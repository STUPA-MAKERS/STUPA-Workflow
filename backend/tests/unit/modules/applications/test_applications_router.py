"""Router tests for applications: endpoint wiring without a database.

A `dependency_overrides` entry replaces the auth dependencies for principal and
applicant and the `ApplicationsService` with fakes. The integration suite covers the
real database paths.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import get_current_applicant, get_current_principal
from app.main import create_app
from app.modules.applications.router import (
    get_applications_service,
    get_comment_mail_sender,
    get_magic_link_sender,
)
from app.modules.applications.schemas import (
    ApplicationListItem,
    ApplicationOut,
    CommentOut,
    StateOut,
    TimelineEventOut,
    VersionOut,
)
from app.modules.applications.type_audience import get_type_gate
from app.modules.auth.people import PersonRef
from app.modules.auth.principal import Applicant, Principal
from app.modules.files.schemas import MessageAttachmentOut
from app.shared.paging import Page

_NOW = datetime(2026, 6, 5, tzinfo=UTC)


class _FakeApp:
    def __init__(self, app_id: UUID) -> None:
        self.id = app_id


def _state() -> StateOut:
    return StateOut(
        id=uuid4(), key="draft", label={"de": "Entwurf"}, color="#4a90d9", editAllowed=True
    )


def _out(app_id: UUID, *, with_pii: bool) -> ApplicationOut:
    return ApplicationOut(
        id=app_id,
        typeId=uuid4(),
        state=_state(),
        teamId=None,
        amount=Decimal("10.00"),
        currency="EUR",
        data={"title": "X"},
        version=1,
        lang="de",
        createdAt=_NOW,
        updatedAt=_NOW,
        applicant=None,
    )


class _FakeAuditResult:
    def scalar_one_or_none(self) -> None:
        return None


class _FakeAuditSession:
    """Minimal session for the audit hook of the export endpoints, without database access."""

    def __init__(self) -> None:
        self.entries: list[Any] = []
        self.committed = False

    async def execute(self, _stmt: object) -> _FakeAuditResult:
        return _FakeAuditResult()

    def add(self, obj: object) -> None:
        self.entries.append(obj)

    async def flush(self) -> None:
        pass

    async def commit(self) -> None:
        self.committed = True

    async def scalar(self, _stmt: object) -> None:
        """Return None: `can_read_pii` asks for `created_by`, and the fake has no creator."""
        return None


class _FakeService:
    def __init__(self) -> None:
        self.created: object | None = None
        self.created_actor: str | None = None
        self.created_email_confirmed: bool | None = None
        self.last_include_pii: bool | None = None
        self.comment_args: dict[str, object] | None = None
        self.comment_write_args: dict[str, object] | None = None
        self.session = _FakeAuditSession()
        self.added_mentions: list[UUID] = []

    async def create(
        self,
        payload,
        *,
        actor="applicant",
        dispatcher=None,
        email_confirmed=None,
        draft_pepper=None,
    ):
        self.created = payload
        self.created_draft_pepper = draft_pepper
        self.created_actor = actor
        self.created_dispatcher = dispatcher
        self.created_email_confirmed = email_confirmed
        return _FakeApp(uuid4()), str(payload.applicant_email)

    async def get(
        self,
        application_id,
        *,
        include_pii,
        requester_sub=None,
        requester_can_manage=False,
        requester_edits_any=False,
        allow_unconfirmed=True,
        strip_pii_fields=False,
        applicant_view=False,
        magic_link_view=False,
        observer=False,
    ):
        self.last_requester_edits_any = requester_edits_any
        self.last_applicant_view = applicant_view
        self.last_include_pii = include_pii
        self.last_strip_pii_fields = strip_pii_fields
        self.last_allow_unconfirmed = allow_unconfirmed
        return _out(application_id, with_pii=include_pii)

    async def patch(
        self,
        application_id,
        data,
        *,
        changed_by,
        bypass_state_lock=False,
        allow_unconfirmed=True,
        preserve_pii=False,
    ):
        self.last_bypass_state_lock = bypass_state_lock
        self.last_preserve_pii = preserve_pii
        return _out(application_id, with_pii=False)

    async def delete(self, application_id, *, actor=None):
        self.deleted = application_id
        self.deleted_actor = actor

    async def set_archived(self, application_id, *, archived, actor=None, strip_pii_fields=False):
        self.archived_call = (application_id, archived, actor)
        self.archived_strip = strip_pii_fields
        return _out(application_id, with_pii=False)

    async def timeline(
        self,
        application_id,
        *,
        allow_unconfirmed=True,
        applicant_view=False,
        magic_link_view=False,
    ):
        self.timeline_applicant_view = applicant_view
        self.timeline_magic_link_view = magic_link_view
        return [
            TimelineEventOut(
                fromStateId=None, toStateId=uuid4(), actor="applicant", at=_NOW, note=None
            )
        ]

    async def versions(
        self,
        application_id,
        *,
        allow_unconfirmed=True,
        applicant_view=False,
        magic_link_view=False,
        strip_pii=False,
    ):
        self.versions_magic_link_view = magic_link_view
        self.versions_allow_unconfirmed = allow_unconfirmed
        self.versions_applicant_view = applicant_view
        self.versions_strip_pii = strip_pii
        return [VersionOut(version=1, data={"title": "X"}, diff=None, changedBy="x", at=_NOW)]

    async def list_applications(self, **kwargs):
        self.list_kwargs = kwargs
        item = ApplicationListItem(
            id=uuid4(), typeId=uuid4(), state=_state(), createdAt=_NOW, updatedAt=_NOW
        )
        return Page(items=[item], total=1, limit=kwargs["limit"], offset=kwargs["offset"])

    async def name_maps(self, locale="de"):
        self.name_maps_called = True
        return {}, {}

    async def add_comment(
        self,
        application_id,
        *,
        author,
        author_kind,
        body,
        visibility,
        allow_unconfirmed=True,
        attachment_ids=(),
        draft_token=None,
        pepper="",
        mentions=(),
        may_mention=False,
    ):
        self.comment_args = {
            "author": author,
            "author_kind": author_kind,
            "visibility": visibility,
        }
        self.comment_mentions = (list(mentions), may_mention)
        self.added_mentions = list(mentions)
        self.comment_files = (list(attachment_ids), draft_token, pepper)
        return CommentOut(
            id=uuid4(),
            author=author,
            authorKind=author_kind,
            body=body,
            visibility=visibility,
            at=_NOW,
            attachments=[
                MessageAttachmentOut(
                    id=aid,
                    filename=f"f{i}.pdf",
                    mime="application/pdf",
                    size=1,
                    scan_state="scanning",
                )
                for i, aid in enumerate(attachment_ids)
            ],
        )

    async def mentionable(self, application_id):
        self.mentionable_for = application_id
        return [PersonRef(principal_id=uuid4(), display_name="Ada")]

    async def list_comments(
        self,
        application_id,
        *,
        include_internal,
        allow_unconfirmed=True,
        viewer_sub=None,
        viewer_is_applicant=False,
        applicant_view=False,
    ):
        self.last_include_internal = include_internal
        self.last_comments_applicant_view = applicant_view
        self.last_viewer_sub = viewer_sub
        self.last_viewer_is_applicant = viewer_is_applicant
        return []

    async def update_comment(
        self,
        application_id,
        comment_id,
        *,
        body,
        actor,
        viewer_sub,
        viewer_is_applicant,
        can_manage,
        allow_unconfirmed=True,
        mentions=None,
        may_mention=False,
    ):
        self.comment_write_args = {
            "comment_id": comment_id,
            "actor": actor,
            "viewer_sub": viewer_sub,
            "viewer_is_applicant": viewer_is_applicant,
            "can_manage": can_manage,
        }
        self.comment_write_mentions = (mentions, may_mention)
        self.added_mentions = list(mentions or [])
        return CommentOut(
            id=comment_id,
            author=viewer_sub,
            authorKind="principal" if viewer_sub else "applicant",
            body=body,
            visibility="internal",
            at=_NOW,
        )

    async def delete_comment(
        self,
        application_id,
        comment_id,
        *,
        actor,
        viewer_sub,
        viewer_is_applicant,
        can_manage,
        allow_unconfirmed=True,
        files=None,
    ):
        self.comment_write_args = {
            "comment_id": comment_id,
            "actor": actor,
            "viewer_sub": viewer_sub,
            "viewer_is_applicant": viewer_is_applicant,
            "can_manage": can_manage,
            "files": files,
        }


@pytest.fixture
def fake_service() -> _FakeService:
    return _FakeService()


@pytest.fixture
def sent() -> list[tuple[str, UUID]]:
    return []


@pytest.fixture
def app(fake_service: _FakeService, sent: list[tuple[str, UUID]]) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_applications_service] = lambda: fake_service
    application.dependency_overrides[get_type_gate] = lambda: _open_gate

    async def _no_mail(settings, email, application_id, pool):
        sent.append((email, application_id))

    async def _no_comment_mail(*args):
        """Replace the comment-mail background task, which needs a DB."""
        pass

    application.dependency_overrides[get_magic_link_sender] = lambda: _no_mail
    application.dependency_overrides[get_comment_mail_sender] = lambda: _no_comment_mail
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _as_principal(app: FastAPI, *perms: str) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="admin", permissions=set(perms)
    )
    app.dependency_overrides[get_current_applicant] = lambda: None


def _as_applicant(app: FastAPI, application_id: UUID) -> None:
    app.dependency_overrides[get_current_principal] = lambda: None
    app.dependency_overrides[get_current_applicant] = lambda: Applicant(
        application_id=str(application_id),
    )


def _create_body() -> dict[str, Any]:
    return {
        "typeId": str(uuid4()),
        "data": {"title": "Mein Antrag"},
        "applicantEmail": "a@example.org",
        "lang": "de",
    }


def test_create_application_201_and_enqueues_mail(
    client: TestClient, fake_service: _FakeService, sent: list[tuple[str, UUID]]
) -> None:
    """Create and enqueue the magic-link mail to the applicant address in the background."""
    r = client.post("/api/applications", json=_create_body())
    assert r.status_code == 201
    body = r.json()
    assert UUID(body["applicationId"])
    assert fake_service.created is not None
    assert sent and sent[0][0] == "a@example.org"


def test_create_application_rejects_bad_email_422(client: TestClient) -> None:
    body = _create_body() | {"applicantEmail": "not-an-email"}
    r = client.post("/api/applications", json=body)
    assert r.status_code == 422


def _login(app: FastAPI, **kw: object) -> None:
    """Set a logged-in principal for the ALTCHA exemption and identity derivation."""
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub=str(kw.get("sub", "u-1")),
        email=kw.get("email"),  # type: ignore[arg-type]
        display_name=kw.get("display_name"),  # type: ignore[arg-type]
        permissions=set(),
    )
    app.dependency_overrides[get_current_applicant] = lambda: None


def test_create_application_logged_in_skips_altcha_and_derives_identity(
    app: FastAPI, client: TestClient, fake_service: _FakeService, sent: list[tuple[str, UUID]]
) -> None:
    """Let a logged-in user omit applicantEmail and ALTCHA.

    The route hands the flow action dispatcher to the create, which starts the flow, and the
    account email confirms the submission at once.
    """
    _login(app, sub="u-7", email="user@example.org", display_name="Userin")
    body = {"typeId": str(uuid4()), "data": {"title": "Mein Antrag"}, "lang": "de"}
    r = client.post("/api/applications", json=body)
    assert r.status_code == 201
    assert fake_service.created.applicant_email == "user@example.org"  # type: ignore[union-attr]
    assert fake_service.created.applicant_name == "Userin"  # type: ignore[union-attr]
    assert fake_service.created_actor == "u-7"
    assert sent and sent[0][0] == "user@example.org"
    assert fake_service.created_dispatcher is not None
    assert fake_service.created_email_confirmed is True


def test_create_application_logged_in_explicit_email_on_behalf(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Let an explicit email win over the account and leave it unconfirmed.

    The account does not prove the other address.
    """
    _login(app, sub="verwalter", email="staff@example.org", display_name="Staff")
    body = _create_body() | {"applicantEmail": "applicant@example.org"}
    r = client.post("/api/applications", json=body)
    assert r.status_code == 201
    assert fake_service.created.applicant_email == "applicant@example.org"  # type: ignore[union-attr]
    assert fake_service.created_actor == "verwalter"
    assert fake_service.created_email_confirmed is False


