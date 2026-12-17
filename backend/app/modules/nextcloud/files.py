"""Nextcloud files as the ends of links (spec 003256, 003257, 003258, 003259, 003260).

A link names a Nextcloud file by the id of its row in ``nextcloud_file``. The id comes
from the key of the cloud and the `fileId` (``file_ref``), so the link search names a
file before a row exists, and the platform stores each file once. The row holds no name,
path or content (spec 000177).

Each read asks the cloud with the token of the reader (``FileLinks.see``). The answer for
one reader and one file may rest in the cache for at most 5 minutes. A reader without a
usable account, a token without the scope `nextcloud:use` and a file that Nextcloud does
not find for the reader give no access. A cloud that does not answer gives the state
`down`, so the page shows `nicht erreichbar` and the rest of the page loads.
"""

from __future__ import annotations

import json
import re
import uuid
import zlib
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.nextcloud.accounts import AccountService, AccountToken, client_of
from app.modules.nextcloud.client import SEARCH_LIMIT, FileHit, NextcloudError, by_name
from app.modules.nextcloud.clouds import Cloud, clouds
from app.modules.nextcloud.models import NextcloudFile
from app.settings import Settings, get_settings

#: The link kind of a Nextcloud file.
LINK_KIND = "nextcloud"
#: The mark in the OAuth scope cap that lets a token use the accounts of its owner
#: (spec 003263). No role holds it: a session cookie passes the cap anyway.
NEXTCLOUD_USE = "org.integration.nextcloud.use"
#: The time in seconds that the answer for one reader and one file may rest in the cache.
CACHE_SECONDS = 300
#: The high 32 bits of the id of a file row: the bytes of `nccf`.
_PREFIX = int.from_bytes(b"nccf") << 96
_CLOUD_BITS = (1 << 32) - 1
_FILE_BITS = (1 << 64) - 1
_PASTED = re.compile(r"^(?:/index\.php)?/f/(\d{1,18})(?:[/?#].*)?$")

SeeState = Literal["ok", "none", "down"]


def _crc(key: str) -> int:
    return zlib.crc32(key.encode())


def file_ref(cloud_key: str, file_id: int) -> uuid.UUID:
    """The id of the row of the file with this id in this cloud."""
    return uuid.UUID(int=_PREFIX | (_crc(cloud_key) << 64) | (file_id & _FILE_BITS))


def ref_parts(ref: uuid.UUID, allowed: Collection[Cloud]) -> tuple[Cloud, int] | None:
    """The cloud and the `fileId` of a row id, or None for another id or cloud."""
    crc = (ref.int >> 64) & _CLOUD_BITS
    file_id = ref.int & _FILE_BITS
    cloud = next((c for c in allowed if _crc(c.key) == crc), None)
    valid = ref.int >> 96 == _PREFIX >> 96 and file_id > 0 and cloud is not None
    return (cloud, file_id) if valid and cloud is not None else None


def pasted(term: str, allowed: Collection[Cloud]) -> tuple[Cloud, int] | None:
    """The cloud and the `fileId` of a pasted address `<url>/f/<id>` (spec 003259)."""
    text = term.strip()
    cloud = next((c for c in allowed if text.startswith(c.url + "/")), None)
    found = _PASTED.match(text[len(cloud.url) :]) if cloud is not None else None
    return (cloud, int(found.group(1))) if cloud is not None and found is not None else None


@dataclass(frozen=True, slots=True)
class FileView:
    """A file as one reader sees it: its state and, with access, its facts."""

    state: SeeState
    name: str | None = None
    content_type: str | None = None
    folder: bool = False
    url: str | None = None


NO_ACCESS = FileView(state="none")
DOWN = FileView(state="down")


def view_of(cloud: Cloud, hit: FileHit | None) -> FileView:
    """The view of a search hit, or no access without a hit."""
    return (
        FileView(
            state="ok",
            name=hit.name,
            content_type=hit.content_type,
            folder=hit.folder,
            url=cloud.file_url(hit.file_id),
        )
        if hit is not None
        else NO_ACCESS
    )


class ViewCache(Protocol):
    """The cache of the views of one reader; a failure of the cache is a miss."""

    async def get(self, key: str) -> str | None:
        """The stored text, or None."""
        ...

    async def set(self, key: str, value: str, seconds: int) -> None:
        """Store a text for a time."""
        ...


