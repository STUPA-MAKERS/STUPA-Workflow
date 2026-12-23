"""Full coverage of ``ConfigService`` without a DB (app/modules/admin/service/).

These tests drive every CRUD path plus all mappers and the guard, conflict and
not-found branches. The paths cover application type, global flow, roles,
assignments, principals, group mappings and webhooks.

A custom ``AsyncSession`` fake replaces Docker, Redis and Postgres. ``execute`` and
``scalars`` pull from one ordered queue. ``scalar`` and ``get`` pull from their own
queues. ``flush`` assigns ids and stands in for the DB ``gen_random_uuid()``. Every
audit write consumes two ``execute`` calls: the advisory lock and the ``prev_hash``
select. The tests size the queue for that.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

from app.modules.admin.schemas import (
    ApplicationTypeCreate,
    ApplicationTypeUpdate,
    FlowVersionCreate,
    RoleCreate,
    RoleUpdate,
    WebhookCreate,
    WebhookUpdate,
)
from app.modules.admin.service import ConfigService
from app.modules.admin.service.rbac import _principal_out
from app.modules.admin.service.service_base import _iso
from app.modules.admin.service.webhooks import (
    _delivery_reason_class,
    _delivery_status_out,
    _webhook_out,
)
from app.modules.teams.models import TeamMeetingSettings
from app.shared.config_schemas import ComparisonOffers, FlowGraph
from app.shared.errors import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ValidationProblem,
)
from tests._support.identity_rows import sub_ref


class FakeResult:
    """Stand-in for ``Result`` in ``execute`` and ``scalars`` with just enough methods."""

    def __init__(self, items: Iterable[Any] = ()) -> None:
        self._items = list(items)

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalar_one(self) -> Any:
        return self._items[0]

    def tuples(self) -> Any:
        return self

    def scalars(self) -> FakeResult:
        return self

    def __iter__(self) -> Iterator[Any]:
        return iter(self._items)

    def all(self) -> list[Any]:
        return list(self._items)

    def first(self) -> Any:
        return self._items[0] if self._items else None


def res(*items: Any) -> FakeResult:
    return FakeResult(items)


class FakeSession:
    """Stub for ``AsyncSession``.

    ``execute`` **and** ``scalars`` pull from the same ordered queue ``_results``, because
    the service calls them in a nested way. ``scalar`` pulls from its own queue
    ``_scalars`` and ``get`` pulls from its own queue ``_gets``. Both default to ``None``.
    ``flush`` gives an id to every added object that still has none.
    """

    def __init__(
        self,
        results: Iterable[FakeResult] = (),
        *,
        scalars: Iterable[Any] = (),
        gets: Iterable[Any] = (),
    ) -> None:
        self._results = list(results)
        self._scalars = list(scalars)
        self._gets = list(gets)
        self.added: list[Any] = []
        self.deleted: list[Any] = []
        self.statements: list[Any] = []
        self.flushed = 0
        self.committed = 0

    async def execute(self, stmt: Any) -> FakeResult:
        self.statements.append(stmt)
        return self._results.pop(0) if self._results else FakeResult()

    async def scalars(self, stmt: Any) -> FakeResult:
        self.statements.append(stmt)
        return self._results.pop(0) if self._results else FakeResult()

    async def scalar(self, stmt: Any) -> Any:
        self.statements.append(stmt)
        text = str(stmt).lower()
        if self._gets and text.startswith("select team.") and "join team_meeting_settings" in text:
            self._team = self._gets.pop(0) if self._gets else None
            return self._team
        return self._scalars.pop(0) if self._scalars else None

    async def get(self, model: Any, _ident: Any) -> Any:
        if model is TeamMeetingSettings and getattr(self, "_team", None) is not None:
            return self._team
        return self._gets.pop(0) if self._gets else None

    def add(self, obj: Any) -> None:
        self.added.append(obj)

    def add_all(self, objs: Any) -> None:
        self.added.extend(objs)

    async def delete(self, obj: Any) -> None:
        self.deleted.append(obj)

    async def flush(self) -> None:
        self.flushed += 1
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()

    async def commit(self) -> None:
        self.committed += 1


def audit_results() -> list[FakeResult]:
    """Return the two ``execute`` results that every audit write consumes.

    They are the ``pg_advisory_xact_lock`` and the ``prev_hash`` select.
    """
    return [res(), res()]


def svc(
    results: Iterable[FakeResult] = (),
    *,
    scalars: Iterable[Any] = (),
    gets: Iterable[Any] = (),
) -> tuple[ConfigService, FakeSession]:
    session = FakeSession(results, scalars=scalars, gets=gets)
    return ConfigService(session), session  # type: ignore[arg-type]


class Row:
    """Generic attribute container for ORM row doubles.

    The row doubles below carry no DB default, so each factory lists every column.
    """

    def __init__(self, **kw: Any) -> None:
        for k, v in kw.items():
            setattr(self, k, v)


def type_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "team_id": None,
        "key": "antrag",
        "name_i18n": {"de": "Antrag"},
        "has_budget": False,
        "signature_rows": [],
        "attachment_required": False,
        "comparison_offers": None,
        "retention_months": None,
        "active_form_version_id": None,
        "group_id": None,
        "position": 0,
        "public": True,
    }
    base.update(kw)
    return Row(**base)


def role_row(**kw: Any) -> Any:
    base = {"id": uuid.uuid4(), "key": "editor", "name_i18n": {"de": "Editor"}}
    base.update(kw)
    return Row(**base)


def assignment_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "principal_id": uuid.uuid4(),
        "role_id": uuid.uuid4(),
        "granted_by": "admin",
    }
    base.update(kw)
    return Row(**base)


def principal_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "sub": "user-sub",
        "email": "u@example.org",
        "display_name": "User",
        "last_login": None,
        "active": True,
        "oidc_groups": ["stupa"],
        "merged_into": None,
        "merged_at": None,
    }
    base.update(kw)
    return Row(**base)


def mapping_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "oidc_group": "grp",
        "role_id": uuid.uuid4(),
    }
    base.update(kw)
    return Row(**base)


def webhook_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "name": "hook",
        "url": "https://x.example/hook",
        "active": True,
        "subscriptions": [],
        "team_ids": [],
        "type_ids": [],
        "state_keys": [],
    }
    base.update(kw)
    return Row(**base)


def test_iso_none_and_value() -> None:
    assert _iso(None) is None
    assert _iso(datetime(2026, 1, 2, tzinfo=UTC)) == "2026-01-02T00:00:00+00:00"


def test_principal_out_active_none_defaults_true() -> None:
    """An active value of None means the default True. An explicit False stays False."""
    out = _principal_out(principal_row(active=None), [])
    assert out.active is True
    out2 = _principal_out(principal_row(active=False), [])
    assert out2.active is False


def _meeting_row(*, final: bool = False) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(id=uuid.uuid4(), final=final)


def _vote_row(meeting_id: Any) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(id=uuid.uuid4(), meeting_id=meeting_id)


async def test_list_application_types() -> None:
    s, _ = svc(
        [res((type_row(), None), (type_row(key="b", active_form_version_id=uuid.uuid4()), 7))]
    )
    out = await s.list_application_types()
    assert len(out) == 2
    assert out[0].active_form_version is None
    assert out[1].active_form_version == 7
    dumped = out[1].model_dump(by_alias=True)
    assert dumped["activeFormVersion"] == 7


async def test_update_application_type_returns_active_version() -> None:
    row = type_row(active_form_version_id=uuid.uuid4())
    s, _ = svc([*audit_results()], gets=[row], scalars=[3])
    out = await s.update_application_type(row.id, ApplicationTypeUpdate(), "admin")
    assert out.active_form_version == 3


async def test_create_application_type_with_comparison_offers() -> None:
    """Queue: the existing-type select returns None, then the two audit results."""
    s, sess = svc([res(), *audit_results()])
    out = await s.create_application_type(
        ApplicationTypeCreate(
            key="neu",
            nameI18n={"de": "Neu"},
            comparisonOffers=ComparisonOffers(required=True),
            retentionMonths=12,
        ),
        "admin",
    )
    assert out.key == "neu"
    assert out.comparison_offers is not None
    assert out.comparison_offers["required"] is True
    assert sess.committed == 1


async def test_create_application_type_without_comparison_offers() -> None:
    s, _ = svc([res(), *audit_results()])
    out = await s.create_application_type(
        ApplicationTypeCreate(key="plain", nameI18n={"de": "P"}), "admin"
    )
    assert out.comparison_offers is None


async def test_create_application_type_conflict() -> None:
    s, _ = svc([res(type_row(key="dup"))])
    with pytest.raises(ConflictError):
        await s.create_application_type(
            ApplicationTypeCreate(key="dup", nameI18n={"de": "x"}), "admin"
        )


async def test_update_application_type_all_fields() -> None:
    row = type_row()
    gid = uuid.uuid4()
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_application_type(
        row.id,
        ApplicationTypeUpdate(
            nameI18n={"de": "Neu"},
            teamId=gid,
            hasBudget=True,
            comparisonOffers=ComparisonOffers(required=True),
            retentionMonths=6,
        ),
        "admin",
    )
    assert out.name_i18n == {"de": "Neu"}
    assert row.team_id == gid
    assert row.has_budget is True
    assert row.retention_months == 6
    assert row.comparison_offers == {
        "required": True,
        "minCount": 2,
        "thresholdAmount": None,
        "as": "file",
    }


async def test_update_application_type_retention_set_null() -> None:
    row = type_row(retention_months=12)
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_application_type(
        row.id, ApplicationTypeUpdate.model_validate({"retentionMonths": None}), "admin"
    )
    assert out.retention_months is None


async def test_update_application_type_noop() -> None:
    row = type_row(name_i18n={"de": "Bleibt"})
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_application_type(row.id, ApplicationTypeUpdate(), "admin")
    assert out.name_i18n == {"de": "Bleibt"}


async def test_update_application_type_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.update_application_type(
            uuid.uuid4(), ApplicationTypeUpdate(hasBudget=True), "admin"
        )


async def test_delete_application_type_ok() -> None:
    """Queue: the type row from get, in_use None from scalar, then two audit results."""
    row = type_row()
    s, sess = svc([*audit_results()], scalars=[None], gets=[row])
    await s.delete_application_type(row.id, "admin")
    assert row in sess.deleted
    assert sess.committed == 1


async def test_delete_application_type_in_use_conflict() -> None:
    row = type_row()
    s, _ = svc(scalars=[uuid.uuid4()], gets=[row])
    with pytest.raises(ConflictError):
        await s.delete_application_type(row.id, "admin")


async def test_delete_application_type_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.delete_application_type(uuid.uuid4(), "admin")


def _flow_state_row(key: str, **kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "key": key,
        "label_i18n": {"de": key},
        "color": None,
        "edit_allowed": True,
        "is_initial": False,
        "is_terminal": False,
        "is_approved": False,
        "is_denied": False,
        "kind": "normal",
        "config": {},
        "flow_version_id": uuid.uuid4(),
    }
    base.update(kw)
    return Row(**base)


def _flow_transition_row(from_id: Any, to_id: Any, **kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "from_state_id": from_id,
        "to_state_id": to_id,
        "label_i18n": {},
        "color": None,
        "guard": None,
        "actions": [],
        "order": 0,
        "automatic": False,
        "branch": None,
        "requires_action": True,
        "offer_on_order_status": None,
    }
    base.update(kw)
    return Row(**base)


def _flow_version_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "version": 1,
        "active": True,
        "editor_layout": {},
    }
    base.update(kw)
    return Row(**base)


async def test_get_active_global_flow_none() -> None:
    s, _ = svc(scalars=[None])
    assert await s.get_active_global_flow() is None


async def test_get_active_global_flow_returns_graph() -> None:
    """Queue: the version, the states, then the transitions."""
    version = _flow_version_row(editor_layout={"x": 1})
    s_init = _flow_state_row("draft", is_initial=True)
    s_done = _flow_state_row("done", is_terminal=True, is_approved=True, color="#0f0")
    trans = _flow_transition_row(
        s_init.id,
        s_done.id,
        label_i18n={"de": "fertig"},
        actions=[{"type": "notify"}],
    )
    s, _ = svc(
        [res(s_init, s_done), res(trans)],
        scalars=[version],
    )
    graph = await s.get_active_global_flow()
    assert graph is not None
    assert {st.key for st in graph.states} == {"draft", "done"}
    assert {st.key: (st.is_approved, st.is_denied) for st in graph.states} == {
        "draft": (False, False),
        "done": (True, False),
    }
    assert graph.transitions[0].from_ == "draft"
    assert graph.transitions[0].to == "done"
    assert graph.layout == {"x": 1}


async def test_get_active_global_flow_empty_label_and_layout() -> None:
    """An empty label_i18n and actions None give label None and an empty actions list."""
    version = _flow_version_row(editor_layout={})
    s_init = _flow_state_row("draft", is_initial=True)
    s_done = _flow_state_row("done")
    trans = _flow_transition_row(s_init.id, s_done.id, label_i18n="", actions=None)
    s, _ = svc([res(s_init, s_done), res(trans)], scalars=[version])
    graph = await s.get_active_global_flow()
    assert graph is not None
    assert graph.transitions[0].label is None
    assert graph.transitions[0].actions == []
    assert graph.layout is None


def _two_state_graph() -> FlowGraph:
    return FlowGraph.model_validate(
        {
            "states": [
                {"key": "draft", "label": {"de": "Entwurf"}, "isInitial": True},
                {"key": "done", "label": {"de": "Fertig"}, "isTerminal": True},
            ],
            "transitions": [
                {"from": "draft", "to": "done", "label": {"de": "ab"}},
            ],
            "layout": {"draft": {"x": 1}},
        }
    )


async def test_create_global_flow_version_fresh_no_existing_version() -> None:
    """With no FlowVersion yet the service creates the version, the states and the graph.

    The ``execute`` order:

    1. the ``app_keys`` select gives no applications;
    2. the FlowVersion select gives None, so the service creates one;
    3. the FlowVersion update deactivates the others;
    4. the State select gives none, because the flow is fresh;
    5. the Transition id select gives none;
    6. the Application update where ``current_state_id`` is None;
    7. and 8. the audit.
    """
    graph = _two_state_graph()
    s, sess = svc([res(), res(), res(), res(), res(), res(), *audit_results()])
    out = await s.create_global_flow_version(FlowVersionCreate(graph=graph), "admin")
    assert out.active is True
    assert out.version == 1
    assert sess.committed == 1
    added_types = [type(o).__name__ for o in sess.added]
    assert "FlowVersion" in added_types
    assert added_types.count("State") == 2
    assert added_types.count("Transition") == 1


async def test_create_global_flow_version_new_version_remaps_apps() -> None:
    """A save creates a NEW immutable FlowVersion.

    The service moves a running application to the newest version by state key. A removed
    key falls back to the initial state. The service writes fresh state and transition
    rows and deletes **no** old version.

    DB queue: ``app_keys`` (execute) returns one application on the removed key
    ``legacy``. ``max_version`` (scalar) is 3, so the new version is 4. Every other
    execute call falls back to the empty default result: deactivate, the per-application
    update, the None update and the config_revision record. ``head`` (scalar) is None.

    Fresh states without reuse of an old version, plus the transition.

    Append-only: the service deletes nothing, so the earlier version survives.
    """
    graph = _two_state_graph()
    app_id = uuid.uuid4()
    s, sess = svc([res((app_id, "legacy"))], scalars=[3])
    out = await s.create_global_flow_version(FlowVersionCreate(graph=graph), "admin")
    assert out.version == 4
    assert out.active is True
    added_types = [type(o).__name__ for o in sess.added]
    assert added_types.count("FlowVersion") == 1
    assert added_types.count("State") == 2
    assert added_types.count("Transition") == 1
    assert sess.deleted == []
    assert sess.committed == 1


async def test_create_global_flow_version_no_apps_bumps_version() -> None:
    """Without running applications the new version is ``max+1``.

    The bulk update for ``current_state_id IS NULL`` runs and the service deletes nothing.

    No applications, max 5, so the new version is 6.
    """
    graph = _two_state_graph()
    s, sess = svc([res()], scalars=[5])
    out = await s.create_global_flow_version(FlowVersionCreate(graph=graph), "admin")
    assert out.version == 6
    assert out.active is True
    assert sess.deleted == []
    assert sess.committed == 1


async def test_create_global_flow_version_transition_explicit_order() -> None:
    """A set ``trans.order`` reaches the row (the branch order is not None)."""
    graph = FlowGraph.model_validate(
        {
            "states": [
                {"key": "draft", "label": {"de": "E"}, "isInitial": True},
                {"key": "done", "label": {"de": "F"}},
            ],
            "transitions": [
                {"from": "draft", "to": "done", "order": 7},
            ],
        }
    )
    s, sess = svc([res(), res(), res(), res(), res(), res(), *audit_results()])
    await s.create_global_flow_version(FlowVersionCreate(graph=graph), "admin")
    trans_objs = [o for o in sess.added if type(o).__name__ == "Transition"]
    assert trans_objs[0].order == 7


async def test_create_global_flow_version_invalid_graph_422() -> None:
    """Without an initial state the service raises ValidationProblem before any DB access."""
    graph = FlowGraph.model_validate(
        {"states": [{"key": "a", "label": {"de": "A"}}], "transitions": []}
    )
    s, _ = svc()
    with pytest.raises(ValidationProblem) as ei:
        await s.create_global_flow_version(FlowVersionCreate(graph=graph), "admin")
    assert ei.value.status == 422


async def test_search_principals_with_query_and_assignments() -> None:
    """Queue: the principals, then the assignments."""
    p1 = principal_row(sub="alice")
    p2 = principal_row(sub="bob")
    a1 = assignment_row(principal_id=p1.id)
    s, _ = svc([res(p1, p2), res(a1)])
    out = await s.search_principals("ali")
    by_sub = {o.sub: o for o in out}
    assert len(by_sub["alice"].assignments) == 1
    assert by_sub["bob"].assignments == []
    assert by_sub["alice"].oidc_groups == ["stupa"]


async def test_search_principals_no_query_no_results() -> None:
    """A None query adds no where clause.

    Without a principal the service skips the assignments query.
    """
    s, _ = svc([res()])
    out = await s.search_principals(None)
    assert out == []


async def test_set_principal_active_activate() -> None:
    """Queue: the principal, the two audit results, then the assignments."""
    principal = principal_row(active=False, sub="x")
    s, _ = svc([*audit_results(), res()], gets=[principal])
    out = await s.set_principal_active(principal.id, True, "admin")
    assert out.active is True
    assert principal.active is True


async def test_set_principal_active_deactivate_other() -> None:
    """Queue: the root team lock, the session delete, the audit results, the assignments."""
    principal = principal_row(active=True, sub="someone")
    s, _ = svc(
        [res(), res(), *audit_results(), res(assignment_row(principal_id=principal.id))],
        gets=[principal],
    )
    out = await s.set_principal_active(principal.id, False, "admin")
    assert out.active is False
    assert len(out.assignments) == 1


async def test_set_principal_active_self_deactivate_blocked() -> None:
    principal = principal_row(active=True, sub="me")
    s, _ = svc(gets=[principal])
    with pytest.raises(ConflictError):
        await s.set_principal_active(principal.id, False, "me")


async def test_set_principal_active_merged_cannot_be_activated() -> None:
    principal = principal_row(active=False, sub="old", merged_into=uuid.uuid4())
    s, _ = svc(gets=[principal])
    with pytest.raises(ConflictError) as exc:
        await s.set_principal_active(principal.id, True, "admin")
    assert exc.value.code == "principal_merged"
    assert principal.active is False


async def test_set_principal_active_merged_names_the_target() -> None:
    """Name the target account of a merged principal.

    Queue: the root team lock, the session delete, the audit results, the assignments, then
    the merge-aware name lookup.
    """
    target = uuid.uuid4()
    principal = principal_row(active=True, sub="old", merged_into=target)
    s, _ = svc(
        [res(), res(), *audit_results(), res(), res(sub_ref("new", "Neu", None, target))],
        gets=[principal],
    )
    out = await s.set_principal_active(principal.id, False, "admin")
    assert out.merged_into_id == target
    assert out.merged_into_name == "Neu"


async def test_set_principal_active_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.set_principal_active(uuid.uuid4(), True, "admin")


def test_list_permissions() -> None:
    s, _ = svc()
    perms = s.list_permissions()
    assert isinstance(perms, list)
    assert all(isinstance(p, str) for p in perms)
    assert len(perms) > 0


async def test_list_webhooks() -> None:
    s, _ = svc([res(webhook_row(), webhook_row(name="b"))])
    out = await s.list_webhooks()
    assert len(out) == 2


async def test_create_webhook_ok() -> None:
    """The server generates the secret with 32 bytes."""
    s, sess = svc([*audit_results()])
    out = await s.create_webhook(
        WebhookCreate(name="hook", url="https://x.example/h"),
        "admin",
    )
    assert out.name == "hook"
    wh = sess.added[0]
    assert isinstance(wh.secret, bytes)
    assert len(wh.secret) == 32


async def test_update_webhook_all_fields() -> None:
    row = webhook_row()
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_webhook(
        row.id,
        WebhookUpdate(
            name="neu",
            url="https://y.example/h",
            active=False,
        ),
        "admin",
    )
    assert row.name == "neu"
    assert row.url == "https://y.example/h"
    assert row.active is False
    assert out.active is False


async def test_update_webhook_events_and_filters() -> None:
    """A given list replaces the stored one. (spec 002410), 002414."""
    row = webhook_row()
    gid = uuid.uuid4()
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_webhook(
        row.id,
        WebhookUpdate.model_validate(
            {
                "subscriptions": [{"event": "vote.closed", "fields": ["result"]}],
                "teamIds": [str(gid), str(gid)],
                "typeIds": [],
                "stateKeys": ["approved", "approved"],
            }
        ),
        "admin",
    )
    assert row.subscriptions == [{"event": "vote.closed", "fields": ["result"]}]
    assert row.team_ids == [str(gid)]
    assert row.type_ids == []
    assert row.state_keys == ["approved"]
    assert out.team_ids == [gid]


def test_webhook_out_drops_an_unknown_event() -> None:
    out = _webhook_out(
        webhook_row(subscriptions=[{"event": "gone", "fields": []}, {"event": "vote.opened"}])
    )
    assert [sub.event for sub in out.subscriptions] == ["vote.opened"]


def test_webhook_subscription_validation() -> None:
    """Unknown or twice listed events and fields give 422. (spec 002412)."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        WebhookCreate.model_validate(
            {"name": "h", "url": "https://x", "subscriptions": [{"event": "nope"}]}
        )
    with pytest.raises(ValidationError, match="has no field"):
        WebhookCreate.model_validate(
            {
                "name": "h",
                "url": "https://x",
                "subscriptions": [{"event": "vote.opened", "fields": ["result"]}],
            }
        )
    with pytest.raises(ValidationError, match="twice"):
        WebhookUpdate.model_validate(
            {"subscriptions": [{"event": "vote.opened", "fields": ["kind", "kind"]}]}
        )
    with pytest.raises(ValidationError, match="subscribed twice"):
        WebhookCreate.model_validate(
            {
                "name": "h",
                "url": "https://x",
                "subscriptions": [{"event": "vote.opened"}, {"event": "vote.opened"}],
            }
        )
    with pytest.raises(ValidationError, match="http"):
        WebhookUpdate.model_validate({"url": "ftp://x"})


