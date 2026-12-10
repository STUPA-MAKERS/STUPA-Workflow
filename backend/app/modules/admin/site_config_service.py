"""Site-config and branding service.

The service versions the config like form and flow. A save writes a new active
version and deactivates the one before; there is no draft. Each save writes a
config revision and a ``config_activation`` audit entry. A partial unique index
allows at most one active version. Inactive rows from the time of the draft stay
as history and are never read as a draft.

``admin.branding.Branding`` validates the branding. A logo must be an image and
inline SVG is not allowed. Invalid branding fails with 422. Every write of a
branding from a request (save, restore, revert) scans each inline logo with ClamAV
before the store (``files.scanner.scan_or_raise``), because the stored bytes are the
bytes of the client: an infected logo fails with 415, and a missing or failed
scanner in production with 503.
"""

from __future__ import annotations

from typing import Any, Literal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.page_head import app_name, app_short_name, description, render_page_head
from app.modules.admin.schemas import (
    AttachmentLimitsOut,
    HelpPageSettings,
    LinkHostsSettings,
    PublicHelpOut,
    PublicSiteConfigOut,
    SiteConfigOut,
)
from app.modules.application_types.models import ApplicationType
from app.modules.applications.guest_settings import load_guest_settings
from app.modules.audit.actions import AuditAction
from app.modules.config_revision.service import (
    ENTITY_SITE_CONFIG,
    GLOBAL_ID,
    ConfigRevisionService,
)
from app.modules.files.scanner import scan_or_raise
from app.modules.site_config.brand_images import MASKABLE_SIZES, IconPurpose, has_icon_mark
from app.modules.site_config.branding import (
    Branding,
    HelpSettings,
    PublicBranding,
    report_url_valid,
)
from app.modules.site_config.feature_uses import FeatureUse, flow_uses, type_uses, uses_of
from app.modules.site_config.features import (
    ALL_FEATURES,
    Feature,
    FeatureSwitches,
    enabled_features,
)
from app.modules.site_config.models import SiteConfigVersion
from app.modules.site_config.reads import branding_of
from app.modules.web_links.address import host_entry
from app.settings import Settings, get_settings
from app.shared.errors import ConflictError, ValidationProblem

#: The manifest colour per theme: the surface of the bottom bar (``--color-surface-3`` of
#: the ui-kit tokens). Chrome cannot draw an installed Android app under the system
#: navigation bar and paints that bar with a manifest colour, ``theme_color`` or
#: ``background_color`` depending on the version. Both take the bottom bar surface, so the
#: two bars meet without a seam in every version; the splash screen shows the same colour.
#: The status bar follows the ``theme-color`` meta tag of the page (frontend ThemeService),
#: so it keeps the page background. The manifest has no per-scheme variant, so the
#: frontend links ``?scheme=dark`` while the dark theme is in effect, and
#: ``?scheme=contrast`` while "Hoher Kontrast" is on, because its bottom bar is black.
MANIFEST_COLORS: dict[str, str] = {
    "light": "#e6e9e5",
    "dark": "#262a27",
    "contrast": "#000000",
}

#: The colour schemes that the manifest route serves.
ManifestScheme = Literal["light", "dark", "contrast"]

#: The sizes of the ``any`` icons in the manifest.
_MANIFEST_ICON_SIZES: tuple[int, ...] = (72, 96, 128, 144, 152, 192, 384, 512)

#: The static manifest fields, that is everything except the names, the description, the
#: icons and the colours.
#: They are the single source of truth for the PWA manifest that the API serves.
#: The fixed ``id`` keeps an installed app the same app when ``start_url`` changes.
#: The shortcut names are German like ``lang`` and equal those of
#: ``frontend/public/manifest.webmanifest``. ``launch_handler`` opens an app link in
#: the running app, not in a second window.
_MANIFEST_BASE: dict[str, Any] = {
    "lang": "de",
    "id": "/",
    "display": "standalone",
    "scope": "./",
    "start_url": "./",
    "launch_handler": {"client_mode": ["navigate-existing", "auto"]},
}

#: The shortcuts of the manifest: name and target.
_SHORTCUTS: tuple[tuple[str, str], ...] = (
    ("Neuer Antrag", "apply"),
    ("Meine To-Dos", "todos"),
    ("Sitzungen", "meetings"),
)


def _icon(prefix: str, query: str, size: int, purpose: IconPurpose) -> dict[str, str]:
    kind = "icon-maskable" if purpose == "maskable" else "icon"
    return {
        "src": f"{prefix}{kind}-{size}x{size}.png{query}",
        "sizes": f"{size}x{size}",
        "type": "image/png",
        "purpose": purpose,
    }


