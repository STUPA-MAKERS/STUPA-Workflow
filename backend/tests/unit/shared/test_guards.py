"""Pure guard and action evaluator. Branch coverage 100 %."""

from decimal import Decimal

import pytest

from app.shared.guards import (
    ACTION_TYPES,
    GUARD_OPERATORS,
    GuardContext,
    GuardError,
    eval_guard,
    validate_action,
    validate_guard,
)


def test_empty_guard_is_true() -> None:
    assert eval_guard(None, GuardContext()) is True
    assert eval_guard({}, GuardContext()) is True


def test_role_is() -> None:
    ctx = GuardContext(roles=frozenset({"reviewer"}))
    assert eval_guard({"roleIs": "reviewer"}, ctx) is True
    assert eval_guard({"roleIs": "admin"}, ctx) is False


def test_is_in_team() -> None:
    ctx = GuardContext(actor_teams=frozenset({"g-1"}))
    assert eval_guard({"isInTeam": "g-1"}, ctx) is True
    assert eval_guard({"isInTeam": "g-2"}, ctx) is False


def test_actor_is_applicant() -> None:
    """Evaluate the gate; the negated gate requires that the actor is NOT the applicant."""
    applicant = GuardContext(actor_is_applicant=True)
    other = GuardContext(actor_is_applicant=False)
    assert eval_guard({"actorIsApplicant": True}, applicant) is True
    assert eval_guard({"actorIsApplicant": True}, other) is False
    assert eval_guard({"actorIsApplicant": False}, other) is True
    assert eval_guard({"actorIsApplicant": False}, applicant) is False


def test_actor_is_applicant_is_actor_gate() -> None:
    """Allow the gate on manual transitions only, like roleIs and isInTeam."""
    validate_guard({"actorIsApplicant": True}, allow_actor_ops=True)
    with pytest.raises(GuardError):
        validate_guard({"actorIsApplicant": True}, allow_actor_ops=False)


def test_applicant_role_and_team() -> None:
    ctx = GuardContext(
        applicant_roles=frozenset({"student"}),
        applicant_teams=frozenset({"g-9"}),
    )
    assert eval_guard({"applicantRoleIs": "student"}, ctx) is True
    assert eval_guard({"applicantRoleIs": "staff"}, ctx) is False
    assert eval_guard({"applicantTeamIs": "g-9"}, ctx) is True
    assert eval_guard({"applicantTeamIs": "g-0"}, ctx) is False


def test_application_type_is() -> None:
    """Match the application type; a type that does not resolve (data drift) fails closed."""
    ctx = GuardContext(application_type_key="qsm")
    assert eval_guard({"applicationTypeIs": "qsm"}, ctx) is True
    assert eval_guard({"applicationTypeIs": "vsm"}, ctx) is False
    assert eval_guard({"applicationTypeIs": "qsm"}, GuardContext()) is False


def test_application_type_is_condition_op_allowed_on_automatic() -> None:
    """Allow the condition on an automatic transition (triage), because it is no actor gate."""
    validate_guard({"applicationTypeIs": "qsm"}, allow_actor_ops=False)


def test_budget_is_and_fits() -> None:
    ctx = GuardContext(budget_id="b-1", budget_fits=True)
    assert eval_guard({"budgetIs": "b-1"}, ctx) is True
    assert eval_guard({"budgetIs": "b-2"}, ctx) is False
    assert eval_guard({"budgetIs": "b-1"}, GuardContext()) is False
    assert eval_guard({"budgetFitsApplication": True}, ctx) is True
    assert eval_guard({"budgetFitsApplication": False}, ctx) is False


def test_removed_deadline_passed_is_unknown() -> None:
    """Reject ``deadlinePassed``, because the deadline policies are gone."""
    with pytest.raises(GuardError, match="unknown guard operator"):
        validate_guard({"deadlinePassed": True})
    with pytest.raises(GuardError, match="unknown guard operator"):
        eval_guard({"deadlinePassed": True}, GuardContext())


def test_attachment_present() -> None:
    """Evaluate the attachment condition; negated, NO attachment may exist.

    It is no actor gate, so an automatic transition may use it.
    """
    with_att = GuardContext(has_attachment=True)
    without = GuardContext(has_attachment=False)
    assert eval_guard({"attachmentPresent": True}, with_att) is True
    assert eval_guard({"attachmentPresent": True}, without) is False
    assert eval_guard({"attachmentPresent": False}, without) is True
    validate_guard({"attachmentPresent": True}, allow_actor_ops=False)


def test_has_field() -> None:
    ctx = GuardContext(field_values={"iban": "DE123", "blank": "", "list": []})
    assert eval_guard({"hasField": "iban"}, ctx) is True
    assert eval_guard({"hasField": "blank"}, ctx) is False
    assert eval_guard({"hasField": "list"}, ctx) is False
    assert eval_guard({"hasField": "missing"}, ctx) is False