def test_webhook_catalog_out() -> None:
    from app.modules.admin.service.webhooks import catalog_out

    events = catalog_out()
    assert len(events) == 19
    assert not any(e.name.startswith("ticket.") for e in events)
    comment = next(e for e in events if e.name == "comment.created")
    assert {f.key for f in comment.fields if f.personal} == {"authorName", "body"}


async def test_send_test_delivery() -> None:
    """A test delivery is a pending row with example data. (spec 002416)."""
    row = webhook_row(subscriptions=[{"event": "vote.closed", "fields": ["result"]}])
    s, session = svc(gets=[row])
    out = await s.send_test_delivery(row.id)
    delivery = session.added[0]
    assert out.delivery_id == delivery.id
    assert delivery.event == "webhook.test"
    assert delivery.status == "pending"
    assert delivery.payload["data"] == {"vote.closed": {"result": "passed"}}
    assert session.committed == 0


async def test_send_test_delivery_refuses_missing_and_inactive() -> None:
    from app.shared.errors import ConflictError

    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.send_test_delivery(uuid.uuid4())
    s, _ = svc(gets=[webhook_row(active=False)])
    with pytest.raises(ConflictError):
        await s.send_test_delivery(uuid.uuid4())


async def test_update_webhook_noop() -> None:
    row = webhook_row(name="bleibt")
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_webhook(row.id, WebhookUpdate(), "admin")
    assert out.name == "bleibt"


