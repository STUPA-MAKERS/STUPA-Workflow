"""A stand-in for the document service of STUPA-MAKERS/templates.

`FakeDocumentClient` records each dataset and answers a small PDF, or fails as the
service does. Each PDF is unique, and a read of a PDF that it rendered answers the
dataset of that PDF with its metadata, as the attachment of a real PDF does. `reads`
gives the answer for another PDF, for example a scan, and `scan_answer` the answer of
the examination of a scan. `printer` binds the client with a
signing key, and `rows` reads the field rows of a form.
"""

from __future__ import annotations

import base64
import io
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pypdf import PdfWriter

from app.modules.document_store.client import DocumentServiceError, ReadAnswer, ScanAnswer
from app.modules.document_store.service import Printer
from app.settings import Settings

PDF = b"%PDF-1.7 fake"


@dataclass
class FakeDocumentClient:
    """Record each dataset and answer a PDF, or raise `error`."""

    datasets: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    error: Exception | None = None
    echo: bool = False
    """With `echo`, the PDF carries ``data`` as JSON, so a test reads what it holds."""
    answer: Callable[[dict[str, Any]], bytes | None] | None = None
    """A PDF for a dataset; ``None`` from it gives the usual answer."""
    reads: dict[bytes, ReadAnswer] = field(default_factory=dict[bytes, ReadAnswer])
    """The read answer of a PDF that this client did not render."""
    read_error: Exception | None = None
    read_by: Callable[[bytes], ReadAnswer | None] | None = None
    """An answer for a PDF that `reads` does not hold, for example a part of a scan."""
    read_calls: list[bytes] = field(default_factory=list[bytes])
    rendered: dict[bytes, dict[str, Any]] = field(default_factory=dict[bytes, dict[str, Any]])
    scan_answer: ScanAnswer | None = None
    """The answer of each scan request; without it a scan answers 500."""
    scan_error: Exception | None = None
    scan_calls: list[tuple[bytes, dict[str, Any]]] = field(
        default_factory=list[tuple[bytes, dict[str, Any]]]
    )
    pages: int | None = None
    """With `pages`, each rendered PDF is a real PDF of so many blank pages."""

    async def render(self, dataset: dict[str, Any]) -> bytes:
        if self.error is not None:
            raise self.error
        self.datasets.append(dataset)
        own = self.answer(dataset) if self.answer is not None else None
        body = json.dumps(dataset["data"], ensure_ascii=False).encode() if self.echo else b""
        fake = PDF + body + f" #{len(self.datasets)}".encode()
        pdf = own if own is not None else _real(fake, self.pages) if self.pages else fake
        self.rendered[pdf] = dataset
        return pdf

    async def read(self, pdf: bytes) -> ReadAnswer:
        if self.read_error is not None:
            raise self.read_error
        self.read_calls.append(pdf)
        if pdf in self.reads:
            return self.reads[pdf]
        own = self.read_by(pdf) if self.read_by is not None else None
        if own is not None:
            return own
        dataset = self.rendered.get(pdf)
        if dataset is None:
            raise DocumentServiceError("no dataset", status=422)
        return ReadAnswer.model_validate(
            {
                "source": "attachment",
                "type": dataset.get("type"),
                "version": dataset.get("version"),
                "uri": dataset.get("uri"),
                "title": dataset["data"].get("title"),
                "correspondent": dataset.get("correspondent"),
                "metadata": dataset.get("metadata"),
                "signature": "valid",
                "dataset": dataset,
            }
        )

    async def scan(self, pdf: bytes, dataset: dict[str, Any]) -> ScanAnswer:
        self.scan_calls.append((pdf, dataset))
        if self.scan_error is not None:
            raise self.scan_error
        if self.scan_answer is None:
            raise DocumentServiceError("no scan answer", status=500)
        return self.scan_answer


def _real(mark: bytes, pages: int) -> bytes:
    """A PDF of `pages` blank pages that holds `mark`, so each PDF stays unique."""
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=100, height=100)
    writer.add_metadata({"/Subject": mark.decode(errors="replace")})
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def signing(settings: Settings) -> Settings:
    """The settings with a signing key, as the document service needs one."""
    return settings.model_copy(
        update={
            "document_signing_key": base64.b64encode(b"k" * 32).decode(),
            "document_signing_key_name": "test",
        }
    )


def printer(client: FakeDocumentClient, settings: Settings) -> Printer:
    """A printer over the fake client."""
    return Printer(client, signing(settings))  # type: ignore[arg-type]


def rows(data: dict[str, Any]) -> list[tuple[str | None, str, object]]:
    """The field rows of a form: (section title, label, value)."""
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


#: A first page with each fact of the protocol and a signature of the minute takers.
FULL_PROTOCOL: dict[str, Any] = {
    "sections": [
        {
            "title": "Sitzung",
            "rows": [
                {"label": fact, "fact": fact}
                for fact in (
                    "gremium",
                    "date",
                    "time",
                    "duration",
                    "kind",
                    "form",
                    "place",
                    "keepers",
                    "quorum",
                    "present",
                    "excused",
                    "absent",
                    "guests",
                )
            ],
        }
    ],
    "signatures": [{"role": "Protokoll", "signer": "keepers"}],
}


async def configure_protocol(session: Any, content: dict[str, Any] | None = None) -> None:
    """Give the protocol type a first page and signatures (spec 003349, 003350)."""
    from sqlalchemy import select

    from app.modules.document_pages.types import DocumentTypes, TypeTexts
    from app.modules.document_store.models import DocumentType

    row = await session.scalar(select(DocumentType).where(DocumentType.kind == "protocol"))
    await DocumentTypes(session).save(
        row, TypeTexts("VS-GRE-PRO-01", "2026-12.1", "Protokoll", content or FULL_PROTOCOL), "test"
    )
    await session.flush()
