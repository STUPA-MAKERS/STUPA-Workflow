"""Config schemas, flow-graph validation and JSON-Schema export."""

from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.shared.config_schemas import (
    ComparisonOffers,
    FlowGraph,
    FlowValidationError,
    FormFieldDef,
    NotificationRule,
    Quorum,
    VoteConfig,
    WebhookConfig,
    export_json_schemas,
    validate_flow_graph,
)


def test_form_field_minimal() -> None:
    f = FormFieldDef(key="title", type="text", label={"de": "Titel"})
    assert f.key == "title"
    assert f.required is False


def test_form_field_camel_alias_roundtrip() -> None:
    raw = {
        "key": "amount",
        "type": "currency",
        "label": {"de": "Betrag"},
        "isPromoted": True,
        "promoteTarget": "amount",
        "isPII": False,
        "visibleIf": {"==": [{"var": "has_budget"}, True]},
    }
    f = FormFieldDef.model_validate(raw)
    assert f.is_promoted is True
    assert f.promote_target == "amount"
    assert f.is_pii is False
    dumped = f.model_dump(by_alias=True, exclude_none=True)
    assert dumped["isPromoted"] is True
    assert dumped["promoteTarget"] == "amount"
    assert "visibleIf" in dumped
    assert FormFieldDef.model_validate(dumped) == f


def test_form_field_bad_key_rejected() -> None:
    with pytest.raises(ValidationError):
        FormFieldDef(key="Title", type="text", label={"de": "x"})
    with pytest.raises(ValidationError):
        FormFieldDef(key="1abc", type="text", label={"de": "x"})


def test_form_field_promoted_requires_target() -> None:
    with pytest.raises(ValidationError):
        FormFieldDef.model_validate(
            {"key": "a", "type": "number", "label": {"de": "x"}, "isPromoted": True}
        )


def test_form_field_select_requires_options() -> None:
    with pytest.raises(ValidationError):
        FormFieldDef(key="a", type="select", label={"de": "x"})
    f = FormFieldDef(
        key="a",
        type="select",
        label={"de": "x"},
        options=[{"value": "a", "label": {"de": "A"}}],  # type: ignore[list-item]
    )
    assert f.options is not None


def test_form_field_dynamic_selects_need_no_options() -> None:
    """Accept the dynamic selects without options, because the server injects them."""
    for t in ("gremium_select", "budget_select"):
        f = FormFieldDef(key="ziel", type=t, label={"de": "Ziel"})
        assert f.options is None


def test_form_field_typed_inputs_valid() -> None:
    for t in ("email", "iban", "daterange"):
        f = FormFieldDef(key="f", type=t, label={"de": "x"})
        assert f.type == t


def test_form_field_computed_requires_compute() -> None:
    with pytest.raises(ValidationError):
        FormFieldDef(key="a", type="computed", label={"de": "x"})
    f = FormFieldDef(
        key="total",
        type="computed",
        label={"de": "Summe"},
        compute={"*": [{"var": "qty"}, {"var": "unit_price"}]},
    )
    assert f.compute is not None


def test_form_field_rejects_bad_jsonlogic() -> None:
    with pytest.raises(ValidationError):
        FormFieldDef.model_validate(
            {"key": "a", "type": "text", "label": {"de": "x"}, "visibleIf": {"system": ["rm"]}}
        )


def test_form_field_rejects_extra_keys() -> None:
    with pytest.raises(ValidationError):
        FormFieldDef.model_validate({"key": "a", "type": "text", "label": {"de": "x"}, "bogus": 1})


