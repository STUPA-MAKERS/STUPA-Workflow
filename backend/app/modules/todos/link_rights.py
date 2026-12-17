"""The change right of each link kind (spec 001404).

A person adds or removes a link when the person reads both ends and may change at least
one of them. The change right of an end is the right that changes the element itself:

* application — the edit right of the Antrag (``require_app_edit``);
* meeting, agenda_item, protocol — ``team.meeting.run`` in the Team of the meeting
  (spec 003317);
* vote — ``team.vote.run`` or ``team.meeting.run`` in the Team of the vote (its meeting,
  else its eligible group);
* appointment — the creator of the Termin or ``org.calendar.manage`` (``rules.can_edit``);
* team — ``org.admin.team.manage``;
* invoice — ``org.finance.booking.manage`` or ``org.finance.invoice.manage``
  (F/finance/invoices/003015);
* expense — ``org.finance.booking.manage``;
* order (a Bestellung) — ``org.finance.order.manage`` (F/finance/orders/002887);
* event (a Veranstaltung) — a member of its team (F/collaboration/events/003026);
* budget — ``org.finance.budget.configure``;
* plan_version (a Haushaltsplan) — ``org.finance.budget.configure`` (spec 003317);
* document — ``org.document.manage`` (spec 003304);
* todo — the write right on the board of the card, or an own assignment with the role
  ``read`` (``BoardAccess.can_edit_card``, spec 003294);
* paperless — no person changes a Paperless document, so the other end gives the right;
* url — no person changes a web address, so the other end gives the right (spec 003396).

A link with a cost centre end also needs ``org.finance.booking.manage`` or
``org.finance.budget.configure``, whatever
the other end is (``may_touch``, spec 001410). A link with a Paperless end also needs
``org.integration.paperless.use`` (spec 002764).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.access import require_app_edit
from app.modules.auth.policy import has_team_permission
from app.modules.auth.principal import Principal
from app.modules.budget.access import INVOICE_WRITE_PERMISSIONS
from app.modules.calendar import rules as calendar_rules
from app.modules.calendar.appointments import AppointmentService
from app.modules.calendar.models import Appointment
from app.modules.events.access import event_team_ids
from app.modules.events.models import Event
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.meetings.protocol_models import Protocol
from app.modules.todos.access import BoardAccess
from app.modules.todos.models import TodoBoard, TodoCard
from app.modules.voting.models import Vote
from app.shared.errors import ForbiddenError, NotFoundError, UnauthorizedError

#: The global rights of which one changes an element of the kind.
GLOBAL_RIGHT: dict[str, tuple[str, ...]] = {
    "team": ("org.admin.team.manage",),
    "invoice": INVOICE_WRITE_PERMISSIONS,
    "expense": ("org.finance.booking.manage",),
    "order": ("org.finance.order.manage",),
    "budget": ("org.finance.budget.configure",),
    "document": ("org.document.manage",),
    "plan_version": ("org.finance.budget.configure",),
}
#: The rights of which one is needed for any link with an end of the kind (spec 001410).
GATE_RIGHTS: dict[str, tuple[str, ...]] = {
    "budget": ("org.finance.booking.manage", "org.finance.budget.configure"),
    "paperless": ("org.integration.paperless.use",),
}
#: The team rights that change a vote.
VOTE_RIGHTS: tuple[str, ...] = ("team.vote.run", "team.meeting.run")


@dataclass(frozen=True, slots=True)
class LinkRights:
    """Tell for one principal whether it changes an element of a link kind.

    Attributes:
        session: The database session.
        access: The board access check of the cards.
    """

    session: AsyncSession
    access: BoardAccess

    @staticmethod
    def may_touch(kind: str, principal: Principal) -> bool:
        """Tell if the principal may add or remove a link with an end of ``kind`` (spec 001410).

        A cost centre end needs a budget write right, whatever the other end is.
        """
        rights = GATE_RIGHTS.get(kind)
        return rights is None or any(principal.has(right) for right in rights)

    async def can_change(self, kind: str, target_id: uuid.UUID, principal: Principal) -> bool:
        """Tell if the principal changes the element ``(kind, target_id)``."""
        if kind in GLOBAL_RIGHT:
            return any(principal.has(right) for right in GLOBAL_RIGHT[kind])
        match kind:
            case "application":
                return await self._application(target_id, principal)
            case "meeting":
                return await self._meeting(target_id, principal)
            case "agenda_item":
                item = await self.session.get(MeetingAgendaItem, target_id)
                return item is not None and await self._meeting(item.meeting_id, principal)
            case "protocol":
                protocol = await self.session.get(Protocol, target_id)
                return protocol is not None and await self._meeting(protocol.meeting_id, principal)
            case "vote":
                return await self._vote(target_id, principal)
            case "appointment":
                return await self._appointment(target_id, principal)
            case "todo":
                return await self._card(target_id, principal)
            case "event":
                return await self._event(target_id, principal)
            case _:
                return False

    async def _application(self, application_id: uuid.UUID, principal: Principal) -> bool:
        try:
            await require_app_edit(application_id, self.session, principal, None)
        except (ForbiddenError, NotFoundError, UnauthorizedError):
            return False
        return True

    async def _in_team(self, team_id: uuid.UUID | None, principal: Principal, *rights: str) -> bool:
        if team_id is None:
            return False
        return any([await has_team_permission(self.session, principal, r, team_id) for r in rights])

    async def _meeting(self, meeting_id: uuid.UUID, principal: Principal) -> bool:
        meeting = await self.session.get(Meeting, meeting_id)
        return meeting is not None and await self._in_team(
            meeting.team_id, principal, "team.meeting.run"
        )

    async def _vote(self, vote_id: uuid.UUID, principal: Principal) -> bool:
        vote = await self.session.get(Vote, vote_id)
        if vote is None:
            return False
        meeting = await self.session.get(Meeting, vote.meeting_id) if vote.meeting_id else None
        team_id = meeting.team_id if meeting is not None else _uuid(vote.eligible_group)
        return await self._in_team(team_id, principal, *VOTE_RIGHTS)

    async def _appointment(self, appointment_id: uuid.UUID, principal: Principal) -> bool:
        row = await self.session.get(Appointment, appointment_id)
        if row is None:
            return False
        viewer = await AppointmentService(self.session).viewer(principal)
        return calendar_rules.can_edit(viewer, row.creator_id)

    async def _event(self, event_id: uuid.UUID, principal: Principal) -> bool:
        event = await self.session.get(Event, event_id)
        return event is not None and event.team_id in await event_team_ids(self.session, principal)

    async def _card(self, card_id: uuid.UUID, principal: Principal) -> bool:
        card = await self.session.get(TodoCard, card_id)
        board = await self.session.get(TodoBoard, card.board_id) if card is not None else None
        return board is not None and await self.access.can_edit_card(board, card_id, principal)


def _uuid(value: str | None) -> uuid.UUID | None:
    try:
        return uuid.UUID(value) if value else None
    except ValueError:
        return None