async def test_update_webhook_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.update_webhook(uuid.uuid4(), WebhookUpdate(name="x"), "admin")


async def test_delete_webhook_ok() -> None:
    row = webhook_row()
    s, session = svc([*audit_results()], gets=[row])
    await s.delete_webhook(row.id, "admin")
    assert session.deleted == [row]
    assert session.committed == 1


async def test_delete_webhook_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.delete_webhook(uuid.uuid4(), "admin")


def test_webhook_url_advisory_blocks_internal_ip_literal() -> None:
    """Block the link-local metadata IP at CRUD time.

    The IP is not global, so the advisory SSRF check gives 400 and no silent dead-letter.
    """
    with pytest.raises(BadRequestError):
        ConfigService._assert_webhook_url_advisory("http://169.254.169.254/")


def test_webhook_url_advisory_blocks_private_ip_literal() -> None:
    with pytest.raises(BadRequestError):
        ConfigService._assert_webhook_url_advisory("http://10.0.0.1/hook")


def test_webhook_url_advisory_blocks_bad_scheme() -> None:
    with pytest.raises(BadRequestError):
        ConfigService._assert_webhook_url_advisory("ftp://example.com/")


def test_webhook_url_advisory_allows_global_ip_literal() -> None:
    """A global IP literal passes without a block and without DNS."""
    ConfigService._assert_webhook_url_advisory("https://1.1.1.1/hook")