def test_create_application_logged_in_same_email_other_case_is_confirmed(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _login(app, sub="u-8", email="User@Example.org", display_name="U")
    body = _create_body() | {"applicantEmail": "user@EXAMPLE.org"}
    r = client.post("/api/applications", json=body)
    assert r.status_code == 201
    assert fake_service.created_email_confirmed is True


def test_create_application_anonymous_is_unconfirmed(
    client: TestClient, fake_service: _FakeService
) -> None:
    r = client.post("/api/applications", json=_create_body())
    assert r.status_code == 201
    assert fake_service.created_email_confirmed is False


def test_create_application_oversize_payload_413(
    client: TestClient, fake_service: _FakeService
) -> None:
    """Answer 413 and never pass the payload on to the service."""
    body = _create_body() | {"data": {"blob": "x" * 200_000}}
    r = client.post("/api/applications", json=body)
    assert r.status_code == 413
    assert r.headers["content-type"] == "application/problem+json"
    assert fake_service.created is None


def test_get_application_principal_sees_pii(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view")
    app_id = uuid4()
    r = client.get(f"/api/applications/{app_id}")
    assert r.status_code == 200
    assert fake_service.last_include_pii is True
    assert fake_service.last_strip_pii_fields is False


def test_get_application_applicant_no_pii(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Let the applicant read the own isPII fields."""
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.get(f"/api/applications/{app_id}")
    assert r.status_code == 200
    assert fake_service.last_include_pii is False
    assert fake_service.last_strip_pii_fields is False


def test_get_application_requires_auth_401(client: TestClient) -> None:
    r = client.get(f"/api/applications/{uuid4()}")
    assert r.status_code == 401


def test_get_application_applicant_other_app_403(app: FastAPI, client: TestClient) -> None:
    _as_applicant(app, uuid4())
    r = client.get(f"/api/applications/{uuid4()}")
    assert r.status_code == 403


def test_patch_application_applicant_edit(app: FastAPI, client: TestClient) -> None:
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.patch(f"/api/applications/{app_id}", json={"data": {"title": "Neu"}})
    assert r.status_code == 200


def test_read_all_reads_any_application(app: FastAPI, client: TestClient) -> None:
    """Let `org.application.view_all` read any application without owner or manage."""
    _as_principal(app, "org.application.view_all")
    r = client.get(f"/api/applications/{uuid4()}")
    assert r.status_code == 200


def test_edit_any_bypasses_state_lock(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Let `org.application.edit_locked` write and lift the state lock."""
    _as_principal(app, "org.application.edit_locked")
    r = client.patch(f"/api/applications/{uuid4()}", json={"data": {"title": "X"}})
    assert r.status_code == 200
    assert fake_service.last_bypass_state_lock is True


def test_get_marks_edit_any_holder(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Tell the read that the reader holds `org.application.edit_locked`."""
    _as_principal(app, "org.application.view_all", "org.application.edit_locked")
    assert client.get(f"/api/applications/{uuid4()}").status_code == 200
    assert fake_service.last_requester_edits_any is True
    _as_principal(app, "org.application.view_all")
    assert client.get(f"/api/applications/{uuid4()}").status_code == 200
    assert fake_service.last_requester_edits_any is False


def test_delete_application_admin(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    app_id = uuid4()
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="a", roles=["admin"], permissions={"org.application.edit"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    r = client.delete(f"/api/applications/{app_id}")
    assert r.status_code == 204
    assert fake_service.deleted == app_id


def test_delete_application_permission_holder(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """A NON-admin role that holds ``org.application.delete`` may delete.

    The route gates on the permission and not on the literal ``admin`` role string,
    so the capability is delegable to any role.
    """
    app_id = uuid4()
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="office", roles=["office"], permissions={"org.application.delete"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    r = client.delete(f"/api/applications/{app_id}")
    assert r.status_code == 204
    assert fake_service.deleted == app_id


def test_archive_needs_its_own_permission(app: FastAPI, client: TestClient) -> None:
    """`org.application.edit` covers editing.

    Archiving decides what everyone else sees by default, so it needs its own key — and it
    is not `org.application.delete` either, because it destroys nothing and is reversible.
    """
    _as_principal(app, "org.application.edit")
    r = client.post(f"/api/applications/{uuid4()}/archive")
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


def test_archive_and_unarchive_reach_the_service(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    app_id = uuid4()
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="office", roles=["office"], permissions={"org.application.archive"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None

    assert client.post(f"/api/applications/{app_id}/archive").status_code == 200
    assert fake_service.archived_call == (app_id, True, "office")

    assert client.delete(f"/api/applications/{app_id}/archive").status_code == 200
    assert fake_service.archived_call == (app_id, False, "office")


def test_an_applicant_cannot_archive(app: FastAPI, client: TestClient) -> None:
    """Refuse the archive to an applicant.

    The applicant token authenticates for one application, and archiving is a decision about
    the working list of the team.
    """
    app_id = uuid4()
    _as_applicant(app, app_id)
    assert client.post(f"/api/applications/{app_id}/archive").status_code == 401


def test_the_list_hides_archived_applications_by_default(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view")
    client.get("/api/applications")
    assert fake_service.list_kwargs["archived"] is False


def test_the_list_can_ask_for_only_archived_or_for_both(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Accept a tri-state archive filter.

    "Only the archived ones" and "both" are different questions, and a boolean answers only
    one of them.
    """
    _as_principal(app, "org.application.view")
    client.get("/api/applications", params={"archived": "true"})
    assert fake_service.list_kwargs["archived"] is True

    client.get("/api/applications", params={"archived": "all"})
    assert fake_service.list_kwargs["archived"] is None


def test_delete_application_manager_forbidden(app: FastAPI, client: TestClient) -> None:
    """A principal without ``org.application.delete`` must NOT delete.

    ``org.application.edit`` covers the editing only. The delete needs the own key.
    """
    _as_principal(app, "org.application.edit")
    r = client.delete(f"/api/applications/{uuid4()}")
    assert r.status_code == 403
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "forbidden"


def test_delete_application_applicant_unauthorized(app: FastAPI, client: TestClient) -> None:
    """Answer 401 without a principal."""
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.delete(f"/api/applications/{app_id}")
    assert r.status_code == 401


def test_timeline_ap(app: FastAPI, client: TestClient, fake_service: _FakeService) -> None:
    """Serve the timeline to the applicant in the applicant view."""
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.get(f"/api/applications/{app_id}/timeline")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert fake_service.timeline_applicant_view is True
    assert fake_service.timeline_magic_link_view is True


def test_versions_principal_full(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view")
    r = client.get(f"/api/applications/{uuid4()}/versions")
    assert r.status_code == 200
    assert fake_service.versions_applicant_view is False
    assert fake_service.versions_strip_pii is False
    assert fake_service.versions_allow_unconfirmed is False


def test_versions_applicant_gets_metadata_view(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Serve the version metadata of the own application to the applicant."""
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.get(f"/api/applications/{app_id}/versions")
    assert r.status_code == 200
    assert fake_service.versions_applicant_view is True
    assert fake_service.versions_magic_link_view is True
    assert fake_service.versions_allow_unconfirmed is True


def test_versions_foreign_applicant_forbidden(app: FastAPI, client: TestClient) -> None:
    _as_applicant(app, uuid4())
    r = client.get(f"/api/applications/{uuid4()}/versions")
    assert r.status_code == 403


def test_list_applications_filters_passed(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Pass the filters through.

    With org.application.view there is no owner filter, and the search covers the PII values.
    """
    _as_principal(app, "org.application.view")
    state, team = uuid4(), uuid4()
    r = client.get(f"/api/applications?state={state}&teamId={team}&q=foo&limit=10")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert fake_service.list_kwargs["state_ids"] == [state]
    assert fake_service.list_kwargs["team_id"] == team
    assert fake_service.list_kwargs["q"] == "foo"
    assert fake_service.list_kwargs["limit"] == 10
    assert fake_service.list_kwargs["owner_sub"] is None
    assert fake_service.list_kwargs["hide_pii_in_search"] is False


def test_list_applications_without_read_scopes_to_own(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Scope the list to the own applications without org.application.view and without admin.

    The search skips the isPII values of the team-scope applications.
    """
    _as_principal(app)
    r = client.get("/api/applications")
    assert r.status_code == 200
    assert fake_service.list_kwargs["owner_sub"] == "admin"
    assert fake_service.list_kwargs["hide_pii_in_search"] is True


def test_list_applications_mine_forces_owner_filter(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Force the owner filter with mine=true, EVEN with org.application.view.

    Without it a permitted user sees other applications on the dashboard.
    """
    _as_principal(app, "org.application.view")
    r = client.get("/api/applications?mine=true")
    assert r.status_code == 200
    assert fake_service.list_kwargs["owner_sub"] == "admin"


def test_list_applications_amount_date_sort_passed(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    from datetime import date
    from decimal import Decimal

    _as_principal(app, "org.application.view")
    r = client.get(
        "/api/applications"
        "?amountMin=100&amountMax=500&createdFrom=2026-01-01&createdTo=2026-02-01"
        "&sort=amount&order=asc"
    )
    assert r.status_code == 200
    kw = fake_service.list_kwargs
    assert kw["amount_min"] == Decimal("100") and kw["amount_max"] == Decimal("500")
    assert kw["created_from"] == date(2026, 1, 1) and kw["created_to"] == date(2026, 2, 1)
    assert kw["sort"] == "amount" and kw["order"] == "asc"


def test_list_applications_state_since_sort_passed(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view")
    r = client.get("/api/applications?mine=true&sort=stateSince&order=desc")
    assert r.status_code == 200
    assert fake_service.list_kwargs["sort"] == "stateSince"


def test_list_applications_rejects_bad_sort_422(app: FastAPI, client: TestClient) -> None:
    _as_principal(app, "org.application.view")
    assert client.get("/api/applications?sort=bogus").status_code == 422


def test_list_applications_requires_auth(client: TestClient) -> None:
    assert client.get("/api/applications").status_code == 401


_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_applications_export_requires_permission(app: FastAPI, client: TestClient) -> None:
    _as_principal(app, "org.application.view")
    assert client.get("/api/applications/export.xlsx").status_code == 403


def test_applications_export_xlsx(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Export and audit in one transaction."""
    _as_principal(app, "org.application.export")
    team = uuid4()
    r = client.get(f"/api/applications/export.xlsx?teamId={team}&q=foo")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith(_XLSX)
    assert "applications.xlsx" in r.headers["content-disposition"]
    assert r.content[:2] == b"PK"
    assert fake_service.list_kwargs["team_id"] == team
    assert fake_service.list_kwargs["q"] == "foo"
    assert fake_service.name_maps_called is True
    (entry,) = fake_service.session.entries
    assert entry.action == "export"
    assert entry.actor == "admin"
    assert entry.target_id == "applications.xlsx"
    assert fake_service.session.committed is True


def test_applications_export_archived_filter(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The export takes `archived` as the list does: hidden by default, else only or both."""
    _as_principal(app, "org.application.export")
    expected = {None: False, "false": False, "true": True, "all": None}
    for raw, value in expected.items():
        suffix = f"?archived={raw}" if raw else ""
        r = client.get(f"/api/applications/export.xlsx{suffix}")
        assert r.status_code == 200
        assert fake_service.list_kwargs["archived"] is value
    assert client.get("/api/applications/export.xlsx?archived=maybe").status_code == 422


def test_applications_export_caps_rows(app: FastAPI, client: TestClient) -> None:
    """A hit count above EXPORT_MAX_ROWS gives 413, not a huge workbook (anti-DoS).

    A `total` above the cap signals "too large". The router never reaches name_maps or the
    workbook build.
    """
    from app.modules.applications.router import EXPORT_MAX_ROWS

    class _BigService:
        def __init__(self) -> None:
            self.name_maps_called = False

        async def list_applications(self, **kwargs: object) -> Page[ApplicationListItem]:
            """Return one item with a total above the cap."""
            item = ApplicationListItem(
                id=uuid4(), typeId=uuid4(), state=_state(), createdAt=_NOW, updatedAt=_NOW
            )
            return Page(
                items=[item],
                total=EXPORT_MAX_ROWS + 1,
                limit=int(kwargs["limit"]),  # type: ignore[call-overload]
                offset=0,
            )

        async def name_maps(self, locale: str = "de") -> tuple[dict[str, Any], dict[str, Any]]:
            self.name_maps_called = True
            return {}, {}

    big = _BigService()
    app.dependency_overrides[get_applications_service] = lambda: big
    app.dependency_overrides[get_type_gate] = lambda: _open_gate
    _as_principal(app, "org.application.export")
    r = client.get("/api/applications/export.xlsx")
    assert r.status_code == 413
    assert big.name_maps_called is False


def test_applications_export_caps_rows_by_item_count(app: FastAPI, client: TestClient) -> None:
    """Even when `total` does not count: more rows than the cap gives 413."""
    from app.modules.applications.router import EXPORT_MAX_ROWS

    class _ManyItemsService:
        async def list_applications(self, **kwargs: object) -> Page[ApplicationListItem]:
            items = [
                ApplicationListItem(
                    id=uuid4(),
                    typeId=uuid4(),
                    state=_state(),
                    createdAt=_NOW,
                    updatedAt=_NOW,
                )
                for _ in range(EXPORT_MAX_ROWS + 1)
            ]
            return Page(items=items, total=0, limit=int(kwargs["limit"]), offset=0)  # type: ignore[call-overload]

        async def name_maps(self, locale: str = "de") -> tuple[dict[str, Any], dict[str, Any]]:
            return {}, {}

    app.dependency_overrides[get_applications_service] = lambda: _ManyItemsService()

    app.dependency_overrides[get_type_gate] = lambda: _open_gate
    _as_principal(app, "org.application.export")
    r = client.get("/api/applications/export.xlsx")
    assert r.status_code == 413


def test_comment_principal_internal_ok(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view")
    r = client.post(
        f"/api/applications/{uuid4()}/comments",
        json={"body": "intern", "visibility": "internal"},
    )
    assert r.status_code == 201
    assert fake_service.comment_args == {
        "author": "admin",
        "author_kind": "principal",
        "visibility": "internal",
    }


def test_comment_with_files_only_mails_the_file_names(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    mails: list[tuple[object, ...]] = []

    async def _record(*args: object) -> None:
        mails.append(args)

    app.dependency_overrides[get_comment_mail_sender] = lambda: _record
    _as_principal(app, "org.application.view")
    ids = [uuid4(), uuid4()]
    r = client.post(
        f"/api/applications/{uuid4()}/comments",
        json={
            "body": "",
            "visibility": "public",
            "attachmentIds": [str(i) for i in ids],
            "draftToken": "tok",
        },
    )
    assert r.status_code == 201
    assert [a["scanState"] for a in r.json()["attachments"]] == ["scanning", "scanning"]
    assert fake_service.comment_files[:2] == (ids, "tok")
    assert fake_service.comment_files[2]
    assert mails[0][5] == "f0.pdf, f1.pdf"


def test_comment_needs_a_text_or_a_file(app: FastAPI, client: TestClient) -> None:
    _as_principal(app, "org.application.view")
    r = client.post(f"/api/applications/{uuid4()}/comments", json={"body": "  "})
    assert r.status_code == 422
    assert r.json()["errors"][0]["field"] == "body"
    too_many = {"body": "x", "attachmentIds": [str(uuid4()) for _ in range(6)]}
    assert client.post(f"/api/applications/{uuid4()}/comments", json=too_many).status_code == 422


def test_comment_applicant_internal_forbidden(app: FastAPI, client: TestClient) -> None:
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.post(
        f"/api/applications/{app_id}/comments",
        json={"body": "x", "visibility": "internal"},
    )
    assert r.status_code == 403


def test_comment_applicant_public_ok(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.post(
        f"/api/applications/{app_id}/comments",
        json={"body": "hallo", "visibility": "public"},
    )
    assert r.status_code == 201
    assert fake_service.comment_args is not None
    assert fake_service.comment_args["author_kind"] == "applicant"


def test_list_comments_applicant_public_only(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.get(f"/api/applications/{app_id}/comments")
    assert r.status_code == 200
    assert fake_service.last_include_internal is False


def test_list_comments_principal_all(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view")
    r = client.get(f"/api/applications/{uuid4()}/comments")
    assert r.status_code == 200
    assert fake_service.last_include_internal is True


def test_comment_body_too_long_422(app: FastAPI, client: TestClient) -> None:
    """Free-text cap: a body above 10 000 characters gives 422."""
    _as_principal(app, "org.application.view")
    r = client.post(
        f"/api/applications/{uuid4()}/comments",
        json={"body": "x" * 10_001, "visibility": "public"},
    )
    assert r.status_code == 422


def test_comment_body_at_cap_ok(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """A body exactly at the cap of 10 000 characters stays valid."""
    _as_principal(app, "org.application.view")
    r = client.post(
        f"/api/applications/{uuid4()}/comments",
        json={"body": "x" * 10_000, "visibility": "public"},
    )
    assert r.status_code == 201


def test_create_application_long_name_rejected_422(client: TestClient) -> None:
    """Cap on `applicantName`: more than 256 characters gives 422."""
    body = _create_body() | {"applicantName": "n" * 257}
    r = client.post("/api/applications", json=body)
    assert r.status_code == 422


def test_openapi_declares_error_responses(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    post = spec["paths"]["/api/applications"]["post"]
    assert {"400", "404", "413", "422"} <= set(post["responses"])
    patch = spec["paths"]["/api/applications/{application_id}"]["patch"]
    assert {"400", "401", "403", "404", "409", "422"} <= set(patch["responses"])
    assert "application/problem+json" in patch["responses"]["409"]["content"]
    comments = spec["paths"]["/api/applications/{application_id}/comments"]["post"]
    assert {"400", "401", "403", "404", "422"} <= set(comments["responses"])


def test_patch_comment_passes_session_identity(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The author and the manage flag come from the session, never from the body.

    The body carries a foreign author on purpose. The server ignores it.
    """
    _as_principal(app, "org.application.view")
    cid = uuid4()
    r = client.patch(
        f"/api/applications/{uuid4()}/comments/{cid}",
        json={"body": "korrigiert", "author": "someone-else"},
    )
    assert r.status_code == 200
    assert r.json()["body"] == "korrigiert"
    assert fake_service.comment_write_args == {
        "comment_id": cid,
        "actor": "admin",
        "viewer_sub": "admin",
        "viewer_is_applicant": False,
        "can_manage": False,
    }


def test_patch_comment_sets_can_manage_for_manager(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _as_principal(app, "org.application.view", "org.application.edit")
    r = client.patch(f"/api/applications/{uuid4()}/comments/{uuid4()}", json={"body": "x"})
    assert r.status_code == 200
    assert fake_service.comment_write_args is not None
    assert fake_service.comment_write_args["can_manage"] is True


def test_patch_comment_applicant_identity(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    app_id = uuid4()
    _as_applicant(app, app_id)
    r = client.patch(f"/api/applications/{app_id}/comments/{uuid4()}", json={"body": "y"})
    assert r.status_code == 200
    assert fake_service.comment_write_args is not None
    assert fake_service.comment_write_args["viewer_is_applicant"] is True
    assert fake_service.comment_write_args["viewer_sub"] is None
    assert fake_service.comment_write_args["can_manage"] is False


def test_patch_comment_requires_read_access_403(app: FastAPI, client: TestClient) -> None:
    """A magic link for ANOTHER application gives no access to these comments."""
    _as_applicant(app, uuid4())
    r = client.patch(f"/api/applications/{uuid4()}/comments/{uuid4()}", json={"body": "x"})
    assert r.status_code == 403


def test_patch_comment_requires_auth_401(client: TestClient) -> None:
    r = client.patch(f"/api/applications/{uuid4()}/comments/{uuid4()}", json={"body": "x"})
    assert r.status_code == 401


def test_patch_comment_empty_body_422(app: FastAPI, client: TestClient) -> None:
    _as_principal(app, "org.application.view")
    r = client.patch(f"/api/applications/{uuid4()}/comments/{uuid4()}", json={"body": ""})
    assert r.status_code == 422


def test_delete_comment_204(app: FastAPI, client: TestClient, fake_service: _FakeService) -> None:
    _as_principal(app, "org.application.view")
    cid = uuid4()
    r = client.delete(f"/api/applications/{uuid4()}/comments/{cid}")
    assert r.status_code == 204
    assert fake_service.comment_write_args is not None
    assert fake_service.comment_write_args["comment_id"] == cid
    assert fake_service.comment_write_args["files"] is not None


def test_delete_comment_requires_read_access_403(app: FastAPI, client: TestClient) -> None:
    _as_applicant(app, uuid4())
    r = client.delete(f"/api/applications/{uuid4()}/comments/{uuid4()}")
    assert r.status_code == 403


def test_delete_comment_requires_auth_401(client: TestClient) -> None:
    assert client.delete(f"/api/applications/{uuid4()}/comments/{uuid4()}").status_code == 401


async def _open_gate(*_args: object) -> None:
    """Let every Antragsart through (the gate of spec 003451 has its own tests)."""
