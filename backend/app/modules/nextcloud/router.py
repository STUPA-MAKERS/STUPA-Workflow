"""The routes of the linked Nextcloud accounts (spec 003254).

Only a person in the browser uses them: a token gets 403 `cookie_session_required`
(spec 003263). The callback ends in a redirect to the account page, with `linked` or
`error` in the query, because the consent page of Nextcloud sends the browser there.
"""

from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.deps import DbSession, Principal, SettingsDep, refuse_agent_token, require_principal
from app.modules.nextcloud.accounts import (
    AccountService,
    issue_state,
    read_state,
    redirect_uri,
    session_mark,
)
from app.modules.nextcloud.client import NextcloudError, authorize_url
from app.modules.nextcloud.clouds import cloud_of
from app.modules.nextcloud.files import principal_row_id
from app.modules.nextcloud.schemas import AccountOut, ConnectOut
from app.shared.errors import NotFoundError, ProblemDetail, UnauthorizedError

router = APIRouter(prefix="/nextcloud", tags=["nextcloud"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_ERRORS: dict[int | str, dict[str, Any]] = {401: _PROBLEM, 403: _PROBLEM, 404: _PROBLEM}
_SESSION_ONLY = "The Nextcloud accounts need a session in the browser."
#: The account page that the callback sends the browser back to.
ACCOUNT_PAGE = "/account/nextcloud"

Person = Annotated[Principal, Depends(require_principal())]


async def _person_id(db: DbSession, principal: Principal) -> UUID:
    refuse_agent_token(principal, _SESSION_ONLY)
    principal_id = await principal_row_id(db, principal)
    if principal_id is None:
        raise UnauthorizedError("Authentication required.")
    return principal_id


@router.get("/accounts", responses=_ERRORS)
async def list_nextcloud_accounts(
    db: DbSession, settings: SettingsDep, principal: Person
) -> list[AccountOut]:
    """List each allowed cloud with the account of the person in it, without a token."""
    principal_id = await _person_id(db, principal)
    views = await AccountService(db, settings).views(principal_id)
    return [
        AccountOut(
            cloud_key=v.cloud_key,
            cloud_name=v.cloud_name,
            cloud_url=v.cloud_url,
            linked=v.linked,
            user_id=v.user_id,
            display_name=v.display_name,
            reconnect=v.reconnect,
        )
        for v in views
    ]


@router.post("/accounts/{cloud_key}/connect", responses=_ERRORS)
async def connect_nextcloud_account(
    cloud_key: str, request: Request, db: DbSession, settings: SettingsDep, principal: Person
) -> ConnectOut:
    """Start the grant of a cloud: the address of its consent page with a signed `state`."""
    principal_id = await _person_id(db, principal)
    cloud = cloud_of(cloud_key, settings)
    if cloud is None:
        raise NotFoundError("No such cloud.", code="nextcloud_cloud_not_found")
    mark = session_mark(request.cookies.get(settings.session_cookie_name))
    state = issue_state(settings.session_secret, principal_id, cloud.key, mark)
    return ConnectOut(authorize_url=authorize_url(cloud, redirect_uri(settings), state))


def _back(**params: str) -> RedirectResponse:
    return RedirectResponse(
        f"{ACCOUNT_PAGE}?{urlencode(params)}", status_code=status.HTTP_303_SEE_OTHER
    )


@router.get("/callback", responses=_ERRORS, response_class=RedirectResponse)
async def nextcloud_callback(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    principal: Person,
    state: Annotated[str, Query(max_length=2000)] = "",
    code: Annotated[str, Query(max_length=2000)] = "",
) -> RedirectResponse:
    """Take the code of the consent page and link the account (spec 003254).

    A missing code, a wrong or old `state`, and a refused code end on the account page
    with `error`; the code is never read without a valid `state`.
    """
    principal_id = await _person_id(db, principal)
    mark = session_mark(request.cookies.get(settings.session_cookie_name))
    key = read_state(settings.session_secret, state, principal_id, mark) if state else None
    cloud = cloud_of(key, settings) if key is not None else None
    if cloud is None or not code:
        return _back(error="state")
    try:
        await AccountService(db, settings).link(principal_id, cloud, code)
    except NextcloudError:
        return _back(error="refused", cloud=cloud.key)
    await db.commit()
    return _back(linked=cloud.key)


@router.delete("/accounts/{cloud_key}", status_code=status.HTTP_204_NO_CONTENT, responses=_ERRORS)
async def unlink_nextcloud_account(
    cloud_key: str, db: DbSession, settings: SettingsDep, principal: Person
) -> Response:
    """Delete the account of the person in a cloud and its tokens (`Trennen`)."""
    principal_id = await _person_id(db, principal)
    if not await AccountService(db, settings).unlink(principal_id, cloud_key):
        raise NotFoundError("No linked account.", code="nextcloud_account_not_found")
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