class RedisLike(Protocol):
    """The two calls of a Redis client that the cache uses."""

    async def get(self, key: str) -> object:
        """Read a key."""
        ...

    async def set(self, key: str, value: str, *, ex: int) -> object:
        """Write a key with a lifetime."""
        ...


def _no_cache() -> ViewCache | None:
    return None


#: Builds the cache of the views. The app puts the Redis cache here; a test leaves None.
cache_of: Callable[[], ViewCache | None] = _no_cache


def _cache_key(principal_id: uuid.UUID, ref: uuid.UUID) -> str:
    return f"nextcloud:see:{principal_id}:{ref}"


def _dump(view: FileView) -> str:
    return json.dumps(
        {"n": view.name, "t": view.content_type, "f": view.folder, "u": view.url, "s": view.state}
    )


def _load(text: str | None) -> FileView | None:
    try:
        raw = json.loads(text) if text is not None else None
    except ValueError:
        return None
    if not isinstance(raw, dict) or raw.get("s") not in ("ok", "none"):
        return None
    return FileView(
        state=raw["s"],
        name=raw.get("n"),
        content_type=raw.get("t"),
        folder=bool(raw.get("f")),
        url=raw.get("u"),
    )


async def principal_row_id(session: AsyncSession, principal: Principal) -> uuid.UUID | None:
    """The id of the row of the person, or None."""
    return await session.scalar(select(PrincipalRow.id).where(PrincipalRow.sub == principal.sub))


@dataclass(frozen=True, slots=True)
class SearchResult:
    """The hits of the clouds of a person, and whether a cloud did not answer."""

    hits: tuple[tuple[uuid.UUID, Cloud, FileHit], ...]
    down: bool