def manifest_icons(branding: Branding, version: int) -> dict[str, Any]:
    """Return the icons and the shortcuts of the manifest.

    With a Bildmarke the icons come from the branding image route, each with ``?v=`` of
    the version, so an installed app fetches a new icon after a save
    (spec 001092). Without one they are the built-in icons of the
    frontend build (``frontend/public/icons``). The paths are relative to
    ``/manifest.webmanifest``, that is to the root.
    """
    prefix, query = (
        ("api/branding/icons/", f"?v={version}") if has_icon_mark(branding) else ("icons/", "")
    )
    shortcut = {k: v for k, v in _icon(prefix, query, 96, "any").items() if k != "purpose"}
    return {
        "icons": [
            *(_icon(prefix, query, size, "any") for size in _MANIFEST_ICON_SIZES),
            *(_icon(prefix, query, size, "maskable") for size in MASKABLE_SIZES),
        ],
        "shortcuts": [{"name": name, "url": url, "icons": [shortcut]} for name, url in _SHORTCUTS],
    }


class SiteConfigService:
    """Site-config operations bound to an ``AsyncSession``.

    Without explicit settings the logo scan reads ``get_settings()``, so the scan
    never falls back to a skip.
    """

    def __init__(self, session: AsyncSession, *, settings: Settings | None = None) -> None:
        """Bind the service to a session and the settings."""
        self.session = session
        self.settings = settings

    async def _scan_logos(self, branding: Branding) -> None:
        """Scan every inline logo of the branding before the store.

        Raises:
            UnsupportedMediaTypeError: The virus scan found a signature (415).
            ServiceUnavailableError: The virus scan is unavailable in production (503).
        """
        settings = self.settings or get_settings()
        for asset in branding.logos.values():
            data = asset.inline_bytes()
            if data is not None:
                await scan_or_raise(data, settings)

    async def _active(self) -> SiteConfigVersion | None:
        return (
            await self.session.scalars(
                select(SiteConfigVersion).where(SiteConfigVersion.active.is_(True))
            )
        ).first()

    async def _latest(self) -> SiteConfigVersion | None:
        return (
            await self.session.scalars(
                select(SiteConfigVersion).order_by(SiteConfigVersion.version.desc())
            )
        ).first()

    async def get(self) -> SiteConfigOut:
        """Return the active branding and its version (0 without one)."""
        active = await self._active()
        return SiteConfigOut(version=active.version if active else 0, branding=branding_of(active))

    async def save(self, branding: Branding, actor: str) -> SiteConfigOut:
        """Save the branding as the new active version.

        The admin pages save directly, without a draft. ``help`` and ``features`` in the
        payload are ignored and keep the values of the active version, because the pages
        "Hilfe" and "Funktionen" are their only writers: an editor that loaded the
        branding earlier sends stale values back, and a save of them would change a link
        or switch a feature on again unnoticed.
        """
        return await self.restore_branding(branding, actor, action=AuditAction.CONFIG_ACTIVATION)

    async def restore_branding(
        self,
        branding: Branding,
        actor: str,
        *,
        action: AuditAction = AuditAction.CONFIG_CHANGE,
        extra_data: dict[str, Any] | None = None,
        section: str | None = None,
    ) -> SiteConfigOut:
        """Replay a branding config as the new active version (restore or revert).

        The method creates a new active ``SiteConfigVersion`` from the snapshot and
        deactivates the rest. It writes a ``config_revision`` entry plus the linked audit
        entry. Earlier versions stay. ``help`` keeps the value of the active version,
        because the page "Hilfe" is its only writer: a restore of an older snapshot would
        otherwise bring back its links. ``features`` keeps the active value for the same
        reason, and because the switches need their own permission; so does ``linkHosts``
        for the page "Link-Hosts". ``section`` is the revert of a save of one of these pages
        (``features`` or ``linkHosts``): it takes only that part of the snapshot and keeps
        the rest of the active branding. A revert of the switches refuses a feature in use
        like the save does. The inline logos pass the virus scan first (``_scan_logos``).

        Raises:
            ConflictError: The revert of the switches would switch off a feature in use
                (409 ``feature_in_use``).
        """
        await self._scan_logos(branding)
        active = branding_of(await self._active())
        if section == "features":
            await self._refuse_in_use(branding.features)
        payload = (
            active.model_copy(update=_section_of(branding, section)).model_dump(by_alias=True)
            if section is not None
            else _with_sections_of(branding, active)
        )
        await self._write(
            payload,
            actor,
            action=action,
            extra_data={**(extra_data or {}), **({"section": section} if section else {})},
        )
        await self.session.commit()
        return await self.get()

    async def _write(
        self,
        snapshot: dict[str, Any],
        actor: str,
        *,
        action: AuditAction,
        extra_data: dict[str, Any],
    ) -> None:
        """Add ``snapshot`` as the new active version with its config revision.

        The active version is deactivated before the add, because the partial unique
        index allows one active row. The caller commits.
        """
        latest = await self._latest()
        base = latest.version if latest is not None else 0
        await self.session.execute(
            update(SiteConfigVersion).where(SiteConfigVersion.active.is_(True)).values(active=False)
        )
        row = SiteConfigVersion(version=base + 1, active=True, branding=snapshot, created_by=actor)
        self.session.add(row)
        await self.session.flush()
        await ConfigRevisionService(self.session).record(
            entity_type=ENTITY_SITE_CONFIG,
            entity_id=GLOBAL_ID,
            snapshot=snapshot,
            actor=actor,
            action=action,
            extra_data={**extra_data, "siteConfigVersion": row.version},
        )

    async def public(self) -> PublicSiteConfigOut:
        """Return the public active branding config (auth-free).

        The response also holds ``confirmTtlHours`` and ``linkTtlDays`` from the
        guest settings, so the wizard can tell a guest how long the confirmation
        waits and how long the link works. ``attachmentLimits`` comes from the
        settings of the draft upload.
        """
        active = await self._active()
        guest = await load_guest_settings(self.session)
        settings = get_settings()
        branding = branding_of(active)
        return PublicSiteConfigOut(
            version=active.version if active else 0,
            branding=PublicBranding.model_validate(branding.model_dump(by_alias=True)),
            help=PublicHelpOut(
                wiki_url=branding.help.wiki_url, report_url=branding.help.report_url
            ),
            features=_enabled_switches(branding.features),
            web_links=bool(branding.link_hosts),
            confirm_ttl_hours=guest.confirm_ttl_hours,
            link_ttl_days=guest.link_ttl_days,
            attachment_limits=AttachmentLimitsOut(
                max_file_bytes=settings.attachment_max_bytes,
                max_draft_files=settings.attachment_draft_max_files,
                max_draft_bytes=settings.attachment_draft_max_bytes,
            ),
        )

    async def help_page(self) -> HelpPageSettings:
        """Return the help settings of the active branding."""
        return _help_page_of(branding_of(await self._active()))

    async def put_help_page(self, payload: HelpPageSettings, actor: str) -> HelpPageSettings:
        """Save the help settings as a new active version.

        The method copies the active branding, replaces ``help`` and writes it as a new
        active version with a config revision and the ``config_activation`` audit entry,
        as ``save`` does.

        Raises:
            ValidationProblem: ``reportUrl`` is not empty, http(s) or ``mailto:`` (422
                ``help_report_url_invalid``, spec 003280).
        """
        if not report_url_valid(payload.report_url):
            raise ValidationProblem(
                "The address must be empty, an http(s) address or a mailto: address.",
                code="help_report_url_invalid",
                errors=[{"field": "reportUrl", "msg": "invalid"}],
            )
        active = branding_of(await self._active())
        help_settings = HelpSettings(wikiUrl=payload.wiki_url, reportUrl=payload.report_url)
        branding = active.model_copy(update={"help": help_settings})
        await self._write(
            branding.model_dump(by_alias=True),
            actor,
            action=AuditAction.CONFIG_ACTIVATION,
            extra_data={"section": "help"},
        )
        await self.session.commit()
        return _help_page_of(branding)

    async def features(self) -> FeatureSwitches:
        """Return the stored feature switches of the active branding."""
        return branding_of(await self._active()).features

    async def put_features(self, payload: FeatureSwitches, actor: str) -> FeatureSwitches:
        """Save the feature switches as a new active version.

        The method copies the active branding, replaces ``features`` and writes it as a
        new active version with a config revision and the ``config_activation`` audit
        entry. The revision carries ``section = features``, so a revert of the entry
        sets only the switches back. The caller commits.

        Raises:
            ConflictError: The save would switch off a feature that the active flow
                or an Antragsart uses (409 ``feature_in_use``). ``errors`` names
                each use.
        """
        await self._refuse_in_use(payload)
        branding = branding_of(await self._active()).model_copy(update={"features": payload})
        await self._write(
            branding.model_dump(by_alias=True),
            actor,
            action=AuditAction.CONFIG_ACTIVATION,
            extra_data={"section": "features"},
        )
        return payload

    async def link_hosts(self) -> LinkHostsSettings:
        """Return the entries of the page "Link-Hosts" (spec 003394)."""
        return LinkHostsSettings(hosts=list(branding_of(await self._active()).link_hosts))

    async def put_link_hosts(self, payload: LinkHostsSettings, actor: str) -> LinkHostsSettings:
        """Save the entries of the page "Link-Hosts" as a new active version.

        Each entry is a host name or a host name after ``*.``, in lower case and
        punycode; the same entry stays once. The save writes a config revision with
        ``section = linkHosts`` and the ``config_activation`` audit entry, so a revert
        sets only the list back. The caller commits.

        Raises:
            ValidationProblem: An entry is no host name (422 ``link_host_invalid``).
        """
        entries = [host_entry(raw) for raw in payload.hosts]
        wrong = [i for i, entry in enumerate(entries) if entry is None]
        if wrong:
            raise ValidationProblem(
                "Each entry must be a host name or a host name after *.",
                code="link_host_invalid",
                errors=[{"field": f"hosts.{i}", "msg": "invalid"} for i in wrong],
            )
        hosts = list(dict.fromkeys(entry for entry in entries if entry is not None))
        branding = branding_of(await self._active()).model_copy(update={"link_hosts": hosts})
        await self._write(
            branding.model_dump(by_alias=True),
            actor,
            action=AuditAction.CONFIG_ACTIVATION,
            extra_data={"section": "linkHosts"},
        )
        return LinkHostsSettings(hosts=hosts)

    async def _refuse_in_use(self, switches: FeatureSwitches) -> None:
        """Refuse switches that turn off a feature in use.

        An Antrag must not stop in a state that waits for a vote or a meeting that
        nobody can open, so the admin removes each use first.

        Raises:
            ConflictError: The active flow or an Antragsart uses a feature that
                ``switches`` turns off (409 ``feature_in_use``).
        """
        blocking = uses_of(await self._uses(), ALL_FEATURES - enabled_features(switches))
        if blocking:
            raise ConflictError(
                "The Antrag flow or an Antragsart uses a feature that would go off.",
                code="feature_in_use",
                errors=[use.as_error() for use in blocking],
            )

    async def _uses(self) -> tuple[FeatureUse, ...]:
        """Return every use of a feature by the active flow and the Antragsarten."""
        from app.modules.admin.service.flow import FlowOps

        graph = await FlowOps(self.session).get_active_global_flow()
        budget_types = (
            await self.session.scalars(
                select(ApplicationType.name_i18n)
                .where(ApplicationType.has_budget.is_(True))
                .order_by(ApplicationType.key)
            )
        ).all()
        return (*flow_uses(graph), *type_uses(budget_types))

    async def manifest(self, scheme: ManifestScheme = "light") -> dict[str, Any]:
        """Build the PWA manifest from the active branding config.

        ``name``, ``short_name`` and ``description`` come from the config. An empty
        value falls back to the default (``page_head``). The icons follow the Bildmarke
        (``manifest_icons``). ``theme_color`` and ``background_color`` follow
        ``scheme``. All other fields are static.
        """
        active = await self._active()
        branding = branding_of(active)
        return {
            "name": app_name(branding),
            "short_name": app_short_name(branding),
            "description": description(branding),
            **_MANIFEST_BASE,
            **manifest_icons(branding, active.version if active else 0),
            "theme_color": MANIFEST_COLORS[scheme],
            "background_color": MANIFEST_COLORS[scheme],
        }

    async def branding_and_version(self) -> tuple[Branding, int]:
        """Return the active branding and its version (0 without one)."""
        active = await self._active()
        return branding_of(active), active.version if active else 0

    async def page_head(self, base_url: str) -> str:
        """Render the branded page head of the app shell (``page_head``)."""
        branding, version = await self.branding_and_version()
        return render_page_head(branding, base_url=base_url, version=version)


def _with_sections_of(branding: Branding, source: Branding) -> dict[str, Any]:
    """Dump ``branding`` with ``help``, ``features`` and ``linkHosts`` taken from ``source``."""
    return branding.model_copy(
        update={"help": source.help, "features": source.features, "link_hosts": source.link_hosts}
    ).model_dump(by_alias=True)


def _section_of(branding: Branding, section: str) -> dict[str, Any]:
    """The part ``section`` of ``branding`` as a ``model_copy`` update."""
    return (
        {"link_hosts": branding.link_hosts}
        if section == "linkHosts"
        else {"features": branding.features}
    )


def _enabled_switches(switches: FeatureSwitches) -> FeatureSwitches:
    """Return the features that are on as switches, for the public config."""
    enabled = enabled_features(switches)
    return FeatureSwitches(**{feature.value: feature in enabled for feature in Feature})


def _help_page_of(branding: Branding) -> HelpPageSettings:
    return HelpPageSettings(wikiUrl=branding.help.wiki_url, reportUrl=branding.help.report_url)
