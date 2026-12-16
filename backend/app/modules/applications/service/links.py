"""The links of an application to its versions, and the copy of answers for a new version.

An application can be a new version of an older one ("Erneut beantragen", specs 001720,
001721): ``replaces_id`` names the older one. `LinkOps.prefill` picks the answers of an
application that fit the current form of its type, for the new draft.

The read rights stay in the router, because only the router knows the caller.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select

from app.modules.applications.models import Application
from app.modules.applications.schemas import ApplicationPrefillOut, LinkedApplicationOut
from app.modules.applications.service.service_base import (
    ApplicationsServiceBase,
    _state_out,
    _title_of,
)
from app.modules.budget.form_options import budget_field_options
from app.modules.flow.models import State
from app.modules.forms.service import FormsService
from app.modules.forms.validation import value_is_valid
from app.shared.config_schemas import FormFieldDef

#: Field types that a prefill never copies: a file is a document of the old Antrag, and
#: a derived or structural field has no answer of its own.
_NOT_COPIED = frozenset({"file", "computed", "section"})


def prefill_data(
    fields: list[FormFieldDef], data: dict[str, Any], hidden: set[str]
) -> dict[str, Any]:
    """Pick the answers of an application that the current form takes.

    An answer is copied when its field key exists in ``fields``, its field type is no
    file, derived or structural field, its key is not in ``hidden`` (the ``isPII`` keys
    that the caller may not read), and its value passes the type check of the field.
    """
    return {
        field.key: data[field.key]
        for field in fields
        if field.type not in _NOT_COPIED
        and field.key not in hidden
        and field.key in data
        and value_is_valid(field, data[field.key])
    }


class LinkOps(ApplicationsServiceBase):
    """The version links of an application and the copy of its answers."""

    async def replaces_of(self, application_id: UUID) -> UUID | None:
        """Return the Antrag that this one is a new version of, or None."""
        return await self.session.scalar(
            select(Application.replaces_id).where(Application.id == application_id)
        )

    async def replaced_by_of(self, application_id: UUID) -> list[UUID]:
        """Return the new versions of an Antrag, oldest first."""
        return list(
            (
                await self.session.scalars(
                    select(Application.id)
                    .where(Application.replaces_id == application_id)
                    .order_by(Application.created_at)
                )
            ).all()
        )

    async def linked_out(self, ids: set[UUID]) -> dict[UUID, LinkedApplicationOut]:
        """Build the rows of the linked applications, in one query.

        An unconfirmed application is left out, as in the lists.
        """
        if not ids:
            return {}
        rows = (
            await self.session.execute(
                select(Application, State)
                .outerjoin(State, State.id == Application.current_state_id)
                .where(Application.id.in_(ids), Application.email_confirmed_at.is_not(None))
            )
        ).all()
        colors = await self._resolve_state_colors()
        return {
            app.id: LinkedApplicationOut(
                id=app.id,
                title=_title_of(app.data),
                state=_state_out(state, colors.get(state.key)) if state else None,
                createdAt=app.created_at,
                archived=app.archived_at is not None,
            )
            for app, state in rows
        }

    async def prefill(self, application_id: UUID, *, hidden: set[str]) -> ApplicationPrefillOut:
        """Return the answers of an application that fit the current form of its type.

        ``hidden`` holds the ``isPII`` keys that the caller may not read.

        Raises:
            NotFoundError: The application does not exist or its type has no form.
        """
        app = await self._get_app(application_id, allow_unconfirmed=False)
        forms = FormsService(self.session, budget_field_options)
        effective = await forms.get_effective_form(app.type_id)
        fields = [f for section in effective.sections for f in section.fields]
        return ApplicationPrefillOut(
            typeId=app.type_id, data=prefill_data(fields, app.data or {}, hidden)
        )
