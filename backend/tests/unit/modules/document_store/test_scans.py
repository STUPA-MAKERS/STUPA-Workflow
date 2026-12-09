"""The pure parts of an upload of a scan.

(spec 003382) a file is a PDF, a PNG or a JPEG by its bytes; images become one PDF with one
page each and without EXIF data. (spec 003383) the pages of one printed copy go into the
sequence of their numbers; a page without a symbol stays behind its page; a second copy
or a second document is found. (spec 003386) the absent pages of a printed copy are found.
"""

from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from app.modules.document_store import scans
from app.modules.document_store.scans import (
    ScanError,
    ScanPage,
    absent_pages,
    images_to_pdf,
    order_pages,
    page_count,
    part,
    reorder,
    sniff,
)


def _image(kind: str, mode: str = "RGB", *, exif: bool = False) -> bytes:
    out = io.BytesIO()
    image = Image.new(mode, (40, 30), "white")
    if exif:
        data = Image.Exif()
        data[0x010F] = "PhoneMaker"
        image.save(out, kind, exif=data.tobytes())
    else:
        image.save(out, kind)
    return out.getvalue()


def _pdf(count: int) -> bytes:
    writer = PdfWriter()
    for index in range(count):
        writer.add_blank_page(width=100 + index, height=100)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _symbol(page: int, name: str = "A") -> dict[str, Any]:
    return {"page": page, "data": {"t": name, "r": "r", "d": "d", "v": 1}}


def test_the_kind_comes_from_the_bytes() -> None:
    assert sniff(_pdf(1)) == "pdf"
    assert sniff(_image("PNG")) == "png"
    assert sniff(_image("JPEG")) == "jpeg"
    assert sniff(b"hello, I am scan.png") is None


def test_images_become_one_pdf_with_a_page_each() -> None:
    pdf = images_to_pdf([_image("PNG"), _image("PNG", "RGBA")])
    assert page_count(pdf) == 2
    box = PdfReader(io.BytesIO(pdf)).pages[0].mediabox
    assert (float(box.width), float(box.height)) == (40.0, 30.0)


def test_the_pdf_of_a_photo_has_no_exif_data() -> None:
    photo = _image("JPEG", exif=True)
    assert b"PhoneMaker" in photo
    assert b"PhoneMaker" not in images_to_pdf([photo])


def test_a_wrong_image_or_count_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ScanError):
        images_to_pdf([])
    with pytest.raises(ScanError):
        images_to_pdf([_image("PNG")] * 21)
    with pytest.raises(ScanError):
        images_to_pdf([b"\x89PNG\r\n\x1a\nbroken"])
    monkeypatch.setattr(scans, "MAX_POINTS", 100)
    with pytest.raises(ScanError):
        images_to_pdf([_image("PNG")])


def test_a_cut_image_is_refused() -> None:
    whole = _image("PNG")
    with pytest.raises(ScanError):
        images_to_pdf([whole[: len(whole) // 2]])


def test_a_pdf_is_cut_and_sorted_without_a_change_of_its_pages() -> None:
    pdf = _pdf(3)
    assert page_count(part(pdf, 1, 3)) == 2
    widths = [float(p.mediabox.width) for p in PdfReader(io.BytesIO(reorder(pdf, [3, 1, 2]))).pages]
    assert widths == [102.0, 100.0, 101.0]
    with pytest.raises(ScanError):
        page_count(b"%PDF-broken")


def test_the_pages_go_into_the_sequence_of_their_numbers() -> None:
    swapped = order_pages([ScanPage(1, True, _symbol(2)), ScanPage(2, False, _symbol(1))])
    assert swapped.foreign == ()
    assert swapped.sequence == (2, 1)
    assert swapped.pages == ({"page": 1, "aligned": False}, {"page": 2, "aligned": True})


def test_a_page_without_a_symbol_stays_behind_its_page() -> None:
    pages = [
        ScanPage(1, False, None),
        ScanPage(2, True, _symbol(2)),
        ScanPage(3, False, None),
        ScanPage(4, True, _symbol(1)),
    ]
    ordered = order_pages(pages)
    assert ordered.sequence == (1, 4, 2, 3)
    assert ordered.pages[0] == {"page": None, "aligned": False}
    same = order_pages([ScanPage(1, True, _symbol(1)), ScanPage(2, True, None)])
    assert same.sequence == (1, 2)


def test_a_second_copy_or_document_is_found() -> None:
    copies = [ScanPage(i + 1, True, _symbol(n)) for i, n in enumerate((1, 2, 1, 2))]
    assert order_pages(copies).foreign == (3, 4)
    other = [ScanPage(1, True, _symbol(1)), ScanPage(2, True, _symbol(2, "B"))]
    assert order_pages(other).foreign == (2,)


def test_a_symbol_without_a_number_has_no_page() -> None:
    assert ScanPage(1, True, {"page": True}).number is None
    assert ScanPage(1, True, {"page": "1"}).number is None
    assert ScanPage(1, True, {"data": "x"}).name == (None, None, None, None)
    assert ScanPage(1, True, None).name is None


def test_the_absent_pages_of_a_printed_copy_are_found() -> None:
    gap = order_pages([ScanPage(1, True, _symbol(1)), ScanPage(2, True, _symbol(3))])
    assert gap.numbered
    assert absent_pages(gap.pages, 3) == (2,)
    end = order_pages([ScanPage(1, True, _symbol(2)), ScanPage(2, True, _symbol(1))])
    assert absent_pages(end.pages, 3) == (3,)
    assert absent_pages(end.pages, 2) == ()


def test_a_copy_without_page_numbers_is_not_numbered() -> None:
    old = order_pages([ScanPage(1, True, {"data": {"t": "A"}}), ScanPage(2, True, None)])
    assert not old.numbered
