"""Uploaded images in protocols: sanitizer, render assets and the public image ids."""

from __future__ import annotations

import base64
import uuid
from datetime import UTC, datetime
from datetime import date as _date
from types import SimpleNamespace
from typing import Any

import pytest

from app.modules.protocol import dataset as ds
from app.modules.protocol.markdown import sanitize_user_markdown
from app.modules.protocol.public import PublicProtocolService, PublicSnapshot, PublicTop
from app.shared.errors import NotFoundError

A = uuid.UUID("0b7c6f0e-3a51-4c3e-9b8e-6f1d2a3b4c5d")
B = uuid.UUID("1b7c6f0e-3a51-4c3e-9b8e-6f1d2a3b4c5d")
C = uuid.UUID("2b7c6f0e-3a51-4c3e-9b8e-6f1d2a3b4c5d")


def test_sanitizer_keeps_the_canonical_image_path() -> None:
    body = f"![Foto](/api/media/images/{A})"
    assert sanitize_user_markdown(body) == body


def test_sanitizer_still_neutralizes_other_absolute_paths() -> None:
    out = sanitize_user_markdown(f"![x](/api/media/images/{A}/../../etc/passwd) ![y](/etc/passwd)")
    assert "/etc/passwd" not in out
    assert out.count("(Bild entfernt)") == 2


def test_the_dataset_refers_to_each_loaded_image_by_name() -> None:
    """Rule: (spec 003315). A loaded image goes into ``images``; the body names it."""
    body = f"![b](/api/media/images/{B})\n\n![a](/api/media/images/{A})\n"
    text, images = ds.with_images(body, {f"img-{B}.jpg": b"BBB", f"img-{A}.png": b"AAA"})
    assert text == f"![b](img-{B}.jpg)\n\n![a](img-{A}.png)\n"
    assert [(i["name"], i["media_type"]) for i in images] == [
        (f"img-{B}.jpg", "image/jpeg"),
        (f"img-{A}.png", "image/png"),
    ]
    assert images[0]["content"] == base64.b64encode(b"BBB").decode()


def test_an_image_that_did_not_load_keeps_its_path() -> None:
    """The PDF then shows the text of the image."""
    body = f"![weg](/api/media/images/{C})"
    assert ds.with_images(body, {}) == (body, [])


def test_the_head_logo_is_the_first_uploaded_title_logo() -> None:
    assets = {"a1-logo.png": b"LOGO", "b2.svg": b"<svg/>"}
    assert ds.logo(assets, ("Vendored", "b2.svg", "a1-logo.png")) == {
        "media_type": "image/png",
        "content": base64.b64encode(b"LOGO").decode(),
    }
    assert ds.logo({}, ("Vendored",)) is None


class _Result:
    def __init__(self, row: Any) -> None:
        self._row = row

    def first(self) -> Any:
        return self._row


class _PublicSession:
    def __init__(self, row: Any) -> None:
        self.row = row

    async def execute(self, _stmt: object) -> _Result:
        return _Result(self.row)


def _visibleadd_image(snapshot: PublicSnapshot) -> tuple[Any, Any, Any]:
    protocol = SimpleNamespace(
        id=uuid.uuid4(),
        finalized_at=datetime(2026, 10, 2, tzinfo=UTC),
        public_content=snapshot.model_dump(mode="json", by_alias=True),
    )
    meeting = SimpleNamespace(title="Sitzung", date=_date(2026, 9, 29))
    gremium = SimpleNamespace(id=uuid.uuid4(), name="StuPa", slug="stupa")
    return protocol, meeting, gremium


async def test_public_image_ids_come_from_the_public_markdown_only() -> None:
    snapshot = PublicSnapshot(
        tops=[
            PublicTop(number=1, title="Offen", markdown=f"![a](/api/media/images/{A})"),
            PublicTop(
                number=2,
                title="Geheim",
                nonPublic=True,
                markdown=f"![b](/api/media/images/{B})",
            ),
        ],
        markdown=f"![c](/api/media/images/{C})",
    )
    svc = PublicProtocolService(_PublicSession(_visibleadd_image(snapshot)))  # pyright: ignore[reportArgumentType]
    assert await svc.public_image_ids(uuid.uuid4()) == {A, C}


async def test_public_image_ids_of_a_hidden_protocol_is_404() -> None:
    svc = PublicProtocolService(_PublicSession(None))  # pyright: ignore[reportArgumentType]
    with pytest.raises(NotFoundError):
        await svc.public_image_ids(uuid.uuid4())
