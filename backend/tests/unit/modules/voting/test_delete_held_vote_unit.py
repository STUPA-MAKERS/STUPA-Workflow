"""The delete of a closed vote (spec 003140, 003141, 003143, 003144, 003145), with fakes.

A closed vote is a decision: a repeat or a next Wahlgang keeps it, its plan step opens
again, its application goes back, and the audit entry keeps the question, the result and
the counts. An open vote is still running.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.budget.tree import service as budget_service
from app.modules.voting import held_delete
from app.modules.voting.service import VotingService
from app.modules.voting.service import delete as voting_delete
from app.shared.config_schemas import ElectionConfig, PollConfig, VoteConfig
from app.shared.errors import ConflictError, NotFoundError
from tests._support.flow_fakes import fake_session, result

GID = UUID("00000000-0000-0000-0000-00000000a1b2")
MOTION = VoteConfig.model_validate(
    {"options": ["yes", "no", "abstain"], "majorityRule": "simple", "secret": True}
).model_dump(by_alias=True)


def _vote(**over: Any) -> SimpleNamespace:
    base: dict[str, Any] = {
        "id": uuid4(),
        "application_id": uuid4(),
        "meeting_id": None,
        "agenda_item_id": None,
        "eligible_group": str(GID),
        "config": MOTION,
        "eligible_count": 5,
        "status": "closed",
        "result": "passed",
        "question": "Frage?",
        "kind": "motion",
        "parent_vote_id": None,
        "plan_version_id": None,
    }
    return SimpleNamespace(**(base | over))


def _audits(db: Any) -> list[Any]:
    return [a for a in db.added if type(a).__name__ == "AuditEntry"]


@pytest.fixture
def reopened(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Record the move back of the application instead of running it."""
    calls: list[Any] = []

    async def _reopen(_session: object, vote: object, *, actor: str) -> bool:
        calls.append((vote, actor))
        return True

    monkeypatch.setattr(held_delete, "reopen_application", _reopen)
    return calls


async def test_a_closed_standalone_vote_is_deleted_with_its_result(reopened: list[Any]) -> None:
    vote = _vote()
    db = fake_session(result(vote), result("yes", "yes", "no"))
    await VotingService(db).delete_standalone(vote.id, actor="mgr")
    assert vote in db.deleted
    assert db.committed == 1
    assert reopened == [(vote, "mgr")]
    [entry] = _audits(db)
    assert entry.action == "vote_delete"
    assert entry.data["status"] == "closed"
    assert entry.data["question"] == "Frage?"
    assert entry.data["result"] == "passed"
    assert entry.data["counts"] == {"yes": 2, "no": 1, "abstain": 0}


async def test_a_vote_with_a_successor_stays(reopened: list[Any]) -> None:
    vote = _vote()
    db = fake_session(result(vote))
    db.scalar_results.append(uuid4())
    with pytest.raises(ConflictError) as ei:
        await VotingService(db).delete_standalone(vote.id, actor="mgr")
    assert ei.value.code == "vote_has_successor"
    assert db.deleted == []
    assert reopened == []


async def test_the_meeting_delete_can_leave_the_commit_to_the_router(reopened: list[Any]) -> None:
    mid = uuid4()
    vote = _vote(meeting_id=mid, agenda_item_id=uuid4(), application_id=None)
    db = fake_session(result(vote), result())
    await VotingService(db).delete(vote.id, meeting_id=mid, actor="mgr", commit=False)
    assert vote in db.deleted
    assert db.committed == 0


async def test_lock_deletable_checks_the_meeting_and_the_status() -> None:
    mid = uuid4()
    vote = _vote(meeting_id=mid)
    assert (
        await VotingService(fake_session(result(vote))).lock_deletable(vote.id, meeting_id=mid)
        is vote
    )
    with pytest.raises(NotFoundError):
        await VotingService(fake_session(result(vote))).lock_deletable(vote.id, meeting_id=uuid4())
    running = _vote(meeting_id=mid, status="open")
    with pytest.raises(ConflictError) as ei:
        await VotingService(fake_session(result(running))).lock_deletable(
            running.id, meeting_id=mid
        )
    assert ei.value.code == "vote_not_deletable"


