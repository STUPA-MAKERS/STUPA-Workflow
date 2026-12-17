"""Unit tests for applicant and principal access resolution on application endpoints."""

from __future__ import annotations

import asyncio
from typing import Any, cast
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.access import (
    principal_reads_all,
    require_app_applicant,
    require_app_edit,
    require_app_read,
)
from app.modules.auth.principal import Applicant, Principal
from app.shared.errors import ForbiddenError, UnauthorizedError


def _principal(*perms: str, sub: str = "p") -> Principal:
    return Principal(sub=sub, permissions=set(perms))


class _EmptyResult:
    """Empty `Result` that covers the `.scalars().all()` chains of the fallback queries."""

    def tuples(self) -> Any:
        return self

    def scalars(self) -> _EmptyResult:
        return self

    def all(self) -> list[Any]:
        return []

    def scalar_one_or_none(self) -> None:
        return None


class _FakeDb:
    """Minimal session stub.

    `scalar` returns the configured `created_by`. `execute` returns an empty result for
    the Team membership fallback.
    """

    def __init__(self, created_by: str | None = None) -> None:
        self._created_by = created_by

    async def scalar(self, *_a: Any, **_k: Any) -> str | None:
        return self._created_by

    async def execute(self, *_a: Any, **_k: Any) -> _EmptyResult:
        return _EmptyResult()


@pytest.fixture(autouse=True)
def _no_teams(monkeypatch: pytest.MonkeyPatch) -> None:
    """The caller is a member of no team, so the Team read path finds nothing."""
    from app.modules.teams import held_roles

    async def _none(*_a: Any) -> set[Any]:
        return set()

    monkeypatch.setattr(held_roles, "team_member_ids", _none)


def _db(created_by: str | None = None) -> AsyncSession:
    """Return a `_FakeDb` disguised as an `AsyncSession`.

    The code under test calls only `scalar`.
    """
    return cast(AsyncSession, _FakeDb(created_by))


def test_read_principal_with_permission() -> None:
    app_id = uuid4()
    access = asyncio.run(require_app_read(app_id, _db(), _principal("org.application.view"), None))
    assert access.principal is not None
    assert access.can_see_internal is True
    assert access.author_kind == "principal"
    assert access.actor == "p"


def test_read_principal_without_permission_403() -> None:
    with pytest.raises(ForbiddenError):
        asyncio.run(require_app_read(uuid4(), _db(), _principal(), None))


def test_read_creator_without_permission_ok() -> None:
    """A logged-in creator can read their own application without a permission.

    The creator reads as the applicant: no internal comments.
    """
    app_id = uuid4()
    access = asyncio.run(require_app_read(app_id, _db(created_by="p"), _principal(sub="p"), None))
    assert access.principal is not None and access.actor == "p"
    assert access.via == "owner"
    assert access.can_see_internal is False
    assert access.is_applicant_view is True


def test_read_applicant_bound_application() -> None:
    app_id = uuid4()
    applicant = Applicant(application_id=str(app_id))
    access = asyncio.run(require_app_read(app_id, _db(), None, applicant))
    assert access.applicant is not None
    assert access.can_see_internal is False
    assert access.author_kind == "applicant"
    assert access.actor == "applicant"


def test_read_applicant_wrong_application_403() -> None:
    applicant = Applicant(application_id=str(uuid4()))
    with pytest.raises(ForbiddenError):
        asyncio.run(require_app_read(uuid4(), _db(), None, applicant))


def test_read_no_identity_401() -> None:
    with pytest.raises(UnauthorizedError):
        asyncio.run(require_app_read(uuid4(), _db(), None, None))


def test_edit_requires_manage_permission() -> None:
    app_id = uuid4()
    with pytest.raises(ForbiddenError):
        asyncio.run(require_app_edit(app_id, _db(), _principal("org.application.view"), None))
    access = asyncio.run(require_app_edit(app_id, _db(), _principal("org.application.edit"), None))
    assert access.principal is not None


def test_edit_creator_without_permission_ok() -> None:
    """A creator can edit their own application without `org.application.edit`."""
    app_id = uuid4()
    access = asyncio.run(require_app_edit(app_id, _db(created_by="p"), _principal(sub="p"), None))
    assert access.principal is not None


def test_edit_non_creator_without_permission_403() -> None:
    app_id = uuid4()
    with pytest.raises(ForbiddenError):
        asyncio.run(
            require_app_edit(app_id, _db(created_by="someone-else"), _principal(sub="p"), None)
        )


def test_edit_applicant_ok() -> None:
    app_id = uuid4()
    applicant = Applicant(application_id=str(app_id))
    access = asyncio.run(require_app_edit(app_id, _db(), None, applicant))
    assert access.applicant is not None


def test_applicant_access_magic_link_edit_ok() -> None:
    """Admit the magic-link applicant to the applicant transitions."""
    app_id = uuid4()
    applicant = Applicant(application_id=str(app_id))
    access = asyncio.run(require_app_applicant(app_id, _db(), None, applicant))
    assert access.applicant is not None


def test_applicant_access_creator_ok_also_with_manage() -> None:
    """The creator passes, with or without `org.application.edit`."""
    app_id = uuid4()
    for perms in ((), ("org.application.edit",)):
        access = asyncio.run(
            require_app_applicant(app_id, _db(created_by="p"), _principal(*perms), None)
        )
        assert access.principal is not None


def test_applicant_access_manager_not_creator_403() -> None:
    """`org.application.edit` edits the data, but it does not act as the applicant."""
    app_id = uuid4()
    for perm in ("org.application.edit", "org.application.edit_locked"):
        with pytest.raises(ForbiddenError, match="applicant"):
            asyncio.run(
                require_app_applicant(
                    app_id, _db(created_by="someone-else"), _principal(perm), None
                )
            )


def test_principal_reads_all() -> None:
    assert principal_reads_all(_principal("org.application.view"))
    assert principal_reads_all(_principal("org.application.view_all"))
    assert not principal_reads_all(_principal("org.application.status.change"))
