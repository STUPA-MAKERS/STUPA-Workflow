"""Full coverage of `app.modules.applications.service` without a database.

A result-queue fake drives every service path. It holds one FIFO queue per `execute`,
`scalars` and `scalar` call, plus a separate queue for `get`. The tests cover the error
paths (404/409/422) and the guard branches (edit lock, bypass). They also cover the PII
anonymization and the filter and sort combinations of `list_applications` and
`list_tasks`. For `list_tasks` they cover both the vote path and the manual transition
path.

The tests monkeypatch the external service dependencies (FormsService, FlowService) and
the full-text helpers (`dialect_of`, `trigram_rank`). No Postgres, Redis or network
access is needed.

The comment tests (PATCH and DELETE on one comment) check that the author check runs on
the server and that the audit log records both operations, because a comment keeps no
version history.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.applications.service import ApplicationsService
from app.modules.applications.service import create as create_mod
from app.modules.applications.service import edits as edits_mod
from app.modules.applications.service import listing as listing_mod
from app.modules.applications.service import reads as reads_mod
from app.modules.applications.service.service_base import (
    _amount_currency,
    _field_from_row,
    _state_out,
    _title_of,
    _whitelist,
)
from app.modules.auth.principal import Principal
from app.modules.forms.models import FormField
from app.shared.config_schemas import FormFieldDef
from app.shared.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationProblem,
)
from tests._support.identity_rows import sub_ref

NOW = datetime(2026, 6, 16, 12, 0, tzinfo=UTC)
AUTHOR_ID = UUID("00000000-0000-0000-0000-00000000a001")


class _Obj:
    """Attribute container that is lighter than `SimpleNamespace` for the type checker.

    ``__getattr__`` runs only for a missing attribute. It makes the object a dynamic ORM row
    stub, so the strict type check stays quiet without an `Any` cast at each access.
    """

    def __init__(self, **kw: Any) -> None:
        self.__dict__.update(kw)

    def __getattr__(self, name: str) -> Any:
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        self.__dict__[name] = value


class _Result:
    """Stand-in for `Result` and `ScalarResult`."""

    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return list(self._items)

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def __iter__(self) -> Any:
        return iter(self._items)


class _Session:
    """Stub for `AsyncSession` with one FIFO queue per access type.

    Attributes:
        get_results: Queue for `session.get(Model, pk)`. An empty queue gives `None`.
        execute_results: Queue for `session.execute`. Each entry becomes a `_Result`.
        scalars_results: Queue for `session.scalars`. Each entry becomes a `_Result`.
        scalar_results: Queue for `session.scalar`. An empty queue gives `None`.
    """

    def __init__(
        self,
        *,
        get_results: list[Any] | None = None,
        execute_results: list[list[Any]] | None = None,
        scalars_results: list[list[Any]] | None = None,
        scalar_results: list[Any] | None = None,
    ) -> None:
        self.get_results = list(get_results or [])
        self.execute_results = list(execute_results or [])
        self.scalars_results = list(scalars_results or [])
        self.scalar_results = list(scalar_results or [])
        self.added: list[Any] = []
        self.deleted: list[Any] = []
        self.statements: list[Any] = []
        self.committed = 0
        self.rolled_back = 0
        self.flushed = 0
        self.refreshed = 0
        self.commit_raises: Exception | None = None
        self.bind = None
        self.get_kw: list[dict[str, Any]] = []

    async def get(self, _model: type, _pk: Any, **kw: Any) -> Any:
        self.get_kw.append(kw)
        return self.get_results.pop(0) if self.get_results else None

    async def execute(self, stmt: Any) -> _Result:
        self.statements.append(stmt)
        rows = self.execute_results.pop(0) if self.execute_results else []
        return _Result(rows)

    async def scalars(self, stmt: Any) -> _Result:
        self.statements.append(stmt)
        rows = self.scalars_results.pop(0) if self.scalars_results else []
        return _Result(rows)

    async def scalar(self, stmt: Any) -> Any:
        self.statements.append(stmt)
        return self.scalar_results.pop(0) if self.scalar_results else None

    def add(self, obj: Any) -> None:
        """Record the object and fill ``at``.

        ``at`` has a DB server_default, so a fresh ORM object holds None. The service serializes
        it right after commit() without a refresh, so the fake sets it here.
        """
        self.added.append(obj)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "at") and getattr(obj, "at", None) is None:
            obj.at = NOW

    async def delete(self, obj: Any) -> None:
        self.deleted.append(obj)

    async def flush(self) -> None:
        self.flushed += 1
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()

    async def commit(self) -> None:
        if self.commit_raises is not None:
            raise self.commit_raises
        self.committed += 1

    async def rollback(self) -> None:
        self.rolled_back += 1

    async def refresh(self, _obj: Any) -> None:
        self.refreshed += 1


def _ff(key: str, **over: Any) -> FormFieldDef:
    base: dict[str, Any] = {"key": key, "type": "text", "label": {"de": key}}
    base.update(over)
    return FormFieldDef.model_validate(base)


def _app(**over: Any) -> _Obj:
    """Build an application row: no decision, not archived, not captured."""
    base: dict[str, Any] = {
        "id": uuid4(),
        "type_id": uuid4(),
        "form_version_id": uuid4(),
        "flow_version_id": uuid4(),
        "current_state_id": uuid4(),
        "gremium_id": uuid4(),
        "vote_gremium_id": None,
        "budget_id": None,
        "fiscal_year_id": None,
        "amount": None,
        "approved_amount": None,
        "currency": None,
        "data": {"title": "Antrag"},
        "lang": "de",
        "created_by": None,
        "email_confirmed_at": NOW,
        "created_at": NOW,
        "updated_at": NOW,
        "archived_at": None,
        "captured_by": None,
        "capture_intake": None,
        "received_on": None,
    }
    base.update(over)
    return _Obj(**base)


def _state(**over: Any) -> _Obj:
    base: dict[str, Any] = {
        "id": uuid4(),
        "key": "draft",
        "label_i18n": {"de": "Entwurf"},
        "color": "#abc",
        "edit_allowed": True,
        "kind": "normal",
        "config": {},
        "is_initial": False,
        "is_terminal": False,
        "is_denied": False,
    }
    base.update(over)
    return _Obj(**base)


def test_field_from_row_maps_all_columns() -> None:
    row = FormField(
        key="cost",
        type="currency",
        label_i18n={"de": "Kosten"},
        help_i18n={"de": "Hilfe"},
        required=True,
        validation={"min": 1},
        visible_if=None,
        compute=None,
        options=None,
        is_pii=True,
        is_promoted=True,
        promote_target="amount",
        display_format=None,
    )
    field = _field_from_row(row)
    assert field.key == "cost"
    assert field.is_pii is True
    assert field.promote_target == "amount"


def test_field_from_row_validation_falsy_becomes_none() -> None:
    """A falsy `validation` value such as `{}` becomes `None` through the or shortcut."""
    row = FormField(
        key="x",
        type="text",
        label_i18n={"de": "x"},
        help_i18n=None,
        required=False,
        validation={},
        visible_if=None,
        compute=None,
        options=None,
        is_pii=False,
        is_promoted=False,
        promote_target=None,
        display_format=None,
    )
    field = _field_from_row(row)
    assert field.validation is None


def test_title_of_variants() -> None:
    assert _title_of(None) is None
    assert _title_of({}) is None
    assert _title_of({"title": "  "}) is None
    assert _title_of({"title": 123}) is None
    assert _title_of({"title": "  Hallo  "}) == "Hallo"


def test_amount_currency_decimal_passthrough() -> None:
    fields = [_ff("cost", type="currency", isPromoted=True, promoteTarget="amount")]
    amount, currency = _amount_currency(fields, {"cost": Decimal("5")})
    assert amount == Decimal("5")
    assert currency == "EUR"


def test_state_out_color_override_empty_string_kept() -> None:
    """An empty color_override applies instead of the fallback because it is not None."""
    state = _state(color="#stored")
    out = _state_out(state, "")  # type: ignore[arg-type]
    assert out is not None
    assert out.color == ""


def test_state_out_none_returns_none() -> None:
    assert _state_out(None) is None


def test_whitelist_keeps_known_drops_unknown() -> None:
    fields = [_ff("title"), _ff("note")]
    assert _whitelist(fields, {"title": "t", "junk": 1, "note": "n"}) == {
        "title": "t",
        "note": "n",
    }


async def test_get_app_missing_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc._get_app(uuid4())


async def test_get_with_pii_owner_and_applicant() -> None:
    """Read with PII as the owner.

    The execute queue holds the stateSince rows (none, so the creation time), the applicant
    row and the state colors. The version count defaults to 0.
    """
    state = _state()
    app = _app(created_by="user-1", current_state_id=state.id)
    applicant = _Obj(email="a@b.de", name="Alice", anonymized_at=None)
    session = _Session(
        get_results=[app, state],
        execute_results=[[], [applicant], [("draft", "#zzz")]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=True, requester_sub="user-1")
    assert out.is_owner is True
    assert out.can_edit is True
    assert out.applicant is not None
    assert out.applicant.email == "a@b.de"
    assert out.version == 0
    assert out.state_since == app.created_at


async def test_get_carries_the_capture_block() -> None:
    """Name the capturing person, or the Gremium in the applicant view.

    The execute queue holds stateSince, the state colors and the `refs_by_sub` row of the
    capturing person (sub, id, name, email, no merge target). The scalar queue ends with the
    Gremium name of the applicant view.
    """
    state = _state()
    app = _app(
        created_by="anna",
        current_state_id=state.id,
        captured_by="clerk",
        capture_intake="per PDF",
        received_on=date(2026, 10, 1),
    )
    clerk_id = uuid4()
    session = _Session(
        get_results=[app, state],
        execute_results=[
            [],
            [("draft", "#zzz")],
            [("clerk", clerk_id, "Clara", "c@x.de", None, None, None)],
        ],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=False, requester_sub="admin")
    assert out.capture is not None
    assert out.capture.captured_by is not None
    assert out.capture.captured_by.kind == "principal"
    assert out.capture.captured_by.display_name == "Clara"
    assert out.capture.received_on == date(2026, 10, 1)
    assert out.capture.intake == "per PDF"
    assert out.capture.captured_at == NOW

    session = _Session(
        get_results=[app, state],
        execute_results=[[], [("draft", "#zzz")]],
        scalar_results=[None, {"de": "Antrag"}, "StuPa"],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=False, requester_sub="anna", applicant_view=True)
    assert out.capture is not None
    assert out.capture.captured_by is not None
    assert out.capture.captured_by.kind == "gremium"


async def test_get_without_pii_and_can_manage() -> None:
    """Read without PII; a manager may edit."""
    state = _state()
    app = _app(created_by="someone-else", current_state_id=state.id)
    session = _Session(
        get_results=[app, state],
        execute_results=[[("draft", "#zzz")]],
        scalar_results=[3],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=False, requester_sub="other", requester_can_manage=True)
    assert out.is_owner is False
    assert out.can_edit is True
    assert out.can_edit_locked is False
    assert out.applicant is None
    assert out.version == 3


async def test_get_edit_any_can_edit_locked() -> None:
    """Let a holder of `application.edit_any` edit, also in a locked state."""
    state = _state()
    app = _app(created_by="someone-else", current_state_id=state.id)
    session = _Session(
        get_results=[app, state],
        execute_results=[[("draft", "#zzz")]],
        scalar_results=[3],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=False, requester_sub="other", requester_edits_any=True)
    assert out.can_edit is True
    assert out.can_edit_locked is True


async def test_get_include_pii_but_no_applicant_row() -> None:
    """Read with PII when the applicant row is missing."""
    state = _state()
    app = _app(current_state_id=state.id)
    session = _Session(
        get_results=[app, state],
        execute_results=[[], [], [("draft", "#zzz")]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=True)
    assert out.applicant is None


async def test_get_state_none_when_no_current_state() -> None:
    app = _app(current_state_id=None)
    session = _Session(get_results=[app], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.get(app.id, include_pii=False)
    assert out.state is None


async def test_resolve_state_colors_caches_result() -> None:
    """Drop None colors, and serve the second call from the cache without a query."""
    session = _Session(execute_results=[[("approved", "#0f0"), ("draft", None)]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    first = await svc._resolve_state_colors()
    assert first == {"approved": "#0f0"}
    second = await svc._resolve_state_colors()
    assert second is first
    assert len(session.statements) == 1


async def test_state_out_resolved_none() -> None:
    svc = ApplicationsService(_Session())  # type: ignore[arg-type]
    assert await svc._state_out_resolved(None) is None


def _payload(**over: Any) -> SimpleNamespace:
    """Build a create payload without draft uploads."""
    base: dict[str, Any] = {
        "type_id": uuid4(),
        "data": {"title": "Mein Antrag", "cost": "10"},
        "applicant_email": "a@b.de",
        "applicant_name": "Alice",
        "lang": "de",
        "attachment_ids": [],
        "draft_token": None,
        "predecessor_id": None,
    }
    base.update(over)
    return SimpleNamespace(**base)


def _effective(fields: list[FormFieldDef], fv_id: UUID) -> Any:
    section = SimpleNamespace(fields=fields)
    return SimpleNamespace(sections=[section], form_version_id=fv_id, rules=())


class _FakeForms:
    """Stand-in for FormsService that returns a predefined effective form."""

    effective: Any = None

    def __init__(self, session: object, budget_options: object = None) -> None:
        self.session = session
        self.budget_options = budget_options

    async def get_effective_form(
        self, _type_id: Any, _pot_id: Any = None, *, form_version_id: Any = None
    ) -> Any:
        return _FakeForms.effective


class _FakeFlow:
    """Record the `start_confirmed` calls as (application id, dispatcher)."""

    started: list[tuple[Any, Any]] = []
    available: list[Any] = []

    def __init__(self, session: object, dispatcher: object = None) -> None:
        self.session = session
        self.dispatcher = dispatcher

    async def start_confirmed(self, application_id: Any) -> None:
        _FakeFlow.started.append((application_id, self.dispatcher))

    async def available_transitions(self, _app_id: Any, _principal: Any) -> list[Any]:
        return _FakeFlow.available


@pytest.fixture(autouse=True)
def _reset_flow() -> None:
    _FakeFlow.started = []
    _FakeFlow.available = []
    _FakeForms.effective = None


class _FakeEditForms(_FakeForms):
    """Stand-in for FormsService in the edit: a form without rules and without a root."""

    async def get_effective_form(
        self, _type_id: Any, _pot_id: Any = None, *, form_version_id: Any = None
    ) -> Any:
        return SimpleNamespace(sections=[], rules=())


@pytest.fixture(autouse=True)
def _patch_edit_forms(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(edits_mod, "FormsService", _FakeEditForms)


@pytest.fixture
def _patch_forms(monkeypatch: pytest.MonkeyPatch) -> type[_FakeForms]:
    monkeypatch.setattr(create_mod, "FormsService", _FakeForms)
    monkeypatch.setattr(reads_mod, "FormsService", _FakeForms)
    return _FakeForms


@pytest.fixture
def _patch_flow(monkeypatch: pytest.MonkeyPatch) -> type[_FakeFlow]:
    monkeypatch.setattr("app.modules.flow.service.FlowService", _FakeFlow)
    return _FakeFlow


async def test_create_unknown_type_404() -> None:
    session = _Session(get_results=[None])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError, match="application type"):
        await svc.create(_payload())  # type: ignore[arg-type]


async def test_create_no_active_flow_404(_patch_forms: type[_FakeForms]) -> None:
    """Answer 404 when no flow is active."""
    app_type = _Obj(id=uuid4(), has_budget=False, gremium_id=uuid4(), attachment_required=False)
    session = _Session(get_results=[app_type], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError, match="no active global flow"):
        await svc.create(_payload())  # type: ignore[arg-type]


async def test_create_validation_error_422(_patch_forms: type[_FakeForms]) -> None:
    """Answer 422 when the required field `title` is missing."""
    app_type = _Obj(id=uuid4(), has_budget=False, gremium_id=uuid4(), attachment_required=False)
    fv_id = uuid4()
    _FakeForms.effective = _effective([_ff("title", required=True)], fv_id)
    session = _Session(
        get_results=[app_type],
        execute_results=[[fv_id]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ValidationProblem):
        await svc.create(_payload(data={"cost": "10"}))  # type: ignore[arg-type]


async def test_create_no_initial_state_404(
    _patch_forms: type[_FakeForms],
) -> None:
    """Answer 404 when the flow has no initial state."""
    app_type = _Obj(id=uuid4(), has_budget=False, gremium_id=uuid4(), attachment_required=False)
    fv_id = uuid4()
    _FakeForms.effective = _effective([_ff("title", required=True)], fv_id)
    session = _Session(
        get_results=[app_type],
        execute_results=[[fv_id], []],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError, match="initial state"):
        await svc.create(_payload(data={"title": "T"}))  # type: ignore[arg-type]


async def test_create_of_a_type_with_a_required_file_needs_a_file(
    _patch_forms: type[_FakeForms],
) -> None:
    """Answer 422 attachment_required when the type needs a file and none came (spec 001732)."""
    app_type = _Obj(id=uuid4(), has_budget=False, gremium_id=uuid4(), attachment_required=True)
    fv_id = uuid4()
    _FakeForms.effective = _effective([_ff("title", required=True)], fv_id)
    session = _Session(get_results=[app_type], execute_results=[[fv_id]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ValidationProblem) as exc:
        await svc.create(_payload(data={"title": "T"}))  # type: ignore[arg-type]
    assert exc.value.code == "attachment_required"
    assert session.added == []


async def test_create_anonymous_ok(
    _patch_forms: type[_FakeForms], _patch_flow: type[_FakeFlow]
) -> None:
    """Create a guest application: unknown keys go, no creator, unconfirmed.

    A guest application rests in the flow until the magic-link verify, so the create starts
    nothing.
    """
    app_type = _Obj(id=uuid4(), has_budget=True, gremium_id=uuid4(), attachment_required=False)
    fv_id = uuid4()
    initial = _state(is_initial=True)
    _FakeForms.effective = _effective(
        [
            _ff("title", required=True),
            _ff("cost", type="currency", isPromoted=True, promoteTarget="amount"),
        ],
        fv_id,
    )
    session = _Session(
        get_results=[app_type],
        execute_results=[[fv_id], [initial]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    app, email = await svc.create(
        _payload(data={"title": "T", "cost": "12.50", "junk": "x"})  # type: ignore[arg-type]
    )
    assert email == "a@b.de"
    assert app.amount == Decimal("12.50")
    assert app.currency == "EUR"
    assert "junk" not in app.data
    assert app.created_by is None
    assert app.email_confirmed_at is None
    assert session.committed == 1
    kinds = {type(o).__name__ for o in session.added}
    assert {"Application", "Applicant", "SubmissionVersion", "StatusEvent"} <= kinds
    assert _FakeFlow.started == []


async def test_create_logged_in_actor_confirms_immediately(
    _patch_forms: type[_FakeForms], _patch_flow: type[_FakeFlow]
) -> None:
    """Confirm a logged-in application and start its flow with the route dispatcher."""
    app_type = _Obj(id=uuid4(), has_budget=False, gremium_id=uuid4(), attachment_required=False)
    fv_id = uuid4()
    initial = _state(is_initial=True)
    _FakeForms.effective = _effective([_ff("title", required=True)], fv_id)
    session = _Session(
        get_results=[app_type],
        execute_results=[[fv_id], [initial]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    dispatcher = object()
    app, _ = await svc.create(
        _payload(data={"title": "T"}),  # type: ignore[arg-type]
        actor="principal-sub-1",
        dispatcher=dispatcher,  # type: ignore[arg-type]
    )
    assert app.created_by == "principal-sub-1"
    assert app.email_confirmed_at is not None
    assert _FakeFlow.started == [(app.id, dispatcher)]


async def test_effective_form_delegates_with_pinned_version(
    _patch_forms: type[_FakeForms],
) -> None:
    app = _app()
    _FakeForms.effective = _effective([_ff("title")], app.form_version_id)
    session = _Session(get_results=[app])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.effective_form(app.id)
    assert out is _FakeForms.effective


def _patch_pinned(monkeypatch: pytest.MonkeyPatch, fields: list[FormFieldDef]) -> None:
    async def _fake_pinned(self: Any, app: Any) -> list[FormFieldDef]:
        return list(fields)

    monkeypatch.setattr(ApplicationsService, "_pinned_fields", _fake_pinned)


async def test_patch_missing_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.patch(uuid4(), {}, changed_by="x")


async def test_patch_locked_state_409(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(data={"title": "x"})
    locked = _state(edit_allowed=False)
    svc = ApplicationsService(_Session(get_results=[app, locked]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError, match="locked"):
        await svc.patch(app.id, {"title": "y"}, changed_by="x")


async def test_patch_locked_state_bypass_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Patch a locked state with the bypass.

    The scalar queue holds the current version of the patch and the version of `_to_out`.
    """
    app = _app(data={"title": "old"})
    locked = _state(edit_allowed=False)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(monkeypatch, [_ff("title", required=True)])
    session = _Session(
        get_results=[app, locked, app_type],
        execute_results=[[("draft", "#z")]],
        scalar_results=[2, None],
    )
    session.get_results.append(locked)
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.patch(app.id, {"title": "new"}, changed_by="u", bypass_state_lock=True)
    assert out.data == {"title": "new"}
    assert session.committed == 1
    assert any(type(o).__name__ == "SubmissionVersion" for o in session.added)