@pytest.mark.parametrize(("outcome", "resets"), [("passed", True), ("rejected", False)])
async def test_a_plan_vote_opens_its_step_again_when_it_passed(
    reopened: list[Any], monkeypatch: pytest.MonkeyPatch, outcome: str, resets: bool
) -> None:
    calls: list[Any] = []

    class _Plans:
        def __init__(self, _session: object, *, actor: str) -> None:
            self.actor = actor

        async def reset_step_by_vote(self, version_id: UUID, vote_id: UUID) -> bool:
            calls.append((version_id, vote_id, self.actor))
            return True

    monkeypatch.setattr(budget_service, "BudgetTreeService", _Plans)
    version = uuid4()
    vote = _vote(plan_version_id=version, result=outcome, application_id=None)
    db = fake_session(result(vote), result())
    await VotingService(db).delete_standalone(vote.id, actor="mgr")
    assert calls == ([(version, vote.id, "mgr")] if resets else [])


async def test_the_audit_entry_of_an_election_and_of_a_poll_keeps_the_counts(
    reopened: list[Any],
) -> None:
    election = _vote(
        kind="election",
        result="elected",
        application_id=None,
        config=ElectionConfig.model_validate(
            {"seats": 1, "candidates": [{"id": "c1", "name": "A"}, {"id": "c2", "name": "B"}]}
        ).model_dump(by_alias=True),
    )
    db = fake_session(result(election), result('["c1"]', '["c1"]', '["c2"]'))
    await VotingService(db).delete_standalone(election.id, actor="mgr")
    [entry] = _audits(db)
    assert entry.data["result"] == "elected"
    assert entry.data["counts"]["c1"] == 2
    poll = _vote(
        kind="poll",
        result=None,
        application_id=None,
        config=PollConfig.model_validate(
            {
                "mode": "single",
                "options": [{"id": "o1", "label": "Ja"}, {"id": "o2", "label": "Nein"}],
            }
        ).model_dump(by_alias=True),
    )
    db = fake_session(result(poll), result())
    await VotingService(db).delete_standalone(poll.id, actor="mgr")
    [entry] = _audits(db)
    assert entry.data["result"] is None
    assert isinstance(entry.data["counts"], dict)


def test_the_delete_module_keeps_one_running_check() -> None:
    with pytest.raises(ConflictError):
        voting_delete._refuse_running(_vote(status="open"))  # type: ignore[arg-type]
    voting_delete._refuse_running(_vote())  # type: ignore[arg-type]


async def test_the_move_back_needs_the_audit_entry_of_the_branch() -> None:
    """Without the status_change entry of the branch event nothing moves back."""
    vote = _vote()
    event = SimpleNamespace(id=uuid4(), vote_id=vote.id, to_state_id=uuid4(), from_state_id=uuid4())
    db = fake_session(result(event))
    db.scalar_results.extend([event.to_state_id, None])
    assert await held_delete.reopen_application(db, vote, actor="mgr") is False  # type: ignore[arg-type]


async def test_the_move_back_skips_an_event_of_another_vote() -> None:
    vote = _vote()
    event = SimpleNamespace(vote_id=uuid4(), to_state_id=uuid4(), from_state_id=uuid4())
    db = fake_session(result(event))
    db.scalar_results.append(event.to_state_id)
    assert await held_delete.reopen_application(db, vote, actor="mgr") is False  # type: ignore[arg-type]
    no_app = _vote(application_id=None)
    assert await held_delete.reopen_application(db, no_app, actor="mgr") is False  # type: ignore[arg-type]


async def test_the_move_back_reverts_the_branch_event(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rule: (spec 003141). The revert names the branch event and the note."""
    calls: list[dict[str, Any]] = []

    class _Flow:
        def __init__(self, _session: object) -> None:
            pass

        async def revert_status(self, application_id: UUID, **kw: Any) -> UUID:
            calls.append({"application_id": application_id, **kw})
            return uuid4()

    monkeypatch.setattr(held_delete, "FlowService", _Flow)
    vote = _vote()
    event = SimpleNamespace(id=uuid4(), vote_id=vote.id, to_state_id=uuid4(), from_state_id=uuid4())
    db = fake_session(result(event))
    db.scalar_results.extend([event.to_state_id, 7])
    assert await held_delete.reopen_application(db, vote, actor="mgr") is True  # type: ignore[arg-type]
    [call] = calls
    assert call["application_id"] == vote.application_id
    assert call["from_state_id"] == event.from_state_id
    assert call["reverted_audit_id"] == 7
    assert call["note"] == "vote:deleted"
    assert call["commit"] is False
