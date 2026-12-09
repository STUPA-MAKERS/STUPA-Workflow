"""Full coverage of ``ConfigService`` without a DB (app/modules/admin/service/).

These tests drive every CRUD path plus all mappers and the guard, conflict and
not-found branches. The paths cover gremium, application type, global flow, roles,
assignments, principals, group mappings and webhooks.

A custom ``AsyncSession`` fake replaces Docker, Redis and Postgres. ``execute`` and
``scalars`` pull from one ordered queue. ``scalar`` and ``get`` pull from their own
queues. ``flush`` assigns ids and stands in for the DB ``gen_random_uuid()``. Every
audit write consumes two ``execute`` calls: the advisory lock and the ``prev_hash``
select. The tests size the queue for that.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

import pytest

from app.modules.admin.schemas import (
    ApplicationTypeCreate,
    ApplicationTypeUpdate,
    FlowVersionCreate,
    GremiumCreate,
    GremiumMailRecipients,
    GremiumUpdate,
    GroupMappingCreate,
    GroupMappingUpdate,
    RoleCreate,
    RoleUpdate,
    WebhookCreate,
    WebhookUpdate,
)
from app.modules.admin.service import ConfigService
from app.modules.admin.service.application_types import _type_out
from app.modules.admin.service.gremien import _gremium_out
from app.modules.admin.service.rbac import (
    _assignment_out,
    _mapping_out,
    _principal_out,
)
from app.modules.admin.service.service_base import _iso
from app.modules.admin.service.webhooks import (
    _delivery_reason_class,
    _delivery_status_out,
    _webhook_out,
)
from app.modules.auth.principal import Principal
from app.modules.todos.models import TodoBoard
from app.shared.config_schemas import ComparisonOffers, FlowGraph
from app.shared.errors import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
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

    def scalars(self) -> FakeResult:
        return self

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
        return self._scalars.pop(0) if self._scalars else None

    async def get(self, _model: Any, _ident: Any) -> Any:
        return self._gets.pop(0) if self._gets else None

    def add(self, obj: Any) -> None:
        self.added.append(obj)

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


def gremium_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "name": "Gremium",
        "slug": "g",
        "cd_variant_id": None,
        "default_lang": "de",
        "allow_vote_delegation": False,
        "delegation_lead_minutes": 0,
        "delegation_allow_external": False,
        "delegation_max_per_delegate": 2,
        "delegation_in_elections": False,
        "quorum_percent": None,
        "quorum_min_present": None,
        "repeat_quorum_percent": None,
        "guests_may_vote": False,
        "term_start_month": 10,
        "protocols_public": False,
        "protocol_signatures": [],
        "chair_role_id": None,
        "protocol_recipients": [],
    }
    base.update(kw)
    return Row(**base)


def type_row(**kw: Any) -> Any:
    base = {
        "id": uuid.uuid4(),
        "gremium_id": None,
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
        "gremium_ids": [],
        "type_ids": [],
        "state_keys": [],
    }
    base.update(kw)
    return Row(**base)


def test_iso_none_and_value() -> None:
    assert _iso(None) is None
    assert _iso(datetime(2026, 1, 2, tzinfo=UTC)) == "2026-01-02T00:00:00+00:00"


def test_mappers_roundtrip() -> None:
    g = _gremium_out(gremium_row(quorum_percent=50))
    assert g.quorum_percent == 50

    t = _type_out(type_row(comparison_offers={"required": True}))
    assert t.comparison_offers == {"required": True}

    a = _assignment_out(assignment_row(granted_by="bootstrap"))
    assert a.granted_by == "bootstrap"

    w = _webhook_out(webhook_row())
    assert w.active is True

    m = _mapping_out(mapping_row())
    assert m.oidc_group == "grp"


def test_principal_out_active_none_defaults_true() -> None:
    """An active value of None means the default True. An explicit False stays False."""
    out = _principal_out(principal_row(active=None), [])
    assert out.active is True
    out2 = _principal_out(principal_row(active=False), [])
    assert out2.active is False


async def test_list_gremien() -> None:
    s, _ = svc([res(gremium_row(name="A"), gremium_row(name="B"))])
    out = await s.list_gremien()
    assert len(out) == 2


async def test_list_gremien_admin_counts() -> None:
    """Count only the memberships of active principals.

    Queue: the gremien, then the member counts, then the role counts. B has no member.
    """
    a = gremium_row(name="A")
    b = gremium_row(name="B")
    s, session = svc([res(a, b), res((a.id, 3)), res((a.id, 4), (b.id, 3))])
    out = await s.list_gremien_admin()
    assert [(g.name, g.member_count, g.role_count) for g in out] == [
        ("A", 3, 4),
        ("B", 0, 3),
    ]
    member_sql = str(session.statements[1])
    assert "principal.active" in member_sql
    assert out[0].model_dump(by_alias=True)["memberCount"] == 3


async def test_create_gremium_ok() -> None:
    """Create a gremium with a free slug, its inherent team and the board of the team.

    Queue: ``_gremium_by_slug`` finds no row, ``ensure_forced_roles`` finds no role, the
    insert of the team, then the two audit results. The scalars:
    no ``term_start_month`` setting, the id of the team, and no board of the team yet
    (spec 003061, 003067).
    """
    team_id = uuid.uuid4()
    s, sess = svc([res(), res(), res(), *audit_results()], scalars=[None, team_id, None])
    out = await s.create_gremium(GremiumCreate(name="Neu", slug="neu", quorumPercent=10), "admin")
    assert out.name == "Neu"
    assert sess.committed == 1
    assert any("INSERT INTO team" in str(stmt) for stmt in sess.statements)
    boards = [o for o in sess.added if isinstance(o, TodoBoard)]
    assert [(b.kind, b.team_id, b.name) for b in boards] == [("team", team_id, "Neu")]


async def test_create_gremium_slug_conflict() -> None:
    s, _ = svc([res(gremium_row(slug="dup"))])
    with pytest.raises(ConflictError):
        await s.create_gremium(GremiumCreate(name="X", slug="dup"), "admin")


async def test_update_gremium_all_fields() -> None:
    """Queue: the row from get, a free slug from _gremium_by_slug, then two audit results."""
    row = gremium_row(slug="old")
    s, _ = svc([res(), *audit_results()], gets=[row])
    out = await s.update_gremium(
        row.id,
        GremiumUpdate(
            name="Neu",
            slug="neu",
            defaultLang="en",
            allowVoteDelegation=True,
            delegationLeadMinutes=5,
            delegationAllowExternal=True,
            quorumPercent=33,
        ),
        "admin",
    )
    assert out.name == "Neu"
    assert row.slug == "neu"
    assert row.quorum_percent == 33


async def test_update_gremium_quorum_set_to_null() -> None:
    """An explicit quorumPercent of None lands in model_fields_set, so the service sets None."""
    row = gremium_row(quorum_percent=50)
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_gremium(
        row.id, GremiumUpdate.model_validate({"quorumPercent": None}), "admin"
    )
    assert out.quorum_percent is None


async def test_update_gremium_takes_the_ballot_from_guests() -> None:
    """A quorum or the switch off sets the open meetings to "nur zuschauen".

    (spec 000904), (spec 000905). The meetings change only
    when the Gremium let guests vote before.
    """
    row = gremium_row(guests_may_vote=True)
    s, session = svc([res(), *audit_results()], gets=[row])
    out = await s.update_gremium(row.id, GremiumUpdate(guestsMayVote=False), "admin")
    assert out.guests_may_vote is False
    assert any("UPDATE meeting" in str(stmt) for stmt in session.statements)
    row = gremium_row(guests_may_vote=True)
    s, session = svc([res(), *audit_results()], gets=[row])
    await s.update_gremium(row.id, GremiumUpdate(quorumPercent=40, repeatQuorumPercent=25), "admin")
    assert row.repeat_quorum_percent == 25
    assert any("UPDATE meeting" in str(stmt) for stmt in session.statements)
    row = gremium_row(guests_may_vote=True)
    s, session = svc([*audit_results()], gets=[row])
    await s.update_gremium(row.id, GremiumUpdate(name="Bleibt offen"), "admin")
    assert not any("UPDATE meeting" in str(stmt) for stmt in session.statements)


async def test_update_gremium_sets_the_delegation_limit_and_the_election_switch() -> None:
    """(spec 000909), (spec 000910)."""
    row = gremium_row()
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_gremium(
        row.id, GremiumUpdate(delegationMaxPerDelegate=3, delegationInElections=True), "admin"
    )
    assert (out.delegation_max_per_delegate, out.delegation_in_elections) == (3, True)
    assert (row.delegation_max_per_delegate, row.delegation_in_elections) == (3, True)
    with pytest.raises(ValueError, match="delegationMaxPerDelegate"):
        GremiumUpdate(delegationMaxPerDelegate=0)
    with pytest.raises(ValueError, match="delegationMaxPerDelegate"):
        GremiumUpdate(delegationMaxPerDelegate=21)


async def test_update_gremium_noop_keeps_values() -> None:
    row = gremium_row(name="Bleibt", slug="same")
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_gremium(row.id, GremiumUpdate(), "admin")
    assert out.name == "Bleibt"


async def test_update_gremium_same_slug_no_conflict_check() -> None:
    """The slug equals row.slug, so the service runs NO _gremium_by_slug query."""
    row = gremium_row(slug="keep")
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_gremium(row.id, GremiumUpdate(slug="keep"), "admin")
    assert out.slug == "keep"


async def test_update_gremium_slug_conflict() -> None:
    row = gremium_row(slug="old")
    s, _ = svc([res(gremium_row(slug="taken"))], gets=[row])
    with pytest.raises(ConflictError):
        await s.update_gremium(row.id, GremiumUpdate(slug="taken"), "admin")


async def test_update_gremium_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.update_gremium(uuid.uuid4(), GremiumUpdate(name="x"), "admin")


_ADMIN = Principal(sub="admin", roles=["admin"])


def todo_locks(*comment_ids: Any) -> list[FakeResult]:
    """The board lock, the card lock and the comment ids of a Gremium delete."""
    return [res(), res(), res(*comment_ids)]


async def test_delete_gremium_ok() -> None:
    """Lock the to-do board, then its cards, before the meetings.

    That is the order of every to-do write. Queue: the locked Gremium, the to-do locks,
    no meeting (the locking select), no vote, the audit.
    """
    row = gremium_row()
    s, sess = svc([*todo_locks(), res(), res(), *audit_results()], scalars=[row])
    await s.delete_gremium(row.id, _ADMIN)
    assert row in sess.deleted
    assert sess.committed == 1
    lock = str(sess.statements[0])
    assert "FROM gremium" in lock and "FOR UPDATE" in lock
    sub_teams, board, cards, comments = (str(sess.statements[i]) for i in (4, 5, 6, 7))
    assert "team.parent_id" in sub_teams
    assert "FROM todo_board" in board and "FOR UPDATE" in board
    assert "team.gremium_id" in board
    assert "FROM todo_card" in cards and "FOR UPDATE" in cards
    assert "ORDER BY todo_card.id" in cards
    assert "FROM todo_comment" in comments and "FOR UPDATE" not in comments


async def test_delete_gremium_removes_the_files_of_the_to_do_comments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The comment file rows go before the cascade, their objects after the commit.

    The Gremium row is still there when the rows go.
    """
    from app.modules.files.service import FilesService

    row = gremium_row()
    c1, c2 = uuid.uuid4(), uuid.uuid4()
    storage = object()
    seen: list[tuple[Any, ...]] = []

    async def _drop(self: FilesService, owner: str, ids: list[Any], *, actor: str) -> list[str]:
        seen.append(("drop", self.storage, owner, list(ids), actor, list(session.deleted)))
        return ["k1", "k2"]

    async def _remove(self: FilesService, keys: list[str]) -> None:
        seen.append(("remove", self.storage, list(keys), session.committed))

    monkeypatch.setattr(FilesService, "drop_for_messages", _drop)
    monkeypatch.setattr(FilesService, "remove_objects", _remove)
    session = FakeSession([*todo_locks(c1, c2), res(), res(), *audit_results()], scalars=[row])
    s = ConfigService(session, storage=storage)  # type: ignore[arg-type]
    await s.delete_gremium(row.id, _ADMIN)
    assert seen == [
        ("drop", storage, "todo_comment", [c1, c2], "admin", []),
        ("remove", storage, ["k1", "k2"], 1),
    ]
    assert row in session.deleted


