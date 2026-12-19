"""Link targets of a card: resolve them per viewer, and search them for the picker.

A card links to an application, a meeting, an agenda item, a vote, a Termin, a team,
an invoice, a booking, a cost centre or another card. Each kind has the read rule
of its own module:

* application — the application read access (``resolve_app_read``), confirmed only;
* meeting — the meeting read scope (``meeting_read_scope``);
* agenda_item — the read scope of its meeting;
* protocol — the read scope of its meeting (spec 003317);
* vote — the read scope of the vote list (``voting.listing.read_scope``, the SQL form
  of ``VotingService.assert_can_read``);
* appointment (a Termin) — the read rule of the Termine (``calendar.appointments.readable``:
  the creator, an invited person, every person for a Termin that is for all or public);
* team — the gate of the tab "Teams" (``team_view_scope``, the set form of
  ``can_view_team``: ``team.view`` or an active membership);
* invoice, expense — the gate of ``GET /api/invoices`` and ``GET /api/expenses``
  (``budget.access.has_budget_read``);
* order (a Bestellung) — the member read of its Antrag (F/finance/orders/002863): the
  creator and an observer of the Antrag get the short view of the orders routes only, so
  they do not link a Bestellung;
* event (a Veranstaltung) — a member of its team (F/collaboration/events/003026,
  ``events.access.event_team_ids``);
* budget (a cost centre) — every reader of the card sees its name and path key (spec
  000552); the url to the cost centre page and the link picker follow the gate of the
  budget pages (``has_budget_read``), so only a budget reader links one;
* plan_version (a Haushaltsplan) — the read of its Haushalt: the full budget read or a
  Team that views the cost centre (spec 000890, 003317);
* document — ``org.document.view`` or the read of its source element (spec 003304);
* todo — the board read rule (``BoardAccess``);
* paperless (a Paperless document) — ``org.integration.paperless.use`` (spec 002764).
  The title, the type and the date come from the row of the document, never from a call
  to Paperless (spec 002765). The url is the address of the document in Paperless.
* nextcloud (a Nextcloud file) — the cloud itself, asked with the token of the reader
  (spec 003257). The name and the type come from that answer, the url is the address of
  the file in Nextcloud (spec 003260). A cloud that does not answer gives
  ``unavailable``.
* url (a web address) — no read rule of its own: each reader of the other end sees it
  (spec 003396), while the list of the page ``Link-Hosts`` allows its host (spec 003397).
  The title is the typed title, else the address; the url is the address itself. The
  server never calls the address (spec 003393).

A card also gives read access to its links (spec 000487): a target that the viewer
cannot read by the rule of its kind resolves as ``granted`` when a card on a board
that the viewer reads links it. A granted target has no url, the card opens it in a
read-only sheet (``link_view``). The grant stops after one step: it comes only from
cards that the viewer reads by the board rule, never from a granted card. A
team, an Event and a Paperless document give no grant: an Event is for the members
of its team only (spec 003026). A granted Termin gives its title, its
start, its end and its place only, never its description, its invitations or its
answers. The link picker and
the link check of ``POST .../links`` use the rule of the kind only, so a person links
only what the person reads.

A target that the viewer cannot read resolves as not accessible: no title, no url,
no detail. The frontend shows "<Kind> (kein Zugriff)". The resolver loads each kind
in one query and caches the rights per request, because a board read resolves one
link per card.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from sqlalchemy import ColumnElement, String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.access import (
    READ_ALL_PERMISSION,
    READ_PERMISSION,
    resolve_app_read,
)
from app.modules.applications.models import Application
from app.modules.applications.service.service_base import _title_of
from app.modules.auth.policy import team_view_scope
from app.modules.auth.principal import Principal
from app.modules.budget.access import has_budget_read
from app.modules.budget.plan_models import BudgetPlan, BudgetPlanVersion
from app.modules.budget.tree_models import Budget, BudgetExpense, FiscalYear, Invoice
from app.modules.calendar.appointments import AppointmentService
from app.modules.calendar.appointments import readable as appointment_readable
from app.modules.calendar.models import Appointment
from app.modules.document_store.models import (
    Document,
    DocumentType,
    format_document_number,
    type_label,
)
from app.modules.events.access import event_team_ids
from app.modules.events.models import Event, format_event_number
from app.modules.flow.models import State
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.meetings.protocol_models import Protocol
from app.modules.nextcloud.clouds import clouds as nextcloud_clouds
from app.modules.nextcloud.files import LINK_KIND as NEXTCLOUD
from app.modules.nextcloud.files import FileLinks, FileView
from app.modules.orders.access import reads_all, reads_free
from app.modules.orders.listing import OrderFilter, OrderListing
from app.modules.orders.models import PurchaseOrder
from app.modules.orders.numbers import format_number as format_order_number
from app.modules.orders.rules import price as order_price
from app.modules.paperless.client import SEARCH_LIMIT, PaperlessError
from app.modules.paperless.links import (
    LINK_KIND as PAPERLESS,
)
from app.modules.paperless.links import (
    PAPERLESS_USE,
    DocumentLinks,
    StoredDocument,
    links_part_on,
)
from app.modules.site_config.features import Feature, active_features
from app.modules.teams.features import MEETINGS, has_feature
from app.modules.teams.models import Team, TeamMeetingSettings
from app.modules.todos import link_store
from app.modules.todos.access import BoardAccess
from app.modules.todos.grouping import grouped
from app.modules.todos.models import (
    LINK_KINDS,
    TodoBoard,
    TodoCard,
    TodoColumn,
)
from app.modules.todos.schemas import TodoLinkDetail, TodoLinkTarget
from app.modules.voting.listing import read_scope as vote_read_scope
from app.modules.voting.models import Vote
from app.modules.web_links.address import AddressError, checked_address, shown_address
from app.modules.web_links.links import LINK_KIND as WEB_LINK
from app.modules.web_links.links import StoredUrl, UrlLinks, link_hosts, url_ref
from app.settings import get_settings
from app.shared.errors import ForbiddenError, ServiceUnavailableError
from app.shared.search import dialect_of, escape_like, trigram_rank

#: The most hits of one kind in the link picker.
PER_KIND = 5
#: The newest cards that ``recent_cards`` offers before a search term (spec 001408).
RECENT_CARDS = 20
#: The shortest search term.
MIN_TERM = 2
#: Every status of a vote: the picker also offers a draft, which a card often prepares.
VOTE_STATUSES = ("open", "draft", "closed", "cancelled")

LinkRef = tuple[str, uuid.UUID]
#: The kinds that a card opens to its readers (spec 000487): every kind but the team
#: and the cost centre,
#: which every reader of the card sees anyway, and the Paperless document, which needs
#: its permission (spec 002764).
GRANT_KINDS: frozenset[str] = frozenset(LINK_KINDS) - {
    "team",
    "budget",
    "event",
    PAPERLESS,
    NEXTCLOUD,
    WEB_LINK,
}
#: The feature that a link kind belongs to; a kind without an entry has no switch.
LINK_FEATURE: dict[str, Feature] = {
    "meeting": Feature.MEETINGS,
    "agenda_item": Feature.MEETINGS,
    "protocol": Feature.MEETINGS,
    "vote": Feature.VOTING,
    "appointment": Feature.CALENDAR,
    "invoice": Feature.INVOICES,
    "order": Feature.ORDERS,
    "event": Feature.EVENTS,
    "expense": Feature.BUDGET,
    "budget": Feature.BUDGET,
    "plan_version": Feature.BUDGET,
    "document": Feature.DOCUMENTS,
    PAPERLESS: Feature.PAPERLESS,
    NEXTCLOUD: Feature.NEXTCLOUD,
}
#: No id passes the gate of its kind without the rule.
NONE: frozenset[uuid.UUID] = frozenset()


@dataclass(frozen=True, slots=True)
class Resolved:
    """One link target as the viewer sees it."""

    accessible: bool
    title: str | None = None
    url: str | None = None
    detail: TodoLinkDetail | None = None
    granted: bool = False
    #: The system of the end does not answer now (spec 003257).
    unavailable: bool = False


HIDDEN = Resolved(accessible=False)


def _by_kind(refs: Iterable[LinkRef]) -> dict[str, frozenset[uuid.UUID]]:
    """Group the target ids by their kind, in the order of the first ref of each kind."""
    return {kind: frozenset(ids) for kind, ids in grouped(refs).items()}


def _iso(value: object) -> str | None:
    return value.isoformat() if value is not None else None  # type: ignore[attr-defined]


def _money(value: object) -> str | None:
    return str(value) if value is not None else None


def _present(condition: ColumnElement[bool] | None) -> tuple[ColumnElement[bool], ...]:
    """The condition as a ``WHERE`` part: nothing for ``None``."""
    return (condition,) if condition is not None else ()


def _agenda_item_target(
    item: MeetingAgendaItem,
    meeting: Meeting,
    titles: Mapping[uuid.UUID, str],
    numbers: Mapping[uuid.UUID, int],
) -> Resolved:
    """An agenda item, titled by its own title, else by its application."""
    title = (
        item.title
        or (titles.get(item.application_id) if item.application_id is not None else None)
        or ""
    )
    return Resolved(
        accessible=True,
        title=title,
        url=f"/meetings/{meeting.id}?item={item.id}",
        detail=TodoLinkDetail(
            date=_iso(meeting.date), meeting_title=meeting.title, position=numbers.get(item.id)
        ),
    )


def _vote_target(
    vote: Vote,
    meeting_title: str | None,
    meeting_date: object,
    titles: Mapping[uuid.UUID, str],
) -> Resolved:
    """A vote, titled by its question, else by its application."""
    title = vote.question or (
        titles.get(vote.application_id) if vote.application_id is not None else None
    )
    return Resolved(
        accessible=True,
        title=title or "",
        url=f"/voting/{vote.id}",
        detail=TodoLinkDetail(
            meeting_title=meeting_title,
            date=_iso(meeting_date),
            vote_status=vote.status,  # type: ignore[arg-type]
            vote_result=vote.result,  # type: ignore[arg-type]
        ),
    )


def _expense_target(exp: BudgetExpense, path_key: str | None) -> Resolved:
    """A booking; a sub-booking links its parent row, because the list shows it there."""
    return Resolved(
        accessible=True,
        title=exp.description,
        url=f"/expenses?id={exp.parent_expense_id or exp.id}",
        detail=TodoLinkDetail(
            amount=_money(exp.amount),
            booking_kind=exp.kind,  # type: ignore[arg-type]
            cost_centre=path_key,
            counterparty=exp.correspondent,
            date=_iso(exp.payment_date or exp.invoice_date),
        ),
    )


def _order_target(order: PurchaseOrder) -> Resolved:
    """A Bestellung; it opens in the pane of the page "Bestellungen"."""
    return Resolved(
        accessible=True,
        title=order.title,
        url=f"/orders/{order.id}",
        detail=TodoLinkDetail(
            number=format_order_number(order.number),
            amount=_money(order_price(order.actual_amount, order.planned_amount)),
            counterparty=order.supplier,
            date=_iso(order.ordered_on),
            order_status=order.status,
        ),
    )


def _event_target(event: Event) -> Resolved:
    """An Event; it opens in the pane of the page "Veranstaltungen" (spec 003027)."""
    return Resolved(
        accessible=True,
        title=event.title,
        url=f"/events?id={event.id}",
        detail=TodoLinkDetail(
            number=format_event_number(event.number),
            date=_iso(event.starts_on),
            end_date=_iso(event.ends_on),
            start_time=_iso(event.start_time),
            end_time=_iso(event.end_time),
            place=event.place,
            event_status=event.status,
        ),
    )


#: The kind of a document (spec 003303).
DOCUMENT = "document"
#: The right that reads every document (spec 003304).
DOCUMENT_VIEW = "org.document.view"
#: The right that changes documents; its holder reads each document (spec 003304).
DOCUMENT_MANAGE = "org.document.manage"


def _document_target_of(doc: Document, type_title: str | None = None) -> Resolved:
    """A document of the platform with its number and type (spec 003302, 003420)."""
    number = format_document_number(doc.number)
    return Resolved(
        accessible=True,
        title=doc.title or number,
        url=f"/documents/{doc.id}",
        detail=TodoLinkDetail(number=number, document_type=type_label(type_title, doc.doc_type)),
    )


def card_url(card_id: uuid.UUID) -> str:
    """The app route of a card: the card id only.

    The page reads the card and opens its board with the drawer, so the link stays valid
    when the card moves to another board.
    """
    return f"/todos?card={card_id}"


def _document_target(doc: StoredDocument) -> Resolved:
    """A Paperless document with its stored values (spec 002765)."""
    return Resolved(
        accessible=True,
        title=doc.title,
        url=doc.url,
        detail=TodoLinkDetail(date=doc.created, document_type=doc.document_type),
    )


def _file_target(view: FileView) -> Resolved:
    """A Nextcloud file as the reader sees it (spec 003257)."""
    match view.state:
        case "ok":
            return Resolved(
                accessible=True,
                title=view.name or "",
                url=view.url,
                detail=TodoLinkDetail(content_type=view.content_type, folder=view.folder),
            )
        case "down":
            return Resolved(accessible=False, unavailable=True)
        case "none":
            return HIDDEN


def _url_target(stored: StoredUrl) -> Resolved:
    """A web address with its title (spec 003390); it opens the address itself."""
    return Resolved(
        accessible=True,
        title=stored.label,
        url=stored.url,
        detail=TodoLinkDetail(address=stored.url),
    )


def nextcloud_unavailable() -> ServiceUnavailableError:
    """The error of a link change or a link search while a Nextcloud does not answer."""
    return ServiceUnavailableError("Nextcloud does not answer.", code="nextcloud_unavailable")


def paperless_unavailable() -> ServiceUnavailableError:
    """The error of a link change or a link search while Paperless does not answer."""
    return ServiceUnavailableError("Paperless does not answer.", code="paperless_unavailable")


async def link_kinds_on(session: AsyncSession) -> tuple[str, ...]:
    """Return the link kinds whose feature is on, in the order of the link picker.

    The kind of the Paperless documents also needs a connection with an address and a
    token (spec 002762), the kind of the Nextcloud files a cloud in `NEXTCLOUD_CLOUDS`
    (spec 003252), the kind of the web addresses an entry of the page ``Link-Hosts``
    (spec 003394).
    """
    on = await active_features(session)
    kinds = tuple(k for k in LINK_KINDS if k not in LINK_FEATURE or LINK_FEATURE[k] in on)
    off = {
        *((PAPERLESS,) if PAPERLESS in kinds and not await links_part_on(session) else ()),
        *((NEXTCLOUD,) if not nextcloud_clouds() else ()),
        *((DOCUMENT,) if not get_settings().documents_configured else ()),
        *((WEB_LINK,) if not await link_hosts(session) else ()),
    }
    return tuple(k for k in kinds if k not in off)


class LinkResolver:
    """Resolve and search link targets for one principal."""

    def __init__(self, session: AsyncSession, access: BoardAccess) -> None:
        """Bind the resolver to a session and the board access check."""
        self.session = session
        self.access = access
        self._meeting_scope: tuple[set[uuid.UUID] | None, set[uuid.UUID]] | None = None
        self._team_scope: tuple[set[uuid.UUID] | None] | None = None
        self._event_teams: dict[str, frozenset[uuid.UUID]] = {}
        self._no_meetings: frozenset[uuid.UUID] | None = None
        #: Paperless did not answer the newest search over all kinds (spec 002766).
        self.paperless_down: bool = False
        #: A Nextcloud did not answer the newest search over all kinds (spec 003259).
        self.nextcloud_down: bool = False

    async def _meetings_scope(
        self, principal: Principal
    ) -> tuple[set[uuid.UUID] | None, set[uuid.UUID]]:
        """The read scope of ``assert_can_read``: visible teams (None = all), delegations."""
        if self._meeting_scope is None:
            from app.modules.livevote.service import MeetingService

            self._meeting_scope = await MeetingService(self.session).meeting_read_scope(principal)
        return self._meeting_scope

    async def _meeting_visible(self, meeting: Meeting, principal: Principal) -> bool:
        if meeting.team_id in await self._teams_without_meetings():
            return False
        teams, delegated = await self._meetings_scope(principal)
        return teams is None or meeting.team_id in teams or meeting.id in delegated

    async def _meeting_shown(self, meeting: Meeting, granted: bool, principal: Principal) -> bool:
        """Tell if a link shows the meeting, one of its agenda items or its protocol.

        A link of a readable card grants the read (``granted``), but never for a team
        with `meetings` off: no link shows an element of a feature that is off (spec
        003536).
        """
        if meeting.team_id in await self._teams_without_meetings():
            return False
        return granted or await self._meeting_visible(meeting, principal)

    async def _teams_without_meetings(self) -> frozenset[uuid.UUID]:
        """The teams with ``meetings`` off: their meetings show nowhere (spec 003536)."""
        if self._no_meetings is None:
            self._no_meetings = frozenset(
                (await self.session.scalars(select(Team.id).where(~has_feature(MEETINGS)))).all()
            )
        return self._no_meetings

    async def _teams_scope(self, principal: Principal) -> set[uuid.UUID] | None:
        """The teams of the tab "Teams" for the principal (None = all), cached."""
        if self._team_scope is None:
            self._team_scope = (await team_view_scope(self.session, principal),)
        return self._team_scope[0]

    async def _application_readable(self, app: Application, principal: Principal) -> bool:
        if app.email_confirmed_at is None:
            return False
        if principal.has(READ_PERMISSION) or principal.has(READ_ALL_PERMISSION):
            return True
        try:
            await resolve_app_read(self.session, app.id, principal, None)
        except ForbiddenError:
            return False
        return True

    async def resolve(
        self, refs: Iterable[LinkRef], principal: Principal, *, grants: bool = True
    ) -> dict[LinkRef, Resolved]:
        """Resolve every ``(kind, target id)`` pair; a missing target is not accessible.

        With ``grants`` a target that the rule of its kind hides resolves as ``granted``
        when a card that the principal reads links it.
        """
        out = await self._resolve(_by_kind(refs), principal, None)
        if not grants:
            return out
        hidden = _by_kind(
            ref for ref, found in out.items() if not found.accessible and ref[0] in GRANT_KINDS
        )
        opened = {
            kind: ids
            for kind, ids in [(k, await self.granted(k, v, principal)) for k, v in hidden.items()]
            if ids
        }
        if not opened:
            return out
        more = await self._resolve(opened, principal, opened)
        return {
            **out,
            **{
                ref: Resolved(
                    accessible=True,
                    title=found.title,
                    detail=found.detail,
                    granted=True,
                )
                for ref, found in more.items()
                if found.accessible
            },
        }

    async def granted(
        self, kind: str, ids: AbstractSet[uuid.UUID], principal: Principal
    ) -> set[uuid.UUID]:
        """The ids of ``ids`` that a card on a board that the principal reads links."""
        if kind not in GRANT_KINDS or not ids:
            return set()
        scope = await self.access.scope(principal)
        cards = (
            select(TodoCard.id)
            .join(TodoBoard, TodoBoard.id == TodoCard.board_id)
            .where(scope.condition())
        )
        ends = link_store.linked_ids(kind, "todo", cards).subquery()
        rows = await self.session.scalars(
            select(ends.c.own_id).where(ends.c.own_id.in_(list(ids))).distinct()
        )
        return set(rows.all())

    async def _resolve(
        self,
        by_kind: Mapping[str, AbstractSet[uuid.UUID]],
        principal: Principal,
        opened: Mapping[str, AbstractSet[uuid.UUID]] | None,
    ) -> dict[LinkRef, Resolved]:
        """Run the handler of each kind; ``opened`` ids pass the gate of their kind.

        A target of a feature that is off is not accessible
        (spec 000758).
        """
        handlers = {
            "application": self._applications,
            "meeting": self._meetings,
            "agenda_item": self._agenda_items,
            "protocol": self._protocols,
            "vote": self._votes,
            "appointment": self._appointments,
            "team": self._teams,
            "invoice": self._invoices,
            "expense": self._expenses,
            "order": self._orders,
            "event": self._events,
            "budget": self._budgets,
            "plan_version": self._plan_versions,
            "todo": self._todos,
            DOCUMENT: self._documents,
            PAPERLESS: self._paperless,
            NEXTCLOUD: self._nextcloud,
            WEB_LINK: self._urls,
        }
        found = {
            kind: await handlers[kind](
                by_kind[kind],
                principal,
                frozenset(opened.get(kind, ())) if opened is not None else NONE,
            )
            for kind in await link_kinds_on(self.session)
            if by_kind.get(kind)
        }
        return {
            (kind, target_id): found.get(kind, {}).get(target_id, HIDDEN)
            for kind, ids in by_kind.items()
            for target_id in ids
        }

    async def readable(self, kind: str, target_id: uuid.UUID, principal: Principal) -> bool:
        """Tell if the principal reads the target (the rule of ``POST .../links``).

        A cost centre shows to every reader of the card, but only a budget reader links one.
        """
        if kind == "budget" and not has_budget_read(principal):
            return False
        resolved = await self.resolve([(kind, target_id)], principal, grants=False)
        return resolved[(kind, target_id)].accessible

    async def prepare(self, refs: Iterable[LinkRef], principal: Principal) -> None:
        """Store the Paperless documents of new links, with their values of now (spec 002765).

        A ref of another kind, a document that Paperless does not have and a person
        without ``org.integration.paperless.use`` change nothing: the read rule then refuses the
        link.

        Raises:
            ServiceUnavailableError: ``paperless_unavailable`` (HTTP 503).
        """
        files = FileLinks.on(self.session)
        for kind, target_id in refs:
            if kind == NEXTCLOUD:
                await files.store(target_id)
        wanted = [target_id for kind, target_id in refs if kind == PAPERLESS]
        if not wanted or not principal.has(PAPERLESS_USE):
            return
        if PAPERLESS not in await link_kinds_on(self.session):
            return
        documents = DocumentLinks(self.session)
        try:
            for target_id in wanted:
                await documents.store(target_id)
        except PaperlessError as exc:
            raise paperless_unavailable() from exc

    async def _paperless(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve Paperless documents, only with ``org.integration.paperless.use``."""
        if not principal.has(PAPERLESS_USE):
            return {}
        stored = await DocumentLinks(self.session).stored(ids)
        return {target_id: _document_target(doc) for target_id, doc in stored.items()}

    async def _nextcloud(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve Nextcloud files with the token of the reader (spec 003257)."""
        views = await FileLinks.on(self.session).see(principal, ids)
        return {target_id: _file_target(view) for target_id, view in views.items()}

    async def _urls(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve web addresses whose host the list allows (spec 003396, 003397)."""
        stored = await UrlLinks(self.session).stored(ids)
        return {target_id: _url_target(row) for target_id, row in stored.items()}

    async def _url_targets(self, term: str) -> list[TodoLinkTarget]:
        """The pasted address as the one hit of its kind (spec 003395).

        An address that (spec 003391) refuses gives no hit. The search lists no other
        address.
        """
        try:
            url, _host = checked_address(term, await link_hosts(self.session))
        except AddressError:
            return []
        stored = await UrlLinks(self.session).find(url)
        return [
            TodoLinkTarget(
                kind=WEB_LINK,
                target_id=stored.id if stored is not None else url_ref(url),
                title=stored.label if stored is not None else shown_address(url),
                detail=TodoLinkDetail(address=url),
            )
        ]

    async def _nextcloud_targets(
        self, term: str, principal: Principal, *, strict: bool
    ) -> list[TodoLinkTarget]:
        """The files of the clouds of the person as link targets (spec 003259).

        With ``strict`` an outage of each cloud is an error. Without it the hits of the
        other clouds stay and ``nextcloud_down`` tells the outage.

        Raises:
            ServiceUnavailableError: ``nextcloud_unavailable`` with ``strict`` when no cloud
                answered (HTTP 503).
        """
        found = await FileLinks.on(self.session).search(principal, term)
        if found.down and strict and not found.hits:
            raise nextcloud_unavailable()
        self.nextcloud_down = found.down
        return [
            TodoLinkTarget(
                kind=NEXTCLOUD,
                target_id=ref,
                title=hit.name,
                detail=TodoLinkDetail(content_type=hit.content_type, folder=hit.folder),
            )
            for ref, _cloud, hit in found.hits
        ]

    async def _paperless_targets(
        self, term: str, principal: Principal, limit: int, *, strict: bool
    ) -> list[TodoLinkTarget]:
        """The hits of Paperless as link targets (spec 002766).

        With ``strict`` an outage is an error. Without it the answer is empty and
        ``paperless_down`` tells the outage, so the other kinds keep their hits.

        Raises:
            ServiceUnavailableError: ``paperless_unavailable`` with ``strict`` (HTTP 503).
        """
        if not principal.has(PAPERLESS_USE):
            return []
        try:
            found = await DocumentLinks(self.session).search(term, limit)
        except PaperlessError as exc:
            if strict:
                raise paperless_unavailable() from exc
            self.paperless_down = True
            return []
        return [
            TodoLinkTarget(
                kind=PAPERLESS,
                target_id=doc.id,
                title=doc.title,
                detail=TodoLinkDetail(date=doc.created, document_type=doc.document_type),
            )
            for doc in found
        ]

    async def _state_labels(self, apps: Iterable[Application]) -> dict[uuid.UUID, dict[str, str]]:
        ids = {a.current_state_id for a in apps if a.current_state_id is not None}
        if not ids:
            return {}
        rows = (
            await self.session.execute(select(State.id, State.label_i18n).where(State.id.in_(ids)))
        ).all()
        return {sid: dict(label or {}) for sid, label in rows}

    async def _applications(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        apps = list(
            (await self.session.scalars(select(Application).where(Application.id.in_(ids)))).all()
        )
        readable = [
            a
            for a in apps
            if (a.id in open_ids and a.email_confirmed_at is not None)
            or await self._application_readable(a, principal)
        ]
        labels = await self._state_labels(readable)
        return {
            a.id: Resolved(
                accessible=True,
                title=_title_of(a.data) or "",
                url=f"/applications/{a.id}",
                detail=TodoLinkDetail(
                    state_label=(
                        labels.get(a.current_state_id) if a.current_state_id is not None else None
                    )
                ),
            )
            for a in readable
        }

    async def _meetings(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        meetings = list(
            (await self.session.scalars(select(Meeting).where(Meeting.id.in_(ids)))).all()
        )
        return {
            m.id: Resolved(
                accessible=True,
                title=m.title,
                url=f"/meetings/{m.id}",
                detail=TodoLinkDetail(date=_iso(m.date)),
            )
            for m in meetings
            if await self._meeting_shown(m, m.id in open_ids, principal)
        }

    async def _agenda_items(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        rows = (
            await self.session.execute(
                select(MeetingAgendaItem, Meeting)
                .join(Meeting, Meeting.id == MeetingAgendaItem.meeting_id)
                .where(MeetingAgendaItem.id.in_(ids))
            )
        ).all()
        visible = [
            (item, m)
            for item, m in rows
            if await self._meeting_shown(m, item.id in open_ids, principal)
        ]
        if not visible:
            return {}
        numbers = await self._agenda_numbers({m.id for _, m in visible})
        titles = await self._application_titles(
            {i.application_id for i, _ in visible if i.application_id is not None}
        )
        return {item.id: _agenda_item_target(item, m, titles, numbers) for item, m in visible}

    async def _agenda_numbers(self, meeting_ids: set[uuid.UUID]) -> dict[uuid.UUID, int]:
        """Return the 1-based TOP number of every item of the meetings (agenda order)."""
        number = (
            func.row_number()
            .over(
                partition_by=MeetingAgendaItem.meeting_id,
                order_by=(
                    MeetingAgendaItem.position.asc(),
                    MeetingAgendaItem.created_at.asc(),
                    MeetingAgendaItem.id.asc(),
                ),
            )
            .label("number")
        )
        rows = (
            await self.session.execute(
                select(MeetingAgendaItem.id, number).where(
                    MeetingAgendaItem.meeting_id.in_(meeting_ids)
                )
            )
        ).all()
        return {item_id: int(n) for item_id, n in rows}

    async def _application_titles(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not ids:
            return {}
        rows = (
            await self.session.execute(
                select(Application.id, Application.data).where(Application.id.in_(ids))
            )
        ).all()
        return {aid: _title_of(data) or "" for aid, data in rows}

    async def _readable_application_titles(
        self, ids: set[uuid.UUID], principal: Principal
    ) -> dict[uuid.UUID, str]:
        """The titles of the applications in ``ids`` that the principal can read."""
        if not ids:
            return {}
        stmt = select(Application).where(Application.id.in_(ids))
        apps = (await self.session.scalars(stmt)).all()
        return {
            a.id: _title_of(a.data) or ""
            for a in apps
            if await self._application_readable(a, principal)
        }

    async def _votes(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        rows = (
            await self.session.execute(
                select(Vote, Meeting.title, Meeting.date)
                .outerjoin(Meeting, Meeting.id == Vote.meeting_id)
                .where(
                    Vote.id.in_(ids),
                    or_(
                        await vote_read_scope(self.session, principal),
                        Vote.id.in_(open_ids),
                    ),
                )
            )
        ).all()
        if not rows:
            return {}
        untitled = {v.application_id for v, _t, _d in rows if not v.question and v.application_id}
        titles = (
            await self._application_titles(untitled)
            if open_ids
            else await self._readable_application_titles(untitled, principal)
        )
        return {
            vote.id: _vote_target(vote, meeting_title, meeting_date, titles)
            for vote, meeting_title, meeting_date in rows
        }

    async def _appointments(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        viewer = await AppointmentService(self.session).viewer(principal)
        rows = (
            await self.session.scalars(
                select(Appointment).where(
                    Appointment.id.in_(ids),
                    or_(appointment_readable(viewer), Appointment.id.in_(open_ids)),
                )
            )
        ).all()
        return {
            row.id: Resolved(
                accessible=True,
                title=row.title,
                url=f"/calendar?appointment={row.id}",
                detail=TodoLinkDetail(
                    date=_iso(row.starts_on),
                    end_date=_iso(row.ends_on),
                    start_time=_iso(row.start_time),
                    end_time=_iso(row.end_time),
                    place=row.place,
                ),
            )
            for row in rows
        }

    async def _teams(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        visible = await self._teams_scope(principal)
        wanted = ids if visible is None else ids & visible
        if not wanted:
            return {}
        rows = (
            await self.session.execute(
                select(Team.id, Team.name)
                .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                .where(Team.id.in_(wanted))
            )
        ).all()
        return {
            gid: Resolved(accessible=True, title=name, url=f"/teams/{gid}", detail=TodoLinkDetail())
            for gid, name in rows
        }

    async def _invoices(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        wanted = ids if has_budget_read(principal) else ids & open_ids
        if not wanted:
            return {}
        invoices = list(
            (await self.session.scalars(select(Invoice).where(Invoice.id.in_(wanted)))).all()
        )
        return {
            inv.id: Resolved(
                accessible=True,
                title=inv.number or inv.supplier or "",
                url=f"/invoices?id={inv.id}",
                detail=TodoLinkDetail(
                    number=inv.number,
                    counterparty=inv.supplier,
                    amount=_money(inv.gross_amount),
                    date=_iso(inv.issue_date),
                    invoice_status=inv.status,  # type: ignore[arg-type]
                ),
            )
            for inv in invoices
        }

    async def _expenses(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve expense links; a sub-booking links to its parent.

        The list shows a sub-booking under its parent only, so the deep link selects the
        parent.
        """
        wanted = ids if has_budget_read(principal) else ids & open_ids
        if not wanted:
            return {}
        rows = (
            await self.session.execute(
                select(BudgetExpense, Budget.path_key)
                .join(Budget, Budget.id == BudgetExpense.budget_id)
                .where(BudgetExpense.id.in_(wanted))
            )
        ).all()
        return {exp.id: _expense_target(exp, path_key) for exp, path_key in rows}

    async def _orders(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve the Bestellungen whose Antrag the principal reads as a member.

        A person of ``reads_all`` reads every Bestellung. A Bestellung without an Antrag
        is readable for the persons of ``reads_free``.
        """
        every = reads_all(principal)
        orders = (
            await self.session.scalars(select(PurchaseOrder).where(PurchaseOrder.id.in_(ids)))
        ).all()
        readable = [
            order
            for order in orders
            if order.id in open_ids
            or every
            or (
                reads_free(principal)
                if order.application_id is None
                else await self._reads_as_member(order.application_id, principal)
            )
        ]
        return {order.id: _order_target(order) for order in readable}

    async def teams_of(self, principal: Principal) -> frozenset[uuid.UUID]:
        """The teams whose Events the principal reads, cached per request (spec 003026)."""
        if principal.sub not in self._event_teams:
            self._event_teams[principal.sub] = await event_team_ids(self.session, principal)
        return self._event_teams[principal.sub]

    async def _events(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve the Events of the teams of the principal."""
        teams = await self.teams_of(principal)
        events = (await self.session.scalars(select(Event).where(Event.id.in_(ids)))).all()
        return {
            event.id: _event_target(event)
            for event in events
            if event.id in open_ids or event.team_id in teams
        }

    async def _documents(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve the documents: ``org.document.view`` or the read of the source (spec 003304)."""
        docs = (await self.session.scalars(select(Document).where(Document.id.in_(ids)))).all()
        type_ids = {doc.type_id for doc in docs if doc.type_id is not None}
        titles: dict[uuid.UUID, str | None] = (
            {
                row.id: row.title
                for row in await self.session.execute(
                    select(DocumentType.id, DocumentType.title).where(DocumentType.id.in_(type_ids))
                )
            }
            if type_ids
            else {}
        )
        every = principal.has(DOCUMENT_VIEW) or principal.has(DOCUMENT_MANAGE)
        return {
            doc.id: _document_target_of(doc, titles.get(doc.type_id) if doc.type_id else None)
            for doc in docs
            if doc.id in open_ids or every or await self.source_readable(doc, principal)
        }

    async def source_readable(self, doc: Document, principal: Principal) -> bool:
        """Tell if the principal reads a document through its element (spec 003304).

        The document of an Antrag needs the full view of the Antrag; the public document
        of a protocol is open to each reader of the public protocol; each other document
        follows the read of its element.
        """
        if doc.from_kind is None or doc.from_id is None or doc.from_kind == DOCUMENT:
            return False
        if doc.from_kind not in LINK_KINDS:
            return False
        if doc.from_kind == "application":
            return await self._reads_as_member(doc.from_id, principal)
        if doc.from_kind == "protocol" and doc.variant == "public":
            return await self.public_protocol(doc.from_id) or await self.readable(
                doc.from_kind, doc.from_id, principal
            )
        return await self.readable(doc.from_kind, doc.from_id, principal)

    async def public_protocol(self, protocol_id: uuid.UUID) -> bool:
        """Tell if a protocol is on the public protocols page (spec 000172)."""
        from app.modules.meetings.protocol_models import Protocol
        from app.modules.protocol.public import visible_clause

        found = await self.session.scalar(
            select(Protocol.id)
            .join(Team, Team.id == Protocol.team_id)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .where(Protocol.id == protocol_id, visible_clause())
        )
        return found is not None

    async def _document_candidates(self, term: str) -> list[uuid.UUID]:
        """The newest documents whose number or title holds the term."""
        pattern = f"%{escape_like(term.removeprefix('D-').removeprefix('d-'))}%"
        rows = await self.session.scalars(
            select(Document.id)
            .where(or_(Document.number.ilike(pattern), Document.title.ilike(pattern)))
            .order_by(Document.created_at.desc())
            .limit(PER_KIND * 4)
        )
        return list(rows.all())

    async def _reads_as_member(self, application_id: uuid.UUID, principal: Principal) -> bool:
        """Tell whether the principal reads the Antrag in the member view."""
        try:
            access = await resolve_app_read(self.session, application_id, principal, None)
        except ForbiddenError:
            return False
        return not access.is_applicant_view

    async def _budgets(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve cost centre links: name and path key for each reader (spec 000552).

        The url follows the gate of the budget pages, so a reader without budget read sees
        the name without a way into the page.
        """
        rows = (
            await self.session.execute(
                select(Budget.id, Budget.name, Budget.path_key).where(Budget.id.in_(ids))
            )
        ).all()
        reads = has_budget_read(principal)
        return {
            bid: Resolved(
                accessible=True,
                title=name,
                url=f"/budget?costCentre={bid}" if reads else None,
                detail=TodoLinkDetail(cost_centre=path_key),
            )
            for bid, name, path_key in rows
        }

    async def _protocols(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve protocols under the read scope of their meeting (spec 003317)."""
        rows = (
            await self.session.execute(
                select(Protocol.id, Meeting)
                .join(Meeting, Meeting.id == Protocol.meeting_id)
                .where(Protocol.id.in_(ids))
            )
        ).all()
        return {
            pid: Resolved(
                accessible=True,
                title=m.title,
                url=f"/meetings/{m.id}",
                detail=TodoLinkDetail(date=_iso(m.date)),
            )
            for pid, m in rows
            if await self._meeting_shown(m, pid in open_ids, principal)
        }

    async def _plan_versions(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        """Resolve plan versions under the read of their Haushalt (spec 000890, 003317)."""
        rows = (
            await self.session.execute(
                select(BudgetPlanVersion, FiscalYear, Budget)
                .join(BudgetPlan, BudgetPlan.id == BudgetPlanVersion.plan_id)
                .join(FiscalYear, FiscalYear.id == BudgetPlan.fiscal_year_id)
                .join(Budget, Budget.id == FiscalYear.budget_id)
                .where(BudgetPlanVersion.id.in_(ids))
            )
        ).all()
        return {
            version.id: Resolved(
                accessible=True,
                title=f"{budget.name} {fy.year}",
                url=f"/budget/plan?budget={budget.id}&fy={fy.id}",
                detail=TodoLinkDetail(
                    cost_centre=budget.path_key,
                    number=str(version.number),
                    date=_iso(version.in_force_at or version.created_at),
                ),
            )
            for version, fy, budget in rows
            if version.id in open_ids or await self._budget_viewable(budget.id, principal)
        }

    async def _budget_viewable(self, budget_id: uuid.UUID, principal: Principal) -> bool:
        """The read of a Haushalt: the full budget read or a Team that views it."""
        if has_budget_read(principal):
            return True
        from app.modules.budget.tree.service import BudgetTreeService
        from app.modules.teams.held_roles import team_member_ids

        member = await team_member_ids(self.session, principal.sub)
        return bool(member) and await BudgetTreeService(self.session).can_view_node(
            budget_id, member
        )

    async def _protocol_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        """The protocols of the meetings whose title holds the term, in the meeting scope."""
        scope = await self._meeting_scope_condition(principal)
        stmt = (
            select(Protocol.id)
            .join(Meeting, Meeting.id == Protocol.meeting_id)
            .where(Meeting.title.ilike(pattern, escape="\\"), *_present(scope))
            .order_by(Meeting.date.desc().nulls_last(), Protocol.id)
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _plan_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        """The plan versions of the cost centres whose name or key holds the term."""
        stmt = (
            select(BudgetPlanVersion.id)
            .join(BudgetPlan, BudgetPlan.id == BudgetPlanVersion.plan_id)
            .join(FiscalYear, FiscalYear.id == BudgetPlan.fiscal_year_id)
            .join(Budget, Budget.id == FiscalYear.budget_id)
            .where(
                or_(
                    Budget.name.ilike(pattern, escape="\\"),
                    Budget.path_key.ilike(pattern, escape="\\"),
                    cast(FiscalYear.year, String).ilike(pattern, escape="\\"),
                )
            )
            .order_by(FiscalYear.year.desc(), BudgetPlanVersion.number.desc())
            .limit(PER_KIND * 4)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _todos(
        self,
        ids: AbstractSet[uuid.UUID],
        principal: Principal,
        open_ids: frozenset[uuid.UUID] = NONE,
    ) -> dict[uuid.UUID, Resolved]:
        rows = (
            await self.session.execute(
                select(TodoCard, TodoBoard, TodoColumn)
                .join(TodoBoard, TodoBoard.id == TodoCard.board_id)
                .join(TodoColumn, TodoColumn.id == TodoCard.column_id)
                .where(TodoCard.id.in_(ids))
            )
        ).all()
        return {
            card.id: Resolved(
                accessible=True,
                title=card.title,
                url=card_url(card.id),
                detail=TodoLinkDetail(
                    board_name=board.name, column_name=column.name, is_done=column.is_done
                ),
            )
            for card, board, column in rows
            if card.id in open_ids or await self.access.can_read(board, principal)
        }

    async def search(
        self,
        q: str,
        kind: str,
        principal: Principal,
        *,
        exclude_card_id: uuid.UUID | None = None,
    ) -> list[TodoLinkTarget]:
        """Search the link targets that the principal may read, ``PER_KIND`` per kind.

        A term below ``MIN_TERM`` characters finds the newest cards for the kind ``todo``
        (``recent_cards``), the newest documents for the kind ``paperless`` and nothing
        for any other kind. A kind of a feature that is off finds nothing
        (spec 000758). The kind ``paperless`` asks Paperless, with at
        most 20 hits (spec 002766).

        Raises:
            ServiceUnavailableError: ``paperless_unavailable`` for the kind ``paperless``
                while Paperless does not answer (HTTP 503).
        """
        term = q.strip()
        if kind == WEB_LINK:
            if WEB_LINK not in await link_kinds_on(self.session):
                return []
            return await self._url_targets(term)
        if kind == NEXTCLOUD:
            if NEXTCLOUD not in await link_kinds_on(self.session):
                return []
            return await self._nextcloud_targets(term, principal, strict=True)
        if kind == PAPERLESS:
            if PAPERLESS not in await link_kinds_on(self.session):
                return []
            return await self._paperless_targets(term, principal, SEARCH_LIMIT, strict=True)
        if len(term) < MIN_TERM:
            return await self.recent_cards(principal) if kind == "todo" else []
        on = await link_kinds_on(self.session)
        kinds: Sequence[str] = on if kind == "all" else tuple(k for k in on if k == kind)
        per_kind = [
            await self._kind_targets(current, term, principal, exclude_card_id) for current in kinds
        ]
        return [target for targets in per_kind for target in targets]

    async def _kind_targets(
        self,
        kind: str,
        term: str,
        principal: Principal,
        exclude_card_id: uuid.UUID | None,
    ) -> list[TodoLinkTarget]:
        """The readable targets of one kind that match ``term``, in candidate order."""
        if kind == PAPERLESS:
            return await self._paperless_targets(term, principal, PER_KIND, strict=False)
        if kind == NEXTCLOUD:
            found = await self._nextcloud_targets(term, principal, strict=False)
            return found[:PER_KIND]
        if kind == WEB_LINK:
            return await self._url_targets(term)
        ids = await self._candidates(kind, term, principal, exclude_card_id)
        return await self._as_targets(kind, ids, principal)

    async def _as_targets(
        self, kind: str, ids: Sequence[uuid.UUID], principal: Principal
    ) -> list[TodoLinkTarget]:
        """The readable ones of ``ids`` as link targets, in the given order."""
        resolved = await self.resolve([(kind, i) for i in ids], principal, grants=False)
        return [
            TodoLinkTarget(
                kind=kind,  # type: ignore[arg-type]
                target_id=i,
                title=r.title or "",
                detail=r.detail or TodoLinkDetail(),
            )
            for i in ids
            if (r := resolved[(kind, i)]).accessible
        ]

    async def _candidates(
        self,
        kind: str,
        term: str,
        principal: Principal,
        exclude_card_id: uuid.UUID | None,
    ) -> list[uuid.UUID]:
        pattern = f"%{escape_like(term)}%"
        match kind:
            case "application":
                return await self._application_candidates(term, principal)
            case "meeting":
                return await self._meeting_candidates(pattern, principal)
            case "agenda_item":
                return await self._agenda_candidates(pattern, principal)
            case "vote":
                return await self._vote_candidates(term, principal)
            case "appointment":
                return await self._appointment_candidates(pattern, principal)
            case "team":
                return await self._team_candidates(term, principal)
            case "invoice":
                return await self._invoice_candidates(term, principal)
            case "expense":
                return await self._expense_candidates(term, principal)
            case "order":
                return await self._order_candidates(term, principal)
            case "event":
                return await self._event_candidates(pattern, principal)
            case "budget":
                return await self._budget_candidates(pattern, principal)
            case "protocol":
                return await self._protocol_candidates(pattern, principal)
            case "plan_version":
                return await self._plan_candidates(pattern, principal)
            case "document":
                return await self._document_candidates(term)
            case _:
                return await self._todo_candidates(pattern, principal, exclude_card_id)

    async def _application_candidates(self, term: str, principal: Principal) -> list[uuid.UUID]:
        """Reuses ``ApplicationsService.list_applications`` with the gate of its router."""
        from app.modules.applications.service import ApplicationsService

        can_read = principal.has(READ_PERMISSION) or principal.has(READ_ALL_PERMISSION)
        page = await ApplicationsService(self.session).list_applications(
            q=term,
            owner_sub=None if can_read else principal.sub,
            team_sub=None if can_read else principal.sub,
            hide_pii_in_search=not can_read,
            archived=None,
            limit=PER_KIND,
            offset=0,
        )
        return [item.id for item in page.items]

    async def _meeting_scope_condition(self, principal: Principal) -> ColumnElement[bool] | None:
        teams, delegated = await self._meetings_scope(principal)
        if teams is None:
            return None
        return or_(Meeting.team_id.in_(teams), Meeting.id.in_(delegated))

    async def _meeting_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        scope = await self._meeting_scope_condition(principal)
        stmt = (
            select(Meeting.id)
            .where(Meeting.title.ilike(pattern, escape="\\"), *_present(scope))
            .order_by(Meeting.date.desc().nulls_last(), Meeting.id)
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _agenda_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        app_title = cast(Application.data["title"].astext, String)
        scope = await self._meeting_scope_condition(principal)
        stmt = (
            select(MeetingAgendaItem.id)
            .join(Meeting, Meeting.id == MeetingAgendaItem.meeting_id)
            .outerjoin(Application, Application.id == MeetingAgendaItem.application_id)
            .where(
                or_(
                    MeetingAgendaItem.title.ilike(pattern, escape="\\"),
                    app_title.ilike(pattern, escape="\\"),
                    Meeting.title.ilike(pattern, escape="\\"),
                ),
                *_present(scope),
            )
            .order_by(
                Meeting.date.desc().nulls_last(),
                MeetingAgendaItem.position,
                MeetingAgendaItem.id,
            )
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _vote_candidates(self, term: str, principal: Principal) -> list[uuid.UUID]:
        """Reuses ``voting.listing.list_votes`` (``GET /votes``), with every status."""
        from app.modules.voting.listing import list_votes

        page = await list_votes(
            self.session, principal, statuses=VOTE_STATUSES, q=term, limit=PER_KIND, offset=0
        )
        return [v.id for v in page.items]

    async def _appointment_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        """The readable Termine by title or place, the newest first."""
        service = AppointmentService(self.session)
        found = await service.matching(await service.viewer(principal), pattern, PER_KIND)
        return [item.row.id for item in found]

    async def _team_candidates(self, term: str, principal: Principal) -> list[uuid.UUID]:
        """The trigram match of the search source on the name, in the Teams scope."""
        visible = await self._teams_scope(principal)
        if visible is not None and not visible:
            return []
        where, rank = trigram_rank(term, [Team.name], dialect=dialect_of(self.session))
        in_scope = (Team.id.in_(visible),) if visible is not None else ()
        stmt = (
            select(Team.id)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .where(where, *in_scope)
            .order_by(rank.desc(), Team.name, Team.id)
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _invoice_candidates(self, term: str, principal: Principal) -> list[uuid.UUID]:
        """Reuses ``list_invoices_paged`` behind the gate of ``GET /invoices``."""
        if not has_budget_read(principal):
            return []
        from app.modules.budget.tree.service import BudgetTreeService

        page = await BudgetTreeService(self.session).list_invoices_paged(
            q=term, limit=PER_KIND, offset=0
        )
        return [inv.id for inv in page.items]

    async def _expense_candidates(self, term: str, principal: Principal) -> list[uuid.UUID]:
        """Reuses ``list_expenses_paged`` behind the gate of ``GET /expenses``."""
        if not has_budget_read(principal):
            return []
        from app.modules.budget.tree.service import BudgetTreeService

        page = await BudgetTreeService(self.session).list_expenses_paged(
            q=term, limit=PER_KIND, offset=0
        )
        return [e.id for e in page.items]

    async def _order_candidates(self, term: str, principal: Principal) -> list[uuid.UUID]:
        """Reuses the list of ``GET /orders``: the Bestellungen of the member-read Anträge."""
        rows, _ = await OrderListing(self.session).page(
            principal, OrderFilter(q=term), limit=PER_KIND, offset=0
        )
        return [row.id for row in rows]

    async def _event_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        """The Events of the teams of the principal by number, name or place."""
        teams = await self.teams_of(principal)
        if not teams:
            return []
        stmt = (
            select(Event.id)
            .where(
                Event.team_id.in_(list(teams)),
                or_(
                    Event.title.ilike(pattern, escape="\\"),
                    Event.place.ilike(pattern, escape="\\"),
                    func.concat("V-", Event.number).ilike(pattern, escape="\\"),
                ),
            )
            .order_by(Event.starts_on.desc().nulls_last(), Event.id)
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _budget_candidates(self, pattern: str, principal: Principal) -> list[uuid.UUID]:
        """Cost centres by name or path key, behind the gate of the budget pages."""
        if not has_budget_read(principal):
            return []
        stmt = (
            select(Budget.id)
            .where(
                or_(
                    Budget.name.ilike(pattern, escape="\\"),
                    Budget.path_key.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Budget.tree_path, Budget.id)
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())

    async def recent_cards(self, principal: Principal) -> list[TodoLinkTarget]:
        """The newest readable open cards, ``RECENT_CARDS`` at most, as link targets."""
        scope = await self.access.scope(principal)
        ids = list(
            (
                await self.session.scalars(
                    select(TodoCard.id)
                    .join(TodoBoard, TodoBoard.id == TodoCard.board_id)
                    .where(scope.condition(), TodoCard.archived_at.is_(None))
                    .order_by(TodoCard.updated_at.desc(), TodoCard.id)
                    .limit(RECENT_CARDS)
                )
            ).all()
        )
        return await self._as_targets("todo", ids, principal)

    async def _todo_candidates(
        self, pattern: str, principal: Principal, exclude_card_id: uuid.UUID | None
    ) -> list[uuid.UUID]:
        scope = await self.access.scope(principal)
        others = (TodoCard.id != exclude_card_id,) if exclude_card_id is not None else ()
        stmt = (
            select(TodoCard.id)
            .join(TodoBoard, TodoBoard.id == TodoCard.board_id)
            .where(
                scope.condition(),
                TodoCard.archived_at.is_(None),
                TodoCard.title.ilike(pattern, escape="\\"),
                *others,
            )
            .order_by(TodoCard.updated_at.desc(), TodoCard.id)
            .limit(PER_KIND)
        )
        return list((await self.session.scalars(stmt)).all())