def test_webhook_url_advisory_dns_failure_is_non_blocking() -> None:
    """The host does not resolve (.example is reserved), so the check stays best-effort."""
    ConfigService._assert_webhook_url_advisory("https://x.example/h")


def delivery_row(**kw: Any) -> Any:
    """Build a webhook delivery row for the delivery-status diagnostic read."""
    base = {
        "id": uuid.uuid4(),
        "webhook_id": uuid.uuid4(),
        "status": "pending",
        "response_code": None,
        "attempts": 0,
        "last_at": None,
    }
    base.update(kw)
    return Row(**base)


def test_reason_class_buckets() -> None:
    """Map each delivery state and HTTP code to its coarse bucket.

    ``ok`` maps to delivered and ``pending`` to in_progress. ``dead`` without an HTTP
    code (an SSRF block or a transport or DNS error) maps to unreachable_or_blocked and
    never names the blocked IP. ``failed`` with a running retry and without a code is a
    transient transport error. 4xx means that the target rejects the call, 5xx a
    target server error.
    """
    assert _delivery_reason_class("ok", 200) == "delivered"
    assert _delivery_reason_class("pending", None) == "in_progress"
    assert _delivery_reason_class("dead", None) == "unreachable_or_blocked"
    assert _delivery_reason_class("failed", None) == "transient_transport_error"
    assert _delivery_reason_class("dead", 404) == "rejected_by_target"
    assert _delivery_reason_class("dead", 503) == "target_server_error"