def test_compare_numeric() -> None:
    ctx = GuardContext(field_values={"amount": Decimal("500")}, field_types={"amount": "currency"})
    assert eval_guard({"compare": {"field": "amount", "op": ">", "value": 100}}, ctx) is True
    assert eval_guard({"compare": {"field": "amount", "op": "<", "value": 100}}, ctx) is False
    assert eval_guard({"compare": {"field": "amount", "op": "==", "value": 500}}, ctx) is True


def test_compare_text_and_in() -> None:
    ctx = GuardContext(field_values={"kind": "hardware"}, field_types={"kind": "text"})
    assert eval_guard({"compare": {"field": "kind", "op": "==", "value": "hardware"}}, ctx) is True
    assert eval_guard({"compare": {"field": "kind", "op": "!=", "value": "food"}}, ctx) is True
    assert (
        eval_guard({"compare": {"field": "kind", "op": "in", "value": ["food", "hardware"]}}, ctx)
        is True
    )


def test_compare_date_and_bool() -> None:
    ctx = GuardContext(
        field_values={"due": "2026-06-09", "flag": True},
        field_types={"due": "date", "flag": "bool"},
    )
    assert eval_guard({"compare": {"field": "due", "op": ">=", "value": "2026-01-01"}}, ctx) is True
    assert eval_guard({"compare": {"field": "flag", "op": "==", "value": True}}, ctx) is True


def test_compare_missing_field_is_false() -> None:
    ctx = GuardContext(field_values={}, field_types={"amount": "currency"})
    assert eval_guard({"compare": {"field": "amount", "op": ">", "value": 0}}, ctx) is False


def test_compare_wrong_op_for_type_fails_closed() -> None:
    """Fail closed for a wrong operator without a raise, because a raise gives 500.

    The runtime type comes from the pinned form version, so drift is possible.
    """
    ctx = GuardContext(field_values={"amount": 5}, field_types={"amount": "currency"})
    assert eval_guard({"compare": {"field": "amount", "op": "in", "value": [1]}}, ctx) is False


def test_and_or_not_combinators() -> None:
    ctx = GuardContext(roles=frozenset({"reviewer"}), budget_fits=True)
    fits = {"budgetFitsApplication": True}
    assert eval_guard({"and": [fits, {"roleIs": "reviewer"}]}, ctx) is True
    assert eval_guard({"and": [fits, {"roleIs": "admin"}]}, ctx) is False
    assert eval_guard({"or": [{"roleIs": "admin"}, fits]}, ctx) is True
    assert eval_guard({"not": {"roleIs": "admin"}}, ctx) is True
    assert eval_guard({"not": [{"roleIs": "reviewer"}]}, ctx) is False


def test_unknown_guard_operator_raises() -> None:
    with pytest.raises(GuardError, match="unknown guard operator"):
        eval_guard({"isAdmin": True}, GuardContext())


def test_multi_key_guard_raises() -> None:
    with pytest.raises(GuardError):
        eval_guard({"roleIs": "x", "budgetFitsApplication": True}, GuardContext())


def test_not_arity_and_bad_child() -> None:
    with pytest.raises(GuardError):
        eval_guard({"not": [{"hasField": "a"}, {"hasField": "b"}]}, GuardContext())
    with pytest.raises(GuardError):
        eval_guard({"and": ["notadict"]}, GuardContext())


def test_validate_guard_ok() -> None:
    validate_guard(None)
    validate_guard({})
    validate_guard({"and": [{"roleIs": "reviewer"}, {"not": {"budgetFitsApplication": True}}]})
    validate_guard({"compare": {"field": "amount", "op": ">=", "value": 0}})


def test_validate_guard_rejects_actor_op_on_automatic() -> None:
    """Reject roleIs and isInTeam on an automatic transition."""
    validate_guard({"roleIs": "x"}, allow_actor_ops=True)
    with pytest.raises(GuardError, match="only allowed on manual"):
        validate_guard({"roleIs": "x"}, allow_actor_ops=False)
    with pytest.raises(GuardError, match="only allowed on manual"):
        validate_guard({"and": [{"isInTeam": "g"}]}, allow_actor_ops=False)


def test_validate_guard_rejects_unknown_and_bad_structure() -> None:
    with pytest.raises(GuardError, match="unknown guard operator"):
        validate_guard({"sudo": True})
    with pytest.raises(GuardError):
        validate_guard({"or": []})
    with pytest.raises(GuardError):
        validate_guard({"not": [{"hasField": "a"}, {"hasField": "b"}]})
    with pytest.raises(GuardError, match="unknown compare operator"):
        validate_guard({"compare": {"field": "x", "op": "~="}})
    with pytest.raises(GuardError, match="requires a list value"):
        validate_guard({"compare": {"field": "x", "op": "in", "value": "notalist"}})


def test_validate_guard_rejects_bad_leaf_value_types() -> None:
    """Reject a wrong value type at save time.

    At runtime a list crashes as unhashable in a frozenset, or the guard evaluates wrong in
    silence.
    """
    with pytest.raises(GuardError, match="non-empty string"):
        validate_guard({"roleIs": ["admin"]})
    with pytest.raises(GuardError, match="non-empty string"):
        validate_guard({"isInTeam": 7})
    with pytest.raises(GuardError, match="non-empty string"):
        validate_guard({"hasField": ""})
    with pytest.raises(GuardError, match="non-empty string"):
        validate_guard({"applicationTypeIs": ""})
    with pytest.raises(GuardError, match="boolean"):
        validate_guard({"budgetFitsApplication": "yes"})
    with pytest.raises(GuardError, match="boolean"):
        validate_guard({"actorIsApplicant": 1})


