"""Test fakes for the protocol unit suite (without DB, document service, MinIO or Redis).

`FakeSession` combines the two access patterns of
`app.modules.protocol.service.ProtocolService`. It answers `get(model, id)` from a store
and `execute(stmt)` from an **ordered** result queue, as `tests._support.flow_fakes` does.
`FakeStorage` and `FakeMailQueue` record each put and each enqueue call.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from app.modules.notifications.mail import MailMessage


class FakeResult:
    def __init__(self, items: Iterable[Any] = ()) -> None:
        self._items = list(items)

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def first(self) -> Any:
        return self._items[0] if self._items else None

    def tuples(self) -> Any:
        return self

    def scalars(self) -> FakeResult:
        return self

    def all(self) -> list[Any]:
        return list(self._items)


class FakeSession:
    """Answer `get` from the store and `execute` from the ordered queue."""

    def __init__(
        self,
        *,
        store: dict[Any, Any] | None = None,
        results: Iterable[FakeResult] = (),
    ) -> None:
        self.store = store or {}
        self._results = list(results)
        self.scalar_results: list[Any] = []
        self.keeper_rows: list[Any] = []
        self.added: list[Any] = []
        self.deleted: list[Any] = []
        self.flushed = 0
        self.committed = 0

    async def execute(self, _stmt: Any) -> FakeResult:
        """Pop the next result of the ordered queue.

        The header metadata path reads the attendance and the delegations, and these
        queries have no entry in the queue. They get an empty result, so that they do not
        take the result of another query. The header also reads the keeper periods. That
        query returns ``keeper_rows``, which a test sets when it needs them, and never
        takes a result of the queue.
        """
        if "meeting_attendance" in str(_stmt).lower():
            return FakeResult()
        if "meeting_delegation" in str(_stmt).lower():
            return FakeResult()
        if "protocol_keeper_period" in str(_stmt).lower():
            return FakeResult(self.keeper_rows)
        return self._results.pop(0) if self._results else FakeResult()

    async def scalars(self, _stmt: Any) -> FakeResult:
        return self._results.pop(0) if self._results else FakeResult()

    async def scalar(self, _stmt: Any) -> Any:
        """Stand in for `session.scalar` (minute taker name, member count).

        This method uses its own queue and returns `None` by default. It keeps the order
        of the `execute` queue unchanged.

        The render path resolves the corporate design of the protocol, and that query
        has no entry in the queue either. It gets ``None``, so the render falls back to
        the variant name and the query does not take the result of another one.
        """
        text = str(_stmt).lower()
        if text.startswith("select team.") and "join team_meeting_settings" in text:
            return self._stored(_stmt)
        if "cd_variant" in text:
            return None
        if self.scalar_results:
            return self.scalar_results.pop(0)
        return None

    async def get(self, _model: type, ident: Any) -> Any:
        return self.store.get(ident)

    def _stored(self, stmt: Any) -> Any:
        """Answer a read of a team with meeting settings by its id from the store."""
        params = stmt.compile().params.values()
        return next((self.store[v] for v in params if v in self.store), None)

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        self.added.append(obj)

    def add_all(self, objs: Any) -> None:
        for obj in objs:
            self.add(obj)

    async def delete(self, obj: Any) -> None:
        self.deleted.append(obj)

    async def flush(self) -> None:
        self.flushed += 1

    async def commit(self) -> None:
        self.committed += 1


class FakeStorage:
    """Object storage fake that records each put and returns a fixed signed URL."""

    def __init__(self, *, url: str = "https://minio.local/signed") -> None:
        self.url = url
        self.puts: list[tuple[str, int, str]] = []
        self.blobs: dict[str, bytes] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.puts.append((key, len(data), content_type))
        self.blobs[key] = data

    async def get(self, key: str) -> bytes:
        return self.blobs[key]

    def presigned_get_url(
        self, key: str, *, expires_seconds: int, download_name: str | None = None
    ) -> str:
        return f"{self.url}?k={key}"


class FakeMailQueue:
    """Collect the enqueued mails."""

    def __init__(self) -> None:
        self.sent: list[MailMessage] = []

    async def enqueue(self, msg: MailMessage) -> None:
        self.sent.append(msg)


def result(*items: Any) -> FakeResult:
    return FakeResult(items)
