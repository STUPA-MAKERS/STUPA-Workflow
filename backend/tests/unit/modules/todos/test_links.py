"""Link targets: the per-kind read rule, the hidden target, and the picker search."""

from __future__ import annotations

import uuid
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import true

from app.modules.applications.service import ApplicationsService
from app.modules.auth.principal import Principal
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.livevote.service import MeetingService
from app.modules.todos import links as links_mod
from app.modules.todos.links import (
    HIDDEN,
    PER_KIND,
    VOTE_STATUSES,
    LinkResolver,
    _document_target_of,
    card_url,
)
from app.modules.voting import listing as vote_listing
from app.shared.errors import ForbiddenError
from tests.unit.modules.todos.fakes import FakeAccess, ScriptedSession, board, card, column

G1 = uuid.UUID(int=21)
APP = uuid.UUID(int=31)
APP2 = uuid.UUID(int=32)
MEETING = uuid.UUID(int=41)
ITEM = uuid.UUID(int=51)
DOC = uuid.UUID(int=61)
STATE = uuid.UUID(int=71)
VOTE = uuid.UUID(int=81)
INVOICE = uuid.UUID(int=91)
EXPENSE = uuid.UUID(int=101)
G2 = uuid.UUID(int=22)
USER = Principal(sub="u")
READER = Principal(sub="r", permissions={"application.read"})
BOOKER = Principal(sub="b", permissions={"budget.view"})
#: The real grant query, saved before the autouse fixture replaces it.
REAL_GRANTED = LinkResolver.granted


