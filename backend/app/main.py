"""FastAPI app factory.

`create_app()` wires settings, logging, middleware (trace id + security headers,
CORS off), the problem+json error contract, and all module routers under `/api`.
The uvicorn entrypoint runs with `--proxy-headers`.

The routers join ``api_router`` once at import time, so repeated ``create_app()`` calls in the
tests do not register them twice. The OAuth admin router is the admin view over the grants of
every principal (kill switch for a leaked agent token). OAuth discovery is mirrored under /api:
the RFC location is the root, but /api always stays reachable through the edge proxy and gives
MCP clients a fallback. The module-level ``app`` serves uvicorn (``app.main:app``).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from starlette.requests import HTTPConnection

from app.db import dispose_engine, get_sessionmaker
from app.deps import EmailSessionResolver, get_email_session_resolver
from app.feature_routes import feature_gate
from app.logging_config import configure_logging
from app.middleware import (
    CsrfMiddleware,
    DefaultWriteRateLimitMiddleware,
    LegacyPathMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.modules.account.router import router as account_router
from app.modules.activity.router import router as activity_router
from app.modules.admin.forms_router import router as form_versions_router
from app.modules.admin.router import authed_router as admin_authed_router
from app.modules.admin.router import public_router as site_config_public_router
from app.modules.admin.router import router as admin_router
from app.modules.antiabuse.router import router as antiabuse_router
from app.modules.application_types.audience import TeamsRead
from app.modules.application_types.router import get_teams_read
from app.modules.application_types.router import router as application_types_router
from app.modules.applications.amend_router import router as application_amend_router
from app.modules.applications.email_login import resolve_session as resolve_email_session
from app.modules.applications.links_router import router as application_links_router
from app.modules.applications.login_router import router as applicant_login_router
from app.modules.applications.observers_router import router as application_observers_router
from app.modules.applications.router import router as applications_router
from app.modules.applications.type_audience import may_read_form
from app.modules.attachments.router import router as files_router
from app.modules.audit_log.router import router as audit_router
from app.modules.auth.mcp_router import router as mcp_router
from app.modules.auth.oauth_admin_router import router as oauth_admin_router
from app.modules.auth.oauth_router import router as oauth_router
from app.modules.auth.oauth_router import well_known_router as oauth_well_known_router
from app.modules.auth.router import router as auth_router
from app.modules.avatars.router import router as avatars_router
from app.modules.backup.router import router as backup_router
from app.modules.budget.form_options import budget_field_options
from app.modules.budget.plan_router import router as budget_plan_router
from app.modules.budget.tree_router import router as budget_tree_router
from app.modules.calendar.public_router import router as public_calendar_router
from app.modules.calendar.router import admin_router as calendar_admin_router
from app.modules.calendar.router import router as calendar_router
from app.modules.config_revision.router import router as config_revision_router
from app.modules.delegations.router import router as delegations_router
from app.modules.document_pages.admin_router import router as document_admin_router
from app.modules.document_pages.router import privacy_router as document_privacy_router
from app.modules.document_pages.router import router as documents_router
from app.modules.document_pages.router import well_known_router as document_key_router
from app.modules.documents.router import router as application_pdf_router
from app.modules.event_sales.router import mollie_admin_router, pretix_admin_router, pretix_router
from app.modules.event_sales.router import router as event_sales_router
from app.modules.events.router import router as events_router
from app.modules.files.storage import build_object_storage
from app.modules.flow.dispatch import ActionDispatcher, build_worker_dispatcher
from app.modules.flow.forced_router import router as forced_status_router
from app.modules.flow.router import get_action_dispatcher
from app.modules.flow.router import router as flow_router
from app.modules.forms.router import FormGate, get_budget_options, get_form_gate
from app.modules.forms.router import router as forms_router
from app.modules.forms.service import BudgetOptions
from app.modules.graph.router import router as graph_router
from app.modules.livevote.broker import RedisBroker
from app.modules.livevote.locks import RedisLocker
from app.modules.livevote.public_router import router as public_meeting_router
from app.modules.livevote.router import router as livevote_router
from app.modules.livevote.service import BrokerPublisher
from app.modules.livevote.vote_open_router import router as vote_open_router
from app.modules.media.router import router as media_router
from app.modules.nextcloud import files as nextcloud_files
from app.modules.nextcloud.clouds import clouds as nextcloud_clouds
from app.modules.nextcloud.files import RedisViewCache
from app.modules.nextcloud.router import router as nextcloud_router
from app.modules.notifications.provider import close_mail_pool, create_mail_pool
from app.modules.notifications.push_router import router as push_router
from app.modules.notifications.router import (
    admin_router as notification_settings_router,
)
from app.modules.notifications.router import router as notifications_router
from app.modules.notifications.router import (
    templates_router as mail_templates_router,
)
from app.modules.orders.list_router import router as orders_list_router
from app.modules.orders.router import router as orders_router
from app.modules.paperless.router import admin_router as paperless_admin_router
from app.modules.paperless.router import router as paperless_router
from app.modules.privacy.request_router import router as erasure_request_router
from app.modules.privacy.router import router as privacy_router
from app.modules.protocol.documents_router import router as protocol_documents_router
from app.modules.protocol.public_images_router import router as public_media_router
from app.modules.protocol.public_router import router as public_protocol_router
from app.modules.protocol.router import router as protocol_router
from app.modules.push_actions.router import router as push_actions_router
from app.modules.roles.router import router as roles_router
from app.modules.search.router import router as search_router
from app.modules.staff.admin_router import router as staff_admin_router
from app.modules.staff.router import router as staff_router
from app.modules.statuses.router import router as statuses_router
from app.modules.team_pages.meeting_settings_router import router as meeting_settings_router
from app.modules.team_pages.router import router as teams_router
from app.modules.team_pages.tabs_router import router as team_tabs_router
from app.modules.teams.members import member_team_ids
from app.modules.todos.links_router import router as links_router
from app.modules.todos.router import router as todos_router
from app.modules.todos.socket import ws_router as todos_ws_router
from app.modules.translations.router import public_router as i18n_public_router
from app.modules.translations.router import router as translations_router
from app.modules.voting.router import router as voting_router
from app.settings import Settings, get_settings
from app.shared.errors import register_exception_handlers, use_problem_json_contract

api_router = APIRouter(prefix="/api")


@api_router.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    """Liveness endpoint (container healthcheck)."""
    return {"status": "ok"}


api_router.include_router(auth_router)
api_router.include_router(account_router)
api_router.include_router(applicant_login_router)
api_router.include_router(oauth_router)
api_router.include_router(oauth_admin_router)
api_router.include_router(mcp_router)
api_router.include_router(oauth_well_known_router)
api_router.include_router(forms_router)
api_router.include_router(form_versions_router)
api_router.include_router(application_types_router)
api_router.include_router(applications_router)
api_router.include_router(application_links_router)
api_router.include_router(application_amend_router)
api_router.include_router(application_observers_router)
api_router.include_router(application_pdf_router)
api_router.include_router(documents_router)
api_router.include_router(document_admin_router)
api_router.include_router(document_privacy_router)
api_router.include_router(flow_router)
api_router.include_router(forced_status_router)
api_router.include_router(voting_router)
api_router.include_router(vote_open_router)
api_router.include_router(livevote_router)
api_router.include_router(public_meeting_router)
api_router.include_router(protocol_router)
api_router.include_router(protocol_documents_router)
api_router.include_router(public_protocol_router)
api_router.include_router(notifications_router)
api_router.include_router(notification_settings_router)
api_router.include_router(mail_templates_router)
api_router.include_router(push_router)
api_router.include_router(push_actions_router)
api_router.include_router(budget_tree_router)
api_router.include_router(budget_plan_router)
api_router.include_router(calendar_router)
api_router.include_router(calendar_admin_router)
api_router.include_router(public_calendar_router)
api_router.include_router(paperless_router)
api_router.include_router(nextcloud_router)
api_router.include_router(paperless_admin_router)
api_router.include_router(statuses_router)
api_router.include_router(avatars_router)
api_router.include_router(antiabuse_router)
api_router.include_router(files_router)
api_router.include_router(media_router)
api_router.include_router(public_media_router)
api_router.include_router(audit_router)
api_router.include_router(config_revision_router)
api_router.include_router(admin_router)
api_router.include_router(delegations_router)
api_router.include_router(privacy_router)
api_router.include_router(erasure_request_router)
api_router.include_router(backup_router)
api_router.include_router(search_router)
api_router.include_router(activity_router)
api_router.include_router(graph_router)
api_router.include_router(orders_list_router)
api_router.include_router(orders_router)
api_router.include_router(staff_router)
api_router.include_router(staff_admin_router)
api_router.include_router(events_router)
api_router.include_router(event_sales_router)
api_router.include_router(pretix_router)
api_router.include_router(pretix_admin_router)
api_router.include_router(mollie_admin_router)
api_router.include_router(todos_router)
api_router.include_router(links_router)
api_router.include_router(todos_ws_router)
api_router.include_router(admin_authed_router)
api_router.include_router(team_tabs_router)
api_router.include_router(teams_router)
api_router.include_router(meeting_settings_router)
api_router.include_router(roles_router)
api_router.include_router(site_config_public_router)
api_router.include_router(translations_router)
api_router.include_router(i18n_public_router)


async def _bootstrap_admins_on_startup(settings: Settings) -> None:  # pragma: no cover
    """Grant the admin role to matched existing principals on startup.

    The sweep is best effort. Without bootstrap config, which is the normal case, it
    touches no database. It logs an error and never raises it, because app startup
    must not fail here.
    """
    if not (settings.bootstrap_admin_subject_set or settings.bootstrap_admin_email_set):
        return
    from app.modules.auth.bootstrap import ensure_bootstrap_admins

    try:
        sessionmaker = get_sessionmaker()
        async with sessionmaker() as db:
            await ensure_bootstrap_admins(db, settings)
            await db.commit()
    except Exception:
        logging.getLogger("app.auth.bootstrap").warning(
            "bootstrap admin startup sweep skipped (db unavailable?)", exc_info=True
        )


def _start_nextcloud(settings: Settings, redis_client: object) -> None:
    """Check `NEXTCLOUD_CLOUDS` and give the file views the Redis cache (spec 003252).

    A wrong entry stops the start with a message that names the entry, never its secret.
    """
    nextcloud_clouds(settings)
    nextcloud_files.cache_of = lambda: RedisViewCache(redis_client)  # pyright: ignore[reportArgumentType]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Open and close the shared clients of the app.

    The arq pool (mail and scan jobs) and the object storage are best effort: without Redis
    or MinIO they are None, and uploads answer 503. The Redis client of the live vote
    connects lazily on the first PUBLISH or SUBSCRIBE, so creating it is cheap.
    """
    settings = get_settings()
    arq_pool = await create_mail_pool(settings.redis_url)
    import redis.asyncio as aioredis

    livevote_redis = aioredis.from_url(settings.redis_url)
    broker = RedisBroker(livevote_redis)
    clients = {
        "arq_pool": arq_pool,
        "object_storage": build_object_storage(settings),
        "broker": broker,
        "locker": RedisLocker(livevote_redis),
        "meeting_publisher": BrokerPublisher(broker),
    }
    for name, client in clients.items():
        setattr(app.state, name, client)
    await _bootstrap_admins_on_startup(settings)
    _start_nextcloud(settings, livevote_redis)
    try:
        yield
    finally:
        await dispose_engine()
        await close_mail_pool(getattr(app.state, "arq_pool", None))
        state = getattr(app, "state", None)
        redis_client = getattr(state, "_antiabuse_redis", None) if state is not None else None
        if redis_client is not None:
            await redis_client.aclose()
        await livevote_redis.aclose()


