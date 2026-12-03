"""A fake Nextcloud for the tests: the OAuth2 token route, the user route and the WebDAV search.

Each person of the fake has a user id, and each file belongs to the set of users that see
it. A code of the consent page names a user. A token names its user; the fake refuses a
token in ``revoked`` with 401 and a refresh token in ``refused`` with 400. ``down`` lets
each request fail. ``calls`` keeps the method and the path of each request, so a test
finds a call that reads content.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs

import httpx

from app.modules.nextcloud.client import NextcloudClient
from app.modules.nextcloud.clouds import Cloud

URL = "https://cloud.example.org"
CLOUD = Cloud(key="stupa", name="StuPa-Cloud", url=URL, client_id="cid", client_secret="csecret")
CLOUDS_JSON = json.dumps(
    [
        {
            "key": CLOUD.key,
            "name": CLOUD.name,
            "url": CLOUD.url,
            "clientId": CLOUD.client_id,
            "clientSecret": CLOUD.client_secret,
        }
    ]
)

_ID = re.compile(r"<oc:fileid/></d:prop><d:literal>(\d+)</d:literal>")
_LIKE = re.compile(r"<d:displayname/></d:prop><d:literal>%(.*)%</d:literal>")


@dataclass
class FakeFile:
    """A file of the fake: its name, its type and the users that see it."""

    name: str
    content_type: str = "application/pdf"
    users: frozenset[str] = frozenset()
    folder: bool = False


@dataclass
class FakeNextcloud:
    """The state of the fake cloud and the requests it got."""

    files: dict[int, FakeFile] = field(default_factory=dict)
    tokens: dict[str, str] = field(default_factory=dict)
    revoked: set[str] = field(default_factory=set)
    refused: set[str] = field(default_factory=set)
    calls: list[tuple[str, str]] = field(default_factory=list)
    down: bool = False
    issued: int = 0

    def _pair(self, user: str) -> httpx.Response:
        self.issued += 1
        access, refresh = f"at-{user}-{self.issued}", f"rt-{user}-{self.issued}"
        self.tokens[access] = user
        self.tokens[refresh] = user
        return httpx.Response(
            200,
            json={
                "access_token": access,
                "refresh_token": refresh,
                "expires_in": 3600,
                "token_type": "Bearer",
                "user_id": user,
            },
        )

    def _user_of(self, request: httpx.Request) -> str | None:
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        return None if token in self.revoked else self.tokens.get(token)

    def _token(self, request: httpx.Request) -> httpx.Response:
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        if form.get("client_id") != CLOUD.client_id:
            return httpx.Response(400)
        if form.get("grant_type") == "authorization_code":
            code = form.get("code", "")
            return (
                self._pair(code.removeprefix("code-"))
                if code.startswith("code-")
                else (httpx.Response(400))
            )
        refresh = form.get("refresh_token", "")
        if refresh in self.refused or refresh not in self.tokens:
            return httpx.Response(400)
        return self._pair(self.tokens[refresh])

    def _search(self, user: str, body: str) -> httpx.Response:
        by_id = _ID.search(body)
        like = _LIKE.search(body)
        term = like.group(1).replace("\\%", "%").replace("\\_", "_").lower() if like else ""
        hits = [
            (file_id, f)
            for file_id, f in sorted(self.files.items(), reverse=True)
            if user in f.users
            and (int(by_id.group(1)) == file_id if by_id else term in f.name.lower())
        ]
        parts = "".join(
            "<d:response><d:href>/x</d:href><d:propstat><d:prop>"
            f"<oc:fileid>{file_id}</oc:fileid><d:displayname>{f.name}</d:displayname>"
            f"<d:getcontenttype>{'' if f.folder else f.content_type}</d:getcontenttype>"
            f"<d:resourcetype>{'<d:collection/>' if f.folder else ''}</d:resourcetype>"
            "</d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>"
            for file_id, f in hits
        )
        return httpx.Response(
            207,
            content=(
                '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" '
                f'xmlns:oc="http://owncloud.org/ns">{parts}</d:multistatus>'
            ).encode(),
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        """Answer one request like a Nextcloud with the OAuth2 app."""
        self.calls.append((request.method, request.url.path))
        if self.down:
            raise httpx.ConnectError("down")
        path = request.url.path
        if path == "/index.php/apps/oauth2/api/v1/token":
            return self._token(request)
        user = self._user_of(request)
        if user is None:
            return httpx.Response(401)
        if path == "/ocs/v2.php/cloud/user":
            return httpx.Response(
                200, json={"ocs": {"data": {"id": user, "display-name": user.title()}}}
            )
        if request.method == "SEARCH" and path == "/remote.php/dav/":
            return self._search(user, request.content.decode())
        return httpx.Response(404)

    def client(self, cloud: Cloud) -> NextcloudClient:
        """A client of the cloud that speaks to this fake."""
        return NextcloudClient(
            cloud,
            client_factory=lambda _t: httpx.AsyncClient(transport=httpx.MockTransport(self.handle)),
        )
