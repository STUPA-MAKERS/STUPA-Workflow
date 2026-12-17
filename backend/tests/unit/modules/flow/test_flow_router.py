"""Tests for the flow router wiring — fail-closed auth and problem+json.

`dependency_overrides` replaces the service. The integration suite covers the DB paths.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import get_current_applicant, get_current_principal
from app.main import create_app
from app.modules.applications.access import require_app_applicant
from app.modules.applications.decision import DecisionIn
from app.modules.auth.principal import Principal
from app.modules.flow import router as flow_router
from app.modules.flow.dispatch import NullActionDispatcher
from app.modules.flow.router import (
    get_action_dispatcher,
    get_flow_service,
)
from app.modules.flow.schemas import TransitionOut, TransitionResult, offered_on
from app.modules.flow.service import FlowService
from app.shared.errors import ForbiddenError


class _FakeService:
    def __init__(self) -> None:
        """Record the `allow_unconfirmed` value of each call; every route passes False."""
        self.fired: dict[str, object] | None = None
        self.allow_unconfirmed: list[bool] = []
        self.force_reasons: list[tuple[str, str | None]] = []
        self.force_decisions: list[object] = []

    async def available_transitions(
        self,
        application_id,
        principal,
        *,
        allow_unconfirmed=True,
    ):
        self.allow_unconfirmed.append(allow_unconfirmed)
        return [
            TransitionOut(
                id=uuid4(),
                fromStateId=uuid4(),
                toStateId=uuid4(),
                label={"de": "Einreichen"},
            )
        ]

    async def fire(
        self,
        application_id,
        transition_id,
        principal,
        *,
        note=None,
        meeting_id=None,
        non_public=False,
        allow_unconfirmed=True,
        decision=None,
    ):
        self.allow_unconfirmed.append(allow_unconfirmed)
        self.fired = {
            "application_id": application_id,
            "transition_id": transition_id,
            "principal": principal,
            "note": note,
            "meeting_id": meeting_id,
            "non_public": non_public,
            "decision": decision,
        }
        return TransitionResult(
            newStateId=uuid4(), statusEventId=uuid4(), dispatchedActions=["notify"]
        )

    async def available_applicant_transitions(
        self,
        application_id,
        *,
        allow_unconfirmed=True,
    ):
        self.allow_unconfirmed.append(allow_unconfirmed)
        return [
            TransitionOut(id=uuid4(), fromStateId=uuid4(), toStateId=uuid4(), label={"de": "OK"})
        ]

    async def fire_as_applicant(
        self,
        application_id,
        transition_id,
        *,
        note=None,
        allow_unconfirmed=True,
    ):
        self.allow_unconfirmed.append(allow_unconfirmed)
        self.fired = {
            "application_id": application_id,
            "transition_id": transition_id,
            "note": note,
        }
        return TransitionResult(newStateId=uuid4(), statusEventId=uuid4(), dispatchedActions=[])

    async def list_states(self, application_id, *, allow_unconfirmed=True):
        self.allow_unconfirmed.append(allow_unconfirmed)
        return []

    async def force_status(
        self,
        application_id,
        target_state_id,
        principal,
        *,
        reason,
        note=None,
        decision=None,
        allow_unconfirmed=True,
    ):
        self.allow_unconfirmed.append(allow_unconfirmed)
        self.force_reasons.append((reason, note))
        self.force_decisions.append(decision)
        return TransitionResult(
            newStateId=target_state_id, statusEventId=uuid4(), dispatchedActions=[]
        )


@pytest.fixture
def fake_service() -> _FakeService:
    return _FakeService()


class _ReadGate:
    """Stand-in for `resolve_app_read` in the flow router.

    It records each checked application and raises 403 when `deny` is set.
    """

    def __init__(self) -> None:
        self.checked: list[object] = []
        self.deny = False

    async def __call__(self, _db, application_id, principal, applicant):
        assert principal is not None
        assert applicant is None
        self.checked.append(application_id)
        if self.deny:
            raise ForbiddenError("no read access")


@pytest.fixture
def read_gate(monkeypatch: pytest.MonkeyPatch) -> _ReadGate:
    gate = _ReadGate()
    monkeypatch.setattr(flow_router, "resolve_app_read", gate)
    return gate


@pytest.fixture
def app(fake_service: _FakeService, read_gate: _ReadGate) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_flow_service] = lambda: fake_service
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _as_principal(app: FastAPI, *perms: str) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="mgr", permissions=set(perms)
    )
    app.dependency_overrides[get_current_applicant] = lambda: None


def test_list_transitions_requires_auth_401(client: TestClient) -> None:
    assert client.get(f"/api/applications/{uuid4()}/transitions").status_code == 401


def test_list_transitions_missing_perm_403(app: FastAPI, client: TestClient) -> None:
    """Answer 403 for a principal with read but not the transition permission."""
    _as_principal(app, "org.application.view")
    r = client.get(f"/api/applications/{uuid4()}/transitions")
    assert r.status_code == 403
    assert r.headers["content-type"] == "application/problem+json"


def test_list_transitions_ok(app: FastAPI, client: TestClient, fake_service: _FakeService) -> None:
    """List the transitions and hide an unconfirmed guest application."""
    _as_principal(app, "org.application.status.change")
    r = client.get(f"/api/applications/{uuid4()}/transitions")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert fake_service.allow_unconfirmed == [False]


def test_list_transitions_keeps_the_offered_ones(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """(spec 002931): ``orderStatus`` keeps the transitions with the setting.

    Any key of the configured list passes (spec 003035); a key that no list can hold is 422.
    """
    _as_principal(app, "org.application.status.change")
    url = f"/api/applications/{uuid4()}/transitions"
    assert client.get(url, params={"orderStatus": "delivered"}).json() == []
    assert client.get(url, params={"orderStatus": "paid"}).json() == []
    assert client.get(url, params={"orderStatus": "Paid!"}).status_code == 422


def test_the_offer_of_a_status_change_of_a_bestellung() -> None:
    """(spec 002931): a flow with the setting, one without, and no right."""

    def out(offer: str | None) -> TransitionOut:
        return TransitionOut.model_validate(
            {
                "id": str(uuid4()),
                "fromStateId": str(uuid4()),
                "toStateId": str(uuid4()),
                "label": {"de": "Weiter"},
                "offerOnOrderStatus": offer,
            }
        )

    with_setting = [out("delivered"), out("ordered"), out(None)]
    assert offered_on(with_setting, "delivered") == [with_setting[0]]
    assert offered_on(with_setting, "ordered") == [with_setting[1]]
    assert offered_on([out(None), out(None)], "delivered") == []
    assert offered_on([], "delivered") == []


def test_fire_requires_auth_401(client: TestClient) -> None:
    r = client.post(f"/api/applications/{uuid4()}/transition", json={"transitionId": str(uuid4())})
    assert r.status_code == 401


def test_fire_ok_passes_note(app: FastAPI, client: TestClient, fake_service: _FakeService) -> None:
    _as_principal(app, "org.application.status.change")
    app_id, transition_id = uuid4(), uuid4()
    r = client.post(
        f"/api/applications/{app_id}/transition",
        json={"transitionId": str(transition_id), "note": "freigegeben"},
    )
    assert r.status_code == 200
    assert r.json()["dispatchedActions"] == ["notify"]
    assert fake_service.fired is not None
    assert fake_service.fired["application_id"] == app_id
    assert fake_service.fired["transition_id"] == transition_id
    assert fake_service.fired["note"] == "freigegeben"
    assert fake_service.allow_unconfirmed == [False]


def test_fire_passes_meeting_and_visibility(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.status.change")
    meeting_id = uuid4()
    r = client.post(
        f"/api/applications/{uuid4()}/transition",
        json={
            "transitionId": str(uuid4()),
            "meetingId": str(meeting_id),
            "nonPublic": True,
        },
    )
    assert r.status_code == 200
    assert fake_service.fired is not None
    assert fake_service.fired["meeting_id"] == meeting_id
    assert fake_service.fired["non_public"] is True


def test_fire_without_meeting_defaults(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.status.change")
    r = client.post(
        f"/api/applications/{uuid4()}/transition",
        json={"transitionId": str(uuid4())},
    )
    assert r.status_code == 200
    assert fake_service.fired is not None
    assert fake_service.fired["meeting_id"] is None
    assert fake_service.fired["non_public"] is False


def test_fire_passes_the_decision(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The route hands the decision of the body to the engine."""
    _as_principal(app, "org.application.status.change")
    r = client.post(
        f"/api/applications/{uuid4()}/transition",
        json={
            "transitionId": str(uuid4()),
            "decision": {"approvedAmount": "900.00", "conditions": ["  Belege  "]},
        },
    )
    assert r.status_code == 200
    assert fake_service.fired is not None
    decision = fake_service.fired["decision"]
    assert str(decision.approved_amount) == "900.00"  # type: ignore[attr-defined]
    assert decision.conditions == ["Belege"]  # type: ignore[attr-defined]