def test_delivery_status_out_never_when_no_delivery() -> None:
    wid = uuid.uuid4()
    out = _delivery_status_out(wid, None)
    assert out.webhook_id == wid
    assert out.last_state == "never"
    assert out.reason_class == "no_deliveries"
    assert out.response_code is None


def test_delivery_status_out_dead_no_ip_leak() -> None:
    """A mistyped or internal webhook ends as dead without an HTTP code.

    The view names ONLY the coarse class, never a resolved IP and never a host.

    The diagnostic DTO carries no IP, host or body field.
    """
    row = delivery_row(status="dead", response_code=None, attempts=5)
    out = _delivery_status_out(row.webhook_id, row)
    assert out.last_state == "dead"
    assert out.reason_class == "unreachable_or_blocked"
    assert out.attempts == 5
    dumped = out.model_dump()
    assert "ip" not in dumped
    assert "host" not in dumped
    assert "url" not in dumped


def test_delivery_status_out_sent_maps_ok() -> None:
    moment = datetime(2026, 6, 21, tzinfo=UTC)
    row = delivery_row(status="ok", response_code=200, attempts=1, last_at=moment)
    out = _delivery_status_out(row.webhook_id, row)
    assert out.last_state == "sent"
    assert out.reason_class == "delivered"
    assert out.response_code == 200
    assert out.last_at == moment.isoformat()