@dataclass(frozen=True, slots=True)
class FileLinks:
    """Read, store and search the Nextcloud files of links for one session."""

    session: AsyncSession
    settings: Settings

    @classmethod
    def on(cls, session: AsyncSession) -> FileLinks:
        """The file links of a session with the settings of the app."""
        return cls(session, get_settings())

    def _accounts(self) -> AccountService:
        return AccountService(self.session, self.settings)

    async def stored(self, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, tuple[Cloud, int]]:
        """The cloud and the `fileId` of the stored rows with these ids."""
        allowed = clouds(self.settings)
        rows = (
            await self.session.scalars(select(NextcloudFile).where(NextcloudFile.id.in_(list(ids))))
            if ids
            else None
        )
        found = rows.all() if rows is not None else []
        return {
            row.id: (cloud, row.file_id)
            for row in found
            if (cloud := next((c for c in allowed if c.key == row.cloud_key), None)) is not None
        }

    async def store(self, ref: uuid.UUID) -> bool:
        """Store the row of a file id once; False for an id of no allowed cloud."""
        parts = ref_parts(ref, clouds(self.settings))
        if parts is None:
            return False
        await self.session.execute(
            pg_insert(NextcloudFile)
            .values(id=ref, cloud_key=parts[0].key, file_id=parts[1])
            .on_conflict_do_nothing()
        )
        return True

    async def _ask(self, account: AccountToken, file_id: int, principal_id: uuid.UUID) -> FileView:
        """Ask the cloud for one file with the token of the reader, once more after a 401."""
        client = client_of(account.cloud)
        try:
            return view_of(
                account.cloud, await client.file(account.token, account.user_id, file_id)
            )
        except NextcloudError as exc:
            if exc.code != "unauthorized":
                return DOWN
        try:
            again = await self._accounts().refreshed(principal_id, account.cloud.key)
            hit = (
                await client.file(again.token, again.user_id, file_id)
                if again is not None
                else None
            )
        except NextcloudError:
            return DOWN
        return view_of(account.cloud, hit) if again is not None else NO_ACCESS

    async def _try_token(
        self, principal_id: uuid.UUID, cloud: Cloud
    ) -> AccountToken | None | NextcloudError:
        """The token of the reader in a cloud, or the failure of its refresh."""
        try:
            return await self._accounts().token_for(principal_id, cloud.key)
        except NextcloudError as exc:
            return exc

    async def see(
        self, principal: Principal, ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, FileView]:
        """The view of each file for the reader (spec 003257).

        A row id that names no allowed cloud, a reader without an account and a token
        without the scope `nextcloud:use` give no access.
        """
        stored = await self.stored(ids)
        principal_id = await principal_row_id(self.session, principal)
        if principal_id is None or not principal.scope_allows(NEXTCLOUD_USE):
            return dict.fromkeys(ids, NO_ACCESS)
        needed = {cloud.key: cloud for cloud, _ in stored.values()}
        tokens = {key: await self._try_token(principal_id, cloud) for key, cloud in needed.items()}
        cache = cache_of()
        return {
            ref: await self._see_one(principal_id, ref, stored.get(ref), cache, tokens)
            for ref in ids
        }

    async def _see_one(
        self,
        principal_id: uuid.UUID,
        ref: uuid.UUID,
        parts: tuple[Cloud, int] | None,
        cache: ViewCache | None,
        tokens: Mapping[str, AccountToken | None | NextcloudError],
    ) -> FileView:
        """The view of one file: from the cache, else from the cloud."""
        if parts is None:
            return NO_ACCESS
        key = _cache_key(principal_id, ref)
        cached = _load(await _cache_get(cache, key))
        if cached is not None:
            return cached
        account = tokens.get(parts[0].key)
        view = (
            DOWN
            if isinstance(account, NextcloudError)
            else NO_ACCESS
            if account is None
            else await self._ask(account, parts[1], principal_id)
        )
        if view.state != "down" and account is not None:
            await _cache_set(cache, key, _dump(view))
        return view

    async def search(self, principal: Principal, term: str) -> SearchResult:
        """Search the linked clouds of the person for a name or a pasted address (spec 003259)."""
        principal_id = await principal_row_id(self.session, principal)
        if principal_id is None or not principal.scope_allows(NEXTCLOUD_USE):
            return SearchResult(hits=(), down=False)
        linked = set(await self._accounts().linked_clouds(principal_id))
        allowed = tuple(c for c in clouds(self.settings) if c.key in linked)
        one = pasted(term, allowed)
        results = [await self._search_cloud(principal_id, cloud, term, one) for cloud in allowed]
        return SearchResult(
            hits=tuple(hit for found, _ in results for hit in found),
            down=any(down for _, down in results),
        )

    async def _search_cloud(
        self, principal_id: uuid.UUID, cloud: Cloud, term: str, one: tuple[Cloud, int] | None
    ) -> tuple[tuple[tuple[uuid.UUID, Cloud, FileHit], ...], bool]:
        """The hits of one cloud and whether it failed; a pasted address asks for one file."""
        if one is not None and one[0].key != cloud.key:
            return ((), False)
        try:
            account = await self._accounts().token_for(principal_id, cloud.key)
            found = await _hits(cloud, account, term, one[1] if one is not None else None)
        except NextcloudError:
            return ((), True)
        return (tuple((file_ref(cloud.key, hit.file_id), cloud, hit) for hit in found), False)


async def _hits(
    cloud: Cloud, account: AccountToken | None, term: str, file_id: int | None
) -> tuple[FileHit, ...]:
    """Ask one cloud: for one file by its id, else for names that hold the term."""
    if account is None:
        return ()
    client = client_of(cloud)
    if file_id is not None:
        hit = await client.file(account.token, account.user_id, file_id)
        return (hit,) if hit is not None else ()
    return await client.search(account.token, account.user_id, by_name(term.strip()), SEARCH_LIMIT)


async def _cache_get(cache: ViewCache | None, key: str) -> str | None:
    if cache is None:
        return None
    try:
        return await cache.get(key)
    except Exception:
        return None


async def _cache_set(cache: ViewCache | None, key: str, value: str) -> None:
    if cache is None:
        return
    try:
        await cache.set(key, value, CACHE_SECONDS)
    except Exception:
        return


@dataclass(frozen=True, slots=True)
class RedisViewCache:
    """The cache of the views on a shared ``redis.asyncio`` client."""

    client: RedisLike

    async def get(self, key: str) -> str | None:
        """The stored text, or None."""
        raw = await self.client.get(key)
        return raw.decode() if isinstance(raw, bytes) else raw if isinstance(raw, str) else None

    async def set(self, key: str, value: str, seconds: int) -> None:
        """Store a text for a time."""
        await self.client.set(key, value, ex=seconds)
