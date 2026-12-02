"""The linked Nextcloud accounts of a person (spec 003254, 003255).

`Verbinden` signs a `state` that names the person, the cloud and a hash of the session
cookie, valid for 10 minutes. The callback takes the code only with a `state` of the
same person and the same session, trades the code for a token pair, reads the user id
and keeps one row for each person and cloud.

The tokens rest sealed in the row and never leave the server. `token_for` gives a valid
access token: it refreshes the pair once before the end of the access token, or after an
answer 401 (`refreshed`). A refused refresh deletes both tokens, and the account page
then shows `Neu verbinden`.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.nextcloud.client import NextcloudClient, NextcloudError, Tokens
from app.modules.nextcloud.clouds import Cloud, cloud_of, clouds
from app.modules.nextcloud.models import NextcloudAccount
from app.settings import Settings

#: The lifetime of a `state` in seconds (spec 003254).
STATE_MAX_AGE = 600
#: A token that ends within this time counts as ended.
EXPIRY_MARGIN = timedelta(seconds=60)
_STATE_SALT = "nextcloud-state"


def _client(cloud: Cloud) -> NextcloudClient:
    return NextcloudClient(cloud)


#: Builds the client of a cloud. A test puts a fake Nextcloud here.
client_of: Callable[[Cloud], NextcloudClient] = _client


def redirect_uri(settings: Settings) -> str:
    """The callback address that the OAuth2 client in Nextcloud must name."""
    return f"{settings.public_base_url.rstrip('/')}/api/nextcloud/callback"


def session_mark(cookie: str | None) -> str:
    """A short hash of the session cookie, so a `state` works only in its session."""
    return hashlib.sha256((cookie or "").encode()).hexdigest()[:32]


def issue_state(secret: str, principal_id: uuid.UUID, cloud_key: str, mark: str) -> str:
    """Sign the `state` of a grant for a person, a cloud and a session."""
    return URLSafeTimedSerializer(secret, salt=_STATE_SALT).dumps(
        {"p": str(principal_id), "c": cloud_key, "s": mark, "n": secrets.token_urlsafe(8)}
    )


def read_state(secret: str, state: str, principal_id: uuid.UUID, mark: str) -> str | None:
    """The cloud key of a valid `state` of this person and session, else None."""
    try:
        data = URLSafeTimedSerializer(secret, salt=_STATE_SALT).loads(state, max_age=STATE_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    valid = (
        isinstance(data, dict)
        and data.get("p") == str(principal_id)
        and data.get("s") == mark
        and isinstance(data.get("c"), str)
    )
    return str(data["c"]) if valid else None


@dataclass(frozen=True, slots=True)
class AccountView:
    """One cloud on the account page: linked or not, and whether it needs a new link."""

    cloud_key: str
    cloud_name: str
    cloud_url: str
    linked: bool
    user_id: str | None = None
    display_name: str | None = None
    reconnect: bool = False


@dataclass(frozen=True, slots=True)
class AccountToken:
    """A valid access token of a person in one cloud, with the user id there."""

    cloud: Cloud
    user_id: str
    token: str


@dataclass(frozen=True, slots=True)
class AccountService:
    """Link, read, refresh and unlink the Nextcloud accounts of one session."""

    session: AsyncSession
    settings: Settings

    async def _rows(self, principal_id: uuid.UUID) -> dict[str, NextcloudAccount]:
        rows = await self.session.scalars(
            select(NextcloudAccount).where(NextcloudAccount.principal_id == principal_id)
        )
        return {row.cloud_key: row for row in rows.all()}

    async def views(self, principal_id: uuid.UUID) -> tuple[AccountView, ...]:
        """Each allowed cloud with the account of the person in it (spec 003254)."""
        rows = await self._rows(principal_id)
        return tuple(
            AccountView(
                cloud_key=cloud.key, cloud_name=cloud.name, cloud_url=cloud.url, linked=False
            )
            if (row := rows.get(cloud.key)) is None
            else AccountView(
                cloud_key=cloud.key,
                cloud_name=cloud.name,
                cloud_url=cloud.url,
                linked=True,
                user_id=row.user_id,
                display_name=row.display_name or row.user_id,
                reconnect=row.refresh_token is None,
            )
            for cloud in clouds(self.settings)
        )

    async def linked_clouds(self, principal_id: uuid.UUID) -> tuple[str, ...]:
        """The keys of the allowed clouds in which the person has a usable account."""
        rows = await self._rows(principal_id)
        return tuple(
            cloud.key
            for cloud in clouds(self.settings)
            if (row := rows.get(cloud.key)) is not None and row.refresh_token is not None
        )

    async def link(self, principal_id: uuid.UUID, cloud: Cloud, code: str) -> None:
        """Trade the code for tokens, read the user and keep one row (spec 003254).

        Raises:
            NextcloudError: The cloud refuses the code or does not answer.
        """
        client = client_of(cloud)
        tokens = await client.exchange(code, redirect_uri(self.settings))
        user = await client.user(tokens.access_token)
        values = {
            "user_id": user.user_id,
            "display_name": user.display_name,
            "access_token": tokens.access_token,
            "refresh_token": tokens.refresh_token,
            "expires_at": tokens.expires_at,
            "linked_at": datetime.now(UTC),
        }
        await self.session.execute(
            pg_insert(NextcloudAccount)
            .values(principal_id=principal_id, cloud_key=cloud.key, **values)
            .on_conflict_do_update(constraint="uq_nextcloud_account_cloud", set_=values)
        )
        await self.session.flush()

    async def unlink(self, principal_id: uuid.UUID, cloud_key: str) -> bool:
        """Delete the account of the person in a cloud; False when there is none."""
        result = await self.session.execute(
            delete(NextcloudAccount)
            .where(NextcloudAccount.principal_id == principal_id)
            .where(NextcloudAccount.cloud_key == cloud_key)
            .returning(NextcloudAccount.id)
        )
        return result.first() is not None

    async def token_for(self, principal_id: uuid.UUID, cloud_key: str) -> AccountToken | None:
        """A valid access token of the person in the cloud, or None without one.

        Raises:
            NextcloudError: The cloud does not answer the refresh.
        """
        return await self._with_token(principal_id, cloud_key, force=False)

    async def refreshed(self, principal_id: uuid.UUID, cloud_key: str) -> AccountToken | None:
        """A new access token after an answer 401, or None after a refused refresh.

        Raises:
            NextcloudError: The cloud does not answer the refresh.
        """
        return await self._with_token(principal_id, cloud_key, force=True)

    async def _with_token(
        self, principal_id: uuid.UUID, cloud_key: str, *, force: bool
    ) -> AccountToken | None:
        """Read the token in a transaction of its own and refresh it when needed.

        Nextcloud gives a new refresh token at each refresh and ends the old one, so the
        new pair must stay even when the request that asked for it fails. The own
        transaction locks the row, so two requests never refresh the same pair. It is not
        a part of the transaction of the caller (spec 000474), so it ends with its block.
        """
        cloud = cloud_of(cloud_key, self.settings)
        if cloud is None:
            return None
        async with (
            AsyncSession(self.session.bind, expire_on_commit=False) as own,
            own.begin(),
        ):
            return await _locked_token(own, principal_id, cloud, force=force)


async def _store(session: AsyncSession, row: NextcloudAccount, tokens: Tokens | None) -> None:
    """Keep a new pair, or delete both tokens after a refused refresh."""
    await session.execute(
        update(NextcloudAccount)
        .where(NextcloudAccount.id == row.id)
        .values(
            access_token=tokens.access_token if tokens is not None else None,
            refresh_token=tokens.refresh_token if tokens is not None else None,
            expires_at=tokens.expires_at if tokens is not None else None,
        )
    )


async def _refresh(session: AsyncSession, row: NextcloudAccount, cloud: Cloud) -> str | None:
    """Refresh the pair of a locked row once; None after a refused refresh.

    Raises:
        NextcloudError: The cloud does not answer.
    """
    if row.refresh_token is None:
        return None
    try:
        tokens = await client_of(cloud).refresh(row.refresh_token)
    except NextcloudError as exc:
        if exc.code not in ("refused", "unauthorized"):
            raise
        await _store(session, row, None)
        return None
    await _store(session, row, tokens)
    return tokens.access_token


async def _locked_token(
    session: AsyncSession, principal_id: uuid.UUID, cloud: Cloud, *, force: bool
) -> AccountToken | None:
    """The token of a locked row: the stored one while fresh, else a refreshed one."""
    row = await session.scalar(
        select(NextcloudAccount)
        .where(NextcloudAccount.principal_id == principal_id)
        .where(NextcloudAccount.cloud_key == cloud.key)
        .with_for_update()
    )
    if row is None or row.access_token is None:
        return None
    fresh = (
        not force
        and row.expires_at is not None
        and row.expires_at - EXPIRY_MARGIN > datetime.now(UTC)
    )
    token = row.access_token if fresh else await _refresh(session, row, cloud)
    return AccountToken(cloud, row.user_id, token) if token is not None else None