async def test_delete_gremium_keeps_the_objects_when_the_commit_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed commit brings the rows back, so their objects must still be there."""
    from app.modules.files.service import FilesService

    removed: list[list[str]] = []

    async def _drop(_self: FilesService, _owner: str, _ids: list[Any], *, actor: str) -> list[str]:
        assert actor == "admin"
        return ["k1"]

    async def _remove(_self: FilesService, keys: list[str]) -> None:
        removed.append(list(keys))

    class _FailingCommit(FakeSession):
        async def commit(self) -> None:
            raise RuntimeError("fk violation")

    monkeypatch.setattr(FilesService, "drop_for_messages", _drop)
    monkeypatch.setattr(FilesService, "remove_objects", _remove)
    row = gremium_row()
    session = _FailingCommit(
        [*todo_locks(uuid.uuid4()), res(), res(), *audit_results()], scalars=[row]
    )
    with pytest.raises(RuntimeError):
        await ConfigService(session, storage=object()).delete_gremium(row.id, _ADMIN)  # type: ignore[arg-type]
    assert removed == []


class _DeleteSpy:
    """Record the calls of the meeting and vote rules in one ordered list."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        votes: list[Any],
        *,
        refuse_meeting: Any = None,
        refuse_lock: bool = False,
    ) -> None:
        from app.modules.livevote.service import MeetingService
        from app.modules.voting.service import VotingService

        self.calls: list[tuple[Any, ...]] = []
        spy = self

        async def _check(_self: Any, meeting: Any, _principal: Any) -> bool:
            spy.calls.append(("check", meeting.id))
            if meeting is refuse_meeting:
                raise ForbiddenError("final", code="meeting_finalized")
            return meeting.final

        async def _lock(_self: Any, gremium_id: Any, meeting_ids: list[Any]) -> list[Any]:
            spy.calls.append(("lock", gremium_id, meeting_ids))
            if refuse_lock:
                raise ConflictError("open", code="open_vote")
            return votes

        async def _delete_votes(
            _self: Any, rows: list[Any], *, actor: str, reason: str
        ) -> list[Any]:
            spy.calls.append(("votes", [v.id for v in rows], actor, reason))
            return [v.id for v in rows]

        async def _write(_self: Any, meeting: Any, _principal: Any, **kw: Any) -> None:
            spy.calls.append(("meeting", meeting.id, kw))

        monkeypatch.setattr(MeetingService, "check_deletable", _check)
        monkeypatch.setattr(MeetingService, "write_delete", _write)
        monkeypatch.setattr(VotingService, "lock_for_gremium_delete", _lock)
        monkeypatch.setattr(VotingService, "delete_locked_votes", _delete_votes)