@pytest.fixture
def vote_scope(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The read scope of the vote list: a constant clause, the calls counted."""
    box: dict[str, Any] = {"calls": 0}

    async def _scope(_session: Any, _principal: Principal) -> Any:
        box["calls"] += 1
        return true()

    monkeypatch.setattr(links_mod, "vote_read_scope", _scope)
    return box


@pytest.fixture
def gremium_scope(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The gremien of the tab "Gremien": ``scope`` (None = all), the calls counted."""
    box: dict[str, Any] = {"scope": {G1}, "calls": 0}

    async def _scope(_session: Any, _principal: Principal) -> Any:
        box["calls"] += 1
        return box["scope"]

    monkeypatch.setattr(links_mod, "gremium_view_scope", _scope)
    return box


@pytest.fixture
def empty_new_kinds(
    monkeypatch: pytest.MonkeyPatch, vote_scope: dict[str, Any], gremium_scope: dict[str, Any]
) -> None:
    """No vote, Termin, gremium, invoice or booking matches: their candidates make no query."""

    async def _none(*_a: Any, **_kw: Any) -> Any:
        return SimpleNamespace(items=[])

    async def _no_ids(*_a: Any, **_kw: Any) -> list[uuid.UUID]:
        return []

    monkeypatch.setattr(LinkResolver, "_appointment_candidates", _no_ids)
    monkeypatch.setattr(LinkResolver, "_order_candidates", _no_ids)
    monkeypatch.setattr(LinkResolver, "_event_candidates", _no_ids)
    monkeypatch.setattr(LinkResolver, "_protocol_candidates", _no_ids)
    monkeypatch.setattr(LinkResolver, "_plan_candidates", _no_ids)

    monkeypatch.setattr(vote_listing, "list_votes", _none)
    monkeypatch.setattr(BudgetTreeService, "list_invoices_paged", _none)
    monkeypatch.setattr(BudgetTreeService, "list_expenses_paged", _none)
    gremium_scope["scope"] = set()


@pytest.fixture
def meeting_scope(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    box: dict[str, Any] = {"scope": ({G1}, set()), "calls": 0, "off": frozenset()}

    async def _scope(_self: Any, _principal: Principal) -> Any:
        box["calls"] += 1
        return box["scope"]

    async def _off(_self: Any) -> frozenset[uuid.UUID]:
        return box["off"]

    monkeypatch.setattr(MeetingService, "meeting_read_scope", _scope)
    monkeypatch.setattr(LinkResolver, "_teams_without_meetings", _off)
    return box


def _app(app_id: uuid.UUID, **kw: Any) -> Any:
    return SimpleNamespace(
        id=app_id,
        data=kw.get("data", {"title": " Antrag "}),
        email_confirmed_at=kw.get("confirmed", date(2026, 1, 1)),
        current_state_id=kw.get("state", STATE),
    )


def _meeting(meeting_id: uuid.UUID = MEETING, gremium: uuid.UUID = G1) -> Any:
    return SimpleNamespace(
        id=meeting_id, gremium_id=gremium, title="Sitzung", date=date(2026, 5, 1)
    )


def test_card_url() -> None:
    assert card_url(APP) == f"/todos?card={APP}"


async def test_resolve_skips_empty_kinds_and_hides_missing_targets() -> None:
    resolver = LinkResolver(ScriptedSession(scalars=[[]]), FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve([("paperless", DOC)], READER)
    assert out == {("paperless", DOC): HIDDEN}
    assert await resolver.resolve([], READER) == {}


async def test_applications_by_permission_and_by_access(monkeypatch: pytest.MonkeyPatch) -> None:
    session = ScriptedSession(
        scalars=[[_app(APP), _app(APP2, state=None, data={})]],
        execute=[[(STATE, {"de": "Neu"})]],
    )
    out = await LinkResolver(session, FakeAccess()).resolve(  # type: ignore[arg-type]
        [("application", APP), ("application", APP2)], READER
    )
    first = out[("application", APP)]
    assert (first.accessible, first.title, first.url) == (True, "Antrag", f"/applications/{APP}")
    assert first.detail is not None and first.detail.state_label == {"de": "Neu"}
    second = out[("application", APP2)]
    assert second.title == "" and second.detail is not None and second.detail.state_label is None

    async def _deny(_db: Any, app_id: uuid.UUID, _p: Any, _a: Any) -> None:
        if app_id == APP:
            raise ForbiddenError("no")

    monkeypatch.setattr(links_mod, "resolve_app_read", _deny)
    unconfirmed = _app(uuid.uuid4(), confirmed=None)
    session = ScriptedSession(scalars=[[_app(APP), _app(APP2, state=None), unconfirmed]])
    out = await LinkResolver(session, FakeAccess()).resolve(  # type: ignore[arg-type]
        [("application", APP), ("application", APP2), ("application", unconfirmed.id)], USER
    )
    assert not out[("application", APP)].accessible
    assert out[("application", APP2)].accessible
    assert not out[("application", unconfirmed.id)].accessible


async def test_meetings_follow_the_meeting_scope(meeting_scope: dict[str, Any]) -> None:
    other = _meeting(uuid.uuid4(), gremium=uuid.uuid4())
    delegated = _meeting(uuid.uuid4(), gremium=uuid.uuid4())
    meeting_scope["scope"] = ({G1}, {delegated.id})
    session = ScriptedSession(scalars=[[_meeting(), other, delegated]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve(
        [("meeting", MEETING), ("meeting", other.id), ("meeting", delegated.id)], USER
    )
    seen = out[("meeting", MEETING)]
    assert seen.url == f"/meetings/{MEETING}"
    assert seen.detail is not None and seen.detail.date == "2026-05-01"
    assert not out[("meeting", other.id)].accessible
    assert out[("meeting", delegated.id)].accessible
    meeting_scope["scope"] = (None, set())
    resolver = LinkResolver(ScriptedSession(scalars=[[other]]), FakeAccess())  # type: ignore[arg-type]
    assert (await resolver.resolve([("meeting", other.id)], USER))[("meeting", other.id)].accessible


async def test_a_meeting_of_a_team_without_meetings_is_hidden(
    meeting_scope: dict[str, Any],
) -> None:
    """A meeting of a team with ``meetings`` off shows nowhere (spec 003536)."""
    meeting_scope["scope"] = (None, set())
    meeting_scope["off"] = frozenset({G1})
    resolver = LinkResolver(ScriptedSession(scalars=[[_meeting()]]), FakeAccess())  # type: ignore[arg-type]
    assert not (await resolver.resolve([("meeting", MEETING)], USER))[
        ("meeting", MEETING)
    ].accessible


async def test_the_teams_without_meetings_are_read_once() -> None:
    session = ScriptedSession(scalars=[[G2]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert await resolver._teams_without_meetings() == {G2}  # pyright: ignore[reportPrivateUsage]
    assert await resolver._teams_without_meetings() == {G2}  # pyright: ignore[reportPrivateUsage]
    assert len(session.statements) == 1


async def test_agenda_items_carry_the_top_number_and_the_application_title(
    meeting_scope: dict[str, Any],
) -> None:
    free = SimpleNamespace(id=ITEM, application_id=None, title="Freitext")
    with_app = SimpleNamespace(id=uuid.uuid4(), application_id=APP, title=None)
    hidden = SimpleNamespace(id=uuid.uuid4(), application_id=None, title="x")
    session = ScriptedSession(
        execute=[
            [(free, _meeting()), (with_app, _meeting()), (hidden, _meeting(gremium=uuid.uuid4()))],
            [(ITEM, 1), (with_app.id, 2)],
            [(APP, {"title": "Antrag"})],
        ]
    )
    out = await LinkResolver(session, FakeAccess()).resolve(  # type: ignore[arg-type]
        [("agenda_item", ITEM), ("agenda_item", with_app.id), ("agenda_item", hidden.id)], USER
    )
    item = out[("agenda_item", ITEM)]
    assert item.title == "Freitext" and item.url == f"/meetings/{MEETING}?item={ITEM}"
    assert item.detail is not None and item.detail.position == 1
    assert item.detail.meeting_title == "Sitzung"
    assert out[("agenda_item", with_app.id)].title == "Antrag"
    assert not out[("agenda_item", hidden.id)].accessible
    assert "row_number" in str(session.statements[1])


async def test_agenda_items_none_visible(meeting_scope: dict[str, Any]) -> None:
    meeting_scope["scope"] = (set(), set())
    item = SimpleNamespace(id=ITEM, application_id=APP, title=None)
    session = ScriptedSession(execute=[[(item, _meeting())]])
    out = await LinkResolver(session, FakeAccess()).resolve(  # type: ignore[arg-type]
        [("agenda_item", ITEM)], USER
    )
    assert out[("agenda_item", ITEM)] == HIDDEN
    assert len(session.statements) == 1


async def test_free_agenda_items_need_no_title_lookup(meeting_scope: dict[str, Any]) -> None:
    item = SimpleNamespace(id=ITEM, application_id=None, title=None)
    session = ScriptedSession(execute=[[(item, _meeting())], [(ITEM, 3)]])
    out = await LinkResolver(session, FakeAccess()).resolve(  # type: ignore[arg-type]
        [("agenda_item", ITEM)], USER
    )
    assert out[("agenda_item", ITEM)].title == ""
    assert len(session.statements) == 2


async def test_todos_follow_the_board_rule() -> None:
    b = board(name="StuPa")
    col = column(b.id, "Erledigt", is_done=True)
    c = card(b, col, title="Plakat")
    resolver = LinkResolver(ScriptedSession(execute=[[(c, b, col)]]), FakeAccess())  # type: ignore[arg-type]
    seen = (await resolver.resolve([("todo", c.id)], USER))[("todo", c.id)]
    assert seen.title == "Plakat" and seen.url == card_url(c.id)
    assert seen.detail is not None and seen.detail.is_done is True
    denied = LinkResolver(ScriptedSession(execute=[[(c, b, col)]]), FakeAccess(read=False))  # type: ignore[arg-type]
    assert not await denied.readable("todo", c.id, USER)


async def test_search_every_kind(
    monkeypatch: pytest.MonkeyPatch, meeting_scope: dict[str, Any], empty_new_kinds: None
) -> None:
    seen: dict[str, Any] = {}

    async def _apps(_self: Any, **kw: Any) -> Any:
        seen["apps"] = kw
        return SimpleNamespace(items=[SimpleNamespace(id=APP)])

    monkeypatch.setattr(ApplicationsService, "list_applications", _apps)
    b = board()
    col = column(b.id)
    c = card(b, col, title="Plakat drucken")
    session = ScriptedSession(
        scalars=[[_app(APP)], [MEETING], [_meeting()], [ITEM], [c.id]],
        execute=[
            [(STATE, {})],
            [(SimpleNamespace(id=ITEM, application_id=None, title="TOP"), _meeting())],
            [(ITEM, 1)],
            [(c, b, col)],
        ],
    )
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    hits = await resolver.search(" pla ", "all", READER, exclude_card_id=uuid.uuid4())
    assert [h.kind for h in hits] == ["application", "meeting", "agenda_item", "todo"]
    assert seen["apps"]["q"] == "pla" and seen["apps"]["owner_sub"] is None
    assert seen["apps"]["limit"] == PER_KIND
    todo_sql = str(session.statements[-2])
    assert "todo_card.id !=" in todo_sql


async def test_search_without_rights(
    monkeypatch: pytest.MonkeyPatch, meeting_scope: dict[str, Any]
) -> None:
    seen: dict[str, Any] = {}

    async def _apps(_self: Any, **kw: Any) -> Any:
        seen.update(kw)
        return SimpleNamespace(items=[])

    monkeypatch.setattr(ApplicationsService, "list_applications", _apps)
    meeting_scope["scope"] = (None, set())
    session = ScriptedSession(scalars=[[], [], []])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert await resolver.search("xy", "application", USER) == []
    assert seen["owner_sub"] == "u" and seen["hide_pii_in_search"] is True
    assert await resolver.search("xy", "meeting", USER) == []
    assert "gremium_id IN" not in str(session.statements[-1])
    assert await resolver.search("xy", "agenda_item", USER) == []
    assert await resolver.search("xy", "todo", USER) == []
    assert "!=" not in str(session.statements[-1])


def _vote(vote_id: uuid.UUID = VOTE, **kw: Any) -> Any:
    return SimpleNamespace(
        id=vote_id,
        question=kw.get("question", "Antrag annehmen?"),
        application_id=kw.get("application_id"),
        status=kw.get("status", "closed"),
        result=kw.get("result", "passed"),
    )


async def test_votes_follow_the_read_scope_of_the_vote_list(vote_scope: dict[str, Any]) -> None:
    by_app = _vote(uuid.uuid4(), question=None, application_id=APP, status="open", result=None)
    bare = _vote(uuid.uuid4(), question=None)
    session = ScriptedSession(
        execute=[
            [(_vote(), "33. Sitzung", date(2026, 5, 1)), (by_app, None, None), (bare, None, None)],
        ],
        scalars=[[_app(APP)]],
    )
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve(
        [("vote", VOTE), ("vote", by_app.id), ("vote", bare.id), ("vote", uuid.uuid4())], READER
    )
    seen = out[("vote", VOTE)]
    assert (seen.title, seen.url) == ("Antrag annehmen?", f"/voting/{VOTE}")
    assert seen.detail is not None
    assert (seen.detail.meeting_title, seen.detail.date) == ("33. Sitzung", "2026-05-01")
    assert (seen.detail.vote_status, seen.detail.vote_result) == ("closed", "passed")
    assert out[("vote", by_app.id)].title == "Antrag"
    assert out[("vote", bare.id)].title == ""
    assert HIDDEN in out.values()
    assert vote_scope["calls"] == 1
    assert "LEFT OUTER JOIN meeting" in str(session.statements[0])


async def test_vote_titles_need_a_readable_application(
    vote_scope: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _deny(_db: Any, _app_id: uuid.UUID, _p: Any, _a: Any) -> None:
        raise ForbiddenError("no")

    monkeypatch.setattr(links_mod, "resolve_app_read", _deny)
    by_app = _vote(question=None, application_id=APP)
    session = ScriptedSession(execute=[[(by_app, None, None)]], scalars=[[_app(APP)]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve([("vote", VOTE)], USER)
    assert out[("vote", VOTE)].accessible
    assert out[("vote", VOTE)].title == ""


async def test_votes_none_readable(vote_scope: dict[str, Any]) -> None:
    session = ScriptedSession(execute=[[]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert not await resolver.readable("vote", VOTE, USER)
    assert len(session.statements) == 1


async def test_votes_with_a_question_need_no_title_lookup(vote_scope: dict[str, Any]) -> None:
    session = ScriptedSession(execute=[[(_vote(application_id=APP), None, None)]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert await resolver.readable("vote", VOTE, USER)
    assert len(session.statements) == 1


async def test_gremien_follow_the_gremien_tab(gremium_scope: dict[str, Any]) -> None:
    """Resolve the gremien by the rules of the gremien tab.

    The scope is read once per resolver.
    """
    session = ScriptedSession(
        execute=[[(G1, "StuPa")], [(G1, "StuPa")], [(G1, "StuPa"), (G2, "AStA")]]
    )
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve([("gremium", G1), ("gremium", G2)], USER)
    seen = out[("gremium", G1)]
    assert (seen.title, seen.url) == ("StuPa", f"/committees/{G1}")
    assert out[("gremium", G2)] == HIDDEN
    await resolver.resolve([("gremium", G1)], USER)
    assert gremium_scope["calls"] == 1

    gremium_scope["scope"] = None
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve([("gremium", G1), ("gremium", G2)], USER)
    assert out[("gremium", G2)].title == "AStA"


async def test_gremien_outside_the_scope_make_no_query(gremium_scope: dict[str, Any]) -> None:
    gremium_scope["scope"] = set()
    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert not await resolver.readable("gremium", G1, USER)
    assert session.statements == []


def _invoice(invoice_id: uuid.UUID = INVOICE, **kw: Any) -> Any:
    return SimpleNamespace(
        id=invoice_id,
        number=kw.get("number", "RE-2026-7"),
        supplier=kw.get("supplier", "Druckerei"),
        gross_amount=kw.get("gross", "119.00"),
        issue_date=kw.get("issue", date(2026, 4, 2)),
        status=kw.get("status", "open"),
    )


async def test_invoices_need_a_budget_read_permission() -> None:
    by_supplier = _invoice(uuid.uuid4(), number=None, issue=None)
    bare = _invoice(uuid.uuid4(), number=None, supplier=None)
    session = ScriptedSession(scalars=[[_invoice(), by_supplier, bare]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve(
        [("invoice", INVOICE), ("invoice", by_supplier.id), ("invoice", bare.id)], BOOKER
    )
    seen = out[("invoice", INVOICE)]
    assert (seen.title, seen.url) == ("RE-2026-7", f"/invoices?id={INVOICE}")
    assert seen.detail is not None
    assert (seen.detail.counterparty, seen.detail.amount) == ("Druckerei", "119.00")
    assert (seen.detail.date, seen.detail.invoice_status) == ("2026-04-02", "open")
    assert out[("invoice", by_supplier.id)].title == "Druckerei"
    assert out[("invoice", by_supplier.id)].detail.date is None  # type: ignore[union-attr]
    assert out[("invoice", bare.id)].title == ""

    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert not await resolver.readable("invoice", INVOICE, USER)
    assert session.statements == []


def _expense(expense_id: uuid.UUID = EXPENSE, **kw: Any) -> Any:
    return SimpleNamespace(
        id=expense_id,
        description=kw.get("description", "Plakate"),
        amount=kw.get("amount", "42.50"),
        kind=kw.get("kind", "expense"),
        correspondent=kw.get("correspondent", "Druckerei"),
        payment_date=kw.get("payment"),
        invoice_date=kw.get("invoice", date(2026, 4, 3)),
        parent_expense_id=kw.get("parent"),
    )


async def test_expenses_need_a_budget_read_permission() -> None:
    """Require a budget read permission for the expenses.

    A sub-booking opens its parent row, because the list shows it there.
    """
    sub = _expense(uuid.uuid4(), parent=EXPENSE, payment=date(2026, 4, 9), kind="income")
    session = ScriptedSession(execute=[[(_expense(), "VS-800"), (sub, "VS-800-04")]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    out = await resolver.resolve([("expense", EXPENSE), ("expense", sub.id)], BOOKER)
    seen = out[("expense", EXPENSE)]
    assert (seen.title, seen.url) == ("Plakate", f"/expenses?id={EXPENSE}")
    assert seen.detail is not None
    assert (seen.detail.amount, seen.detail.cost_centre) == ("42.50", "VS-800")
    assert (seen.detail.booking_kind, seen.detail.counterparty) == ("expense", "Druckerei")
    assert seen.detail.date == "2026-04-03"
    child = out[("expense", sub.id)]
    assert child.url == f"/expenses?id={EXPENSE}"
    assert child.detail is not None and child.detail.date == "2026-04-09"

    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert not await resolver.readable("expense", EXPENSE, USER)
    assert session.statements == []


async def test_a_card_reader_reads_a_linked_booking_without_budget_read(
    grants: dict[str, set[uuid.UUID]],
) -> None:
    """Spec 000487: a board reader without ``budget.read`` reads the linked Buchung.

    The target resolves as granted and without url: the card opens it in its read
    sheet. The link check stays on the rule of the kind.
    """
    grants["expense"] = {EXPENSE}
    session = ScriptedSession(execute=[[(_expense(), "VS-800")]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    seen = (await resolver.resolve([("expense", EXPENSE)], USER))[("expense", EXPENSE)]
    assert seen.accessible and seen.granted
    assert (seen.title, seen.url) == ("Plakate", None)
    assert seen.detail is not None and seen.detail.amount == "42.50"
    assert len(session.statements) == 1

    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert not await resolver.readable("expense", EXPENSE, USER)
    assert session.statements == []


async def test_a_gremium_gets_no_grant() -> None:
    """Spec 000487: a gremium link gives no access."""
    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert await REAL_GRANTED(resolver, "gremium", {G1}, USER) == set()
    assert session.statements == []


async def test_search_votes_gremien_invoices_and_bookings(
    monkeypatch: pytest.MonkeyPatch, vote_scope: dict[str, Any], gremium_scope: dict[str, Any]
) -> None:
    seen: dict[str, Any] = {}

    async def _votes(_session: Any, principal: Principal, **kw: Any) -> Any:
        seen["votes"] = kw
        return SimpleNamespace(items=[SimpleNamespace(id=VOTE)])

    async def _invoices(_self: Any, **kw: Any) -> Any:
        seen["invoices"] = kw
        return SimpleNamespace(items=[SimpleNamespace(id=INVOICE)])

    async def _expenses(_self: Any, **kw: Any) -> Any:
        seen["expenses"] = kw
        return SimpleNamespace(items=[SimpleNamespace(id=EXPENSE)])

    monkeypatch.setattr(vote_listing, "list_votes", _votes)
    monkeypatch.setattr(BudgetTreeService, "list_invoices_paged", _invoices)
    monkeypatch.setattr(BudgetTreeService, "list_expenses_paged", _expenses)
    session = ScriptedSession(
        scalars=[[G1], [_invoice()]],
        execute=[[(_vote(), None, None)], [(G1, "StuPa")], [(_expense(), "VS-800")]],
    )
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    hits = []
    for kind in ("vote", "gremium", "invoice", "expense"):
        hits.extend(await resolver.search(" stu ", kind, BOOKER))
    assert [(h.kind, h.target_id) for h in hits] == [
        ("vote", VOTE),
        ("gremium", G1),
        ("invoice", INVOICE),
        ("expense", EXPENSE),
    ]
    assert seen["votes"] == {"statuses": VOTE_STATUSES, "q": "stu", "limit": PER_KIND, "offset": 0}
    assert seen["invoices"] == {"q": "stu", "limit": PER_KIND, "offset": 0}
    assert seen["expenses"] == {"q": "stu", "limit": PER_KIND, "offset": 0}
    gremium_sql = str(session.statements[1])
    assert "team.id IN" in gremium_sql and "LIMIT" in gremium_sql

    gremium_scope["scope"] = None
    session = ScriptedSession(scalars=[[]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert await resolver.search("stu", "gremium", USER) == []
    assert "team.id IN" not in str(session.statements[0])


async def test_search_new_kinds_without_rights(gremium_scope: dict[str, Any]) -> None:
    gremium_scope["scope"] = set()
    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    for kind in ("gremium", "invoice", "expense"):
        assert await resolver.search("stu", kind, USER) == []
    assert session.statements == []


async def test_a_cost_centre_shows_to_each_card_reader() -> None:
    """Spec 000552: name and path key for each reader; url and link only with budget read."""
    ks = uuid.uuid4()
    session = ScriptedSession(execute=[[(ks, "Kultur", "SP.300")], [(ks, "Kultur", "SP.300")]])
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    seen = (await resolver.resolve([("budget", ks)], USER))[("budget", ks)]
    assert seen.accessible and not seen.granted
    assert (seen.title, seen.url) == ("Kultur", None)
    assert seen.detail is not None and seen.detail.cost_centre == "SP.300"
    booker = (await resolver.resolve([("budget", ks)], BOOKER))[("budget", ks)]
    assert booker.url == f"/budget?costCentre={ks}"

    session = ScriptedSession()
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    assert not await resolver.readable("budget", ks, USER)
    assert await resolver.search("kul", "budget", USER) == []
    assert await REAL_GRANTED(resolver, "budget", {ks}, USER) == set()
    assert session.statements == []

    session = ScriptedSession(scalars=[[ks]], execute=[[(ks, "Kultur", "SP.300")]] * 2)
    resolver = LinkResolver(session, FakeAccess())  # type: ignore[arg-type]
    (hit,) = await resolver.search("kul", "budget", BOOKER)
    assert (hit.kind, hit.target_id, hit.title) == ("budget", ks, "Kultur")
    assert "budget.path_key" in str(session.statements[0])
    assert await resolver.readable("budget", ks, BOOKER)


def test_a_document_link_opens_the_page_of_its_id() -> None:
    doc: Any = SimpleNamespace(id=DOC, number="7K3QX9MD", title=None, doc_type="VS-FIN-AUS-01")
    target = _document_target_of(doc)
    assert target.url == f"/documents/{DOC}"
    assert target.title == "D-7K3QX9MD"
