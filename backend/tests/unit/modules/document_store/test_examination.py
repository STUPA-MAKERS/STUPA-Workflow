"""The answer of a scan examination (spec 003384, 003388).

A good answer keeps each field without its image and names the images of the filled
fields; an answer without a page of the document makes the scan unreadable.
"""

from __future__ import annotations

import base64

import pytest

from app.modules.document_store.client import ScanAnswer
from app.modules.document_store.examination import Unreadable, examined


def _answer(pages: list[int | None], image: str | None) -> ScanAnswer:
    return ScanAnswer.model_validate(
        {
            "pages": [{"page": page, "aligned": True} for page in pages],
            "fields": [
                {
                    "path": "/a",
                    "kind": "text",
                    "page": 1,
                    "state": "read",
                    "filled": True,
                    "ink": 0.1,
                    "image": image,
                },
                {"path": "/b", "kind": "text", "page": 2, "state": "missing"},
                {
                    "path": "/c",
                    "kind": "text",
                    "page": 1,
                    "state": "read",
                    "filled": False,
                    "image": base64.b64encode(b"x").decode(),
                },
            ],
        }
    )


def test_the_filled_fields_keep_their_images() -> None:
    found = examined(_answer([1, None], base64.b64encode(b"png").decode()))
    assert found.images == {0: b"png"}
    assert [(f["path"], f["image"]) for f in found.fields] == [
        ("/a", True),
        ("/b", False),
        ("/c", False),
    ]
    assert found.fields[1]["state"] == "missing"


def test_a_broken_image_is_left_out() -> None:
    assert examined(_answer([1], "not base64!")).images == {}
    assert examined(_answer([1], None)).images == {}


def test_a_scan_without_a_page_of_the_document_is_unreadable() -> None:
    with pytest.raises(Unreadable):
        examined(_answer([None], None))