def test_validate_action_ok() -> None:
    validate_action(
        {"type": "notify", "recipients": [{"kind": "applicant"}, {"kind": "email", "ref": "a@b.c"}]}
    )
    validate_action({"type": "addToNextSession", "teamId": "g-1"})
    validate_action({"type": "assignBudget", "budgetId": "b-1"})
    validate_action({"type": "assignBudgetFromField", "field": "ziel_kostenstelle"})


def test_validate_action_required_fields() -> None:
    with pytest.raises(GuardError, match="recipients"):
        validate_action({"type": "notify", "recipients": []})
    with pytest.raises(GuardError, match="unknown notify recipient kind"):
        validate_action({"type": "notify", "recipients": [{"kind": "nope"}]})
    with pytest.raises(GuardError, match="requires 'ref'"):
        validate_action({"type": "notify", "recipients": [{"kind": "team"}]})
    with pytest.raises(GuardError, match="budgetId"):
        validate_action({"type": "assignBudget"})
    with pytest.raises(GuardError, match="field"):
        validate_action({"type": "assignBudgetFromField"})


def test_validate_action_rejects_webhook() -> None:
    """The flow has no webhook action. (spec 002410)."""
    with pytest.raises(GuardError, match="unknown action type"):
        validate_action({"type": "webhook", "webhookId": "w-1"})


def test_validate_action_rejects_unknown_and_missing() -> None:
    with pytest.raises(GuardError, match="unknown action type"):
        validate_action({"type": "deleteEverything"})
    with pytest.raises(GuardError, match="missing 'type'"):
        validate_action({"group": "team"})
    with pytest.raises(GuardError):
        validate_action("notadict")  # type: ignore[arg-type]


def test_whitelists_exact() -> None:
    assert {
        "applicantRoleIs",
        "applicantTeamIs",
        "applicationTypeIs",
        "attachmentPresent",
        "budgetIs",
        "budgetFitsApplication",
        "hasField",
        "compare",
        "roleIs",
        "isInTeam",
        "actorIsApplicant",
        "and",
        "or",
        "not",
        "isInVoteTeam",
        "budgetHasDecisionTeam",
    } == GUARD_OPERATORS
    assert {
        "notify",
        "addToNextSession",
        "assignBudget",
        "assignBudgetFromField",
        "assignBudgetFromApplicantTeam",
        "assignBudgetFromMap",
    } == ACTION_TYPES


def test_budget_is_reads_the_aliases_of_the_stored_cost_centres() -> None:
    """A stored cost centre holds when it stands for the assigned one (spec 003287)."""
    ctx = GuardContext(budget_id="b-2", budget_aliases=frozenset({"b-1", "b-2"}))
    assert eval_guard({"budgetIs": "b-1"}, ctx) is True
    assert eval_guard({"budgetIs": "b-3"}, ctx) is False
    assert (
        eval_guard({"budgetIs": "b-2"}, GuardContext(budget_id="b-2", budget_aliases=frozenset()))
        is False
    )


def test_the_stored_cost_centres_of_guards_and_actions() -> None:
    from app.shared.guards import guard_budget_ids, stored_budget_ids_of_action

    guard = {"and": [{"budgetIs": "a"}, {"not": {"budgetIs": "b"}}, {"hasField": "x"}, "junk"]}
    assert guard_budget_ids(guard) == ["a", "b"]
    assert guard_budget_ids({"or": {"budgetIs": "c"}}) == ["c"]
    assert guard_budget_ids(None) == []
    assert guard_budget_ids({"budgetIs": ""}) == []
    assert stored_budget_ids_of_action({"type": "assignBudget", "budgetId": "a"}) == ["a"]
    assert stored_budget_ids_of_action({"type": "assignBudget"}) == []
    assert stored_budget_ids_of_action({"type": "assignBudgetFromMap", "map": {"x": "m"}}) == ["m"]
    assert stored_budget_ids_of_action({"type": "assignBudgetFromField", "field": "f"}) == []


def test_the_roles_that_a_guard_names() -> None:
    """`roleIs` and `applicantRoleIs` name a role by id or by key (spec 003707)."""
    from app.shared.guards import guard_role_refs

    guard = {
        "and": [{"roleIs": "kasse"}, {"not": {"applicantRoleIs": "r-1"}}, {"hasField": "roleIs"}]
    }
    assert guard_role_refs(guard) == ["kasse", "r-1"]
    assert guard_role_refs({"or": {"roleIs": "a"}}) == ["a"]
    assert guard_role_refs(None) == []
    assert guard_role_refs({"roleIs": ""}) == []
    assert guard_role_refs({"roleIs": 7}) == []
    assert guard_role_refs({"compare": {"field": "roleIs", "op": "eq", "value": "kasse"}}) == []
