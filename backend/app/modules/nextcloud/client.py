"""The HTTP client of one Nextcloud: the OAuth2 token calls, the user and the WebDAV search.

Each call goes to the address of a cloud of `NEXTCLOUD_CLOUDS` and follows no redirect
(spec 003252). A file call carries the access token of the person, so Nextcloud answers
only with what that person may see (spec 003257). The client reads no file content
(spec 003260): the WebDAV search asks only for the id, the name, the type and the kind.

A failure is a `NextcloudError` with a short cause code and never the text of an
exception or of an answer, because such a text can hold a token.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

import httpx

from app.modules.nextcloud.clouds import Cloud

#: The causes of a failed call. `unauthorized`: Nextcloud refuses the token.
#: `refused`: Nextcloud refuses a code or a refresh token. `format`: an answer that is not
#: the format of the API.
ErrorCode = Literal[
    "timeout", "unreachable", "redirect", "unauthorized", "refused", "status", "format"
]

TIMEOUT_SECONDS = 8.0
#: The most hits of one search for each cloud (spec 003259).
SEARCH_LIMIT = 20
#: The largest answer that the client reads.
MAX_ANSWER_BYTES = 2_000_000

_DAV = "DAV:"
_OC = "http://owncloud.org/ns"


class NextcloudError(Exception):
    """A call to Nextcloud failed. ``code`` is the short cause."""

    def __init__(self, code: ErrorCode) -> None:
        """Keep the cause code."""
        super().__init__(code)
        self.code: ErrorCode = code


@dataclass(frozen=True, slots=True)
class Tokens:
    """A token pair of a person and the end of the access token."""

    access_token: str
    refresh_token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class NextcloudUser:
    """The user id and the name of a person in Nextcloud."""

    user_id: str
    display_name: str


@dataclass(frozen=True, slots=True)
class FileHit:
    """A file or a folder that the person sees: its id, name, type and kind."""

    file_id: int
    name: str
    content_type: str | None
    folder: bool


def _client(timeout_seconds: float) -> httpx.AsyncClient:  # pragma: no cover - real HTTP
    return httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(timeout_seconds))


def authorize_url(cloud: Cloud, redirect_uri: str, state: str) -> str:
    """The address of the consent page of the cloud for the authorization code grant."""
    query = urlencode(
        {
            "response_type": "code",
            "client_id": cloud.client_id,
            "redirect_uri": redirect_uri,
            "state": state,
        }
    )
    return f"{cloud.url}/index.php/apps/oauth2/authorize?{query}"


def _escape(text: str) -> str:
    """Escape a text for an XML literal."""
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _like(term: str) -> str:
    """The pattern of a name search: the term anywhere, with `%` and `_` as plain text."""
    plain = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{plain}%"


def search_body(user_id: str, where: str, limit: int) -> str:
    """The body of a WebDAV SEARCH over the files of the user, newest change first."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<d:searchrequest xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">'
        "<d:basicsearch><d:select><d:prop>"
        "<oc:fileid/><d:displayname/><d:getcontenttype/><d:resourcetype/>"
        "</d:prop></d:select>"
        f"<d:from><d:scope><d:href>/files/{_escape(user_id)}</d:href>"
        "<d:depth>infinity</d:depth></d:scope></d:from>"
        f"<d:where>{where}</d:where>"
        "<d:orderby><d:order><d:prop><d:getlastmodified/></d:prop>"
        "<d:descending/></d:order></d:orderby>"
        f"<d:limit><d:nresults>{limit}</d:nresults></d:limit>"
        "</d:basicsearch></d:searchrequest>"
    )


def by_id(file_id: int) -> str:
    """The condition of the search for one file id."""
    return f"<d:eq><d:prop><oc:fileid/></d:prop><d:literal>{file_id}</d:literal></d:eq>"


def by_name(term: str) -> str:
    """The condition of the search for a part of a name; an empty term finds each file."""
    return (
        "<d:like><d:prop><d:displayname/></d:prop>"
        f"<d:literal>{_escape(_like(term))}</d:literal></d:like>"
    )


def _hit(response: ET.Element) -> FileHit | None:
    """Read one `d:response` of a multistatus answer; a part without an id is None."""
    prop = response.find(f"{{{_DAV}}}propstat/{{{_DAV}}}prop")
    raw_id = prop.findtext(f"{{{_OC}}}fileid") if prop is not None else None
    if prop is None or raw_id is None or not raw_id.strip().isdigit():
        return None
    kind = prop.find(f"{{{_DAV}}}resourcetype")
    folder = kind is not None and kind.find(f"{{{_DAV}}}collection") is not None
    return FileHit(
        file_id=int(raw_id.strip()),
        name=(prop.findtext(f"{{{_DAV}}}displayname") or "").strip(),
        content_type=(prop.findtext(f"{{{_DAV}}}getcontenttype") or None),
        folder=folder,
    )


