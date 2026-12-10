"""The pure parts of an upload of a scan (spec 003382, 003383, 003389).

* :func:`sniff` finds the type of a file from its first bytes.
* :func:`images_to_pdf` makes one PDF from the images of an upload, without EXIF data.
* :func:`order_pages` checks that the pages show one printed copy and finds their sequence.
* :func:`absent_pages` finds the pages of a printed copy that a scan does not show.
* :func:`page_count`, :func:`part` and :func:`reorder` read and cut a PDF with pypdf.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

FileKind = Literal["pdf", "png", "jpeg"]

#: The most images of one upload (spec 003382).
MAX_IMAGES = 20
#: The most points of one image (spec 003382).
MAX_POINTS = 40_000_000
#: The most pages that the service reads in one request (rule 000041 of STUPA-MAKERS/templates).
READ_PAGES = 20
#: The most pages of a scan (spec 003383).
MAX_SCAN_PAGES = 100

_SIGNATURES: tuple[tuple[bytes, FileKind], ...] = (
    (b"%PDF-", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
)
_NAME_KEYS = ("t", "r", "d", "v")


class ScanError(ValueError):
    """A file of an upload is not a usable PDF or image."""


def sniff(data: bytes) -> FileKind | None:
    """The type of a file from its first bytes, else None (spec 003382)."""
    return next((kind for head, kind in _SIGNATURES if data.startswith(head)), None)


def _page_of(data: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(data))
    except (UnidentifiedImageError, OSError) as exc:
        raise ScanError("not an image") from exc
    width, height = image.size
    if width * height > MAX_POINTS:
        raise ScanError("too many points")
    try:
        image.load()
    except OSError as exc:
        raise ScanError("not an image") from exc
    return image if image.mode in {"RGB", "L", "CMYK"} else image.convert("RGB")


def images_to_pdf(images: Sequence[bytes]) -> bytes:
    """One PDF with one page for each image, in their sequence (spec 003382).

    The size in points and the direction of each image stay. The PDF holds the points of
    the images only, so no EXIF data goes into it.

    Raises:
        ScanError: A file is not an image, or an image has too many points.
    """
    if not images or len(images) > MAX_IMAGES:
        raise ScanError("wrong count of images")
    pages = [_page_of(data) for data in images]
    out = io.BytesIO()
    pages[0].save(out, "PDF", save_all=True, append_images=pages[1:], resolution=72.0)
    return out.getvalue()


def _reader(pdf: bytes) -> PdfReader:
    try:
        return PdfReader(io.BytesIO(pdf))
    except (PdfReadError, OSError, ValueError) as exc:
        raise ScanError("not a PDF") from exc


def page_count(pdf: bytes) -> int:
    """The count of the pages of a PDF.

    Raises:
        ScanError: The bytes are not a PDF that pypdf reads.
    """
    try:
        return len(_reader(pdf).pages)
    except (PdfReadError, OSError, ValueError) as exc:
        raise ScanError("not a PDF") from exc


def _write(reader: PdfReader, indexes: Sequence[int]) -> bytes:
    writer = PdfWriter()
    for index in indexes:
        writer.add_page(reader.pages[index])
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def part(pdf: bytes, start: int, stop: int) -> bytes:
    """A PDF of the pages ``start`` to ``stop - 1`` (from 0) of a PDF, without a change."""
    return _write(_reader(pdf), range(start, stop))


def reorder(pdf: bytes, sequence: Sequence[int]) -> bytes:
    """A PDF with the pages of a PDF in a new sequence (positions from 1)."""
    return _write(_reader(pdf), [position - 1 for position in sequence])


@dataclass(frozen=True, slots=True)
class ScanPage:
    """One page of an upload: its position (from 1), its alignment and its symbol."""

    position: int
    aligned: bool
    symbol: dict[str, Any] | None

    @property
    def number(self) -> int | None:
        """The page number in the document from the symbol, else None."""
        page = self.symbol.get("page") if self.symbol else None
        return page if isinstance(page, int) and not isinstance(page, bool) else None

    @property
    def name(self) -> tuple[object, ...] | None:
        """``t``, ``r``, ``d`` and ``v`` of the key ``data`` of the symbol, else None."""
        if self.symbol is None:
            return None
        data = self.symbol.get("data")
        found = data if isinstance(data, dict) else {}
        return tuple(found.get(key) for key in _NAME_KEYS)


@dataclass(frozen=True, slots=True)
class Ordered:
    """The result of :func:`order_pages`.

    Attributes:
        foreign: The positions of the pages of a second printed copy; empty if none.
        sequence: The positions of the pages in the sequence of their page numbers.
        pages: For each page of ``sequence``, its page number and its alignment.
        numbered: Each page with a symbol has a page number (spec 003389).
    """

    foreign: tuple[int, ...]
    sequence: tuple[int, ...]
    pages: tuple[dict[str, Any], ...]
    numbered: bool = True


def _foreign(pages: Sequence[ScanPage]) -> tuple[int, ...]:
    marked = [page for page in pages if page.symbol is not None]
    first = marked[0].name if marked else None
    return tuple(
        page.position
        for index, page in enumerate(marked)
        if page.name != first
        or any(seen.name == first and seen.number == page.number for seen in marked[:index])
    )


def _blocks(pages: Sequence[ScanPage]) -> tuple[list[ScanPage], list[list[ScanPage]]]:
    starts = [index for index, page in enumerate(pages) if page.symbol is not None]
    ends = [*starts[1:], len(pages)]
    lead = list(pages[: starts[0]] if starts else pages)
    return lead, [list(pages[start:end]) for start, end in zip(starts, ends, strict=True)]


def order_pages(pages: Sequence[ScanPage]) -> Ordered:
    """Check that the pages show one printed copy and sort them by their numbers (spec 003383).

    A page without a symbol stays behind the page that it followed. The pages before the
    first page with a symbol stay in front.
    """
    foreign = _foreign(pages)
    if foreign:
        return Ordered(foreign, (), ())
    lead, rest = _blocks(pages)
    ordered = lead + [
        page for block in sorted(rest, key=lambda b: b[0].number or 0) for page in block
    ]
    return Ordered(
        (),
        tuple(page.position for page in ordered),
        tuple({"page": page.number, "aligned": page.aligned} for page in ordered),
        all(page.number is not None for page in ordered if page.symbol is not None),
    )


def absent_pages(pages: Sequence[dict[str, Any]], count: int) -> tuple[int, ...]:
    """The page numbers from 1 to ``count`` that no page of a scan shows (spec 003389)."""
    shown = {page.get("page") for page in pages}
    return tuple(number for number in range(1, count + 1) if number not in shown)
