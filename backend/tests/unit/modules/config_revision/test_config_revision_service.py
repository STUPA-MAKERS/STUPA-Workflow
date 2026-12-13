"""Unit coverage for the config_revision module, without a DB.

The tests drive `_flatten`, `_lock_key`, `ConfigRevisionService` (record, head, get,
list_for and diff), `RevertService` (every error branch) and `reapply_snapshot` (the
else branch). They use the queue fake of `tests._support.auth_fakes`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest

from app.modules.audit.actions import AuditAction
from app.modules.audit.models import AuditEntry
from app.modules.config_revision.models import ConfigRevision
from app.modules.config_revision.reapply import reapply_snapshot
from app.modules.config_revision.revert import RevertService
from app.modules.config_revision.schemas import ConfigRevisionOut
from app.modules.config_revision.service import (
    ENTITY_FLOW,
    GLOBAL_ID,
    ConfigRevisionService,
    _flatten,
    _lock_key,
)
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem
from tests._support.auth_fakes import fake_session, result


def _rev(**kw: object) -> ConfigRevision:
    row = ConfigRevision(**kw)
    if getattr(row, "id", None) is None:
        row.id = uuid.uuid4()
    return row


def test_flatten_form_keys_by_field() -> None:
    flat = _flatten(
        "form",
        {"fields": [{"key": "a", "type": "text"}, {"no_key": 1}], "description": {"de": "x"}},
    )
    assert flat == {"field:a": {"key": "a", "type": "text"}, "meta:description": {"de": "x"}}


def test_flatten_flow_keys_states_and_transitions() -> None:
    flat = _flatten(
        "flow",
        {
            "states": [{"key": "s1"}, {"nokey": 1}],
            "transitions": [
                {"from": "s1", "to": "s2"},
                {"from": "s2", "to": "s3", "branch": "pass"},
            ],
            "layout": {"x": 1},
        },
    )
    assert "state:s1" in flat
    assert "transition:s1->s2" in flat
    assert "transition:s2->s3:pass" in flat
    assert flat["meta:layout"] == {"x": 1}


def test_flatten_site_config_is_identity() -> None:
    assert _flatten("site_config", {"appName": "X"}) == {"appName": "X"}


def test_flatten_unknown_entity_is_identity() -> None:
    assert _flatten("other", {"k": 1}) == {"k": 1}


def test_lock_key_stable_distinct_and_in_bigint_range() -> None:
    """Give a lock key that is deterministic, distinct and fits into a Postgres bigint."""
    k = _lock_key("flow", "global")
    assert k == _lock_key("flow", "global")
    assert _lock_key("form", "x") != _lock_key("form", "y")
    assert -(2**63) <= k < 2**63


async def test_record_first_revision_no_prev() -> None:
    """Record the first revision without prev: the lock, head None and two audits."""
    db = fake_session(result(), result(), result(), result())
    rev = await ConfigRevisionService(db).record(
        entity_type=ENTITY_FLOW,
        entity_id=GLOBAL_ID,
        snapshot={"a": 1},
        actor="admin",
        action=AuditAction.CONFIG_ACTIVATION,
    )
    assert rev.version == 1
    assert rev.prev_revision_id is None
    assert rev.snapshot == {"a": 1}
    assert any(type(o).__name__ == "ConfigRevision" for o in db.added)
    assert any(type(o).__name__ == "AuditEntry" for o in db.added)


async def test_record_chains_from_head() -> None:
    """Chain a revision from the head: the lock, the head as prev and two audits."""
    prev = _rev(entity_type=ENTITY_FLOW, entity_id=GLOBAL_ID, version=2, snapshot={})
    db = fake_session(result(), result(prev), result(), result())
    rev = await ConfigRevisionService(db).record(
        entity_type=ENTITY_FLOW,
        entity_id=GLOBAL_ID,
        snapshot={"b": 2},
        actor="admin",
        extra_data={"global": True},
    )
    assert rev.version == 3
    assert rev.prev_revision_id == prev.id


async def test_head_get_list_for() -> None:
    rev = _rev(entity_type="form", entity_id="t1", version=1)
    assert await ConfigRevisionService(fake_session(result(rev))).head("form", "t1") is rev
    assert await ConfigRevisionService(fake_session(gets=[rev])).get(rev.id) is rev
    assert await ConfigRevisionService(fake_session()).get("not-a-uuid") is None
    assert await ConfigRevisionService(fake_session(result(rev))).list_for("form", "t1") == [rev]


async def test_diff_against_previous_snapshot() -> None:
    prev = _rev(
        entity_type="form",
        entity_id="t1",
        version=1,
        snapshot={"fields": [{"key": "a", "type": "text"}]},
    )
    cur = _rev(
        entity_type="form",
        entity_id="t1",
        version=2,
        snapshot={"fields": [{"key": "a", "type": "number"}]},
    )
    cur.prev_revision_id = prev.id
    d = await ConfigRevisionService(fake_session(gets=[prev])).diff(cur)
    assert "field:a" in d["changed"]


async def test_diff_first_revision_is_all_added() -> None:
    cur = _rev(entity_type="site_config", entity_id=GLOBAL_ID, version=1, snapshot={"appName": "X"})
    d = await ConfigRevisionService(fake_session()).diff(cur)
    assert d["added"] == {"appName": "X"}
    assert d["removed"] == {} and d["changed"] == {}


async def test_revert_unknown_entry_404() -> None:
    """Answer 404 for an unknown entry.

    This and the following tests cover the error branches of RevertService. An
    integration test covers the success path.
    """
    with pytest.raises(NotFoundError):
        await RevertService(fake_session(result())).revert(1, "admin")


async def test_revert_without_revision_id_conflict() -> None:
    entry = AuditEntry(id=1, action="login", data={})
    with pytest.raises(ConflictError) as ei:
        await RevertService(fake_session(result(entry))).revert(1, "admin")
    assert ei.value.code == "not_revertable"


async def test_revert_missing_recorded_revision_404() -> None:
    """Answer 404 when the recorded revision is missing.

    The entry select returns the entry, and the get for the recorded revision returns
    None.
    """
    rid = uuid.uuid4()
    entry = AuditEntry(id=1, action="config_change", data={"revisionId": str(rid)})
    with pytest.raises(NotFoundError):
        await RevertService(fake_session(result(entry), gets=[None])).revert(1, "admin")


async def test_revert_first_state_nothing_to_revert() -> None:
    rid = uuid.uuid4()
    entry = AuditEntry(id=1, action="config_change", data={"revisionId": str(rid)})
    recorded = _rev(entity_type=ENTITY_FLOW, entity_id=GLOBAL_ID, version=1)
    recorded.id = rid
    recorded.prev_revision_id = None
    with pytest.raises(ConflictError) as ei:
        await RevertService(fake_session(result(entry), gets=[recorded])).revert(1, "admin")
    assert ei.value.code == "nothing_to_revert"


async def test_revert_status_missing_state_ids_not_revertable() -> None:
    """Return not_revertable for a status_change without from and to in data."""
    entry = AuditEntry(id=1, action="status_change", target_id="app-1", data={"toStateId": "b"})
    with pytest.raises(ConflictError) as ei:
        await RevertService(fake_session(result(entry))).revert(1, "admin")
    assert ei.value.code == "not_revertable"


async def test_revert_non_revertable_budget_action() -> None:
    """Refuse a deletion such as budget_expense_delete, which is not revertable by design."""
    entry = AuditEntry(id=1, action="budget_expense_delete", target_id="x", data={})
    with pytest.raises(ConflictError) as ei:
        await RevertService(fake_session(result(entry))).revert(1, "admin")
    assert ei.value.code == "not_revertable"


async def test_revert_stale_when_newer_head_exists() -> None:
    """Report stale when a newer head exists.

    The queue holds the entry select, a head scalar that differs from the recorded
    revision, then the recorded revision and its prev.
    """
    rid, pid = uuid.uuid4(), uuid.uuid4()
    entry = AuditEntry(id=1, action="config_change", data={"revisionId": str(rid)})
    recorded = _rev(entity_type=ENTITY_FLOW, entity_id=GLOBAL_ID, version=2)
    recorded.id = rid
    recorded.prev_revision_id = pid
    prev = _rev(entity_type=ENTITY_FLOW, entity_id=GLOBAL_ID, version=1)
    prev.id = pid
    head = _rev(entity_type=ENTITY_FLOW, entity_id=GLOBAL_ID, version=3)
    db = fake_session(result(entry), result(head), gets=[recorded, prev])
    with pytest.raises(ConflictError) as ei:
        await RevertService(db).revert(1, "admin")
    assert ei.value.code == "stale_revert"


async def test_reapply_unsupported_entity_type() -> None:
    with pytest.raises(ValidationProblem):
        await reapply_snapshot(
            fake_session(),
            entity_type="bogus",
            entity_id="x",
            snapshot={},
            actor="admin",
            action=AuditAction.CONFIG_CHANGE,
        )


async def test_reapply_flow_drops_the_removed_replaced_target_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A flow snapshot from before spec 001722 was removed still restores."""
    from app.modules.admin.service import ConfigService

    seen: list[object] = []

    async def _create(_self: object, payload: object, *_args: object, **_kw: object) -> None:
        seen.append(payload)

    monkeypatch.setattr(ConfigService, "create_global_flow_version", _create)
    snapshot = {
        "states": [
            {"key": "draft", "label": {"de": "Entwurf"}, "isInitial": True},
            {
                "key": "done",
                "label": {"de": "Erledigt"},
                "isTerminal": True,
                "isReplacedTarget": False,
            },
        ],
        "transitions": [{"from": "draft", "to": "done"}],
    }
    await reapply_snapshot(
        fake_session(),
        entity_type=ENTITY_FLOW,
        entity_id=GLOBAL_ID,
        snapshot=snapshot,
        actor="admin",
        action=AuditAction.CONFIG_CHANGE,
    )
    assert [s.key for s in seen[0].graph.states] == ["draft", "done"]  # type: ignore[attr-defined]


def test_config_revision_out_from_row() -> None:
    row = _rev(entity_type="form", entity_id="t1", version=2, created_by="sub")
    row.at = datetime(2026, 6, 10, tzinfo=UTC)
    out = ConfigRevisionOut.from_row(row, created_by_name="Alice", is_current=True)
    assert out.version == 2
    assert out.created_by_name == "Alice"
    assert out.is_current is True
    assert out.entity_type == "form"