def parse_multistatus(body: bytes) -> tuple[FileHit, ...]:
    """Read the hits of a WebDAV multistatus answer.

    Raises:
        NextcloudError: ``format`` for an answer that is no multistatus or has a DOCTYPE.
    """
    if b"<!DOCTYPE" in body or b"<!ENTITY" in body:
        raise NextcloudError("format")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise NextcloudError("format") from exc
    if root.tag != f"{{{_DAV}}}multistatus":
        raise NextcloudError("format")
    hits = (_hit(part) for part in root.findall(f"{{{_DAV}}}response"))
    return tuple(hit for hit in hits if hit is not None)


def _expires(seconds: object, now: datetime) -> datetime:
    """The end of an access token from its `expires_in`; one hour without a number."""
    return now + timedelta(seconds=seconds if isinstance(seconds, int) and seconds > 0 else 3600)


@dataclass(frozen=True, slots=True)
class NextcloudClient:
    """Speak to one cloud. A test injects the HTTP client factory."""

    cloud: Cloud
    timeout_seconds: float = TIMEOUT_SECONDS
    client_factory: Callable[[float], httpx.AsyncClient] = _client

    async def _request(
        self,
        method: Literal["GET", "POST", "SEARCH"],
        path: str,
        *,
        token: str | None = None,
        data: Mapping[str, str] | None = None,
        content: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """Send one request to the cloud and return an answer with a success status.

        Raises:
            NextcloudError: The cloud does not answer in time, answers with a redirect or
                an error, or the answer is too large.
        """
        auth = {"Authorization": f"Bearer {token}"} if token is not None else {}
        try:
            async with self.client_factory(self.timeout_seconds) as client:
                response = await client.request(
                    method,
                    f"{self.cloud.url}{path}",
                    data=data,
                    content=content,
                    headers={**auth, **(headers or {})},
                    timeout=self.timeout_seconds,
                )
        except httpx.TimeoutException as exc:
            raise NextcloudError("timeout") from exc
        except httpx.HTTPError as exc:
            raise NextcloudError("unreachable") from exc
        if 300 <= response.status_code < 400:
            raise NextcloudError("redirect")
        if response.status_code == 401:
            raise NextcloudError("unauthorized")
        if response.status_code in (400, 403) and token is None:
            raise NextcloudError("refused")
        if not 200 <= response.status_code < 300:
            raise NextcloudError("status")
        if len(response.content) > MAX_ANSWER_BYTES:
            raise NextcloudError("format")
        return response

    async def _tokens(self, form: Mapping[str, str]) -> Tokens:
        """Call the token route and read the pair."""
        now = datetime.now(UTC)
        response = await self._request(
            "POST",
            "/index.php/apps/oauth2/api/v1/token",
            data={
                **form,
                "client_id": self.cloud.client_id,
                "client_secret": self.cloud.client_secret,
            },
            headers={"Accept": "application/json"},
        )
        try:
            raw = response.json()
        except ValueError as exc:
            raise NextcloudError("format") from exc
        access = raw.get("access_token") if isinstance(raw, dict) else None
        refresh = raw.get("refresh_token") if isinstance(raw, dict) else None
        if not isinstance(access, str) or not isinstance(refresh, str):
            raise NextcloudError("format")
        return Tokens(access, refresh, _expires(raw.get("expires_in"), now))

    async def exchange(self, code: str, redirect_uri: str) -> Tokens:
        """Trade the code of the consent page for a token pair (spec 003254)."""
        return await self._tokens(
            {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri}
        )

    async def refresh(self, refresh_token: str) -> Tokens:
        """Get a new token pair with the refresh token (spec 003255)."""
        return await self._tokens({"grant_type": "refresh_token", "refresh_token": refresh_token})

    async def user(self, token: str) -> NextcloudUser:
        """Read the user id and the name of the owner of the token."""
        response = await self._request(
            "GET",
            "/ocs/v2.php/cloud/user?format=json",
            token=token,
            headers={"OCS-APIRequest": "true", "Accept": "application/json"},
        )
        try:
            raw = response.json()
        except ValueError as exc:
            raise NextcloudError("format") from exc
        data = raw.get("ocs", {}).get("data", {}) if isinstance(raw, dict) else {}
        user_id = data.get("id") if isinstance(data, dict) else None
        if not isinstance(user_id, str) or not user_id:
            raise NextcloudError("format")
        name = data.get("display-name") or data.get("displayname") or user_id
        return NextcloudUser(user_id=user_id, display_name=str(name))

    async def search(self, token: str, user_id: str, where: str, limit: int) -> tuple[FileHit, ...]:
        """Search the files of the person with the WebDAV SEARCH of the cloud."""
        response = await self._request(
            "SEARCH",
            "/remote.php/dav/",
            token=token,
            content=search_body(user_id, where, limit),
            headers={"Content-Type": "text/xml; charset=utf-8"},
        )
        return parse_multistatus(response.content)

    async def file(self, token: str, user_id: str, file_id: int) -> FileHit | None:
        """The file with this id if the person sees it, else None (spec 003257)."""
        hits = await self.search(token, user_id, by_id(file_id), 1)
        return next((hit for hit in hits if hit.file_id == file_id), None)
