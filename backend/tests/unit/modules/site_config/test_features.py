"""Unit: the feature switches, their uses and the route table.

(spec 000756): each feature is on without an entry.
(spec 000760): `Rechnungen` is off while `Budget` is off and keeps its
stored switch.
(spec 000761): the uses of a feature by the flow and the Antragsarten.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.feature_routes import features_of_route
from app.modules.site_config.branding import Branding, PublicBranding
from app.modules.site_config.feature_uses import FeatureUse, flow_uses, type_uses, uses_of
from app.modules.site_config.features import (
    ALL_FEATURES,
    Feature,
    FeatureDisabledError,
    FeatureSwitches,
    enabled_features,
    switches_of,
)
from app.shared.config_schemas import FlowGraph


def test_a_configuration_without_feature_entries_reads_each_feature_on() -> None:
    on = ALL_FEATURES - {Feature.STAFF}
    assert enabled_features(switches_of(None)) == on
    assert enabled_features(Branding.model_validate({}).features) == on
    assert enabled_features(switches_of({"graph": False})) == on - {Feature.GRAPH}
    assert enabled_features(switches_of({"staff": True})) == ALL_FEATURES


def test_the_old_ticket_switch_is_dropped() -> None:
    """A stored configuration from before spec 003283 still loads."""
    assert enabled_features(switches_of({"tickets": False})) == ALL_FEATURES - {Feature.STAFF}
    assert "tickets" not in FeatureSwitches.model_validate({"tickets": True}).model_dump()


def test_an_unknown_feature_key_is_refused() -> None:
    with pytest.raises(ValidationError):
        FeatureSwitches.model_validate({"wiki": False})


def test_invoices_are_off_while_budget_is_off_and_keep_their_switch() -> None:
    switches = FeatureSwitches(budget=False)
    assert switches.invoices is True
    assert enabled_features(switches) == ALL_FEATURES - {
        Feature.BUDGET,
        Feature.INVOICES,
        Feature.ORDERS,
        Feature.STAFF,
    }
    back_on = switches.model_copy(update={"budget": True})
    assert Feature.INVOICES in enabled_features(back_on)


def test_the_public_branding_leaves_the_stored_switches_out() -> None:
    dumped = PublicBranding.model_validate({"features": {"todos": False}}).model_dump(by_alias=True)
    assert "features" not in dumped


def test_the_error_names_the_features_and_the_code() -> None:
    err = FeatureDisabledError(frozenset({Feature.VOTING, Feature.MEETINGS}))
    assert (err.status, err.code) == (404, "feature_disabled")
    assert "meetings, voting" in (err.detail or "")


def _graph() -> FlowGraph:
    return FlowGraph.model_validate(
        {
            "states": [
                {"key": "eingang", "label": {"de": "Eingang"}, "isInitial": True},
                {
                    "key": "abstimmung",
                    "label": {"en": "Vote"},
                    "kind": "vote",
                    "config": {"teamsource": "budget"},
                },
                {"key": "wahl", "label": {}, "kind": "vote", "config": {"teamId": "x"}},
                {"key": "ende", "label": {"de": "Ende"}},
            ],
            "transitions": [
                {
                    "from": "eingang",
                    "to": "abstimmung",
                    "actions": [
                        {"type": "assignBudget"},
                        {"type": "addToNextSession"},
                        {"type": "notify"},
                    ],
                },
                {"from": "abstimmung", "to": "ende", "branch": "pass"},
            ],
        }
    )


def test_the_flow_uses_name_states_and_transitions() -> None:
    assert flow_uses(_graph()) == (
        FeatureUse(Feature.VOTING, "state", "Vote"),
        FeatureUse(Feature.BUDGET, "state", "Vote"),
        FeatureUse(Feature.VOTING, "state", "wahl"),
        FeatureUse(Feature.MEETINGS, "transition", "Eingang → Vote"),
        FeatureUse(Feature.BUDGET, "transition", "Eingang → Vote"),
    )
    assert flow_uses(None) == ()


def test_the_type_uses_name_each_type_with_a_budget() -> None:
    assert type_uses([{"de": "Finanzantrag"}, None]) == (
        FeatureUse(Feature.BUDGET, "type", "Finanzantrag"),
        FeatureUse(Feature.BUDGET, "type", "?"),
    )


def test_uses_of_keeps_the_uses_of_the_given_features() -> None:
    uses = flow_uses(_graph())
    assert uses_of(uses, frozenset({Feature.MEETINGS})) == (
        FeatureUse(Feature.MEETINGS, "transition", "Eingang → Vote"),
    )
    assert uses_of(uses, frozenset()) == ()
    assert uses[0].as_error() == {"field": "voting", "msg": "state:Vote"}


@pytest.mark.parametrize(
    ("template", "features"),
    [
        ("/api/todos/boards/{board_id}", {Feature.TODOS}),
        ("/api/ws/todos", {Feature.TODOS}),
        ("/api/calendar/{token}.ics", {Feature.CALENDAR}),
        ("/api/push/actions/{token}", {Feature.PUSH}),
        ("/api/paperless/search", {Feature.PAPERLESS}),
        ("/api/admin/paperless/test", {Feature.PAPERLESS}),
        (
            "/api/meetings/{meeting_id}/documents/paperless",
            {Feature.MEETINGS, Feature.PAPERLESS},
        ),
        ("/api/admin/calendars", {Feature.CALENDAR}),
        ("/api/public/calendar.ics", {Feature.CALENDAR, Feature.PUBLIC}),
        ("/api/meetings", {Feature.MEETINGS}),
        ("/api/ws/meetings/{meeting_id}/projector", {Feature.MEETINGS}),
        ("/api/public/meetings/{code}", {Feature.MEETINGS}),
        (
            "/api/public/protocols/{protocol_id}/images/{image_id}",
            {Feature.MEETINGS, Feature.PUBLIC},
        ),
        ("/api/public/teams", {Feature.MEETINGS, Feature.PUBLIC}),
        ("/api/public/decisions", {Feature.MEETINGS, Feature.PUBLIC}),
        ("/api/delegations/substitutes", {Feature.MEETINGS}),
        ("/api/admin/meeting-settings", {Feature.MEETINGS}),
        ("/api/teams/{team_id}/meeting-defaults", {Feature.MEETINGS}),
        ("/api/teams/{team_id}/attendance/{principal_id}", {Feature.MEETINGS}),
        ("/api/votes/{vote_id}/ballot", {Feature.VOTING}),
        ("/api/applications/{application_id}/votes", {Feature.VOTING}),
        ("/api/meetings/{meeting_id}/votes/{vote_id}/open", {Feature.MEETINGS, Feature.VOTING}),
        ("/api/public/meetings/{code}/votes", {Feature.MEETINGS, Feature.VOTING}),
        ("/api/protocols/{protocol_id}/votes", {Feature.MEETINGS, Feature.VOTING}),
        ("/api/delegations/votes/{vote_id}", {Feature.MEETINGS, Feature.VOTING}),
        ("/api/budgets/{budget_id}/fiscal-years", {Feature.BUDGET}),
        ("/api/budget/export.xlsx", {Feature.BUDGET}),
        ("/api/budget-expenses/{expense_id}", {Feature.BUDGET}),
        ("/api/budget-transfers", {Feature.BUDGET}),
        ("/api/budget-plan-versions/{version_id}/state", {Feature.BUDGET}),
        (
            "/api/budget-plan-versions/{version_id}/steps/next/request",
            {Feature.BUDGET, Feature.VOTING, Feature.MEETINGS},
        ),
        ("/api/expenses/export.xlsx", {Feature.BUDGET}),
        ("/api/applications/{application_id}/assign-budget", {Feature.BUDGET}),
        ("/api/invoices/{invoice_id}/file", {Feature.INVOICES}),
        ("/api/invoices/{invoice_id}/orders", {Feature.INVOICES, Feature.ORDERS}),
        ("/api/orders", {Feature.ORDERS}),
        ("/api/events", {Feature.EVENTS}),
        ("/api/events/{event_id}/status", {Feature.EVENTS}),
        ("/api/orders/{order_id}/attachments/{attachment_id}", {Feature.ORDERS}),
        ("/api/applications/{application_id}/orders", {Feature.ORDERS}),
        ("/api/activity", {Feature.ACTIVITY}),
        ("/api/activity/seen", {Feature.ACTIVITY}),
        ("/api/navigation/status", set()),
        ("/api/graph", {Feature.GRAPH}),
        ("/api/media/documents/{document_id}", {Feature.MEETINGS}),
        ("/api/media/documents/{document_id}/info", {Feature.MEETINGS}),
        ("/api/media/images/{image_id}", set()),
        ("/api/applications/{application_id}", set()),
        ("/api/applications/{application_id}/transition", set()),
        ("/api/teams/{team_id}/decisions", {Feature.VOTING}),
        ("/api/teams/{team_id}/members", set()),
        ("/api/teams", set()),
        ("/api/admin/features", set()),
        ("/api/admin/help", set()),
        ("/api/site-config", set()),
        ("/api/search", set()),
        ("", set()),
    ],
)
def test_the_route_table_names_the_features_of_a_route(
    template: str, features: set[Feature]
) -> None:
    assert features_of_route(template) == features


def test_every_route_of_the_app_is_in_the_expected_feature() -> None:
    """Each route of the app maps to the feature that its first path segment names.

    A new route under a known segment gets the gate without a new entry, and a new
    segment shows up here.
    """
    from app.main import create_app

    by_feature = {
        feature: sorted(
            path for path in create_app().openapi()["paths"] if feature in features_of_route(path)
        )
        for feature in Feature
    }
    assert all(by_feature.values())
    assert all(p.startswith("/api/invoices") for p in by_feature[Feature.INVOICES])
    assert all(
        p.startswith("/api/orders") or p.endswith("/orders") for p in by_feature[Feature.ORDERS]
    )
    assert all(p.startswith("/api/events") for p in by_feature[Feature.EVENTS])
    assert all(p.startswith("/api/activity") for p in by_feature[Feature.ACTIVITY])
    assert all(p.startswith("/api/graph") for p in by_feature[Feature.GRAPH])
    assert by_feature[Feature.PAPERLESS]
    assert all(
        p.startswith(("/api/paperless", "/api/admin/paperless"))
        or p == "/api/meetings/{meeting_id}/documents/paperless"
        for p in by_feature[Feature.PAPERLESS]
    )
    assert all(p.startswith("/api/public/") for p in by_feature[Feature.PUBLIC])
    assert not any(p.startswith("/api/public/meetings") for p in by_feature[Feature.PUBLIC])
    assert all(p.startswith(("/api/todos", "/api/ws/todos")) for p in by_feature[Feature.TODOS])