def test_fire_refuses_a_bad_decision_422(app: FastAPI, client: TestClient) -> None:
    """An empty condition or an unknown key is a 422 before the engine runs."""
    _as_principal(app, "org.application.status.change")
    for decision in ({"conditions": ["  "]}, {"approvedAmount": "1", "extra": 1}):
        r = client.post(
            f"/api/applications/{uuid4()}/transition",
            json={"transitionId": str(uuid4()), "decision": decision},
        )
        assert r.status_code == 422


def test_fire_rejects_bad_body_422(app: FastAPI, client: TestClient) -> None:
    _as_principal(app, "org.application.status.change")
    r = client.post(f"/api/applications/{uuid4()}/transition", json={"transitionId": "not-a-uuid"})
    assert r.status_code == 422


def test_list_applicant_transitions_ok(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """List the applicant transitions through a magic link."""
    app_id = uuid4()
    app.dependency_overrides[require_app_applicant] = lambda: SimpleNamespace(application_id=app_id)
    r = client.get(f"/api/applications/{app_id}/applicant-transitions")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert fake_service.allow_unconfirmed == [False]


def test_fire_applicant_transition_ok(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    app_id, transition_id = uuid4(), uuid4()
    app.dependency_overrides[require_app_applicant] = lambda: SimpleNamespace(application_id=app_id)
    r = client.post(
        f"/api/applications/{app_id}/applicant-transition",
        json={"transitionId": str(transition_id), "note": "los"},
    )
    assert r.status_code == 200
    assert fake_service.fired is not None
    assert fake_service.fired["application_id"] == app_id
    assert fake_service.fired["note"] == "los"
    assert fake_service.allow_unconfirmed == [False]


def test_fire_applicant_transition_refuses_a_decision(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The applicant never sets a decision (422 `decision_not_allowed`)."""
    app_id = uuid4()
    app.dependency_overrides[require_app_applicant] = lambda: SimpleNamespace(application_id=app_id)
    r = client.post(
        f"/api/applications/{app_id}/applicant-transition",
        json={"transitionId": str(uuid4()), "decision": {"conditions": ["x"]}},
    )
    assert r.status_code == 422
    assert r.json()["code"] == "decision_not_allowed"
    assert fake_service.fired is None


def test_force_routes_hide_unconfirmed(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The force-status picker and the force call pass `allow_unconfirmed=False`."""
    _as_principal(app, "org.application.status.force")
    app_id = uuid4()
    assert client.get(f"/api/applications/{app_id}/flow-states").status_code == 200
    r = client.post(
        f"/api/applications/{app_id}/force-status",
        json={"stateId": str(uuid4()), "reason": "error_correction", "note": "Korrektur"},
    )
    assert r.status_code == 200
    assert fake_service.allow_unconfirmed == [False, False]
    assert fake_service.force_decisions == [None]


def test_force_route_passes_the_decision(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """(spec 001653): the force call carries the approved amount to the service."""
    _as_principal(app, "org.application.status.force")
    r = client.post(
        f"/api/applications/{uuid4()}/force-status",
        json={
            "stateId": str(uuid4()),
            "reason": "outside_decision",
            "decision": {"approvedAmount": "80.00"},
        },
    )
    assert r.status_code == 200
    decision = fake_service.force_decisions[0]
    assert isinstance(decision, DecisionIn)
    assert decision.approved_amount == Decimal("80.00")


def test_di_factories_build_real_objects() -> None:
    assert isinstance(get_action_dispatcher(), NullActionDispatcher)
    dispatcher = NullActionDispatcher()
    publisher = object()
    service = get_flow_service(
        session=object(),  # type: ignore[arg-type]
        dispatcher=dispatcher,
        publisher=publisher,  # type: ignore[arg-type]
    )
    assert isinstance(service, FlowService)
    assert service.dispatcher is dispatcher
    assert service.publisher is publisher


def test_openapi_declares_flow_error_responses(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    get = spec["paths"]["/api/applications/{application_id}/transitions"]["get"]
    assert {"401", "403", "404"} <= set(get["responses"])
    post = spec["paths"]["/api/applications/{application_id}/transition"]["post"]
    assert {"400", "401", "403", "404", "409", "422"} <= set(post["responses"])
    assert "application/problem+json" in post["responses"]["409"]["content"]


def test_transition_routes_check_read_access(
    app: FastAPI, client: TestClient, fake_service: _FakeService, read_gate: _ReadGate
) -> None:
    """A holder of the status change key lists and fires only on a readable application."""
    _as_principal(app, "org.application.status.change")
    app_id = uuid4()
    assert client.get(f"/api/applications/{app_id}/transitions").status_code == 200
    assert read_gate.checked == [app_id]

    read_gate.deny = True
    r = client.get(f"/api/applications/{app_id}/transitions")
    assert r.status_code == 403
    assert r.headers["content-type"] == "application/problem+json"
    r = client.post(f"/api/applications/{app_id}/transition", json={"transitionId": str(uuid4())})
    assert r.status_code == 403
    assert fake_service.fired is None


def test_force_routes_check_read_access(
    app: FastAPI, client: TestClient, fake_service: _FakeService, read_gate: _ReadGate
) -> None:
    _as_principal(app, "org.application.status.force")
    read_gate.deny = True
    app_id = uuid4()
    assert client.get(f"/api/applications/{app_id}/flow-states").status_code == 403
    r = client.post(
        f"/api/applications/{app_id}/force-status",
        json={"stateId": str(uuid4()), "reason": "error_correction", "note": "Korrektur"},
    )
    assert r.status_code == 403
    assert fake_service.allow_unconfirmed == []


def test_force_status_needs_a_reason(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """(spec 001650): a reason is required, and `other` needs a note of 10 characters."""
    _as_principal(app, "org.application.status.force")
    url = f"/api/applications/{uuid4()}/force-status"
    state = str(uuid4())
    assert client.post(url, json={"stateId": state, "note": "Korrektur"}).status_code == 422
    assert client.post(url, json={"stateId": state, "reason": "nope"}).status_code == 422
    short = client.post(url, json={"stateId": state, "reason": "other", "note": " kurz     "})
    assert short.status_code == 422
    for body in (
        {"reason": "other", "note": "Ein langer Grund"},
        {"reason": "applicant_error"},
        {"reason": "outside_decision", "note": "  "},
    ):
        assert client.post(url, json={"stateId": state, **body}).status_code == 200
    assert fake_service.force_reasons == [
        ("other", "Ein langer Grund"),
        ("applicant_error", None),
        ("outside_decision", None),
    ]
