"""Integration (real Postgres, testcontainers): admin and config service.

The tests run against a real schema. Flow version creation maps the graph to state and
transition rows. The version counter grows, and a partial unique index keeps exactly
one version active. CRUD for Gremium, application type, role and webhook reports a
conflict on a duplicate key. RBAC delegation runs through `role_assignment` and
`group_mapping`. Each site-config save produces a new active
version. Each of these steps writes an audit entry.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.admin.schemas import (
    ApplicationTypeCreate,
    ApplicationTypeUpdate,
    FlowVersionCreate,
    GremiumCreate,
    GremiumUpdate,
    GroupMappingCreate,
    RoleCreate,
    RoleUpdate,
    WebhookCreate,
    WebhookUpdate,
)
from app.modules.admin.service import ConfigService
from app.modules.admin.site_config_service import SiteConfigService
from app.modules.application_types.models import ApplicationType
from app.modules.audit.models import AuditEntry
from app.modules.auth.models import Principal, Role, RoleAssignment
from app.modules.flow.models import FlowVersion, State
from app.modules.gremien.models import Gremium, GremiumMembership, GremiumRole
from app.modules.site_config.branding import Branding
from app.modules.site_config.models import SiteConfigVersion
from app.modules.webhooks.models import Webhook
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem

pytestmark = pytest.mark.integration

_ACTOR = "oidc|admin"


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


@pytest.fixture(autouse=True)
def _clean_admin(migrated: tuple[str, str]) -> Iterator[None]:
    """Empty the admin tables for each test.

    This truncation adds to the core truncation of the `engine` fixture. The seeded
    roles stay. New roles carry unique keys.
    """
    eng = create_engine(migrated[0])
    with eng.begin() as c:
        c.execute(
            text(
                "TRUNCATE webhook, webhook_delivery, role_assignment, group_mapping, "
                "site_config_version RESTART IDENTITY CASCADE"
            )
        )
    eng.dispose()
    yield


async def _make_type(session: AsyncSession) -> ApplicationType:
    gremium = Gremium(name="G", slug=f"g-{uuid.uuid4()}")
    session.add(gremium)
    await session.flush()
    app_type = ApplicationType(
        gremium_id=gremium.id, key=f"t-{uuid.uuid4()}", name_i18n={"de": "Antrag"}
    )
    session.add(app_type)
    await session.commit()
    return app_type


def _graph(*, with_action: bool = True) -> dict[str, Any]:
    return {
        "states": [
            {"key": "draft", "label": {"de": "Entwurf"}, "isInitial": True, "color": "#4a90d9"},
            {"key": "review", "label": {"de": "Prüfung"}, "color": "#4a90d9"},
        ],
        "transitions": [
            {
                "from": "draft",
                "to": "review",
                "label": {"de": "Einreichen"},
                "guard": {"hasField": "title"},
                "actions": ([{"type": "notify", "event": "status_changed"}] if with_action else []),
            }
        ],
    }


def _global_graph(*, with_accepted: bool = True) -> dict[str, Any]:
    states = [{"key": "created", "label": {"de": "Erstellt"}, "isInitial": True}]
    if with_accepted:
        states.append({"key": "accepted", "label": {"de": "Angenommen"}})
    states.append({"key": "rejected", "label": {"de": "Abgelehnt"}})
    transitions = [{"from": "created", "to": "rejected", "label": {"de": "ab"}}]
    if with_accepted:
        transitions.append({"from": "created", "to": "accepted", "label": {"de": "an"}})
    return {"states": states, "transitions": transitions}


async def test_global_flow_new_version_per_save_app_follows_newest(
    session: AsyncSession,
) -> None:
    """Prove that every save creates a NEW, immutable FlowVersion.

    Earlier versions stay. Open applications follow the newest active version by state
    KEY, so they are NOT pinned. A key that the new version drops sends the application
    to the initial state.

    The test creates an application in state "accepted" and saves again without that
    state. The save makes a new version and keeps the old one. Both versions still exist,
    and exactly one (g2) is active.
    """
    from app.modules.applications.models import Application
    from app.modules.forms.models import FormVersion

    svc = ConfigService(session)
    g1 = await svc.create_global_flow_version(
        FlowVersionCreate.model_validate({"graph": _global_graph()}), _ACTOR
    )
    accepted = (
        await session.scalars(
            select(State).where(State.flow_version_id == g1.id, State.key == "accepted")
        )
    ).one()

    app_type = await _make_type(session)
    fv = FormVersion(application_type_id=app_type.id, version=1)
    session.add(fv)
    await session.flush()
    app = Application(
        type_id=app_type.id,
        form_version_id=fv.id,
        flow_version_id=g1.id,
        current_state_id=accepted.id,
        data={},
    )
    session.add(app)
    await session.commit()

    g2 = await svc.create_global_flow_version(
        FlowVersionCreate.model_validate({"graph": _global_graph(with_accepted=False)}),
        _ACTOR,
    )
    assert g2.id != g1.id

    n_global = await session.scalar(select(func.count()).select_from(FlowVersion))
    assert n_global == 2
    n_active = await session.scalar(
        select(func.count()).select_from(FlowVersion).where(FlowVersion.active.is_(True))
    )
    assert n_active == 1

    new_initial = (
        await session.scalars(
            select(State).where(State.flow_version_id == g2.id, State.is_initial.is_(True))
        )
    ).one()
    await session.refresh(app)
    assert app.flow_version_id == g2.id
    assert app.current_state_id == new_initial.id


async def test_global_flow_save_keeps_prior_states_and_timeline(
    session: AsyncSession,
) -> None:
    """A save that omits a state does NOT delete the old version.

    The state rows of the old version stay valid, and so does the `status_event`
    timeline. No foreign key breaks and no row needs a new target.

    A timeline entry points to "accepted", and the new graph omits that state. The
    timeline stays valid, because "accepted" still exists in g1.
    """
    from app.modules.applications.models import Application, StatusEvent
    from app.modules.forms.models import FormVersion

    svc = ConfigService(session)
    g1 = await svc.create_global_flow_version(
        FlowVersionCreate.model_validate({"graph": _global_graph()}), _ACTOR
    )
    accepted = (
        await session.scalars(
            select(State).where(State.flow_version_id == g1.id, State.key == "accepted")
        )
    ).one()

    app_type = await _make_type(session)
    fv = FormVersion(application_type_id=app_type.id, version=1)
    session.add(fv)
    await session.flush()
    app = Application(
        type_id=app_type.id,
        form_version_id=fv.id,
        flow_version_id=g1.id,
        current_state_id=accepted.id,
        data={},
    )
    session.add(app)
    await session.flush()
    ev = StatusEvent(application_id=app.id, from_state_id=None, to_state_id=accepted.id)
    session.add(ev)
    await session.commit()

    await svc.create_global_flow_version(
        FlowVersionCreate.model_validate({"graph": _global_graph(with_accepted=False)}),
        _ACTOR,
    )

    await session.refresh(ev)
    assert ev.to_state_id == accepted.id
    still_there = await session.scalar(
        select(func.count()).select_from(State).where(State.id == accepted.id)
    )
    assert still_there == 1


async def test_gremium_crud_and_slug_conflict(session: AsyncSession) -> None:
    svc = ConfigService(session)
    slug = f"asta-{uuid.uuid4().hex[:8]}"
    created = await svc.create_gremium(GremiumCreate(name="AStA", slug=slug), _ACTOR)
    assert created.cd_variant_id is None
    with pytest.raises(ConflictError):
        await svc.create_gremium(GremiumCreate(name="Dup", slug=slug), _ACTOR)
    updated = await svc.update_gremium(created.id, GremiumUpdate(name="AStA neu"), _ACTOR)
    assert updated.name == "AStA neu"
    assert updated.protocol_signatures == []
    signed = await svc.update_gremium(
        created.id,
        GremiumUpdate.model_validate({"protocolSignatures": [" Kasse ", "Vorsitz"]}),
        _ACTOR,
    )
    assert signed.protocol_signatures == ["Kasse", "Vorsitz"]
    kept = await svc.update_gremium(created.id, GremiumUpdate(name="AStA"), _ACTOR)
    assert kept.protocol_signatures == ["Kasse", "Vorsitz"]


async def test_admin_gremien_list_counts_members_and_roles(session: AsyncSession) -> None:
    """The admin list counts the current members and the roles of each gremium.

    A deactivated principal does not count. The forced roles exist in every gremium.
    """
    svc = ConfigService(session)
    full = await svc.create_gremium(
        GremiumCreate(name="Zählgremium", slug=f"z-{uuid.uuid4().hex[:8]}"), _ACTOR
    )
    empty = await svc.create_gremium(
        GremiumCreate(name="Leergremium", slug=f"l-{uuid.uuid4().hex[:8]}"), _ACTOR
    )
    roles = (
        await session.scalars(select(GremiumRole).where(GremiumRole.gremium_id == full.id))
    ).all()
    member_role = next(r for r in roles if r.key == "member")
    for _ in range(2):
        principal = Principal(sub=f"s-{uuid.uuid4()}", display_name="P")
        session.add(principal)
        await session.flush()
        session.add(
            GremiumMembership(
                principal_id=principal.id, gremium_id=full.id, gremium_role_id=member_role.id
            )
        )
    inactive = Principal(sub=f"s-{uuid.uuid4()}", display_name="Gesperrt", active=False)
    session.add(inactive)
    await session.flush()
    session.add(
        GremiumMembership(
            principal_id=inactive.id, gremium_id=full.id, gremium_role_id=member_role.id
        )
    )
    await session.commit()

    by_id = {g.id: g for g in await svc.list_gremien_admin()}
    assert by_id[full.id].member_count == 2
    assert by_id[full.id].role_count == len(roles)
    assert by_id[empty.id].member_count == 0
    assert by_id[empty.id].role_count == len(roles)


async def test_application_type_crud_and_conflict(session: AsyncSession) -> None:
    svc = ConfigService(session)
    key = f"grant-{uuid.uuid4().hex[:8]}"
    created = await svc.create_application_type(
        ApplicationTypeCreate.model_validate(
            {
                "key": key,
                "nameI18n": {"de": "Förderantrag"},
                "hasBudget": True,
                "comparisonOffers": {"required": True, "minCount": 3},
            }
        ),
        _ACTOR,
    )
    assert created.has_budget is True
    assert created.comparison_offers is not None and created.comparison_offers["minCount"] == 3
    with pytest.raises(ConflictError):
        await svc.create_application_type(
            ApplicationTypeCreate.model_validate({"key": key, "nameI18n": {"de": "X"}}), _ACTOR
        )
    updated = await svc.update_application_type(
        created.id, ApplicationTypeUpdate(hasBudget=False), _ACTOR
    )
    assert updated.has_budget is False
    assert updated.active_form_version is None
    listed = {t.id: t for t in await svc.list_application_types()}
    assert listed[created.id].signature_rows == []
    rows = [{"label": "Geprüft", "signer": "Kasse"}, {"label": "Frei", "signer": "Vorsitz"}]
    with_rows = await svc.update_application_type(
        created.id, ApplicationTypeUpdate.model_validate({"signatureRows": rows}), _ACTOR
    )
    assert [r.model_dump() for r in with_rows.signature_rows] == rows
    kept = await svc.update_application_type(
        created.id, ApplicationTypeUpdate(hasBudget=False), _ACTOR
    )
    assert len(kept.signature_rows) == 2


async def test_application_type_list_gives_the_active_form_version(
    session: AsyncSession,
) -> None:
    from app.modules.forms.models import FormVersion

    svc = ConfigService(session)
    with_form = ApplicationType(
        key=f"with-{uuid.uuid4().hex[:8]}", name_i18n={"de": "Mit"}, has_budget=False
    )
    without_form = ApplicationType(
        key=f"without-{uuid.uuid4().hex[:8]}", name_i18n={"de": "Ohne"}, has_budget=False
    )
    session.add_all([with_form, without_form])
    await session.flush()
    old = FormVersion(application_type_id=with_form.id, version=1, active=False)
    active = FormVersion(application_type_id=with_form.id, version=2, active=True)
    session.add_all([old, active])
    await session.flush()
    with_form.active_form_version_id = active.id
    await session.commit()

    listed = {t.key: t for t in await svc.list_application_types()}
    assert listed[with_form.key].active_form_version == 2
    assert listed[without_form.key].active_form_version is None
    updated = await svc.update_application_type(
        with_form.id, ApplicationTypeUpdate(hasBudget=True), _ACTOR
    )
    assert updated.active_form_version == 2


async def test_role_crud_and_listing(session: AsyncSession) -> None:
    """Create and list roles.

    The list holds the new role and the seeded roles. A role is deletable, except the
    protected admin and member roles.
    """
    svc = ConfigService(session)
    key = f"role_{uuid.uuid4().hex[:8]}"
    created = await svc.create_role(
        RoleCreate(
            key=key, label={"de": "Sonderrolle"}, permissions=["application.read", "audit.read"]
        ),
        _ACTOR,
    )
    assert set(created.permissions) == {"application.read", "audit.read"}
    with pytest.raises(ConflictError):
        await svc.create_role(RoleCreate(key=key), _ACTOR)
    updated = await svc.update_role(
        created.id, RoleUpdate(permissions=["budget.structure"]), _ACTOR
    )
    assert updated.permissions == ["budget.structure"]
    listed = await svc.list_roles()
    keys = {r.key for r in listed}
    assert key in keys and "admin" in keys

    await svc.delete_role(created.id, _ACTOR)
    assert key not in {r.key for r in await svc.list_roles()}
    admin = next(r for r in await svc.list_roles() if r.key == "admin")
    with pytest.raises(ConflictError):
        await svc.delete_role(admin.id, _ACTOR)


async def test_read_only_assignments_and_group_mapping(session: AsyncSession) -> None:
    """The service lists the bootstrap assignments. Global roles come from group mappings."""
    svc = ConfigService(session)
    principal = Principal(sub=f"u-{uuid.uuid4()}", email=None, display_name="U")
    session.add(principal)
    await session.flush()
    role = (await session.scalars(select(Role).where(Role.key == "member"))).first()
    assert role is not None
    session.add(RoleAssignment(principal_id=principal.id, role_id=role.id, granted_by="bootstrap"))
    await session.flush()

    assert not hasattr(svc, "create_role_assignment")
    mapping = await svc.create_group_mapping(
        GroupMappingCreate.model_validate({"oidcGroup": "fsr-info", "roleId": str(role.id)}),
        _ACTOR,
    )
    assert mapping.oidc_group == "fsr-info"
    [assignment] = await svc.list_role_assignments()
    assert assignment.granted_by == "bootstrap"
    assert len(await svc.list_group_mappings()) == 1


async def test_webhook_crud_secret_not_exposed(session: AsyncSession, engine: Engine) -> None:
    """Create a webhook whose secret is stored in the DB column but never returned."""
    svc = ConfigService(session)
    created = await svc.create_webhook(
        WebhookCreate.model_validate(
            {
                "name": "n8n",
                "url": "https://hooks.x/abc",
            }
        ),
        _ACTOR,
    )
    assert created.active is True and "secret" not in created.model_dump()

    row = await session.get(Webhook, created.id)
    assert row is not None and row.secret is not None and len(row.secret) == 32

    updated = await svc.update_webhook(created.id, WebhookUpdate(active=False), _ACTOR)
    assert updated.active is False
    assert len(await svc.list_webhooks()) == 1
    with pytest.raises(NotFoundError):
        await svc.update_webhook(uuid.uuid4(), WebhookUpdate(active=True), _ACTOR)


async def test_site_config_save_cycle(session: AsyncSession) -> None:
    """Save and activate the site config.

    The partial unique index holds exactly one active version. Every save writes an audit
    entry.
    """
    svc = SiteConfigService(session)
    empty = await svc.get()
    assert empty.version == 0

    b1 = Branding.model_validate({"copyright": {"de": "© 2026 STUPA"}})
    first = await svc.save(b1, _ACTOR)
    assert first.version == 1
    assert first.branding.copyright == {"de": "© 2026 STUPA"}

    b2 = Branding.model_validate({"copyright": {"de": "© 2027"}, "accentColor": "#0075BF"})
    final = await svc.save(b2, _ACTOR)
    assert final.version == 2
    assert final.branding.accent_color == "#0075bf"

    pub = await svc.public()
    assert pub.version == 2 and pub.branding.copyright == {"de": "© 2027"}
    assert pub.branding.accent_color == "#0075bf"

    actives = (
        await session.scalars(
            select(func.count())
            .select_from(SiteConfigVersion)
            .where(SiteConfigVersion.active.is_(True))
        )
    ).all()
    assert actives[0] == 1

    acts = (
        await session.scalars(
            select(AuditEntry.action).where(AuditEntry.target_type == "site_config")
        )
    ).all()
    assert acts.count("config_activation") == 2


async def test_gremium_names_one_of_its_roles_as_the_vorsitz_role(session: AsyncSession) -> None:
    """(spec 003381): an own role saves, a role of another gremium is 422, a delete clears."""
    svc = ConfigService(session)
    own = await svc.create_gremium(
        GremiumCreate(name="Vorsitzgremium", slug=f"v-{uuid.uuid4().hex[:8]}"), _ACTOR
    )
    other = await svc.create_gremium(
        GremiumCreate(name="Anderes", slug=f"o-{uuid.uuid4().hex[:8]}"), _ACTOR
    )
    chair = GremiumRole(
        gremium_id=own.id, key="vorsitz", name_i18n={"de": "Vorsitz"}, permissions=[]
    )
    foreign = GremiumRole(gremium_id=other.id, key="vorsitz", name_i18n={}, permissions=[])
    session.add_all([chair, foreign])
    await session.commit()
    chair_id, foreign_id = chair.id, foreign.id
    assert own.chair_role_id is None
    saved = await svc.update_gremium(
        own.id, GremiumUpdate.model_validate({"chairRoleId": str(chair_id)}), _ACTOR
    )
    assert saved.chair_role_id == chair_id
    with pytest.raises(ValidationProblem):
        await svc.update_gremium(
            own.id, GremiumUpdate.model_validate({"chairRoleId": str(foreign_id)}), _ACTOR
        )
    await session.rollback()
    kept = await svc.update_gremium(own.id, GremiumUpdate(name="Vorsitzgremium"), _ACTOR)
    assert kept.chair_role_id == chair_id
    await session.delete(await session.get(GremiumRole, chair_id))
    await session.commit()
    row = await session.get(Gremium, own.id)
    assert row is not None
    await session.refresh(row)
    assert row.chair_role_id is None
    cleared = await svc.update_gremium(
        own.id, GremiumUpdate.model_validate({"chairRoleId": None}), _ACTOR
    )
    assert cleared.chair_role_id is None