def _valid_graph_dict() -> dict[str, Any]:
    return {
        "states": [
            {"key": "draft", "label": {"de": "Entwurf"}, "color": "#4a90d9", "isInitial": True},
            {"key": "review", "label": {"de": "Prüfung"}, "color": "#4a90d9"},
            {"key": "approved", "label": {"de": "Bewilligt"}, "color": "#4a90d9"},
        ],
        "transitions": [
            {
                "from": "draft",
                "to": "review",
                "guard": {"and": [{"hasField": "title"}, {"roleIs": "applicant"}]},
                "actions": [{"type": "notify", "recipients": [{"kind": "applicant"}]}],
            },
            {
                "from": "review",
                "to": "approved",
                "guard": {"compare": {"field": "amount", "op": ">=", "value": 0}},
            },
        ],
    }


def test_valid_flow_graph_passes() -> None:
    graph = FlowGraph.model_validate(_valid_graph_dict())
    validate_flow_graph(graph)


def test_flow_graph_from_alias_parsed() -> None:
    graph = FlowGraph.model_validate(_valid_graph_dict())
    assert graph.transitions[0].from_ == "draft"


def _vote_graph_dict() -> dict[str, Any]:
    return {
        "states": [
            {"key": "draft", "label": {"de": "Entwurf"}, "color": "#4a90d9", "isInitial": True},
            {
                "key": "voting",
                "label": {"de": "Abstimmung"},
                "color": "#4a90d9",
                "kind": "vote",
                "config": {"gremiumId": "g-1"},
            },
            {"key": "passed", "label": {"de": "Angenommen"}, "color": "#4a90d9"},
            {"key": "failed", "label": {"de": "Abgelehnt"}, "color": "#4a90d9"},
        ],
        "transitions": [
            {"from": "draft", "to": "voting"},
            {"from": "voting", "to": "passed", "branch": "pass"},
            {"from": "voting", "to": "failed", "branch": "fail"},
        ],
    }


def test_vote_state_valid_passes() -> None:
    validate_flow_graph(FlowGraph.model_validate(_vote_graph_dict()))