def _flow_action_dispatcher(conn: HTTPConnection) -> ActionDispatcher:
    """Build the flow action dispatcher: notify, webhook, addToNextSession, assignBudget.

    The dispatcher reads the arq pool from the app state. Without a pool it logs the
    notify mails and the webhook deliveries and keeps them pending. The API never
    blocks. The override on `get_action_dispatcher` reaches every route that fires a
    transition: the flow routes, `POST /votes/{id}/close` and the live-vote routes.

    The parameter is an `HTTPConnection`, not a `Request`. FastAPI injects an
    `HTTPConnection` for HTTP routes and for WebSocket routes. The live-vote sockets
    (`/ws/meetings/{id}` and the beamer) also resolve this override. A `Request`
    parameter makes these sockets fail with `TypeError` before the handshake.
    """
    pool = getattr(conn.app.state, "arq_pool", None)
    return build_worker_dispatcher(pool, get_sessionmaker())


def _email_session_resolver() -> EmailSessionResolver:
    """Give `app.deps` the e-mail session lookup of `applications` (spec 000649)."""
    return resolve_email_session


def _budget_options() -> BudgetOptions:
    """Give `forms` the cost-center options of `budget` (spec 000651)."""
    return budget_field_options


def _form_gate() -> FormGate:
    """Give `forms` the gate of the audience of an Antragsart (spec 003451)."""
    return may_read_form