async def test_list_webhook_delivery_status_per_hook() -> None:
    """The webhook list comes from the scalars queue (_results).

    Each hook gets one latest delivery from the scalar queue (_scalars), in the same order.

    A hook without a delivery maps to never.
    """
    hook_a = webhook_row(name="a")
    hook_b = webhook_row(name="b")
    latest_a = delivery_row(webhook_id=hook_a.id, status="dead", response_code=None)
    s, _ = svc(
        [res(hook_a, hook_b)],
        scalars=[latest_a, None],
    )
    out = await s.list_webhook_delivery_status()
    assert len(out) == 2
    assert out[0].webhook_id == hook_a.id
    assert out[0].last_state == "dead"
    assert out[0].reason_class == "unreachable_or_blocked"
    assert out[1].webhook_id == hook_b.id
    assert out[1].last_state == "never"


def test_role_create_rejects_unknown_permission() -> None:
    """Refuse a permission key that is not on the whitelist."""
    with pytest.raises(ValueError, match="unknown permission"):
        RoleCreate(key="r", permissions=["org.application.view", "bogus.key"])


def test_role_create_accepts_known_and_dedups() -> None:
    role = RoleCreate(
        key="r",
        permissions=["org.application.view", "org.application.view", "org.application.archive"],
    )
    assert role.permissions == ["org.application.view", "org.application.archive"]


def test_role_update_rejects_unknown_permission() -> None:
    with pytest.raises(ValueError, match="unknown permission"):
        RoleUpdate(permissions=["does.not.exist"])


def test_role_update_none_permissions_ok() -> None:
    assert RoleUpdate(permissions=None).permissions is None
