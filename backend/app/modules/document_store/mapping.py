"""The mapping of the values of a document type to the data of the platform.

The rules: (spec 003310, 003311, 003312).

A mapping holds one JsonLogic expression per slot of the recommended content of the type
(``s0.f1``, see :mod:`app.modules.document_store.recommended`). :func:`values_of`
evaluates each expression against the view of the source element; the source of the rows
of a table gives a list, and each column reads one entry of it. :func:`fill` builds the
``data`` from these values. A type without a recommended content nests the values by
their dot paths instead. An expression that fails gives no value (spec 003312). The
store reads and writes the rows and records each change (spec 003314).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record
from app.modules.document_store.models import DocumentMapping
from app.modules.document_store.recommended import RecommendedForm, build
from app.shared.errors import NotFoundError, ValidationProblem
from app.shared.jsonlogic import (
    MAPPING_OPERATORS,
    JsonLogicError,
    eval_jsonlogic,
    validate_jsonlogic,
)

#: The most fields of one mapping.
MAX_FIELDS = 500


def _value(expr: object, view: Mapping[str, object]) -> object:
    try:
        return eval_jsonlogic(expr, view, operators=MAPPING_OPERATORS)
    except (JsonLogicError, ArithmeticError, TypeError, ValueError):
        return None


def nest(values: Mapping[str, object]) -> dict[str, Any]:
    """Nest values by their dot paths; a shorter path wins over a longer one below it."""
    heads = dict.fromkeys(path.split(".", 1)[0] for path in values)
    return {
        head: values[head]
        if head in values
        else nest(
            {
                path.split(".", 1)[1]: value
                for path, value in values.items()
                if path.startswith(f"{head}.")
            }
        )
        for head in heads
    }


def values_of(
    fields: Mapping[str, object], view: Mapping[str, object], form: RecommendedForm
) -> dict[str, object]:
    """The value of each slot of the form that the mapping fills (spec 003312)."""
    tables = {
        f"s{i}.rows": section.columns
        for i, section in enumerate(form.sections)
        if section.kind == "table" and section.columns
    }

    def rows(key: str) -> list[dict[str, object]]:
        listed = _value(fields[key], view)
        head = key.removesuffix("rows")
        return [
            {
                c.key: _value(fields[f"{head}c.{c.key}"], entry)
                for c in tables[key]
                if f"{head}c.{c.key}" in fields and isinstance(entry, Mapping)
            }
            for entry in (listed if isinstance(listed, list) else [])
        ]

    return {
        key: rows(key) if key in tables else _value(expr, view)
        for key, expr in fields.items()
        if key in form.slots() and ".c." not in key
    }


def fill(
    fields: Mapping[str, object],
    view: Mapping[str, object],
    form: RecommendedForm | None = None,
) -> dict[str, Any]:
    """The ``data`` of a document from the view of its source (spec 003310, 003312)."""
    if form is not None:
        return build(form, values_of(fields, view, form))
    values = {path: _value(expr, view) for path, expr in fields.items()}
    return nest({path: value for path, value in values.items() if value is not None})


def check_fields(fields: Mapping[str, object]) -> None:
    """Refuse a mapping with a wrong path or an expression outside the whitelist.

    Raises:
        ValidationProblem: ``document_mapping_invalid`` with the paths of the errors.
    """
    wrong = [path for path, expr in fields.items() if not _path_ok(path) or not _expr_ok(expr)]
    if wrong or len(fields) > MAX_FIELDS:
        raise ValidationProblem(
            "The mapping has wrong fields.",
            code="document_mapping_invalid",
            errors=[
                {"field": f"fields.{path}", "msg": "document_mapping_invalid"} for path in wrong
            ]
            or [{"field": "fields", "msg": "document_mapping_too_large"}],
        )


def _path_ok(path: str) -> bool:
    return bool(path) and all(part.strip() == part and part for part in path.split("."))


def _expr_ok(expr: object) -> bool:
    try:
        validate_jsonlogic(expr, operators=MAPPING_OPERATORS)
    except JsonLogicError:
        return False
    return True


@dataclass(frozen=True, slots=True)
class MappingChange:
    """A write of a mapping: the type, the edition and the expressions."""

    doc_type: str
    edition: str
    fields: dict[str, Any]
    source_kind: str = "application"


@dataclass(frozen=True, slots=True)
class MappingStore:
    """The rows of ``document_mapping`` for one request."""

    session: AsyncSession

    async def all(self) -> list[DocumentMapping]:
        """Each mapping, the type mappings first."""
        rows = await self.session.scalars(
            select(DocumentMapping).order_by(
                DocumentMapping.application_type_id.is_not(None),
                DocumentMapping.doc_type,
                DocumentMapping.edition,
            )
        )
        return list(rows.all())

    async def of_type(
        self, doc_type: str, edition: str, source_kind: str
    ) -> DocumentMapping | None:
        """The mapping of a type and edition for one kind of source (spec 003310)."""
        return await self.session.scalar(
            select(DocumentMapping).where(
                DocumentMapping.application_type_id.is_(None),
                DocumentMapping.doc_type == doc_type,
                DocumentMapping.edition == edition,
                DocumentMapping.source_kind == source_kind,
            )
        )

    async def of_form(self, application_type_id: uuid.UUID) -> DocumentMapping | None:
        """The mapping of the form of an Antragsart (spec 003311)."""
        return await self.session.scalar(
            select(DocumentMapping).where(
                DocumentMapping.application_type_id == application_type_id
            )
        )

    async def put_type(self, change: MappingChange, actor: uuid.UUID | None) -> DocumentMapping:
        """Create or change the mapping of a type and edition."""
        found = await self.of_type(change.doc_type, change.edition, change.source_kind)
        return await self._put(found, change, None, actor)

    async def put_form(
        self, application_type_id: uuid.UUID, change: MappingChange, actor: uuid.UUID | None
    ) -> DocumentMapping:
        """Create or change the mapping of the form of an Antragsart."""
        found = await self.of_form(application_type_id)
        return await self._put(found, change, application_type_id, actor)

    async def _put(
        self,
        found: DocumentMapping | None,
        change: MappingChange,
        application_type_id: uuid.UUID | None,
        actor: uuid.UUID | None,
    ) -> DocumentMapping:
        check_fields(change.fields)
        old = _facts(found) if found else None
        row = found or DocumentMapping(application_type_id=application_type_id)
        for name, value in (
            ("doc_type", change.doc_type),
            ("edition", change.edition),
            ("source_kind", change.source_kind),
            ("fields", dict(change.fields)),
            ("updated_by", actor),
        ):
            setattr(row, name, value)
        self.session.add(row)
        await self.session.flush()
        await self._record(row, actor, old=old, new=_facts(row))
        return row

    async def delete(self, mapping_id: uuid.UUID, actor: uuid.UUID | None) -> None:
        """Delete a mapping.

        Raises:
            NotFoundError: ``document_mapping_not_found``.
        """
        row = await self.session.get(DocumentMapping, mapping_id)
        if row is None:
            raise NotFoundError("No such mapping.", code="document_mapping_not_found")
        await self._record(row, actor, old=_facts(row), new=None)
        await self.session.delete(row)
        await self.session.flush()

    async def _record(
        self,
        row: DocumentMapping,
        actor: uuid.UUID | None,
        *,
        old: dict[str, Any] | None,
        new: dict[str, Any] | None,
    ) -> None:
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_MAPPING,
            target_type="document_mapping",
            target_id=str(row.id),
            data={"old": old, "new": new},
        )


def _facts(row: DocumentMapping) -> dict[str, Any]:
    return {
        "type": row.doc_type,
        "edition": row.edition,
        "sourceKind": row.source_kind,
        "applicationTypeId": str(row.application_type_id) if row.application_type_id else None,
        "fields": dict(row.fields),
    }