def test_vote_state_requires_gremium() -> None:
    g = _vote_graph_dict()
    g["states"][1]["config"] = {}
    with pytest.raises(FlowValidationError):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_vote_state_requires_two_branches() -> None:
    g = _vote_graph_dict()
    g["transitions"] = [t for t in g["transitions"] if t.get("branch") != "fail"]
    g["states"] = [s for s in g["states"] if s["key"] != "failed"]
    with pytest.raises(FlowValidationError):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_vote_state_rejects_automatic_exit() -> None:
    """Reject an automatic non-branch exit out of a vote state.

    Such a transition moves the application on at once and skips the vote. The
    validator fails closed and rejects the graph when someone saves it.
    """
    g = _vote_graph_dict()
    g["transitions"].append({"from": "voting", "to": "passed", "automatic": True})
    with pytest.raises(FlowValidationError, match="automatic"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_vote_state_allows_manual_exit() -> None:
    """A manual exit stays allowed, for example "cancel the vote"."""
    g = _vote_graph_dict()
    g["transitions"].append({"from": "voting", "to": "failed"})
    validate_flow_graph(FlowGraph.model_validate(g))


def test_actor_gate_rejected_on_automatic_transition() -> None:
    """Reject the actor gates roleIs and isInCommittee on an automatic transition."""
    g = _valid_graph_dict()
    g["transitions"][0]["automatic"] = True
    g["transitions"][0]["guard"] = {"roleIs": "applicant"}
    with pytest.raises(FlowValidationError, match="manual"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_add_to_next_session_requires_vote_target() -> None:
    """Reject ``addToNextSession`` on a transition that does not lead into a vote state."""
    g = _vote_graph_dict()
    g["transitions"][1]["actions"] = [{"type": "addToNextSession", "gremiumId": "g-1"}]
    with pytest.raises(FlowValidationError, match="vote state"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_add_to_next_session_into_vote_ok() -> None:
    g = _vote_graph_dict()
    g["transitions"][0]["actions"] = [{"type": "addToNextSession", "gremiumId": "g-1"}]
    validate_flow_graph(FlowGraph.model_validate(g))


def test_flow_self_loop_rejected() -> None:
    """Reject a self-loop, because it defeats the optimistic locking and fires twice."""
    g = _valid_graph_dict()
    g["transitions"].append({"from": "review", "to": "review"})
    with pytest.raises(FlowValidationError, match="self-loop"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_flow_automatic_two_state_cycle_rejected() -> None:
    """Reject two states that ping-pong over automatic transitions.

    They pass the reachability check but would advance forever.
    """
    g = _valid_graph_dict()
    g["transitions"].append({"from": "review", "to": "approved", "automatic": True})
    g["transitions"].append({"from": "approved", "to": "review", "automatic": True})
    with pytest.raises(FlowValidationError, match="cycle"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_flow_automatic_longer_cycle_rejected() -> None:
    """Reject a cycle over three states inside the automatic subgraph."""
    g = {
        "states": [
            {"key": "a", "label": {"de": "A"}, "isInitial": True},
            {"key": "b", "label": {"de": "B"}},
            {"key": "c", "label": {"de": "C"}},
        ],
        "transitions": [
            {"from": "a", "to": "b", "automatic": True},
            {"from": "b", "to": "c", "automatic": True},
            {"from": "c", "to": "a", "automatic": True},
        ],
    }
    with pytest.raises(FlowValidationError, match="cycle"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_flow_manual_cycle_allowed() -> None:
    """Allow a cycle of manual transitions, because it cannot ping-pong on its own."""
    g = _valid_graph_dict()
    g["transitions"].append({"from": "approved", "to": "review"})
    validate_flow_graph(FlowGraph.model_validate(g))


def test_flow_mixed_cycle_with_one_manual_edge_allowed() -> None:
    """Allow a cycle with one manual edge, because the cron loops only over automatic edges."""
    g = _valid_graph_dict()
    g["transitions"].append({"from": "review", "to": "approved", "automatic": True})
    g["transitions"].append({"from": "approved", "to": "review"})
    validate_flow_graph(FlowGraph.model_validate(g))


def test_branch_on_non_vote_state_rejected() -> None:
    """Reject a branch transition on a normal state, where it is a dead edge."""
    g = _vote_graph_dict()
    g["transitions"].append({"from": "passed", "to": "failed", "branch": "pass"})
    with pytest.raises(FlowValidationError, match="branch"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_flow_no_initial() -> None:
    g = _valid_graph_dict()
    g["states"][0]["isInitial"] = False
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="no initial state"):
        validate_flow_graph(graph)


def test_flow_two_initials() -> None:
    g = _valid_graph_dict()
    g["states"][1]["isInitial"] = True
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="multiple initial"):
        validate_flow_graph(graph)


def test_flow_dangling_to_ref() -> None:
    g = _valid_graph_dict()
    g["transitions"][0]["to"] = "ghost"
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="unknown to-state"):
        validate_flow_graph(graph)


def test_flow_dangling_from_ref() -> None:
    g = _valid_graph_dict()
    g["transitions"][0]["from"] = "ghost"
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="unknown from-state"):
        validate_flow_graph(graph)


def test_flow_unknown_action_type() -> None:
    g = _valid_graph_dict()
    g["transitions"][0]["actions"] = [{"type": "wipeDb"}]
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="unknown action type"):
        validate_flow_graph(graph)


def test_flow_unknown_guard_operator() -> None:
    g = _valid_graph_dict()
    g["transitions"][0]["guard"] = {"isBoss": True}
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="unknown guard operator"):
        validate_flow_graph(graph)


def test_flow_unreachable_state() -> None:
    g = _valid_graph_dict()
    g["transitions"] = [g["transitions"][0]]
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="unreachable"):
        validate_flow_graph(graph)


def test_flow_duplicate_keys() -> None:
    g = _valid_graph_dict()
    g["states"][1]["key"] = "draft"
    graph = FlowGraph.model_validate(g)
    with pytest.raises(FlowValidationError, match="duplicate"):
        validate_flow_graph(graph)


