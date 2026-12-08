"""The mappings of the document types and of the forms (spec 003310, 003311, 003312).

- ``GET /admin/documents/mappings`` lists each mapping.
- ``PUT /admin/documents/mappings/types`` stores the mapping of a type and edition for one
  kind of source (spec 003310).
- ``PUT /admin/documents/mappings/forms/{application_type_id}`` stores the type of the
  form of an Antragsart and its mapping (spec 003311).
- ``DELETE /admin/documents/mappings/{mapping_id}`` deletes a mapping; a form without one
  uses the fallback type again.

Each route needs ``admin.documents``. A type or an edition that the catalog does not have
answers 422 ``document_type_unknown``.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from app.deps import DbSession, require_principal
from app.modules.application_types.models import ApplicationType
from app.modules.auth.principal import Principal
from app.modules.document_pages.reading import DocumentReader
from app.modules.document_pages.router import Configured, ReaderDep, StoreDep
from app.modules.document_pages.schemas import FormMappingIn, MappingOut, TypeMappingIn
from app.modules.document_store.mapping import MappingChange, MappingStore
from app.modules.document_store.models import DocumentMapping
from app.modules.document_store.service import DocumentStore
from app.shared.errors import NotFoundError, ProblemDetail, ValidationProblem

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
ADMIN_DOCUMENTS = "admin.documents"

Admin = Annotated[Principal, Depends(require_principal(ADMIN_DOCUMENTS))]

router = APIRouter(prefix="/admin/documents", tags=["documents"])


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_mappings(session: DbSession, _: Configured) -> MappingStore:
    """The mapping rows of the request; 404 without the service (spec 003299)."""
    return MappingStore(session)


MappingsDep = Annotated[MappingStore, Depends(get_mappings)]


def _out(row: DocumentMapping) -> MappingOut:
    return MappingOut.model_validate(
        {
            "id": row.id,
            "type": row.doc_type,
            "edition": row.edition,
            "sourceKind": row.source_kind,
            "applicationTypeId": row.application_type_id,
            "fields": row.fields,
            "updatedAt": row.updated_at,
        }
    )


async def _known(store: DocumentStore, doc_type: str, edition: str) -> None:
    """Refuse a type or an edition that the catalog does not have."""
    found = (await store.catalog()).find(doc_type)
    if found is None or all(e.version != edition for e in found.editions):
        raise ValidationProblem(
            "The catalog has no such document type or edition.",
            code="document_type_unknown",
            errors=[{"field": "type", "msg": "document_type_unknown"}],
        )


async def _saved(mappings: MappingStore, row: DocumentMapping) -> MappingOut:
    await mappings.session.commit()
    await mappings.session.refresh(row)
    return _out(row)


async def _actor(reader: DocumentReader, principal: Principal) -> uuid.UUID:
    return await reader.actor(principal)


@router.get("/mappings", response_model=list[MappingOut], responses=_errors(401, 403, 404))
async def list_mappings(mappings: MappingsDep, _: Admin) -> list[MappingOut]:
    """Each mapping, the type mappings first (spec 003310)."""
    return [_out(row) for row in await mappings.all()]


@router.put(
    "/mappings/types", response_model=MappingOut, responses=_errors(401, 403, 404, 422, 503)
)
async def put_type_mapping(
    payload: TypeMappingIn,
    mappings: MappingsDep,
    store: StoreDep,
    reader: ReaderDep,
    principal: Admin,
) -> MappingOut:
    """Store the mapping of a type and edition (spec 003310)."""
    await _known(store, payload.doc_type, payload.edition)
    row = await mappings.put_type(
        MappingChange(payload.doc_type, payload.edition, payload.fields, payload.source_kind),
        await _actor(reader, principal),
    )
    return await _saved(mappings, row)


@router.put(
    "/mappings/forms/{application_type_id}",
    response_model=MappingOut,
    responses=_errors(401, 403, 404, 422, 503),
)
async def put_form_mapping(
    application_type_id: uuid.UUID,
    payload: FormMappingIn,
    mappings: MappingsDep,
    store: StoreDep,
    reader: ReaderDep,
    principal: Admin,
) -> MappingOut:
    """Store the document type of a form and its mapping (spec 003311)."""
    if await mappings.session.get(ApplicationType, application_type_id) is None:
        raise NotFoundError("No such Antragsart.", code="application_type_not_found")
    await _known(store, payload.doc_type, payload.edition)
    row = await mappings.put_form(
        application_type_id,
        MappingChange(payload.doc_type, payload.edition, payload.fields),
        await _actor(reader, principal),
    )
    return await _saved(mappings, row)


@router.delete(
    "/mappings/{mapping_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_errors(401, 403, 404),
)
async def delete_mapping(
    mapping_id: uuid.UUID, mappings: MappingsDep, reader: ReaderDep, principal: Admin
) -> Response:
    """Delete a mapping (spec 003310)."""
    await mappings.delete(mapping_id, await _actor(reader, principal))
    await mappings.session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
