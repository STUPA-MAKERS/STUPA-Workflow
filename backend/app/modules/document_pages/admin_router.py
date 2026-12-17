"""The document forms and the assignments on the page /admin/documents.

The rules: (spec 003311, 003338, 003339, 003340, 003341, 003348, 003349, 003350, 003354, 003368,
003369, 003370, 003371, 003372).

- ``GET|POST /admin/documents/forms`` lists and makes the document forms (spec 003338).
- ``GET|PUT|DELETE /admin/documents/forms/{id}`` reads, saves and deletes a form; a save
  with a change makes a revision (spec 003369), a delete marks the type (spec 003372).
- ``PUT /admin/documents/forms/{id}/active`` switches a form; no revision.
- ``GET /admin/documents/assignments`` lists the assignments of the Antragsarten, of the
  protocol and, while ``Budget`` is on, of the Haushaltsplan (spec 003311, 003348, 003354),
  and the two assignments of the feature Personal (spec 003623).
- ``PUT /admin/documents/assignments/{type_id}`` saves one assignment.

Each route needs ``org.admin.doc_template.manage``. The switch ``documents`` closes the routes of
the forms and leaves the assignments open (spec 003300).
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select

from app.deps import DbSession, require_principal
from app.modules.application_types.models import ApplicationType
from app.modules.auth.principal import Principal
from app.modules.config_revision.models import ConfigRevision
from app.modules.document_pages.router import form_out
from app.modules.document_pages.schemas import (
    AssignmentIn,
    AssignmentOut,
    FormActive,
    FormIn,
    FormOut,
)
from app.modules.document_pages.types import DocumentTypes, TypeTexts
from app.modules.document_store.models import DocumentType
from app.modules.site_config.features import Feature, feature_on
from app.modules.staff.documents import STAFF_TYPES
from app.shared.errors import NotFoundError, ProblemDetail, ValidationProblem
from app.shared.i18n import resolve_i18n

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
ADMIN_DOCUMENTS = "org.admin.doc_template.manage"

Admin = Annotated[Principal, Depends(require_principal(ADMIN_DOCUMENTS))]

router = APIRouter(prefix="/admin/documents", tags=["documents"])


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


async def _revision(session: DbSession, row: DocumentType) -> int:
    found = await session.scalar(
        select(ConfigRevision.version).where(ConfigRevision.id == row.revision_id)
    )
    return int(found or 0)


async def _form(session: DbSession, form_id: uuid.UUID) -> DocumentType:
    return await DocumentTypes(session).get(form_id, "form")


def _texts(payload: FormIn) -> TypeTexts:
    return TypeTexts(
        payload.key,
        payload.edition,
        payload.title,
        payload.content.model_dump(mode="json", by_alias=True, exclude_none=True),
    )


@router.get("/forms", response_model=list[FormOut], responses=_errors(401, 403, 404))
async def list_forms(session: DbSession, _: Admin) -> list[FormOut]:
    """The document forms that are not deleted (spec 003338, 003372)."""
    rows = await DocumentTypes(session).forms()
    return [form_out(row, await _revision(session, row)) for row in rows]


@router.post(
    "/forms",
    response_model=FormOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 409, 422),
)
async def create_form(payload: FormIn, session: DbSession, principal: Admin) -> FormOut:
    """Make a document form with a new Type UUID (spec 003338, 003368)."""
    row = await DocumentTypes(session).create("form", _texts(payload), principal.sub)
    await session.commit()
    await session.refresh(row)
    return form_out(row, await _revision(session, row))


@router.get("/forms/{form_id}", response_model=FormOut, responses=_errors(401, 403, 404))
async def read_form(form_id: uuid.UUID, session: DbSession, _: Admin) -> FormOut:
    """One document form."""
    row = await _form(session, form_id)
    return form_out(row, await _revision(session, row))


@router.put("/forms/{form_id}", response_model=FormOut, responses=_errors(401, 403, 404, 409, 422))
async def save_form(
    form_id: uuid.UUID, payload: FormIn, session: DbSession, principal: Admin
) -> FormOut:
    """Save a document form; only a change makes a revision (spec 003369)."""
    row = await _form(session, form_id)
    await DocumentTypes(session).save(row, _texts(payload), principal.sub)
    await session.commit()
    await session.refresh(row)
    return form_out(row, await _revision(session, row))


@router.put("/forms/{form_id}/active", response_model=FormOut, responses=_errors(401, 403, 404))
async def switch_form(
    form_id: uuid.UUID, payload: FormActive, session: DbSession, principal: Admin
) -> FormOut:
    """Switch a document form active or not active (spec 003338)."""
    row = await _form(session, form_id)
    await DocumentTypes(session).set_active(row, payload.active, principal.sub)
    await session.commit()
    await session.refresh(row)
    return form_out(row, await _revision(session, row))


@router.delete(
    "/forms/{form_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_errors(401, 403, 404)
)
async def delete_form(form_id: uuid.UUID, session: DbSession, principal: Admin) -> Response:
    """Mark a document form as deleted; its documents stay (spec 003342, 003372)."""
    row = await _form(session, form_id)
    await DocumentTypes(session).delete(row, principal.sub)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _assignment(session: DbSession, row: DocumentType) -> AssignmentOut:
    names = (
        await session.scalar(
            select(ApplicationType.name_i18n).where(ApplicationType.id == row.application_type_id)
        )
        if row.application_type_id is not None
        else None
    )
    name = resolve_i18n(names, "de") if isinstance(names, dict) else None
    content = row.content or {}
    return AssignmentOut.model_validate(
        {
            "typeId": row.id,
            "kind": row.kind,
            "applicationTypeId": row.application_type_id,
            "name": name,
            "key": row.key,
            "edition": row.edition,
            "title": row.title,
            "protocol": content if row.kind == "protocol" else None,
            "revision": await _revision(session, row),
        }
    )


@router.get("/assignments", response_model=list[AssignmentOut], responses=_errors(401, 403))
async def list_assignments(session: DbSession, _: Admin) -> list[AssignmentOut]:
    """The assignments of the Antragsarten, of the protocol and of the plan.

    While the features ``staff`` and ``documents`` are on, the list also holds the
    assignment for the request of an absence and for the month record (spec 003623).
    """
    kinds = (
        "application",
        "protocol",
        *(("plan",) if await feature_on(session, Feature.BUDGET) else ()),
        *(
            STAFF_TYPES
            if await feature_on(session, Feature.STAFF)
            and await feature_on(session, Feature.DOCUMENTS)
            else ()
        ),
    )
    rows = await session.scalars(
        select(DocumentType)
        .where(DocumentType.kind.in_(kinds), DocumentType.deleted_at.is_(None))
        .order_by(DocumentType.kind.desc(), DocumentType.created_at)
    )
    return [await _assignment(session, row) for row in rows.all()]


@router.put(
    "/assignments/{type_id}",
    response_model=AssignmentOut,
    responses=_errors(401, 403, 404, 422),
)
async def save_assignment(
    type_id: uuid.UUID, payload: AssignmentIn, session: DbSession, principal: Admin
) -> AssignmentOut:
    """Save an assignment; only a change makes a revision (spec 003311, 003369)."""
    row = await DocumentTypes(session).get(type_id)
    if row.kind == "form":
        raise NotFoundError("Document type not found.", code="document_type_not_found")
    parts = (payload.key, payload.edition, payload.title)
    if any(p is None for p in parts) and any(p is not None for p in parts):
        raise ValidationProblem(
            "An assignment has an ID, an edition and a title, or none of them.",
            code="document_assignment_incomplete",
            errors=[
                {"field": name, "msg": "required"}
                for name, value in zip(("key", "edition", "title"), parts, strict=True)
                if value is None
            ],
        )
    content: dict[str, Any] = (
        payload.protocol.model_dump(mode="json", exclude_none=True)
        if row.kind == "protocol" and payload.protocol is not None
        else (dict(row.content or {}) if row.kind == "protocol" else {})
    )
    await DocumentTypes(session).save(
        row, TypeTexts(payload.key, payload.edition, payload.title, content), principal.sub
    )
    await session.commit()
    await session.refresh(row)
    return await _assignment(session, row)