def test_flow_no_states() -> None:
    graph = FlowGraph(states=[])
    with pytest.raises(FlowValidationError, match="no states"):
        validate_flow_graph(graph)


def test_flow_diamond_reconverges_ok() -> None:
    """Accept two paths into the same state, which the BFS visits twice."""
    g = {
        "states": [
            {"key": "draft", "label": {"de": "E"}, "isInitial": True},
            {"key": "a", "label": {"de": "A"}},
            {"key": "b", "label": {"de": "B"}},
            {"key": "done", "label": {"de": "D"}},
        ],
        "transitions": [
            {"from": "draft", "to": "a"},
            {"from": "draft", "to": "b"},
            {"from": "a", "to": "done"},
            {"from": "b", "to": "done"},
        ],
    }
    validate_flow_graph(FlowGraph.model_validate(g))


def test_form_field_explicit_none_jsonlogic_ok() -> None:
    f = FormFieldDef.model_validate(
        {"key": "a", "type": "text", "label": {"de": "x"}, "visibleIf": None, "compute": None}
    )
    assert f.visible_if is None


def test_vote_config_defaults_and_alias() -> None:
    v = VoteConfig.model_validate(
        {
            "options": ["yes", "no", "abstain"],
            "majorityRule": "two_thirds",
            "quorum": {"type": "count", "value": 7},
        }
    )
    assert v.majority_rule == "two_thirds"
    assert v.tie_break == "rejected"
    assert v.quorum == Quorum(type="count", value=7)
    assert v.model_dump(by_alias=True)["abstainCountsQuorum"] is True


def test_vote_config_too_few_options() -> None:
    with pytest.raises(ValidationError):
        VoteConfig.model_validate({"options": ["yes"], "majorityRule": "simple"})


def test_vote_config_duplicate_options() -> None:
    with pytest.raises(ValidationError):
        VoteConfig.model_validate({"options": ["yes", "yes"], "majorityRule": "simple"})


def test_notification_rule_ok() -> None:
    r = NotificationRule.model_validate(
        {
            "event": "status_changed",
            "recipients": [{"kind": "group", "ref": "stupa"}, {"kind": "applicant"}],
            "templateKey": "status_update",
        }
    )
    assert r.enabled is True
    assert r.template_key == "status_update"


def test_notification_recipient_ref_rules() -> None:
    with pytest.raises(ValidationError):
        NotificationRule.model_validate(
            {"event": "status_changed", "recipients": [{"kind": "group"}], "templateKey": "t"}
        )
    with pytest.raises(ValidationError):
        NotificationRule.model_validate(
            {
                "event": "status_changed",
                "recipients": [{"kind": "applicant", "ref": "x"}],
                "templateKey": "t",
            }
        )


def test_notification_unknown_event_rejected() -> None:
    with pytest.raises(ValidationError):
        NotificationRule.model_validate(
            {"event": "meltdown", "recipients": [{"kind": "applicant"}], "templateKey": "t"}
        )


def test_webhook_config_ok() -> None:
    w = WebhookConfig.model_validate({"name": "buchhaltung", "url": "https://example.org/hook"})
    assert w.active is True
    assert str(w.url).startswith("https://")


def test_webhook_requires_url() -> None:
    with pytest.raises(ValidationError):
        WebhookConfig(name="x", url="not-a-url")  # type: ignore[arg-type]


def test_comparison_offers_alias() -> None:
    c = ComparisonOffers.model_validate(
        {"required": True, "minCount": 2, "thresholdAmount": "250.00", "as": "file"}
    )
    assert c.min_count == 2
    assert c.threshold_amount == Decimal("250.00")
    assert c.as_ == "file"
    assert c.model_dump(by_alias=True)["as"] == "file"