def _teams_read() -> TeamsRead:
    """Give `application_types` the read of the teams of a person (spec 003451)."""
    return member_team_ids


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app with its middleware, handlers and routers.

    CORS stays unregistered on purpose: no cross-origin access. The last middleware added
    becomes the outermost one. LegacyPath is outermost, so every other middleware and the
    route see the English path of an old German API path (spec 000592). SecurityHeaders
    comes next, so its headers also reach the CSRF and 429 responses; then come the trace
    id, CSRF, and innermost the default write rate limit. All but LegacyPath are
    BaseHTTPMiddleware, so a WebSocket scope passes through them untouched.

    OAuth discovery (RFC 8414/9728) sits at the root, per well-known convention. The public
    share pages ``/s/<token>`` sit at the root and NOT under /api, because Matrix, WhatsApp
    and Signal build a link preview by fetching the URL server-side and reading the
    OpenGraph tags. The answer must be HTML from a path nginx proxies ahead of the SPA
    fallback; under /api it would work but read as an internal URL in a chat.
    """
    config = settings or get_settings()
    configure_logging(config.log_level)

    app = FastAPI(
        title=config.app_name,
        version=config.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(DefaultWriteRateLimitMiddleware, settings=config)
    app.add_middleware(CsrfMiddleware, settings=config)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(LegacyPathMiddleware)

    register_exception_handlers(app)

    app.dependency_overrides.update(
        {
            get_action_dispatcher: _flow_action_dispatcher,
            get_email_session_resolver: _email_session_resolver,
            get_budget_options: _budget_options,
            get_form_gate: _form_gate,
            get_teams_read: _teams_read,
        }
    )

    app.include_router(api_router, dependencies=[Depends(feature_gate)])
    app.include_router(oauth_well_known_router)
    app.include_router(document_key_router)
    use_problem_json_contract(app)
    return app


app = create_app()