async def test_patch_validation_error_422(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer 422 when the patch lacks the title."""
    app = _app(data={"title": "x"})
    state = _state(edit_allowed=True)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(monkeypatch, [_ff("title", required=True)])
    session = _Session(get_results=[app, state, app_type])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ValidationProblem):
        await svc.patch(app.id, {"other": "v"}, changed_by="u")
    assert session.committed == 0


async def test_patch_adds_system_title_field_when_absent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a 'title' entry in `_pinned_fields` the system title field goes first.

    The title is NOT dropped.
    """
    app = _app(data={"title": "old", "note": "a"})
    state = _state(edit_allowed=True)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(monkeypatch, [_ff("note")])
    session = _Session(
        get_results=[app, state, app_type, state],
        execute_results=[[("draft", "#z")]],
        scalar_results=[1, None],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.patch(app.id, {"title": "new", "note": "b"}, changed_by="u")
    assert out.data == {"title": "new", "note": "b"}


async def test_patch_empty_diff_stores_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """A patch without a data change stores `diff=None` in the new version."""
    app = _app(data={"title": "same"})
    state = _state(edit_allowed=True)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(monkeypatch, [_ff("title", required=True)])
    session = _Session(
        get_results=[app, state, app_type, state],
        execute_results=[[("draft", "#z")]],
        scalar_results=[0, None],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    await svc.patch(app.id, {"title": "same"}, changed_by="u")
    version = next(o for o in session.added if type(o).__name__ == "SubmissionVersion")
    assert version.diff is None


async def test_patch_app_type_missing_uses_false_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing `app_type` makes the has_budget context fall back to False.

    The third `get` is the application type, and it gives None.
    """
    app = _app(data={"title": "x"})
    state = _state(edit_allowed=True)
    _patch_pinned(monkeypatch, [_ff("title", required=True)])
    session = _Session(
        get_results=[app, state, None, state],
        execute_results=[[("draft", "#z")]],
        scalar_results=[0, None],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.patch(app.id, {"title": "y"}, changed_by="u")
    assert out.data == {"title": "y"}


@pytest.mark.parametrize("cost", ["600", None])
async def test_patch_refuses_an_amount_below_the_approved_amount(
    monkeypatch: pytest.MonkeyPatch, cost: str | None
) -> None:
    """After a decision the requested amount stays at or above the approved one."""
    app = _app(
        data={"title": "x", "cost": "1000"},
        amount=Decimal("1000"),
        approved_amount=Decimal("800"),
    )
    state = _state(edit_allowed=True)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(
        monkeypatch,
        [
            _ff("title", required=True),
            _ff("cost", type="currency", isPromoted=True, promoteTarget="amount"),
        ],
    )
    session = _Session(get_results=[app, state, app_type])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    body: dict[str, Any] = {"title": "x"}
    if cost is not None:
        body["cost"] = cost
    with pytest.raises(ValidationProblem) as exc:
        await svc.patch(app.id, body, changed_by="u")
    assert exc.value.code == "approved_amount_exceeds_requested"
    assert app.amount == Decimal("1000")
    assert session.added == []


async def test_patch_keeps_an_amount_at_the_approved_amount(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _app(data={"title": "x"}, amount=Decimal("1000"), approved_amount=Decimal("800"))
    state = _state(edit_allowed=True)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(
        monkeypatch,
        [
            _ff("title", required=True),
            _ff("cost", type="currency", isPromoted=True, promoteTarget="amount"),
        ],
    )
    session = _Session(get_results=[app, state, app_type], scalar_results=[0])
    session.commit_raises = RuntimeError("stop after the write")
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(RuntimeError):
        await svc.patch(app.id, {"title": "x", "cost": "800"}, changed_by="u")
    assert app.amount == Decimal("800")


async def test_patch_concurrent_integrity_error_409(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sqlalchemy.exc import IntegrityError

    app = _app(data={"title": "x"})
    state = _state(edit_allowed=True)
    app_type = _Obj(id=app.type_id, has_budget=False)
    _patch_pinned(monkeypatch, [_ff("title", required=True)])
    session = _Session(get_results=[app, state, app_type], scalar_results=[0])
    session.commit_raises = IntegrityError("stmt", {}, Exception("dup"))
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ConflictError, match="Concurrent"):
        await svc.patch(app.id, {"title": "y"}, changed_by="u")
    assert session.rolled_back == 1


async def test_delete_removes_and_commits() -> None:
    """Write the APPLICATION_DELETE audit entry, then delete and commit.

    The audit record runs an advisory lock and a prev-hash select. The fake gives an empty
    result to both, so the entry is the genesis entry. The entry is added and flushed before
    the delete, in the same transaction.
    """
    app = _app()
    session = _Session(get_results=[app], scalar_results=[0])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    await svc.delete(app.id, actor="admin")
    assert app in session.deleted
    assert session.committed == 1
    assert any(type(o).__name__ == "AuditEntry" for o in session.added)
    assert session.flushed == 1


async def test_archive_stamps_the_time_and_audits_the_actor() -> None:
    """A plain column change writes no timeline entry by itself, so the audit is explicit.

    Archiving is no flow state, so the audit entry is the only record of who did it.
    """
    app = _app()
    session = _Session(get_results=[app])
    svc = ApplicationsService(session)  # type: ignore[arg-type]

    await svc.set_archived(app.id, archived=True, actor="admin")

    assert app.archived_at is not None
    entries = [o for o in session.added if type(o).__name__ == "AuditEntry"]
    assert [e.actor for e in entries] == ["admin"]
    assert session.committed == 1


async def test_unarchive_clears_the_time_and_audits() -> None:
    """Clear `archived_at` and audit the change."""
    app = _app(archived_at=NOW)
    session = _Session(get_results=[app])
    svc = ApplicationsService(session)  # type: ignore[arg-type]

    await svc.set_archived(app.id, archived=False, actor="admin")

    assert app.archived_at is None
    assert any(type(o).__name__ == "AuditEntry" for o in session.added)


async def test_archiving_twice_changes_nothing_and_writes_no_second_entry() -> None:
    """A second click is not an error, and must not overwrite when it was archived first."""
    first = datetime(2026, 1, 1, tzinfo=UTC)
    app = _app(archived_at=first)
    session = _Session(get_results=[app])
    svc = ApplicationsService(session)  # type: ignore[arg-type]

    await svc.set_archived(app.id, archived=True, actor="second-admin")

    assert app.archived_at == first
    assert session.added == []
    assert session.committed == 0


async def test_unarchiving_an_active_application_is_a_no_op() -> None:
    app = _app()
    session = _Session(get_results=[app])
    svc = ApplicationsService(session)  # type: ignore[arg-type]

    await svc.set_archived(app.id, archived=False, actor="admin")

    assert app.archived_at is None
    assert session.added == []
    assert session.committed == 0


async def test_archive_missing_404_writes_nothing() -> None:
    session = _Session(get_results=[None])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.set_archived(uuid4(), archived=True, actor="admin")
    assert session.added == []
    assert session.committed == 0


async def test_delete_missing_404() -> None:
    """Answer 404 first: no audit entry, no delete and no commit."""
    session = _Session(get_results=[None])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.delete(uuid4(), actor="admin")
    assert session.added == []
    assert session.deleted == []
    assert session.committed == 0


async def test_timeline_resolves_actor_names_and_states() -> None:
    """Resolve the actor names and the transition labels.

    An event without an actor keeps None, and the creation or a revert has no transition
    label.
    """
    app = _app()
    to_state = _state(key="approved")
    ev1 = _Obj(
        from_state_id=None,
        to_state_id=to_state.id,
        actor="sub-1",
        at=NOW,
        note="hi",
        vote_id=None,
    )
    ev2 = _Obj(
        from_state_id=to_state.id,
        to_state_id=to_state.id,
        actor=None,
        at=NOW,
        note=None,
        vote_id=None,
    )
    session = _Session(
        get_results=[app, to_state, to_state],
        execute_results=[
            [(ev1, {"de": "Genehmigen"}), (ev2, None)],
            [sub_ref("sub-1", "Alice", None, AUTHOR_ID)],
            [("approved", "#0f0")],
        ],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.timeline(app.id)
    assert len(out) == 2
    assert out[0].actor == "Alice"
    assert out[0].transition_label == {"de": "Genehmigen"}
    assert out[1].actor is None
    assert out[1].transition_label is None


async def test_timeline_links_the_vote_or_names_it_as_deleted() -> None:
    """A branch event carries its vote; a deleted vote (with its meeting) is named.

    The applicant cannot open the vote, so the applicant view has no link, but the deleted
    note stays.
    """
    app = _app()
    to_state = _state(key="approved")
    vote_id = uuid4()
    linked = _Obj(
        from_state_id=None,
        to_state_id=to_state.id,
        actor=None,
        at=NOW,
        note="vote:passed",
        vote_id=vote_id,
    )
    deleted = _Obj(
        from_state_id=None,
        to_state_id=to_state.id,
        actor=None,
        at=NOW,
        note="vote:rejected",
        vote_id=None,
    )
    session = _Session(
        get_results=[app, to_state, to_state, app, to_state, to_state],
        execute_results=[
            [(linked, None), (deleted, None)],
            [("approved", "#0f0")],
            [],
            [(linked, None), (deleted, None)],
        ],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.timeline(app.id)
    assert [(e.vote_id, e.vote_deleted) for e in out] == [(vote_id, False), (None, True)]
    view = await svc.timeline(app.id, applicant_view=True)
    assert [(e.vote_id, e.vote_deleted) for e in view] == [(None, False), (None, True)]


async def test_timeline_applicant_view_names_the_gremium() -> None:
    """Name the Gremium of the application in the applicant view."""
    app = _app(created_by="owner-sub")
    to_state = _state(key="approved")
    member = _Obj(
        from_state_id=None,
        to_state_id=to_state.id,
        actor="sub-1",
        at=NOW,
        note=None,
        vote_id=None,
    )
    own = _Obj(
        from_state_id=None,
        to_state_id=to_state.id,
        actor="owner-sub",
        at=NOW,
        note=None,
        vote_id=None,
    )
    magic = _Obj(
        from_state_id=None,
        to_state_id=to_state.id,
        actor="applicant",
        at=NOW,
        note=None,
        vote_id=None,
    )
    session = _Session(
        get_results=[app, to_state, to_state, to_state],
        execute_results=[
            [(member, None), (own, None), (magic, None)],
            [
                sub_ref("sub-1", "Alice", None, AUTHOR_ID),
                sub_ref("owner-sub", "Olga", None, uuid4()),
            ],
            [("approved", "#0f0")],
        ],
        scalar_results=["StuPa"],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.timeline(app.id, applicant_view=True)
    assert [e.actor for e in out] == ["StuPa", "Olga", "applicant"]


async def test_gremium_actor_without_gremium_is_none() -> None:
    svc = ApplicationsService(_Session())  # type: ignore[arg-type]
    assert await svc._gremium_actor(_app(gremium_id=None)) is None  # type: ignore[arg-type]


async def test_timeline_missing_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.timeline(uuid4())


async def test_versions_resolves_names() -> None:
    """Resolve an editor without a display name to the email."""
    app = _app()
    no_change = {"from_type_id": None, "to_type_id": None, "from_form_version_id": None}
    v1 = _Obj(version=1, data={"title": "a"}, diff=None, changed_by="sub-1", at=NOW, **no_change)
    v2 = _Obj(version=2, data={"title": "b"}, diff=None, changed_by=None, at=NOW, **no_change)
    session = _Session(
        get_results=[app],
        execute_results=[[sub_ref("sub-1", None, "alice@x.de", AUTHOR_ID)]],
        scalars_results=[[v1, v2]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.versions(app.id)
    assert out[0].changed_by == "alice@x.de"
    assert out[1].changed_by is None


async def test_versions_missing_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.versions(uuid4())


async def test_pinned_fields_returns_the_version_fields() -> None:
    app = _app()
    row = _Obj(
        key="title",
        type="text",
        label_i18n={"de": "t"},
        help_i18n=None,
        required=True,
        validation=None,
        visible_if=None,
        compute=None,
        options=None,
        is_pii=False,
        is_promoted=False,
        promote_target=None,
        display_format=None,
    )
    session = _Session(scalars_results=[[row]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    fields = await svc._pinned_fields(app)  # type: ignore[arg-type]
    assert {f.key for f in fields} == {"title"}


async def test_pii_keys_for_type() -> None:
    session = _Session(scalars_results=[["email", "name"]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    keys = await svc._pii_keys_for_type(uuid4())
    assert keys == {"email", "name"}


@pytest.fixture
def _patch_search(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listing_mod, "dialect_of", lambda _s: "postgresql")

    def _rank(q: str, cols: list[Any], *, dialect: str = "postgresql") -> Any:
        from sqlalchemy import literal

        return literal(True), literal(1)

    monkeypatch.setattr(listing_mod, "trigram_rank", _rank)


async def test_list_applications_no_filters_default_sort() -> None:
    """List without filters: stateSince falls back to the creation time."""
    app = _app()
    state = _state()
    session = _Session(
        get_results=[state],
        execute_results=[[(app, None, {"de": "Antrag"})], [("draft", "#z")]],
        scalar_results=[1],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(limit=20, offset=0)
    assert page.total == 1
    assert len(page.items) == 1
    assert page.items[0].title == "Antrag"
    assert page.items[0].state_since == app.created_at
    assert page.items[0].type_name == {"de": "Antrag"}


async def test_list_applications_all_filters_postgres_search(
    _patch_search: None,
) -> None:
    """List with every filter and the Postgres search."""
    app = _app(budget_id=uuid4())
    state = _state()
    node_path = "VS-800"
    since = datetime(2026, 7, 1, tzinfo=UTC)
    session = _Session(
        get_results=[state],
        execute_results=[[(app, since, {"de": "Antrag"})], [("draft", "#z")]],
        scalar_results=[node_path, 1],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(
        state_ids=[uuid4()],
        gremium_id=uuid4(),
        type_id=uuid4(),
        budget_id=uuid4(),
        q="suche",
        amount_min=Decimal("1"),
        amount_max=Decimal("99"),
        created_from=date(2026, 1, 1),
        created_to=date(2026, 12, 31),
        sort="amount",
        order="asc",
        owner_sub="me",
        limit=10,
        offset=5,
    )
    assert page.total == 1
    assert page.offset == 5
    assert page.items[0].state_since == since


async def test_list_applications_sort_state_since() -> None:
    """`sort=stateSince` orders by the last status change (the order itself: integration)."""
    app = _app()
    since = datetime(2026, 7, 1, tzinfo=UTC)
    session = _Session(
        get_results=[_state()],
        execute_results=[[(app, since, {"de": "Antrag"})], [("draft", "#z")]],
        scalar_results=[1],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(sort="stateSince", order="desc", limit=10, offset=0)
    assert page.items[0].state_since == since


async def test_list_applications_unknown_budget_yields_empty() -> None:
    """Give an empty page for an unknown cost center."""
    session = _Session(
        scalar_results=[None, 0],
        scalars_results=[[]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(budget_id=uuid4(), limit=10, offset=0)
    assert page.total == 0
    assert page.items == []


async def test_list_applications_blank_q_skips_search() -> None:
    """A q value of only whitespace skips the trigram path."""
    session = _Session(scalar_results=[0], scalars_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(q="   ", limit=10, offset=0)
    assert page.total == 0


async def test_list_applications_sqlite_search_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(listing_mod, "dialect_of", lambda _s: "sqlite")

    def _rank(q: str, cols: list[Any], *, dialect: str = "postgresql") -> Any:
        from sqlalchemy import literal

        return literal(True), literal(1)

    monkeypatch.setattr(listing_mod, "trigram_rank", _rank)
    session = _Session(scalar_results=[0], scalars_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(q="foo", limit=10, offset=0)
    assert page.total == 0


async def test_list_applications_total_none_becomes_zero() -> None:
    session = _Session(scalar_results=[None], scalars_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    page = await svc.list_applications(limit=10, offset=0)
    assert page.total == 0


async def test_name_maps_locale_fallbacks() -> None:
    """Fall back from the wanted locale to `de`, and from None to an empty string."""
    tid1, tid2, tid3 = uuid4(), uuid4(), uuid4()
    gid = uuid4()
    session = _Session(
        execute_results=[
            [
                (tid1, {"de": "DE", "en": "EN"}),
                (tid2, {"de": "NurDE"}),
                (tid3, None),
            ],
            [(gid, "Gremium A")],
        ]
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    types, gremien = await svc.name_maps(locale="en")
    assert types[tid1] == "EN"
    assert types[tid2] == "NurDE"
    assert types[tid3] == ""
    assert gremien[gid] == "Gremium A"


async def test_name_maps_en_missing_falls_to_de() -> None:
    tid = uuid4()
    session = _Session(execute_results=[[(tid, {"de": "X"})], []])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    types, _ = await svc.name_maps(locale="en")
    assert types[tid] == "X"


def _principal(
    *, sub: str = "me", roles: list[str] | None = None, _perms: set[str] | None = None
) -> Principal:
    """Build a real principal, so `has` is the production rule.

    The admin role holds every right. A fake `has` could let a test pass against
    behaviour that production does not have.
    """
    return Principal(sub=sub, roles=roles or [], permissions=_perms or set())


def _sql(clause: Any) -> str:
    return str(clause.compile(compile_kwargs={"literal_binds": True}))


@pytest.fixture
def _task_checks(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Fake the two per-row checks of `list_tasks` and the state output."""
    checks = SimpleNamespace(casts=set(), fires=set(), filters_for=[])

    async def _filters(_self: Any, principal: Any, *, can_transition: bool) -> list[Any]:
        checks.filters_for.append((principal.sub, can_transition))
        return []

    async def _casts(_self: Any, app_id: Any, _principal: Any, _now: Any) -> bool:
        return app_id in checks.casts

    async def _fires(_flow: Any, app: Any, _principal: Any, *, can_transition: bool) -> bool:
        return app.id in checks.fires

    async def _state_out(_self: Any, _state: Any) -> None:
        return None

    async def _since(_self: Any, _ids: Any) -> dict[Any, Any]:
        return {}

    monkeypatch.setattr(ApplicationsService, "_task_filters", _filters)
    monkeypatch.setattr(ApplicationsService, "_casts_in_open_vote", _casts)
    monkeypatch.setattr(ApplicationsService, "_fires_task_transition", staticmethod(_fires))
    monkeypatch.setattr(ApplicationsService, "_state_out_resolved", _state_out)
    monkeypatch.setattr(ApplicationsService, "_state_since_map", _since)
    return checks


async def test_list_tasks_no_rows_returns_empty(
    _patch_flow: type[_FakeFlow], _task_checks: SimpleNamespace
) -> None:
    svc = ApplicationsService(_Session(execute_results=[[]]))  # type: ignore[arg-type]
    assert await svc.list_tasks(_principal(roles=["admin"])) == []
    assert _task_checks.filters_for == [("me", True)]


async def test_list_tasks_keeps_ballot_and_transition_rows_only(
    _patch_flow: type[_FakeFlow], _task_checks: SimpleNamespace
) -> None:
    """A row is a task when the principal casts in it or fires a task transition."""
    ballot, transition, nothing = _app(), _app(), _app()
    _task_checks.casts = {ballot.id}
    _task_checks.fires = {transition.id}
    rows = [(a, _state(), {"de": "Antrag"}) for a in (ballot, transition, nothing)]
    svc = ApplicationsService(_Session(execute_results=[rows]))  # type: ignore[arg-type]
    out = await svc.list_tasks(_principal(_perms=set()))
    assert [t.id for t in out] == [ballot.id, transition.id]
    assert _task_checks.filters_for == [("me", False)]
    assert out[0].state_since == ballot.created_at


async def test_task_filters_full_reader_with_transition() -> None:
    """A full reader gets no read-scope clause; any manual task exit counts."""
    svc = ApplicationsService(_Session())  # type: ignore[arg-type]
    filters = await svc._task_filters(_principal(_perms={"application.read"}), can_transition=True)
    assert len(filters) == 3
    sql = _sql(filters[-1])
    assert "vote.status = 'open'" in sql
    assert "transition.requires_action IS true" in sql
    assert "created_by" not in sql


async def test_task_filters_scoped_reader_without_transition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a read right the read scope applies; the exit path needs the creator."""

    async def _no_committee(_self: Any, _sub: str) -> list[Any]:
        return []

    monkeypatch.setattr(ApplicationsService, "_committee_read_clauses", _no_committee)
    svc = ApplicationsService(_Session())  # type: ignore[arg-type]
    filters = await svc._task_filters(_principal(sub="me"), can_transition=False)
    assert len(filters) == 4
    assert _sql(filters[2]) == "application.created_by = 'me'"
    assert "application.created_by = 'me'" in _sql(filters[3])


async def test_read_scope_for(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _no_committee(_self: Any, _sub: str) -> list[Any]:
        return []

    monkeypatch.setattr(ApplicationsService, "_committee_read_clauses", _no_committee)
    svc = ApplicationsService(_Session())  # type: ignore[arg-type]
    assert await svc.read_scope_for(_principal(_perms={"application.read_all"})) is None
    assert await svc.read_scope_for(_principal(roles=["admin"])) is None
    scope = await svc.read_scope_for(_principal(sub="x"))
    assert scope is not None and _sql(scope) == "application.created_by = 'x'"


async def test_casts_in_open_vote(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any open vote that takes a ballot makes the row a ballot task."""
    from app.modules.voting.service import VotingService

    seen: list[Any] = []
    yes = _Obj(id=uuid4(), ok=True)
    no = _Obj(id=uuid4(), ok=False)

    async def _can(_self: Any, vote: Any, _principal: Any, *, now: Any) -> bool:
        seen.append(vote.id)
        return vote.ok

    monkeypatch.setattr(VotingService, "can_still_cast", _can)
    svc = ApplicationsService(_Session(scalars_results=[[no, yes], [no], []]))  # type: ignore[arg-type]
    assert await svc._casts_in_open_vote(uuid4(), _principal(), NOW) is True
    assert seen == [no.id, yes.id]
    assert await svc._casts_in_open_vote(uuid4(), _principal(), NOW) is False
    assert await svc._casts_in_open_vote(uuid4(), _principal(), NOW) is False


class _TaskFlow:
    def __init__(self, member: list[Any], applicant: list[Any]) -> None:
        self.member = member
        self.applicant = applicant
        self.calls: list[str] = []

    async def available_transitions(self, _app_id: Any, _principal: Any) -> list[Any]:
        self.calls.append("member")
        return self.member

    async def available_applicant_transitions(self, _app_id: Any) -> list[Any]:
        self.calls.append("applicant")
        return self.applicant


async def test_fires_task_transition_member_route() -> None:
    """Make no task of an optional transition; a non-creator has no applicant route."""
    fires: Any = ApplicationsService._fires_task_transition
    flow = _TaskFlow([_Obj(requires_action=False), _Obj(requires_action=True)], [])
    assert await fires(flow, _app(created_by="x"), _principal(), can_transition=True)
    assert flow.calls == ["member"]
    flow = _TaskFlow([_Obj(requires_action=False)], [_Obj(requires_action=True)])
    assert not await fires(flow, _app(created_by="x"), _principal(), can_transition=True)
    assert flow.calls == ["member"]


async def test_fires_task_transition_applicant_route() -> None:
    """Give the creator the applicant transitions, with or without the transition right.

    An anonymous application has no creator.
    """
    fires: Any = ApplicationsService._fires_task_transition
    flow = _TaskFlow([_Obj(requires_action=True)], [_Obj(requires_action=True)])
    assert await fires(flow, _app(created_by="me"), _principal(), can_transition=False)
    assert flow.calls == ["applicant"]
    flow = _TaskFlow([], [_Obj(requires_action=False)])
    assert not await fires(flow, _app(created_by="me"), _principal(), can_transition=True)
    assert flow.calls == ["member", "applicant"]
    flow = _TaskFlow([], [_Obj(requires_action=True)])
    assert not await fires(flow, _app(created_by=None), _principal(), can_transition=False)
    assert flow.calls == []


async def test_author_names_empty_set_short_circuits() -> None:
    """Run no query for an empty set."""
    session = _Session()
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    assert await svc._author_refs(set()) == {}
    assert session.statements == []


async def test_author_refs_resolve_display_then_email_and_skip_the_rest() -> None:
    """Resolve the display name, else the email, and never the raw sub of an erased account."""
    id1, id2 = uuid4(), uuid4()
    session = _Session(
        execute_results=[
            [
                sub_ref("s1", "Display", "e1@x.de", id1),
                sub_ref("s2", None, "e2@x.de", id2),
                sub_ref("s3", None, None, uuid4()),
            ]
        ]
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    refs = await svc._author_refs({"s1", "s2", "s3", ""})
    assert refs == {"s1": ("Display", id1), "s2": ("e2@x.de", id2)}


async def test_add_comment_with_author() -> None:
    """Resolve the author; the author info carries the id for the avatar."""
    app = _app()
    session = _Session(
        get_results=[app],
        execute_results=[[sub_ref("sub-1", "Alice", None, AUTHOR_ID)]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.add_comment(
        app.id, author="sub-1", author_kind="principal", body="hi", visibility="public"
    )
    assert out.author == "Alice"
    assert out.author_info is not None and out.author_info.principal_id == AUTHOR_ID
    assert out.body == "hi"
    assert session.committed == 1


async def test_add_comment_anonymous_author_none() -> None:
    app = _app()
    session = _Session(get_results=[app], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.add_comment(
        app.id, author=None, author_kind="applicant", body="hi", visibility="public"
    )
    assert out.author is None


async def test_add_comment_missing_app_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.add_comment(
            uuid4(), author=None, author_kind="applicant", body="x", visibility="public"
        )


async def test_list_comments_include_internal() -> None:
    app = _app()
    c1 = _Obj(
        id=uuid4(),
        author="sub-1",
        author_kind="principal",
        body="intern",
        visibility="internal",
        at=NOW,
        mentions=[],
    )
    c2 = _Obj(
        id=uuid4(),
        author=None,
        author_kind="applicant",
        body="öffentlich",
        visibility="public",
        at=NOW,
        mentions=[],
    )
    session = _Session(
        get_results=[app],
        execute_results=[[sub_ref("sub-1", "Alice", None, AUTHOR_ID)]],
        scalars_results=[[c1, c2]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.list_comments(app.id, include_internal=True)
    assert len(out) == 2
    assert out[0].author == "Alice"
    assert out[1].author is None


async def test_list_comments_public_only() -> None:
    app = _app()
    c = _Obj(
        id=uuid4(),
        author="sub-1",
        author_kind="principal",
        body="x",
        visibility="public",
        at=NOW,
        mentions=[],
    )
    session = _Session(
        get_results=[app],
        execute_results=[[sub_ref("sub-1", "A", None, AUTHOR_ID)]],
        scalars_results=[[c]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.list_comments(app.id, include_internal=False)
    assert len(out) == 1


async def test_list_comments_missing_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.list_comments(uuid4(), include_internal=False)


async def test_anonymize_full_with_files_service_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Anonymize with a files service and commit.

    The PII key goes from ``data``. The application row is locked before the attachments go,
    as `add_comment` locks it before it binds files.
    """
    app = _app(data={"title": "T", "email": "secret@x.de", "note": "n"})
    applicant = _Obj(email="a@b.de", name="Alice", anonymized_at=None)
    v1 = _Obj(
        version=1,
        data={"title": "T", "email": "secret@x.de"},
        diff={"added": {"email": "secret@x.de", "title": "T"}, "removed": {}, "changed": {}},
    )
    _patch_pinned_keys(monkeypatch, [_ff("email", isPII=True), _ff("note")])

    session = _Session(
        get_results=[app],
        execute_results=[
            [applicant],
        ],
        scalars_results=[
            ["email"],
            [v1],
        ],
    )

    files_calls: list[Any] = []

    class _Files:
        async def delete_for_application(self, app_id: Any, *, comments: Any, actor: str) -> None:
            files_calls.append((app_id, actor))

    svc = ApplicationsService(session)  # type: ignore[arg-type]
    await svc.anonymize(app.id, files=_Files(), actor="admin")  # type: ignore[arg-type]

    assert applicant.email is None
    assert applicant.name is None
    assert applicant.anonymized_at is not None
    assert "email" not in app.data
    assert "email" not in v1.data
    assert "email" not in v1.diff["added"]
    assert files_calls == [(app.id, "admin")]
    assert session.committed == 1
    assert session.refreshed == 1
    assert session.get_kw[0] == {
        "with_for_update": {"key_share": True},
        "populate_existing": True,
    }


def _patch_pinned_keys(monkeypatch: pytest.MonkeyPatch, fields: list[FormFieldDef]) -> None:
    async def _fake(self: Any, app: Any) -> list[FormFieldDef]:
        return list(fields)

    monkeypatch.setattr(ApplicationsService, "_pinned_fields", _fake)


async def test_anonymize_no_applicant_no_pii_keys_no_files_no_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cover the path with no applicant, no PII keys, `files=None` and `commit=False`.

    The test covers the `applicant is None` branch and the false `if pii_keys` branch.
    It also covers the files else branch with the database delete and the flush branch.

    The type has no ``isPII`` field, so ``data`` stays unchanged.
    """
    app = _app(data={"title": "T"})
    _patch_pinned_keys(monkeypatch, [_ff("title")])
    session = _Session(
        get_results=[app],
        execute_results=[[]],
        scalars_results=[[]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    await svc.anonymize(app.id, files=None, commit=False)
    assert session.committed == 0
    assert session.flushed == 1
    assert app.data == {"title": "T"}


async def test_anonymize_version_without_diff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With PII keys present, a version with `diff=None` skips the diff scrub.

    The pinned form has the PII key `email`, while `_pii_keys_for_type` gives nothing.
    """
    app = _app(data={"title": "T", "email": "x@y.de"})
    v1 = _Obj(version=1, data={"email": "x@y.de"}, diff=None)
    _patch_pinned_keys(monkeypatch, [_ff("email", isPII=True)])
    session = _Session(
        get_results=[app],
        execute_results=[[]],
        scalars_results=[[], [v1]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    await svc.anonymize(app.id, files=None, commit=True)
    assert "email" not in v1.data
    assert v1.diff is None
    assert session.committed == 1


async def test_anonymize_missing_app_404() -> None:
    svc = ApplicationsService(_Session(get_results=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.anonymize(uuid4())


async def test_current_version_default_zero() -> None:
    session = _Session(scalar_results=[None])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    assert await svc._current_version(uuid4()) == 0


async def test_current_version_value() -> None:
    session = _Session(scalar_results=[5])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    assert await svc._current_version(uuid4()) == 5


def _comment(**over: Any) -> Any:
    base: dict[str, Any] = {
        "id": uuid4(),
        "application_id": uuid4(),
        "author": "sub-1",
        "author_kind": "principal",
        "body": "alt",
        "visibility": "internal",
        "at": NOW,
    }
    base.update(over)
    return _Obj(**base)


def test_is_comment_author_rules() -> None:
    """Match a principal on the stored sub, and only with a session sub.

    An applicant comment stores no sub, so the magic-link applicant owns it.
    """
    from app.modules.applications.service.comments import is_comment_author

    assert is_comment_author("s1", "principal", viewer_sub="s1", viewer_is_applicant=False)
    assert not is_comment_author("s1", "principal", viewer_sub="s2", viewer_is_applicant=False)
    assert not is_comment_author("s1", "principal", viewer_sub=None, viewer_is_applicant=True)
    assert is_comment_author(None, "applicant", viewer_sub=None, viewer_is_applicant=True)
    assert not is_comment_author(None, "applicant", viewer_sub="s1", viewer_is_applicant=False)


async def test_update_comment_by_author() -> None:
    """Update as the author; the audit payload carries metadata only, never the text."""
    app = _app()
    c = _comment(application_id=app.id)
    session = _Session(
        get_results=[app],
        execute_results=[[c], [], [], [sub_ref("sub-1", "Alice", None, AUTHOR_ID)]],
    )
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.update_comment(
        app.id,
        c.id,
        body="neu",
        actor="sub-1",
        viewer_sub="sub-1",
        viewer_is_applicant=False,
        can_manage=False,
    )
    assert out.body == "neu" and c.body == "neu"
    assert out.author == "Alice" and out.is_own is True
    assert session.committed == 1
    entries = [o for o in session.added if type(o).__name__ == "AuditEntry"]
    assert [e.action for e in entries] == ["comment_update"]
    assert entries[0].data == {
        "applicationId": str(app.id),
        "authorKind": "principal",
        "visibility": "internal",
    }


async def test_update_comment_by_manager_of_foreign_comment() -> None:
    """Update a foreign comment as a manager.

    The response is not marked as own. The author sub names no account, so the response
    carries no name and no sub.
    """
    app = _app()
    c = _comment(application_id=app.id, author="other")
    session = _Session(get_results=[app], execute_results=[[c], [], [], []])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.update_comment(
        app.id,
        c.id,
        body="neu",
        actor="mgr",
        viewer_sub="mgr",
        viewer_is_applicant=False,
        can_manage=True,
    )
    assert out.is_own is False and out.author is None
    assert out.author_info is not None and out.author_info.kind == "deleted"


async def test_update_comment_of_applicant_by_applicant() -> None:
    app = _app()
    c = _comment(application_id=app.id, author=None, author_kind="applicant")
    session = _Session(get_results=[app], execute_results=[[c], [], []])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.update_comment(
        app.id,
        c.id,
        body="neu",
        actor="applicant",
        viewer_sub=None,
        viewer_is_applicant=True,
        can_manage=False,
    )
    assert out.author is None and out.is_own is True


async def test_update_comment_foreign_author_403() -> None:
    app = _app()
    c = _comment(application_id=app.id, author="somebody-else")
    session = _Session(get_results=[app], execute_results=[[c]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.update_comment(
            app.id,
            c.id,
            body="neu",
            actor="sub-1",
            viewer_sub="sub-1",
            viewer_is_applicant=False,
            can_manage=False,
        )
    assert session.committed == 0


async def test_update_comment_unknown_404() -> None:
    app = _app()
    session = _Session(get_results=[app], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.update_comment(
            app.id,
            uuid4(),
            body="x",
            actor="s",
            viewer_sub="s",
            viewer_is_applicant=False,
            can_manage=True,
        )


async def test_delete_comment_by_author() -> None:
    app = _app()
    c = _comment(application_id=app.id)
    session = _Session(get_results=[app], execute_results=[[c], [], []])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    await svc.delete_comment(
        app.id,
        c.id,
        actor="sub-1",
        viewer_sub="sub-1",
        viewer_is_applicant=False,
        can_manage=False,
    )
    assert session.deleted == [c]
    assert session.committed == 1
    entries = [o for o in session.added if type(o).__name__ == "AuditEntry"]
    assert [e.action for e in entries] == ["comment_delete"]


async def test_delete_comment_foreign_author_403() -> None:
    app = _app()
    c = _comment(application_id=app.id, author="other")
    session = _Session(get_results=[app], execute_results=[[c]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.delete_comment(
            app.id,
            c.id,
            actor="sub-1",
            viewer_sub="sub-1",
            viewer_is_applicant=False,
            can_manage=False,
        )
    assert session.deleted == []


async def test_delete_comment_unknown_404() -> None:
    app = _app()
    session = _Session(get_results=[app], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.delete_comment(
            app.id,
            uuid4(),
            actor="s",
            viewer_sub="s",
            viewer_is_applicant=False,
            can_manage=True,
        )


async def test_add_comment_checks_and_binds_its_files(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lock the application before the anonymized check, then bind the files."""
    from app.modules.applications.service import comments as comments_mod

    calls: list[tuple[str, dict[str, Any]]] = []

    async def _check(_s: object, **kw: Any) -> str:
        calls.append(("check", kw))
        return "tok"

    async def _bind(_s: object, **kw: Any) -> None:
        calls.append(("bind", kw))

    monkeypatch.setattr(comments_mod, "check_message_drafts", _check)
    monkeypatch.setattr(comments_mod, "bind_drafts", _bind)
    app = _app()
    draft = uuid4()
    session = _Session(get_results=[app], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.add_comment(
        app.id,
        author=None,
        author_kind="applicant",
        body="",
        visibility="public",
        attachment_ids=[draft],
        draft_token="tok",
        pepper="p",
    )
    assert [k for k, _ in calls] == ["check", "bind"]
    assert session.get_kw == [{"with_for_update": {"key_share": True}, "populate_existing": True}]
    assert calls[1][1]["comment_id"] == out.id
    assert calls[1][1]["attachment_ids"] == [draft]
    assert session.flushed == 1
    assert out.attachments == []


async def test_add_comment_with_files_on_an_anonymized_application_is_422(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.applications.service import comments as comments_mod

    async def _check(_s: object, **_kw: Any) -> str:
        raise AssertionError("no draft check on an anonymized application")

    monkeypatch.setattr(comments_mod, "check_message_drafts", _check)
    app = _app()
    session = _Session(get_results=[app], scalar_results=[datetime.now(UTC)])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    with pytest.raises(ValidationProblem) as exc:
        await svc.add_comment(
            app.id,
            author="sub-1",
            author_kind="principal",
            body="",
            visibility="internal",
            attachment_ids=[uuid4()],
            draft_token="tok",
            pepper="p",
        )
    assert exc.value.code == "application_anonymized"
    assert session.added == []


async def test_add_comment_without_files_on_an_anonymized_application_skips_the_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Skip the anonymized check and the lock for a comment without files."""
    from app.modules.applications.service import comments as comments_mod

    async def _check(_s: object, **_kw: Any) -> None:
        return None

    monkeypatch.setattr(comments_mod, "check_message_drafts", _check)
    app = _app()
    session = _Session(get_results=[app], scalar_results=[datetime.now(UTC)], execute_results=[[]])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    out = await svc.add_comment(
        app.id, author=None, author_kind="applicant", body="hallo", visibility="public"
    )
    assert out.body == "hallo"
    assert session.get_kw == [{}]


async def test_delete_comment_removes_its_files_first() -> None:
    """Lock the file rows before the COMMENT_DELETE audit entry."""
    app = _app()
    c = _comment(application_id=app.id)
    session = _Session(get_results=[app], execute_results=[[c], [], []])
    svc = ApplicationsService(session)  # type: ignore[arg-type]
    removed: list[tuple[str, list[UUID], str]] = []

    locked: list[tuple[str, list[UUID]]] = []

    class _Files:
        async def lock_for_messages(self, owner: str, ids: list[UUID]) -> None:
            locked.append((owner, list(ids)))

        async def delete_for_messages(self, owner: str, ids: list[UUID], *, actor: str) -> int:
            removed.append((owner, list(ids), actor))
            assert session.deleted == []
            return 1

    await svc.delete_comment(
        app.id,
        c.id,
        actor="sub-1",
        viewer_sub="sub-1",
        viewer_is_applicant=False,
        can_manage=False,
        files=_Files(),  # type: ignore[arg-type]
    )
    assert removed == [("comment", [c.id], "sub-1")]
    assert locked == [("comment", [c.id])]
    assert session.deleted == [c]
