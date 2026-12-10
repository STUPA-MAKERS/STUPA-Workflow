"""The document types and their revisions (spec 003338, 003368, 003369, 003370, 003371, 003372).

A document type is a row of ``document_type``; its id is the Type UUID. Each saved change
of its ID, edition, title or content is a config revision with the entity type
``document_type`` (spec 003371): the Revision UUID is the id of the config revision and
the number of the revision is its version. A save without a change, the switch active and
the delete make no revision (spec 003369). A delete only marks the type (spec 003372).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record
from app.modules.config_revision.service import ENTITY_DOCUMENT_TYPE, ConfigRevisionService
from app.modules.document_store.models import DocumentType
from app.shared.errors import ConflictError, NotFoundError


@dataclass(frozen=True, slots=True)
class TypeTexts:
    """The values of a revision: the ID, the edition, the title and the content."""

    key: str | None
    edition: str | None
    title: str | None
    content: dict[str, Any]


def snapshot(row: DocumentType, texts: TypeTexts) -> dict[str, Any]:
    """The snapshot of a revision (spec 003371)."""
    return {
        "kind": row.kind,
        "key": texts.key,
        "edition": texts.edition,
        "title": texts.title,
        "content": texts.content,
    }


def texts_of(row: DocumentType) -> TypeTexts:
    """The values of the newest revision, as the row holds them."""
    return TypeTexts(row.key, row.edition, row.title, dict(row.content or {}))


def _set(row: DocumentType, values: dict[str, Any]) -> None:
    for name, value in values.items():
        setattr(row, name, value)


def _write(row: DocumentType, texts: TypeTexts) -> None:
    """Put the values of a revision on the row."""
    _set(
        row,
        {
            "key": texts.key,
            "edition": texts.edition,
            "title": texts.title,
            "content": texts.content,
        },
    )


def _not_found() -> NotFoundError:
    return NotFoundError("Document type not found.", code="document_type_not_found")


@dataclass(frozen=True, slots=True)
class DocumentTypes:
    """The writes of the document types for one request."""

    session: AsyncSession

    async def get(self, type_id: uuid.UUID, kind: str | None = None) -> DocumentType:
        """A type that is not deleted, of the kind when one is given, else 404."""
        row = await self.session.get(DocumentType, type_id)
        if row is None or row.deleted_at is not None or (kind is not None and row.kind != kind):
            raise _not_found()
        return row

    async def single(self, kind: str) -> DocumentType:
        """The type of the protocol or of the Haushaltsplan (spec 003368)."""
        row = await self.session.scalar(select(DocumentType).where(DocumentType.kind == kind))
        if row is None:  # pragma: no cover - the migration makes both
            raise _not_found()
        return row

    async def of_application_type(self, application_type_id: uuid.UUID) -> DocumentType:
        """The type of an Antragsart; it is made with the Antragsart (spec 003368)."""
        row = await self.session.scalar(
            select(DocumentType).where(DocumentType.application_type_id == application_type_id)
        )
        if row is None:
            raise _not_found()
        return row

    async def forms(self) -> list[DocumentType]:
        """The document forms that are not deleted, by ID (spec 003338, 003372)."""
        rows = await self.session.scalars(
            select(DocumentType)
            .where(DocumentType.kind == "form", DocumentType.deleted_at.is_(None))
            .order_by(DocumentType.key)
        )
        return list(rows.all())

    async def _free_key(self, key: str | None, own: uuid.UUID | None) -> None:
        if key is None:
            return
        taken = await self.session.scalar(
            select(DocumentType.id).where(
                DocumentType.kind == "form",
                DocumentType.deleted_at.is_(None),
                DocumentType.key == key,
            )
        )
        if taken is not None and taken != own:
            raise ConflictError("A document form has this ID.", code="document_form_key_taken")

    async def create(
        self,
        kind: str,
        texts: TypeTexts,
        actor: str,
        *,
        application_type_id: uuid.UUID | None = None,
    ) -> DocumentType:
        """Make a type with a random Type UUID and its first revision (spec 003368, 003369)."""
        if kind == "form":
            await self._free_key(texts.key, None)
        row = DocumentType(
            id=uuid.uuid4(),
            kind=kind,
            application_type_id=application_type_id,
            key=texts.key,
            edition=texts.edition,
            title=texts.title,
            content=texts.content,
            active=True,
        )
        self.session.add(row)
        await self.session.flush()
        await self._revise(row, texts, actor)
        return row

    async def save(self, row: DocumentType, texts: TypeTexts, actor: str) -> bool:
        """Save the values of a type; only a change makes a revision (spec 003369).

        Returns:
            Whether the save made a revision.
        """
        if snapshot(row, texts) == snapshot(row, texts_of(row)):
            return False
        if row.kind == "form":
            await self._free_key(texts.key, row.id)
        _write(row, texts)
        await self._revise(row, texts, actor)
        return True

    async def _revise(
        self,
        row: DocumentType,
        texts: TypeTexts,
        actor: str,
        action: AuditAction = AuditAction.CONFIG_CHANGE,
        extra: dict[str, Any] | None = None,
    ) -> None:
        revision = await ConfigRevisionService(self.session).record(
            entity_type=ENTITY_DOCUMENT_TYPE,
            entity_id=str(row.id),
            snapshot=snapshot(row, texts),
            actor=actor,
            action=action,
            extra_data={"kind": row.kind, **(extra or {})},
        )
        row.revision_id = revision.id
        await self.session.flush()

    async def restore(
        self,
        type_id: uuid.UUID,
        values: dict[str, Any],
        actor: str,
        *,
        action: AuditAction,
        extra_data: dict[str, Any] | None,
    ) -> None:
        """Write the snapshot of an old revision as a new revision (spec 003371, 000383)."""
        row = await self.get(type_id)
        texts = TypeTexts(
            values.get("key"),
            values.get("edition"),
            values.get("title"),
            dict(values.get("content") or {}),
        )
        if row.kind == "form":
            await self._free_key(texts.key, row.id)
        _write(row, texts)
        await self._revise(row, texts, actor, action, extra_data)

    async def set_active(self, row: DocumentType, active: bool, actor: str) -> None:
        """Switch a document form; this makes no revision (spec 003338, 003369)."""
        if row.active == active:
            return
        row.active = active
        await self._state(row, actor, {"active": active})

    async def delete(self, row: DocumentType, actor: str) -> None:
        """Mark a type as deleted; the row and its revisions stay (spec 003372)."""
        _set(row, {"deleted_at": datetime.now(UTC), "active": False})
        await self._state(row, actor, {"deleted": True})

    async def _state(self, row: DocumentType, actor: str, data: dict[str, Any]) -> None:
        await record(
            self.session,
            actor=actor,
            action=AuditAction.DOCUMENT_TYPE_STATE,
            target_type=ENTITY_DOCUMENT_TYPE,
            target_id=str(row.id),
            data={"kind": row.kind, "key": row.key, **data},
        )
        await self.session.flush()

    async def made_with_application_type(self, application_type_id: uuid.UUID, actor: str) -> None:
        """Make the type of a new Antragsart, without an assignment (spec 003368).

        An Antragsart that has its type already keeps it.
        """
        found = await self.session.scalar(
            select(DocumentType.id).where(DocumentType.application_type_id == application_type_id)
        )
        if found is not None:
            return
        await self.create(
            "application",
            TypeTexts(None, None, None, {}),
            actor,
            application_type_id=application_type_id,
        )

    async def deleted_with_application_type(
        self, application_type_id: uuid.UUID, actor: str
    ) -> None:
        """Mark the type of a deleted Antragsart as deleted (spec 003372)."""
        row = await self.session.scalar(
            select(DocumentType).where(DocumentType.application_type_id == application_type_id)
        )
        if row is not None and row.deleted_at is None:
            await self.delete(row, actor)
