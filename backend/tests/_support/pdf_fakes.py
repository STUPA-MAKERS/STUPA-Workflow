"""Test fakes for the PDF unit tests. They use no real service, MinIO, Redis or database.

`FakePdfSession` serves the database methods that `PdfService` and `RenderPipeline` call
(`get`, `scalar`, `add`, `flush`, `commit`) from an in-memory store. `FakeSessionmaker`
hands that session out as an async context manager. `FakeRenderQueue` collects the enqueued job ids.
"""

from __future__ import annotations

import uuid
from typing import Any


class FakePdfSession:
    """In-memory session. `get` reads the store and `scalar` pops a queue."""

    def __init__(
        self,
        *,
        store: dict[uuid.UUID, Any] | None = None,
        scalar: list[Any] | None = None,
    ) -> None:
        self.store: dict[uuid.UUID, Any] = store or {}
        self._scalar = scalar or []
        self.added: list[Any] = []
        self.committed = 0
        self.flushed = 0

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        self.added.append(obj)
        self.store[obj.id] = obj

    def add_all(self, objs: Any) -> None:
        for obj in objs:
            self.add(obj)

    async def flush(self) -> None:
        self.flushed += 1

    async def commit(self) -> None:
        self.committed += 1

    async def get(self, _model: type, ident: uuid.UUID) -> Any:
        return self.store.get(ident)

    async def scalar(self, _stmt: Any) -> Any:
        return self._scalar.pop(0) if self._scalar else None


class FakeSessionmaker:
    """Callable async context manager that always returns the same session."""

    def __init__(self, session: FakePdfSession) -> None:
        self.session = session

    def __call__(self) -> FakeSessionmaker:
        return self

    async def __aenter__(self) -> FakePdfSession:
        return self.session

    async def __aexit__(self, *_exc: object) -> None:
        return None


class FakeRenderQueue:
    """Collects the enqueued job ids."""

    def __init__(self) -> None:
        self.enqueued: list[uuid.UUID] = []

    async def enqueue(self, job_id: uuid.UUID) -> None:
        self.enqueued.append(job_id)


class FakeProtocolRender:
    """Stand-in for the protocol render of ``RenderOps`` through the document service.

    The real render reads the database and stores a version of the document of each
    variant (spec 003352). The fake records each render, raises the given error, or sets
    the key column of the variant and returns the PDF. The finalize renders both variants.
    """

    def __init__(
        self,
        *,
        pdf: bytes = b"%PDF-1.4 fake",
        error: Exception | None = None,
        build: bool = False,
    ) -> None:
        """With `build`, an internal render also builds the Markdown of the protocol.

        The public Markdown is built once by the snapshot of `_render_both`, so the fake
        reads the same rows in the same order as the render through typst once did.
        """
        self.pdf = pdf
        self.error = error
        self.build = build
        self.calls: list[dict[str, Any]] = []
        self.markdowns: list[str] = []

    def key(self, protocol: Any, *, public: bool) -> str:
        return f"documents/{protocol.id}/{'public' if public else 'internal'}.pdf"

    def install(self, monkeypatch: Any) -> FakeProtocolRender:
        fake = self

        async def _render_pdf(
            svc: Any, protocol: Any, *, public: bool = False, watermark: str | None = None
        ) -> bytes | None:
            fake.calls.append({"protocol": protocol, "public": public, "watermark": watermark})
            if svc.storage is None:
                return None
            if fake.build and not public:
                await svc._build_document(protocol)
            if fake.error is not None:
                raise fake.error
            if not watermark:
                setattr(
                    protocol,
                    "public_pdf_storage_key" if public else "pdf_storage_key",
                    fake.key(protocol, public=public),
                )
            return fake.pdf

        async def _render_both(
            svc: Any, protocol: Any, *, mail_public: bool, compare: bool = True
        ) -> tuple[tuple[tuple[str, bytes], ...], bytes | None]:
            from app.modules.protocol.public import PublicSnapshot, apply_public_snapshot

            if svc.storage is None:
                return (), None
            internal = await _render_pdf(svc, protocol, public=False)
            snapshot = PublicSnapshot()
            await svc._build_document(protocol, public=True, snapshot=snapshot)
            public = await _render_pdf(svc, protocol, public=True)
            apply_public_snapshot(protocol, snapshot, public or b"")
            return (), (public if mail_public else internal)

        async def _render_public(svc: Any, protocol: Any) -> bytes | None:
            return await _render_pdf(svc, protocol, public=True)

        base = "app.modules.protocol.service.render.RenderOps"
        monkeypatch.setattr(f"{base}._render_pdf", _render_pdf)
        monkeypatch.setattr(f"{base}._render_both", _render_both)
        monkeypatch.setattr(f"{base}._render_public", _render_public)
        if self.build:
            from app.modules.protocol.service.document import DocumentOps

            built = DocumentOps._build_document

            async def _recorded(svc: Any, protocol: Any, **kwargs: Any) -> str:
                markdown = await built(svc, protocol, **kwargs)
                fake.markdowns.append(markdown)
                return markdown

            monkeypatch.setattr(DocumentOps, "_build_document", _recorded)
        return self