def _meeting_row(*, final: bool = False) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(id=uuid.uuid4(), final=final)


def _vote_row(meeting_id: Any) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(id=uuid.uuid4(), meeting_id=meeting_id)


async def test_delete_gremium_locks_and_checks_everything_before_the_first_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Locks and refusals come first; then the meeting deletes. A vote without a meeting stays.

    The Gremium row first, then the meetings of the Gremium in id order.
    """
    row = gremium_row()
    m1, m2 = _meeting_row(final=True), _meeting_row()
    v1, v2, loose = _vote_row(m1.id), _vote_row(m2.id), _vote_row(None)
    spy = _DeleteSpy(monkeypatch, [v1, loose, v2])
    s, sess = svc([*todo_locks(), res(m1, m2), *audit_results()], scalars=[row])
    await s.delete_gremium(row.id, _ADMIN)
    assert spy.calls == [
        ("check", m1.id),
        ("check", m2.id),
        ("lock", row.id, [m1.id, m2.id]),
        ("votes", [v1.id], "admin", "meeting_deleted"),
        (
            "meeting",
            m1.id,
            {"finalized": True, "deleted_votes": [v1.id], "reason": "gremium_deleted"},
        ),
        ("votes", [v2.id], "admin", "meeting_deleted"),
        (
            "meeting",
            m2.id,
            {"finalized": False, "deleted_votes": [v2.id], "reason": "gremium_deleted"},
        ),
    ]
    assert all(loose.id not in call[1] for call in spy.calls if call[0] == "votes")
    lock = str(sess.statements[8])
    assert "FOR UPDATE" in lock and "meeting.gremium_id" in lock
    assert "ORDER BY meeting.id" in lock
    assert row in sess.deleted
    assert sess.committed == 1


@pytest.mark.parametrize("refusal", ["meeting", "lock"])
async def test_delete_gremium_refusal_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, refusal: str
) -> None:
    """A final protocol or an open vote stops the delete before any write."""
    row = gremium_row()
    m1, m2 = _meeting_row(), _meeting_row(final=True)
    spy = _DeleteSpy(
        monkeypatch,
        [],
        refuse_meeting=m2 if refusal == "meeting" else None,
        refuse_lock=refusal == "lock",
    )
    s, sess = svc([*todo_locks(), res(m1, m2)], scalars=[row])
    with pytest.raises(ForbiddenError if refusal == "meeting" else ConflictError):
        await s.delete_gremium(row.id, _ADMIN)
    assert all(call[0] in {"check", "lock"} for call in spy.calls)
    assert sess.added == []
    assert sess.deleted == []
    assert sess.committed == 0


async def test_delete_gremium_not_found() -> None:
    s, _ = svc()
    with pytest.raises(NotFoundError):
        await s.delete_gremium(uuid.uuid4(), _ADMIN)


async def test_get_gremium_mail_recipients_dedup() -> None:
    """Read the column of the Gremium. One address appears twice."""
    gid = uuid.uuid4()
    s, _ = svc(gets=[gremium_row(id=gid, protocol_recipients=["a@x.de", "b@x.de", "b@x.de"])])
    out = await s.get_gremium_mail_recipients(gid)
    assert out.recipients == ["a@x.de", "b@x.de"]


async def test_get_gremium_mail_recipients_null_column() -> None:
    """A NULL column of a row that is not flushed yet gives no address."""
    gid = uuid.uuid4()
    s, _ = svc(gets=[gremium_row(id=gid, protocol_recipients=None)])
    assert (await s.get_gremium_mail_recipients(gid)).recipients == []


async def test_get_gremium_mail_recipients_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.get_gremium_mail_recipients(uuid.uuid4())


async def test_set_gremium_mail_recipients_with_addresses() -> None:
    """Queue: the Gremium from get, then the two audit results.

    The service writes the list into the column of the Gremium.
    """
    gid = uuid.uuid4()
    row = gremium_row(id=gid)
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.set_gremium_mail_recipients(
        gid, GremiumMailRecipients(recipients=["a@x.de"]), "admin"
    )
    assert out.recipients == ["a@x.de"]
    assert row.protocol_recipients == ["a@x.de"]


async def test_set_gremium_mail_recipients_empty_clears_the_column() -> None:
    """An empty list clears the column and writes the audit row."""
    gid = uuid.uuid4()
    row = gremium_row(id=gid, protocol_recipients=["old@x.de"])
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.set_gremium_mail_recipients(gid, GremiumMailRecipients(recipients=[]), "admin")
    assert out.recipients == []
    assert row.protocol_recipients == []


async def test_set_gremium_mail_recipients_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.set_gremium_mail_recipients(
            uuid.uuid4(), GremiumMailRecipients(recipients=[]), "admin"
        )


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
            gremiumId=gid,
            hasBudget=True,
            comparisonOffers=ComparisonOffers(required=True),
            retentionMonths=6,
        ),
        "admin",
    )
    assert out.name_i18n == {"de": "Neu"}
    assert row.gremium_id == gid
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
        "is_replaced_target": False,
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


async def test_list_roles_groups_permissions() -> None:
    """Queue: the roles, then the permissions."""
    r1 = role_row(key="a")
    r2 = role_row(key="b")
    perm = Row(role_id=r1.id, permission="x.read")
    perm2 = Row(role_id=r1.id, permission="x.write")
    s, _ = svc([res(r1, r2), res(perm, perm2)])
    out = await s.list_roles()
    by_key = {o.key: o for o in out}
    assert by_key["a"].permissions == ["x.read", "x.write"]
    assert by_key["b"].permissions == []


async def test_create_role_ok() -> None:
    """Queue: the existing-role select returns None, then the two audit results.

    One RolePermission row, because the service drops the duplicate.
    """
    s, sess = svc([res(), *audit_results()])
    out = await s.create_role(
        RoleCreate(
            key="neu",
            label={"de": "Neu"},
            permissions=["application.read", "application.read"],
        ),
        "admin",
    )
    assert out.key == "neu"
    assert out.permissions == ["application.read"]
    assert sum(type(o).__name__ == "RolePermission" for o in sess.added) == 1


async def test_create_role_conflict() -> None:
    s, _ = svc([res(role_row(key="dup"))])
    with pytest.raises(ConflictError):
        await s.create_role(RoleCreate(key="dup"), "admin")


async def test_update_role_label_and_permissions() -> None:
    """Queue: the role, the permission delete, two audit results, the permissions after."""
    role = role_row()
    s, _ = svc(
        [res(), *audit_results(), res("application.read", "application.archive")],
        gets=[role],
    )
    out = await s.update_role(
        role.id,
        RoleUpdate(
            label={"de": "Neu"},
            permissions=["application.read", "application.archive"],
        ),
        "admin",
    )
    assert role.name_i18n == {"de": "Neu"}
    assert out.permissions == ["application.archive", "application.read"]


async def test_update_role_permissions_only_label_none() -> None:
    """A None label leaves the label unchanged. The payload sets the permissions."""
    role = role_row(name_i18n={"de": "Alt"})
    s, _ = svc(
        [res(), *audit_results(), res("application.archive")],
        gets=[role],
    )
    out = await s.update_role(role.id, RoleUpdate(permissions=["application.archive"]), "admin")
    assert role.name_i18n == {"de": "Alt"}
    assert out.permissions == ["application.archive"]


async def test_update_role_no_permissions_change() -> None:
    """A None permissions field skips the delete.

    Queue: two audit results, then no row.
    """
    role = role_row()
    s, _ = svc([*audit_results(), res()], gets=[role])
    out = await s.update_role(role.id, RoleUpdate(label={"de": "Nur Label"}), "admin")
    assert out.label == {"de": "Nur Label"}
    assert out.permissions == []


async def test_update_role_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.update_role(uuid.uuid4(), RoleUpdate(label={"de": "x"}), "admin")


async def test_delete_role_ok() -> None:
    role = role_row(key="editor")
    s, sess = svc([*audit_results()], gets=[role])
    await s.delete_role(role.id, "admin")
    assert role in sess.deleted


async def test_delete_role_protected() -> None:
    for key in ("admin", "member"):
        role = role_row(key=key)
        s, _ = svc(gets=[role])
        with pytest.raises(ConflictError):
            await s.delete_role(role.id, "admin")


async def test_delete_role_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.delete_role(uuid.uuid4(), "admin")


async def test_list_role_assignments() -> None:
    s, _ = svc([res(assignment_row(), assignment_row())])
    out = await s.list_role_assignments()
    assert len(out) == 2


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
    """Queue: the session delete, the audit results, the assignments."""
    principal = principal_row(active=True, sub="someone")
    s, _ = svc(
        [res(), *audit_results(), res(assignment_row(principal_id=principal.id))], gets=[principal]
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

    Queue: the session delete, the audit results, the assignments, then the merge-aware
    name lookup.
    """
    target = uuid.uuid4()
    principal = principal_row(active=True, sub="old", merged_into=target)
    s, _ = svc(
        [res(), *audit_results(), res(), res(sub_ref("new", "Neu", None, target))], gets=[principal]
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


async def test_list_group_mappings() -> None:
    s, _ = svc([res(mapping_row(), mapping_row())])
    out = await s.list_group_mappings()
    assert len(out) == 2


async def test_create_group_mapping_ok() -> None:
    """Queue: the role, then the two audit results."""
    role = role_row()
    s, sess = svc([*audit_results()], gets=[role])
    out = await s.create_group_mapping(GroupMappingCreate(oidcGroup="grp", roleId=role.id), "admin")
    assert out.oidc_group == "grp"
    assert sess.committed == 1


async def test_create_group_mapping_role_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.create_group_mapping(
            GroupMappingCreate(oidcGroup="g", roleId=uuid.uuid4()), "admin"
        )


async def test_update_group_mapping_all_fields() -> None:
    """Queue: the mapping row, the role for the existence check, then two audit results."""
    row = mapping_row()
    new_role = role_row()
    s, _ = svc([*audit_results()], gets=[row, new_role])
    out = await s.update_group_mapping(
        row.id, GroupMappingUpdate(oidcGroup="neu", roleId=new_role.id), "admin"
    )
    assert row.oidc_group == "neu"
    assert row.role_id == new_role.id
    assert out.oidc_group == "neu"


async def test_update_group_mapping_noop() -> None:
    row = mapping_row(oidc_group="bleibt")
    s, _ = svc([*audit_results()], gets=[row])
    out = await s.update_group_mapping(row.id, GroupMappingUpdate(), "admin")
    assert out.oidc_group == "bleibt"


async def test_update_group_mapping_role_not_found() -> None:
    row = mapping_row()
    s, _ = svc(gets=[row, None])
    with pytest.raises(NotFoundError):
        await s.update_group_mapping(row.id, GroupMappingUpdate(roleId=uuid.uuid4()), "admin")


async def test_update_group_mapping_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.update_group_mapping(uuid.uuid4(), GroupMappingUpdate(oidcGroup="x"), "admin")


async def test_delete_group_mapping_ok() -> None:
    row = mapping_row()
    s, sess = svc([*audit_results()], gets=[row])
    await s.delete_group_mapping(row.id, "admin")
    assert row in sess.deleted


async def test_delete_group_mapping_not_found() -> None:
    s, _ = svc(gets=[None])
    with pytest.raises(NotFoundError):
        await s.delete_group_mapping(uuid.uuid4(), "admin")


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
                "gremiumIds": [str(gid), str(gid)],
                "typeIds": [],
                "stateKeys": ["approved", "approved"],
            }
        ),
        "admin",
    )
    assert row.subscriptions == [{"event": "vote.closed", "fields": ["result"]}]
    assert row.gremium_ids == [str(gid)]
    assert row.type_ids == []
    assert row.state_keys == ["approved"]
    assert out.gremium_ids == [gid]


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
        RoleCreate(key="r", permissions=["application.read", "bogus.key"])