def test_export_json_schemas_keys_and_deterministic() -> None:
    """(spec 000644): the caller passes the models that a module owns."""
    schemas = export_json_schemas({"Extra": VoteConfig})
    assert set(schemas) == {
        "FormFieldDef",
        "FlowGraph",
        "VoteConfig",
        "NotificationRule",
        "WebhookConfig",
        "ComparisonOffers",
        "Extra",
    }
    assert export_json_schemas({"Extra": VoteConfig}) == schemas
    assert set(export_json_schemas()) == set(schemas) - {"Extra"}
    assert "isPromoted" in schemas["FormFieldDef"]["properties"]


def test_vote_state_gremium_source_budget_ok() -> None:
    g = _vote_graph_dict()
    g["states"][1]["config"] = {"gremiumSource": "budget"}
    g["transitions"][0]["actions"] = [{"type": "addToNextSession"}]
    validate_flow_graph(FlowGraph.model_validate(g))


@pytest.mark.parametrize(
    ("config", "match"),
    [
        ({"gremiumId": "g-1", "gremiumSource": "budget"}, "not both"),
        ({"gremiumSource": "type"}, "must be 'budget'"),
        ({"gremiumId": ""}, "requires config.gremiumId"),
        ({"gremiumId": 5}, "requires config.gremiumId"),
    ],
)
def test_vote_state_gremium_exactly_one(config: dict[str, Any], match: str) -> None:
    g = _vote_graph_dict()
    g["states"][1]["config"] = config
    with pytest.raises(FlowValidationError, match=match):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_initial_vote_state_cannot_use_the_budget() -> None:
    g = _vote_graph_dict()
    g["states"][0]["isInitial"] = False
    g["states"][1]["isInitial"] = True
    g["states"][1]["config"] = {"gremiumSource": "budget"}
    g["transitions"].append({"from": "voting", "to": "draft"})
    with pytest.raises(FlowValidationError, match="initial state"):
        validate_flow_graph(FlowGraph.model_validate(g))


@pytest.mark.parametrize(
    "action",
    [
        {"type": "assignBudget", "budgetId": "b-1"},
        {"type": "assignBudgetFromField", "field": "f"},
        {"type": "assignBudgetFromApplicantGremium"},
        {"type": "assignBudgetFromMap", "field": "f", "map": {"a": "b-1"}},
    ],
)
def test_assign_budget_into_a_budget_vote_state_rejected(action: dict[str, Any]) -> None:
    """Reject a cost-center action into a budget vote state, but not into a fixed-Gremium one.

    Into a vote state with a fixed Gremium the action stays valid.
    """
    g = _vote_graph_dict()
    g["states"][1]["config"] = {"gremiumSource": "budget"}
    g["transitions"][0]["actions"] = [action]
    with pytest.raises(FlowValidationError, match="earlier transition"):
        validate_flow_graph(FlowGraph.model_validate(g))
    g["states"][1]["config"] = {"gremiumId": "g-1"}
    validate_flow_graph(FlowGraph.model_validate(g))


def test_add_to_next_session_with_gremium_into_a_budget_vote_state_rejected() -> None:
    g = _vote_graph_dict()
    g["states"][1]["config"] = {"gremiumSource": "budget"}
    g["transitions"][0]["actions"] = [{"type": "addToNextSession", "gremiumId": "g-1"}]
    with pytest.raises(FlowValidationError, match="must not name a gremiumId"):
        validate_flow_graph(FlowGraph.model_validate(g))


def test_vote_gremium_recipient_only_into_a_vote_state() -> None:
    """Allow ``voteGremium`` into a vote state only, because the snapshot is gone after it."""
    notify = {"type": "notify", "recipients": [{"kind": "voteGremium"}]}
    g = _vote_graph_dict()
    g["transitions"][0]["actions"] = [notify]
    validate_flow_graph(FlowGraph.model_validate(g))
    g["transitions"][1]["actions"] = [notify]
    with pytest.raises(FlowValidationError, match="voteGremium"):
        validate_flow_graph(FlowGraph.model_validate(g))
