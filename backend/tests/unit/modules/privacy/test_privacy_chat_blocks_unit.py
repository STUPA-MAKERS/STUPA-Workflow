"""Unit tests of the chat files in the privacy module (no database).

The Auskunft names the files of the comments that the subject can see.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from io import BytesIO
from typing import Any

import pytest
from openpyxl import load_workbook

from app.modules.applications.models import Applicant, Application, Comment
from app.modules.auth.models import Principal
from app.modules.privacy import service as privacy_service
from app.modules.privacy.service import (
    AuskunftService,
    build_auskunft_workbook,
)
from tests._support.privacy_fakes import fake_session, result

_AT = datetime(2026, 6, 16, 12, 0, tzinfo=UTC)


async def test_the_export_names_the_comment_files(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Name the comment files in the export.

    The last queued results are the versions and the application attachments.
    """

    async def _todos(_session: object, _ids: list[uuid.UUID]) -> dict[str, Any]:
        return {"cards": [], "comments": []}

    monkeypatch.setattr(privacy_service, "todo_export", _todos)
    app_id, type_id = uuid.uuid4(), uuid.uuid4()
    applicant = Applicant(application_id=app_id, email="x@example.org", name="X")
    application = Application(
        id=app_id, type_id=type_id, current_state_id=None, created_at=_AT, data={}
    )
    with_files = Comment(
        id=uuid.uuid4(),
        application_id=app_id,
        author_kind="applicant",
        body="",
        visibility="public",
        at=_AT,
    )
    plain = Comment(
        id=uuid.uuid4(),
        application_id=app_id,
        author_kind="principal",
        body="Antwort",
        visibility="public",
        at=_AT,
    )
    principal = Principal(id=uuid.uuid4(), sub="kc", email="x@example.org", active=True)
    db = fake_session(
        scalars=[
            result(applicant),
            result(application),
            result(),
            result(with_files, plain),
            result(),
        ],
        execute=[
            result((type_id, {"de": "Typ"})),
            result((with_files.id, "a.pdf"), (with_files.id, "b.png")),
        ],
        scalar=[principal],
    )
    data = await AuskunftService(db).collect("x@example.org")
    assert [c["attachments"] for c in data["comments"]] == [["a.pdf", "b.png"], []]


async def test_the_export_without_comments_asks_for_no_files() -> None:
    app_id, type_id = uuid.uuid4(), uuid.uuid4()
    applicant = Applicant(application_id=app_id, email="y@example.org", name="Y")
    application = Application(
        id=app_id, type_id=type_id, current_state_id=None, created_at=_AT, data={}
    )
    db = fake_session(
        scalars=[result(applicant), result(application)],
        execute=[result((type_id, {"de": "Typ"}))],
        scalar=[None],
    )
    data = await AuskunftService(db).collect("y@example.org")
    assert data["comments"] == []


def test_the_workbook_names_the_comment_files() -> None:
    raw = build_auskunft_workbook(
        email="x@example.org",
        applications=[],
        versions=[],
        principal=None,
        comments=[
            {
                "applicationId": "a1",
                "authorKind": "applicant",
                "visibility": "public",
                "body": "",
                "at": _AT,
                "attachments": ["a.pdf", "=b.png"],
            },
            {"applicationId": None, "body": None},
        ],
    )
    book = load_workbook(BytesIO(raw))
    comments = [[c.value for c in row] for row in book["Kommentare"].iter_rows()]
    assert comments[0][-1] == "Anhänge"
    assert comments[1][-1] == "a.pdf; =b.png"
    assert comments[2][-1] is None
    assert "Ticket-Sperren" not in book.sheetnames