def test_role_create_accepts_known_and_dedups() -> None:
    role = RoleCreate(
        key="r",
        permissions=["application.read", "application.read", "application.archive"],
    )
    assert role.permissions == ["application.read", "application.archive"]


def test_role_update_rejects_unknown_permission() -> None:
    with pytest.raises(ValueError, match="unknown permission"):
        RoleUpdate(permissions=["does.not.exist"])


def test_role_update_none_permissions_ok() -> None:
    assert RoleUpdate(permissions=None).permissions is None


async def test_update_gremium_protocols_public_audits_old_and_new(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same value again changes nothing and names no field."""
    from app.modules.admin.service import service_base

    entries: list[dict[str, Any]] = []

    async def _record(_session: Any, **kw: Any) -> None:
        entries.append(kw)

    monkeypatch.setattr(service_base, "audit_record", _record)
    row = gremium_row()
    s, _ = svc([], gets=[row])
    out = await s.update_gremium(row.id, GremiumUpdate(protocolsPublic=True), "admin")
    assert out.protocols_public is True
    assert entries[-1]["data"] == {"field": "protocolsPublic", "old": False, "new": True}
    s, _ = svc([], gets=[row])
    await s.update_gremium(row.id, GremiumUpdate(protocolsPublic=True), "admin")
    assert entries[-1]["data"] == {}


async def test_create_public_gremium_audits_the_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.admin.service import service_base

    entries: list[dict[str, Any]] = []

    async def _record(_session: Any, **kw: Any) -> None:
        entries.append(kw)

    async def _roles(self: Any, gremium_id: Any) -> None: ...

    monkeypatch.setattr(service_base, "audit_record", _record)
    monkeypatch.setattr(
        "app.modules.admin.service.gremien.GremiumRoleService.ensure_forced_roles", _roles
    )
    s, _ = svc([res(), res()], scalars=[None, uuid.uuid4(), None])
    out = await s.create_gremium(GremiumCreate(name="FS", slug="fs", protocolsPublic=True), "admin")
    assert out.protocols_public is True
    assert entries[-1]["data"] == {"protocolsPublic": True}


async def test_gremium_public_preview_counts() -> None:
    row = gremium_row()
    s, _ = svc([], scalars=[6, 5], gets=[row])
    out = await s.gremium_public_preview(row.id)
    assert (out.final_count, out.missing_count) == (6, 5)
    s, _ = svc([], scalars=[None, None], gets=[row])
    out = await s.gremium_public_preview(row.id)
    assert (out.final_count, out.missing_count) == (0, 0)
    s, _ = svc([], gets=[None])
    with pytest.raises(NotFoundError):
        await s.gremium_public_preview(row.id)


async def test_gremium_protocols_public_reads_the_flag() -> None:
    s, _ = svc([], scalars=[True])
    assert await s.gremium_protocols_public(uuid.uuid4()) is True
    s, _ = svc([], scalars=[None])
    assert await s.gremium_protocols_public(uuid.uuid4()) is False


async def test_update_gremium_sets_and_clears_its_vorsitz_role() -> None:
    """(spec 003381): an own role saves; a foreign or unknown role is 422; null clears."""
    row = gremium_row()
    own = Row(id=uuid.uuid4(), gremium_id=row.id)
    s, _ = svc([*audit_results()], gets=[row, own])
    out = await s.update_gremium(
        row.id, GremiumUpdate.model_validate({"chairRoleId": str(own.id)}), "admin"
    )
    assert out.chair_role_id == own.id
    foreign = Row(id=uuid.uuid4(), gremium_id=uuid.uuid4())
    for found in (foreign, None):
        s, _ = svc([], gets=[row, found])
        with pytest.raises(ValidationProblem):
            await s.update_gremium(
                row.id, GremiumUpdate.model_validate({"chairRoleId": str(foreign.id)}), "admin"
            )
    s, _ = svc([*audit_results()], gets=[row])
    cleared = await s.update_gremium(
        row.id, GremiumUpdate.model_validate({"chairRoleId": None}), "admin"
    )
    assert cleared.chair_role_id is None
