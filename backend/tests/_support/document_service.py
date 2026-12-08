"""A stand-in for the document service of STUPA-MAKERS/templates (spec 003315).

`FakeDocumentClient` answers the catalog with the protocol type, the plan type and the
fallback, records each dataset and answers a minimal PDF, or fails as the service does.
`printer` binds it with a signing key, and `rows` reads the field rows of a fallback
document.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.modules.budget.plan_document import PLAN_TYPE
from app.modules.document_store.catalog import CATALOG_CACHE
from app.modules.document_store.client import Catalog
from app.modules.document_store.service import Printer
from app.modules.protocol.dataset import PROTOCOL_EDITION, PROTOCOL_TYPE
from app.settings import Settings

PDF = b"%PDF-1.7 fake"
PLAN_EDITION = "2026-12.1"

_CATALOG: dict[str, Any] = {
    "types": [
        {
            "number": PROTOCOL_TYPE,
            "title": "Sitzungsprotokoll",
            "newest": PROTOCOL_EDITION,
            "editions": [{"edition": PROTOCOL_EDITION, "schema": {}}],
        },
        {
            "number": PLAN_TYPE,
            "title": "Haushaltsplan",
            "newest": PLAN_EDITION,
            "editions": [{"edition": PLAN_EDITION, "schema": {}}],
        },
    ],
    "fallback": {"schema": {}},
}


@dataclass
class FakeDocumentClient:
    """Record each dataset and answer a PDF, or raise `error`."""

    datasets: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    error: Exception | None = None
    echo: bool = False
    """With `echo`, the PDF carries ``data`` as JSON, so a test reads what it holds."""
    answer: Callable[[dict[str, Any]], bytes | None] | None = None
    """A PDF for a dataset; ``None`` from it gives the usual answer."""

    async def catalog(self) -> Catalog:
        return Catalog.model_validate(_CATALOG)

    async def render(self, dataset: dict[str, Any]) -> bytes:
        if self.error is not None:
            raise self.error
        self.datasets.append(dataset)
        own = self.answer(dataset) if self.answer is not None else None
        if own is not None:
            return own
        return PDF + json.dumps(dataset["data"], ensure_ascii=False).encode() if self.echo else PDF


def signing(settings: Settings) -> Settings:
    """The settings with a signing key, as the document service needs one."""
    return settings.model_copy(
        update={
            "document_signing_key": base64.b64encode(b"k" * 32).decode(),
            "document_signing_key_name": "test",
        }
    )


def printer(client: FakeDocumentClient, settings: Settings) -> Printer:
    """A printer over the fake client; the catalog cache starts empty."""
    CATALOG_CACHE.clear()
    return Printer(client, signing(settings))  # type: ignore[arg-type]


def rows(data: dict[str, Any]) -> list[tuple[str | None, str, str | None]]:
    """The field rows of a fallback document: (section title, label, value)."""
    return [
        (section.get("title"), row["label"], row.get("value"))
        for section in data.get("sections", [])
        if section.get("kind") == "fields"
        for row in section["fields"]
    ]


def echo_printer(client: FakeDocumentClient | None = None) -> Printer:
    """A printer whose PDFs carry their ``data``, with the settings of the environment."""
    from app.settings import get_settings

    return printer(client or FakeDocumentClient(echo=True), get_settings())
