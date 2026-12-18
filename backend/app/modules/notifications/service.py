"""Notifications service: template CRUD, the `notify` action, magic link.

The service wires the building blocks (resolver, templating, queue) to the DB and the
settings:

`mail_template`: CRUD and preview.
`handle_notify_action`: the handler of the `notify` flow action.
`send_magic_link`: renders and sends the magic-link mail.

The API never sends a mail synchronously. The service only enqueues and the arq worker
sends. When the queue is missing (no Redis) the service logs the drop and skips it. It
never blocks the request.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.brand import MailBrand, load_mail_brand
from app.modules.notifications.compose import branded_mail
from app.modules.notifications.kinds import NOTIFICATION_KINDS, kind_default
from app.modules.notifications.links import MailLink
from app.modules.notifications.mail import MailAttachment, MailMessage, compute_idempotency_key
from app.modules.notifications.models import (
    MailTemplate,
    NotificationPreference,
    NotificationSettings,
)
from app.modules.notifications.push_service import PushButton, PushNote, PushService
from app.modules.notifications.queue import MailQueue, PushQueue
from app.modules.notifications.recipients import RecipientResolver, SpecExpander
from app.modules.notifications.schemas import (
    MailPreviewOut,
    MailPreviewPayloadRequest,
    MailPreviewRequest,
    MailTemplateCreate,
    MailTemplateOut,
    MailTemplateUpdate,
    MailTemplateUpsert,
)
from app.modules.notifications.templating import RenderedMail, TemplateRenderError, render_mail
from app.settings import Settings, get_settings
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem

if TYPE_CHECKING:
    from app.modules.notifications.templates_catalogue import MailTemplateSpec

logger = logging.getLogger("app.notifications")

MAGIC_LINK_TEMPLATE_KEY = "magic_link"

#: The placeholders that every mail template can use, next to the ones of its catalogue
#: entry. The editor lists them with each builtin template.
COMMON_PLACEHOLDERS: dict[str, str] = {"platformName": "Name der Plattform (aus dem Branding)"}

#: Builtin magic-link subject, used when the DB has no ``magic_link`` template. The
#: body states no lifetime, because by default a link has no expiry.
_BUILTIN_MAGIC_LINK_SUBJECT = {
    "de": "Ihr Zugangslink für {{ platformName }}",
    "en": "Your access link for {{ platformName }}",
}
_BUILTIN_MAGIC_LINK_BODY = {
    "de": "Hallo,\n\nüber diesen Link gelangen Sie zu Ihrem Antrag:\n{{ link }}\n\n"
    "Bewahren Sie den Link vertraulich auf. Er öffnet Ihren Antrag. Wenn Sie das "
    "nicht angefordert haben, ignorieren Sie diese Mail.\n",
    "en": "Hello,\n\nuse this link to access your application:\n{{ link }}\n\n"
    "Keep this link private. It opens your application. If you did not request it, "
    "ignore this email.\n",
}

#: Template key of the login link of the e-mail login (all Anträge of an address).
EMAIL_LOGIN_TEMPLATE_KEY = "email_login"
_BUILTIN_EMAIL_LOGIN_SUBJECT = {
    "de": "Ihr Login-Link zu Ihren Anträgen",
    "en": "Your login link to your applications",
}
_BUILTIN_EMAIL_LOGIN_BODY = {
    "de": "Hallo,\n\nüber diesen Link sehen und bearbeiten Sie alle Anträge, die Sie mit "
    "dieser Adresse gestellt haben:\n{{ link }}\n\nDer Link funktioniert einmal "
    "und läuft bald ab. Danach fordern Sie auf der Anmeldeseite einen neuen an. Wenn "
    "Sie das nicht angefordert haben, ignorieren Sie diese Mail.\n",
    "en": "Hello,\n\nuse this link to see and edit every application that you filed "
    "with this address:\n{{ link }}\n\nThe link works once and ends soon. After "
    "that, request a new one on the login page. If you did not request it, ignore "
    "this email.\n",
}
#: Template of a ``notify`` action without ``templateKey``. When it is absent, the
#: variable-free builtin applies, which is safe under StrictUndefined.
DEFAULT_NOTIFY_TEMPLATE_KEY = "status_update"
#: Team-facing default for the non-applicant recipients of such an action.
TEAM_NOTIFY_TEMPLATE_KEY = "status_update_team"
#: Builtin notify subject. It names the title of the Antrag (spec 003901).
_BUILTIN_NOTIFY_SUBJECT = {
    "de": "Aktualisierung zu Ihrem Antrag"
    "{% if applicationTitle %} „{{ applicationTitle }}“{% endif %}",
    "en": 'Update on your application{% if applicationTitle %} "{{ applicationTitle }}"{% endif %}',
}
#: Block that shows an approval with deviations. The dispatcher sets
#: ``amountDeviates`` and ``conditions`` for a flow mail; the ``is defined`` tests keep
#: the block safe under StrictUndefined for a caller without these keys.
DECISION_BLOCK = {
    "de": "{% if (amountDeviates is defined and amountDeviates)"
    " or (conditions is defined and conditions) %}"
    "\n\nDer Antrag wurde mit Abweichungen genehmigt."
    "{% if amountDeviates is defined and amountDeviates %}"
    "\nBeantragt: {{ requestedAmount }}\nBewilligt: {{ approvedAmount }}{% endif %}"
    "{% if conditions is defined and conditions %}\nAuflagen:"
    "{% for condition in conditions %}\n- {{ condition }}{% endfor %}{% endif %}"
    "{% endif %}",
    "en": "{% if (amountDeviates is defined and amountDeviates)"
    " or (conditions is defined and conditions) %}"
    "\n\nThe application was approved with deviations."
    "{% if amountDeviates is defined and amountDeviates %}"
    "\nRequested: {{ requestedAmount }}\nApproved: {{ approvedAmount }}{% endif %}"
    "{% if conditions is defined and conditions %}\nConditions:"
    "{% for condition in conditions %}\n- {{ condition }}{% endfor %}{% endif %}"
    "{% endif %}",
}
#: Builtin notify body. It names the title and the new status when they are supplied.
_BUILTIN_NOTIFY_BODY = {
    "de": "Hallo,\n\nes gibt eine Aktualisierung zu Ihrem Antrag"
    "{% if applicationTitle %} „{{ applicationTitle }}“{% endif %}."
    "{% if status %}\n\nNeuer Status: {{ status }}{% endif %}" + DECISION_BLOCK["de"] + "\n",
    "en": "Hello,\n\nthere is an update on your application"
    '{% if applicationTitle %} "{{ applicationTitle }}"{% endif %}.'
    "{% if status %}\n\nNew status: {{ status }}{% endif %}" + DECISION_BLOCK["en"] + "\n",
}


class NotificationService:
    """DB-backed notification operations bound to an `AsyncSession`."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        queue: MailQueue | None = None,
        settings: Settings | None = None,
        expand_specs: SpecExpander | None = None,
    ) -> None:
        """Bind the service to a session, an optional mail queue and the settings.

        ``expand_specs`` resolves the recipient kinds that need an application. A
        sender that mails about an application passes
        `app.modules.applications.mail_data.application_specs`.
        """
        self.session = session
        self.queue = queue
        self.settings = settings or get_settings()
        self.resolver = RecipientResolver(session, expand_specs)
        self._brand: MailBrand | None = None

    async def brand(self) -> MailBrand:
        """Return the mail brand of the active branding; the service reads it once."""
        if self._brand is None:
            self._brand = await load_mail_brand(self.session, self.settings)
        return self._brand

    async def render_context(self, context: dict[str, Any]) -> dict[str, Any]:
        """Return the context of a render: ``platformName`` plus the values of the caller.

        Every template can name the platform as ``{{ platformName }}``
        (spec 000998).
        """
        return {"platformName": (await self.brand()).name, **context}

    async def _render_builtin(
        self,
        *,
        subject_i18n: dict[str, str],
        body_i18n: dict[str, str],
        context: dict[str, Any],
        lang: str | None,
        body_html_i18n: dict[str, str] | None = None,
    ) -> RenderedMail:
        """Render a builtin subject and body in ``lang`` or the default language."""
        return render_mail(
            subject_i18n=subject_i18n,
            body_i18n=body_i18n,
            body_html_i18n=body_html_i18n,
            context=await self.render_context(context),
            lang=lang or self.settings.mail_default_lang,
            default_lang=self.settings.mail_default_lang,
        )

    async def create_template(self, payload: MailTemplateCreate) -> MailTemplateOut:
        """Create a mail template.

        Raises:
            ConflictError: The key exists, or a concurrent insert of the same key won
                between the read and the commit (HTTP 409, so the client retries
                instead of seeing 500).
        """
        existing = await self._get_template_by_key(payload.key)
        if existing is not None:
            raise ConflictError(
                f"mail template {payload.key!r} already exists",
                code="mail_template_exists",
            )
        tpl = MailTemplate(
            key=payload.key,
            subject_i18n=payload.subject_i18n,
            body_i18n=payload.body_i18n,
            body_html_i18n=payload.body_html_i18n,
            placeholders=payload.placeholders,
        )
        self.session.add(tpl)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(
                f"mail template {payload.key!r} already exists", code="mail_template_exists"
            ) from exc
        return _template_out(tpl)

    async def list_templates(self) -> list[MailTemplateOut]:
        """Return every mail kind, as a DB override or as the builtin default.

        The order follows the catalogue. The method appends the DB rows that are not
        in the catalogue (for example a custom flow ``templateKey``) in alphabetical
        order.
        """
        from app.modules.notifications.templates_catalogue import (
            CATALOGUE_BY_KEY,
            TEMPLATE_CATALOGUE,
        )

        rows = {t.key: t for t in (await self.session.scalars(select(MailTemplate))).all()}
        listed = [
            _template_out(rows[spec.key], source="override")
            if spec.key in rows
            else _builtin_out(spec)
            for spec in TEMPLATE_CATALOGUE
        ]
        return [
            *listed,
            *(
                _template_out(rows[key], source="override")
                for key in sorted(rows)
                if key not in CATALOGUE_BY_KEY
            ),
        ]

    async def upsert_template(self, payload: MailTemplateUpsert) -> MailTemplateOut:
        """Create or update an override by key.

        A builtin key is allowed.

        Raises:
            ValidationProblem: The key has no catalogue entry and no existing row
                (HTTP 422).

        A concurrent insert of the same key gives 409, not 500, so the client retries.
        """
        from app.modules.notifications.templates_catalogue import CATALOGUE_BY_KEY

        existing = await self._get_template_by_key(payload.key)
        if existing is None and payload.key not in CATALOGUE_BY_KEY:
            raise ValidationProblem(
                "Unknown template key.",
                errors=[{"field": "key", "msg": f"unknown: {payload.key}"}],
            )
        inserting = existing is None
        row = (
            MailTemplate(
                key=payload.key,
                subject_i18n=payload.subject_i18n,
                body_i18n=payload.body_i18n,
                body_html_i18n=payload.body_html_i18n,
                placeholders=CATALOGUE_BY_KEY[payload.key].placeholders,
            )
            if existing is None
            else existing
        )
        if inserting:
            self.session.add(row)
        else:
            row.subject_i18n = payload.subject_i18n
            row.body_i18n = payload.body_i18n
            row.body_html_i18n = payload.body_html_i18n
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if inserting:
                raise ConflictError(
                    f"mail template {payload.key!r} already exists",
                    code="mail_template_exists",
                ) from exc
            raise
        return _template_out(row, source="override")

    async def reset_template(self, key: str) -> MailTemplateOut:
        """Delete the override and restore the builtin default."""
        from app.modules.notifications.templates_catalogue import CATALOGUE_BY_KEY

        spec = CATALOGUE_BY_KEY.get(key)
        if spec is None:
            raise NotFoundError(f"mail template {key!r} not in catalogue")
        existing = await self._get_template_by_key(key)
        if existing is not None:
            await self.session.delete(existing)
            await self.session.commit()
        return _builtin_out(spec)

    async def update_template(
        self, template_id: uuid.UUID, payload: MailTemplateUpdate
    ) -> MailTemplateOut:
        """Update the given fields of a mail template.

        Raises:
            NotFoundError: The template is unknown (HTTP 404).
        """
        tpl = await self.session.get(MailTemplate, template_id)
        if tpl is None:
            raise NotFoundError(f"mail template {template_id} not found")
        if payload.subject_i18n is not None:
            tpl.subject_i18n = payload.subject_i18n
        if payload.body_i18n is not None:
            tpl.body_i18n = payload.body_i18n
        if payload.body_html_i18n is not None:
            tpl.body_html_i18n = payload.body_html_i18n
        if payload.placeholders is not None:
            tpl.placeholders = payload.placeholders
        await self.session.commit()
        return _template_out(tpl)

    async def preview_template(
        self, template_id: uuid.UUID, req: MailPreviewRequest
    ) -> MailPreviewOut:
        """Render a mail template with a sample context.

        Raises:
            NotFoundError: The template is unknown (HTTP 404).
            ValidationProblem: The template does not render with the context (HTTP 422).
        """
        tpl = await self.session.get(MailTemplate, template_id)
        if tpl is None:
            raise NotFoundError(f"mail template {template_id} not found")
        try:
            rendered = await self._render(tpl, context=req.context, lang=req.lang)
        except TemplateRenderError as exc:
            raise ValidationProblem(
                "Template render failed.",
                errors=[{"field": "context", "msg": str(exc)}],
            ) from exc
        return MailPreviewOut(
            subject=rendered.subject,
            text=rendered.text,
            html=rendered.html,
            lang=rendered.lang,
        )

    async def preview_payload(self, req: MailPreviewPayloadRequest) -> MailPreviewOut:
        """Render a preview from an editor draft (no DB row)."""
        transient = MailTemplate(
            key="__preview__",
            subject_i18n=req.subject_i18n,
            body_i18n=req.body_i18n,
            body_html_i18n=req.body_html_i18n,
            placeholders={},
        )
        try:
            rendered = await self._render(transient, context=req.context, lang=req.lang)
        except TemplateRenderError as exc:
            raise ValidationProblem(
                "Template render failed.",
                errors=[{"field": "context", "msg": str(exc)}],
            ) from exc
        return MailPreviewOut(
            subject=rendered.subject,
            text=rendered.text,
            html=rendered.html,
            lang=rendered.lang,
        )

    async def get_notification_settings(self) -> NotificationSettings:
        """Read the platform config.

        The config is a single row. The method creates it with the defaults when the
        row is missing.
        """
        row = await self.session.get(NotificationSettings, 1)
        if row is not None:
            return row
        created = NotificationSettings(id=1)
        self.session.add(created)
        await self.session.commit()
        await self.session.refresh(created)
        return created

    async def update_notification_settings(
        self,
        *,
        actor: str,
        task_reminder_enabled: bool | None = None,
        task_reminder_after_days: int | None = None,
        task_reminder_repeat_days: int | None = None,
    ) -> NotificationSettings:
        """Update the platform config partially and audit it as CONFIG_CHANGE."""
        from app.modules.audit.actions import AuditAction
        from app.modules.audit.service import record as audit_record

        row = await self.get_notification_settings()
        if task_reminder_enabled is not None:
            row.task_reminder_enabled = task_reminder_enabled
        if task_reminder_after_days is not None:
            row.task_reminder_after_days = task_reminder_after_days
        if task_reminder_repeat_days is not None:
            row.task_reminder_repeat_days = task_reminder_repeat_days
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            target_type="notification_settings",
            target_id="1",
            data={
                "taskReminderEnabled": row.task_reminder_enabled,
                "taskReminderAfterDays": row.task_reminder_after_days,
                "taskReminderRepeatDays": row.task_reminder_repeat_days,
            },
        )
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def get_preferences(self, principal_sub: str) -> list[tuple[str, bool]]:
        """Return the effective switches of the user.

        The result holds the full catalogue with the stored deviations merged in. A
        kind without a stored row has its default (`kinds.kind_default`).
        """
        principal_id = await self._principal_id(principal_sub)
        rows = (
            (
                await self.session.execute(
                    select(NotificationPreference.kind, NotificationPreference.enabled).where(
                        NotificationPreference.principal_id == principal_id
                    )
                )
            ).all()
            if principal_id is not None
            else []
        )
        stored: dict[str, bool] = dict(rows)
        return [(k, stored.get(k, kind_default(k))) for k in NOTIFICATION_KINDS]

    async def set_preferences(
        self, principal_sub: str, items: list[tuple[str, bool]]
    ) -> list[tuple[str, bool]]:
        """Upsert the own switches in bulk.

        The method stores only the deviations from the default of each kind
        (`kinds.kind_default`) and deletes a row that equals the default.
        """
        unknown = sorted({k for k, _ in items} - set(NOTIFICATION_KINDS))
        if unknown:
            raise ValidationProblem(
                "Unknown notification kinds.",
                errors=[{"field": "preferences", "msg": f"unknown: {unknown}"}],
            )
        principal_id = await self._principal_id(principal_sub)
        if principal_id is None:
            raise NotFoundError(f"principal {principal_sub!r} not found")
        for kind, enabled in items:
            row = await self.session.get(NotificationPreference, (principal_id, kind))
            match enabled == kind_default(kind), row:
                case True, None:
                    pass
                case True, NotificationPreference() as stale:
                    await self.session.delete(stale)
                case False, None:
                    self.session.add(
                        NotificationPreference(
                            principal_id=principal_id, kind=kind, enabled=enabled
                        )
                    )
                case False, NotificationPreference() as stored:
                    stored.enabled = enabled
        await self.session.commit()
        return await self.get_preferences(principal_sub)

    async def _principal_id(self, sub: str) -> uuid.UUID | None:
        from app.modules.auth.models import Principal as PrincipalRow

        return await self.session.scalar(select(PrincipalRow.id).where(PrincipalRow.sub == sub))

    async def send_kind_mail(
        self,
        recipients: list[str],
        *,
        kind: str,
        template_key: str,
        builtin_subject: dict[str, str],
        builtin_body: dict[str, str],
        context: dict[str, Any],
        idempotency_parts: tuple[str, ...],
        lang: str | None = None,
        link: MailLink | None = None,
        builtin_html: dict[str, str] | None = None,
        attachments: tuple[MailAttachment, ...] = (),
        reply_to: str | None = None,
        push_buttons: tuple[PushButton, ...] = (),
    ) -> bool:
        """Send one notification kind, and its push to the devices that want it.

        The method drops the recipients that opted out. It prefers the DB template
        ``template_key`` and falls back to the builtin. It wraps the mail in the
        layout. ``link`` is the deep link to the element of the mail: the context
        gets it as ``link``, and the mail shows it (see `links`). ``builtin_html`` is
        the HTML body of the builtin; without it the layout escapes the text body.
        ``attachments`` go with the mail, whichever template renders it. ``reply_to``
        sets the Reply-To header. ``push_buttons`` go with the push (spec 002508, 002509).

        The push filters on its own switch, not on the mail switch (spec 002501), so a
        recipient without the mail can still get the push, and the other way round.

        Returns:
            True when the method enqueued a mail.

        The context defaults ``link`` to an empty string, so a template that uses ``{{
        link }}`` stays safe under StrictUndefined.
        """
        wanted = await filter_recipients_by_preference(self.session, recipients, kind)
        pushing = await self._push_possible(recipients, kind)
        if not wanted and not pushing:
            return False
        full_context = {"link": link.url if link is not None else "", **context}
        rendered = await self._render_kind(
            template_key,
            builtin_subject=builtin_subject,
            builtin_body=builtin_body,
            builtin_html=builtin_html,
            context=full_context,
            lang=lang,
        )
        if rendered is None:
            return False
        if pushing:
            await self._push(rendered, recipients, kind, idempotency_parts, link, push_buttons)
        if not wanted:
            return False
        return await self._enqueue(
            await self._message(
                rendered, wanted, kind, idempotency_parts, link, attachments, reply_to=reply_to
            )
        )

    async def _render_kind(
        self,
        template_key: str,
        *,
        builtin_subject: dict[str, str],
        builtin_body: dict[str, str],
        builtin_html: dict[str, str] | None,
        context: dict[str, Any],
        lang: str | None,
    ) -> RenderedMail | None:
        """Render the DB template ``template_key``, else the builtin; None on an error."""
        tpl = await self._get_template_by_key(template_key)
        try:
            return (
                await self._render(tpl, context=context, lang=lang)
                if tpl is not None
                else await self._render_builtin(
                    subject_i18n=builtin_subject,
                    body_i18n=builtin_body,
                    body_html_i18n=builtin_html,
                    context=context,
                    lang=lang,
                )
            )
        except TemplateRenderError as exc:
            logger.warning("template %r render failed: %s", template_key, exc)
            return None

    def _push_queue(self) -> PushQueue | None:
        return self.queue if isinstance(self.queue, PushQueue) else None

    async def _push_possible(self, recipients: list[str], kind: str) -> bool:
        """Return whether a push of ``kind`` may reach one of ``recipients``.

        Push is best effort: an error here logs and counts as no push, so it never
        stops the mail.
        """
        if self._push_queue() is None or not recipients:
            return False
        try:
            return await PushService(self.session, self.settings).has_receivers(recipients, kind)
        except Exception:
            logger.exception("push receiver check failed")
            return False

    async def _push(
        self,
        rendered: RenderedMail,
        recipients: list[str],
        kind: str,
        idempotency_parts: tuple[str, ...],
        link: MailLink | None,
        buttons: tuple[PushButton, ...] = (),
    ) -> None:
        """Enqueue the push of an event next to its mail (spec 002503).

        The title names the kind, the short line is the mail subject, a tap opens the
        link of the mail. A failure logs and leaves the mail alone.
        """
        queue = self._push_queue()
        if queue is None:
            return
        note = PushNote(
            kind=kind,
            line=rendered.subject,
            lang=rendered.lang,
            url=link.url if link is not None else None,
            tag=compute_idempotency_key(*idempotency_parts).removeprefix("mail:")[:32],
            buttons=buttons,
        )
        try:
            brand = await self.brand()
            jobs = await PushService(self.session, self.settings).jobs(
                note, recipients, fallback_title=brand.name
            )
            for job in jobs:
                await queue.enqueue_push(job)
        except Exception:
            logger.exception("push enqueue failed (kind=%s)", kind)

    async def handle_notify_action(
        self,
        action: dict[str, Any],
        *,
        application_id: uuid.UUID | None = None,
        application_type_id: uuid.UUID | None = None,
        context: dict[str, Any] | None = None,
        lang: str | None = None,
        idempotency_base: str | None = None,
        applicant_link: MailLink | None = None,
        team_link: MailLink | None = None,
    ) -> int:
        """Handle the `notify` flow action.

        Ad-hoc mode: ``{"type":"notify","templateKey":"...","recipients":[...]}``.

        ``applicant_link`` and ``team_link`` are the deep links to the application for
        the applicant and for the team. A guest applicant cannot open the team link,
        so a mail to both audiences goes out as two mails, each with its own link.

        Returns:
            The number of enqueued sends.

        The title and the status default to empty strings, because not every caller
        (legacy flows) supplies them and StrictUndefined would fail the send. Without
        ``templateKey`` (the flow editor often stores only the recipients), applicants
        get the applicant default and every other recipient kind the team wording. The
        audience or the template key is part of the idempotency parts, so the two sends
        get distinct keys.
        """
        specs = _as_specs(action.get("recipients", []))
        full_context = {"applicationTitle": "", "status": "", **(context or {})}
        template_key = action.get("templateKey") or action.get("template_key")
        sends = _notify_sends(
            str(template_key) if template_key else None,
            specs,
            applicant_link=applicant_link,
            team_link=team_link,
        )
        counts = [
            await self._notify_send(
                template_key=send.template_key,
                specs=send.specs,
                application_id=application_id,
                context=full_context,
                lang=lang,
                idempotency_base=idempotency_base,
                link=send.link,
                audience=send.audience,
            )
            for send in sends
        ]
        return sum(counts)

    async def _notify_send(
        self,
        *,
        template_key: str,
        specs: list[dict[str, Any]],
        application_id: uuid.UUID | None,
        context: dict[str, Any],
        lang: str | None,
        idempotency_base: str | None,
        link: MailLink | None = None,
        audience: str | None = None,
    ) -> int:
        """Resolve, filter and enqueue one `notify` send for ``template_key``.

        The notification kind comes from the catalog, because it drives the opt-out
        filter and the footer reason; an unknown or DB-only key falls back to
        ``status_update``. Without a DB template a catalog key (for example
        ``status_update_team``) uses its own builtin, every other key the
        ``status_update`` builtin. A status mail to the team only (no ``applicant``
        spec) filters on the kind ``status_update_team``, which is off by default; the
        footer reason stays ``status_update``.
        """
        from app.modules.notifications.templates_catalogue import CATALOGUE_BY_KEY

        spec = CATALOGUE_BY_KEY.get(template_key)
        reason = spec.kind if spec is not None else DEFAULT_NOTIFY_TEMPLATE_KEY
        resolved = await self.resolver.resolve(specs, application_id=application_id)
        kind = _filter_kind(reason, specs)
        recipients = await filter_recipients_by_preference(self.session, resolved, kind)
        pushing = await self._push_possible(resolved, kind)
        if not recipients and not pushing:
            logger.info("notify action resolved no recipients — skipped")
            return 0
        idem = (
            *_idem_parts(idempotency_base, "notify", str(application_id or ""), template_key),
            *((audience,) if audience is not None else ()),
        )
        full_context = {"link": link.url if link is not None else "", **context}
        rendered = await self._render_kind(
            template_key,
            builtin_subject=spec.subject_i18n if spec else _BUILTIN_NOTIFY_SUBJECT,
            builtin_body=spec.body_i18n if spec else _BUILTIN_NOTIFY_BODY,
            builtin_html=None,
            context=full_context,
            lang=lang,
        )
        if rendered is None:
            return 0
        if pushing:
            await self._push(rendered, resolved, kind, idem, link)
        if not recipients:
            return 0
        return int(
            await self._enqueue(await self._message(rendered, recipients, reason, idem, link))
        )

    async def send_magic_link(self, *, email: str, link: str, lang: str | None = None) -> None:
        """Render and enqueue the magic-link mail in `lang`.

        `lang` is the language of the application that the link opens. The applicant
        chose it at submit time, so the first mail must use it. ``None`` keeps the
        configured default language. A template without that language falls back to the
        default, as every other mail does.
        """
        await self._send_builtin_or_template(
            key=MAGIC_LINK_TEMPLATE_KEY,
            subject_i18n=_BUILTIN_MAGIC_LINK_SUBJECT,
            body_i18n=_BUILTIN_MAGIC_LINK_BODY,
            email=email,
            context={"link": link},
            lang=lang,
            idempotency=("magic_link", email, link),
        )

    async def send_email_login(self, *, email: str, link: str, lang: str | None = None) -> None:
        """Render and enqueue the login link of the e-mail login in `lang`."""
        await self._send_builtin_or_template(
            key=EMAIL_LOGIN_TEMPLATE_KEY,
            subject_i18n=_BUILTIN_EMAIL_LOGIN_SUBJECT,
            body_i18n=_BUILTIN_EMAIL_LOGIN_BODY,
            email=email,
            context={"link": link},
            lang=lang,
            idempotency=(EMAIL_LOGIN_TEMPLATE_KEY, email, link),
        )

    async def _send_builtin_or_template(
        self,
        *,
        key: str,
        subject_i18n: dict[str, str],
        body_i18n: dict[str, str],
        email: str,
        context: dict[str, Any],
        lang: str | None,
        idempotency: tuple[str, ...],
    ) -> None:
        """Render a mail from its DB template or its builtin and enqueue it to `email`."""
        tpl = await self._get_template_by_key(key)
        rendered = (
            await self._render(tpl, context=context, lang=lang)
            if tpl is not None
            else await self._render_builtin(
                subject_i18n=subject_i18n, body_i18n=body_i18n, context=context, lang=lang
            )
        )
        await self._enqueue(await self._message(rendered, [email], "magic_link", idempotency, None))

    async def _get_template_by_key(self, key: str) -> MailTemplate | None:
        return (
            await self.session.scalars(select(MailTemplate).where(MailTemplate.key == key))
        ).first()

    async def _render(
        self, tpl: MailTemplate, *, context: dict[str, Any], lang: str | None
    ) -> RenderedMail:
        return render_mail(
            subject_i18n=tpl.subject_i18n,
            body_i18n=tpl.body_i18n,
            body_html_i18n=tpl.body_html_i18n or None,
            context=await self.render_context(context),
            lang=lang or self.settings.mail_default_lang,
            default_lang=self.settings.mail_default_lang,
        )

    async def _message(
        self,
        rendered: RenderedMail,
        recipients: list[str],
        reason: str,
        idempotency_parts: tuple[str, ...],
        link: MailLink | None,
        attachments: tuple[MailAttachment, ...] = (),
        *,
        reply_to: str | None = None,
    ) -> MailMessage:
        """Build the branded mail of a render (see `compose.branded_mail`).

        The template HTML is the content of the frame. Jinja2 renders that HTML with
        autoescape. When the template has no HTML, the frame escapes the text body and
        wraps it. Every mail therefore has one consistent HTML version with the footer
        that says why the reader gets it. ``link`` adds the button to the element of
        the mail.
        """
        return branded_mail(
            brand=await self.brand(),
            settings=self.settings,
            to=tuple(recipients),
            subject=rendered.subject,
            text=rendered.text,
            html=rendered.html,
            reason=reason,
            lang=rendered.lang,
            idempotency_key=compute_idempotency_key(*idempotency_parts),
            link=link,
            attachments=attachments,
            reply_to=reply_to,
        )

    async def _render_and_enqueue(
        self,
        tpl: MailTemplate,
        recipients: list[str],
        *,
        context: dict[str, Any],
        lang: str | None,
        idempotency_parts: tuple[str, ...],
        reason: str = "generic",
        link: MailLink | None = None,
        attachments: tuple[MailAttachment, ...] = (),
        reply_to: str | None = None,
    ) -> bool:
        """Render the template and enqueue the mail.

        Returns:
            False when the method sends nothing, because of missing recipients or a
            render error.
        """
        if not recipients:
            return False
        try:
            rendered = await self._render(tpl, context=context, lang=lang)
        except TemplateRenderError as exc:
            logger.warning("template %r render failed: %s", tpl.key, exc)
            return False
        return await self._enqueue(
            await self._message(
                rendered,
                recipients,
                reason,
                idempotency_parts,
                link,
                attachments,
                reply_to=reply_to,
            )
        )

    async def _enqueue(self, msg: MailMessage) -> bool:
        if self.queue is None:
            logger.warning(
                "mail queue unavailable — message dropped (domains=%s)",
                msg.recipient_domains(),
            )
            return False
        await self.queue.enqueue(msg)
        return True


async def filter_recipients_by_preference(
    session: AsyncSession, recipients: list[str], kind: str
) -> list[str]:
    """Drop the recipients whose switch for ``kind`` is off.

    The match runs on the principal mail (CITEXT, case-insensitive). A kind that is
    on by default drops the accounts with an ``enabled = false`` row. A kind that is
    off by default (`kinds.DEFAULT_OFF_KINDS`) drops every account without an
    ``enabled = true`` row. An address without an account (anonymous applicant,
    mailing list) has no preference and stays. An unknown kind never filters. The
    send stays fail-open.
    """
    if not recipients or kind not in NOTIFICATION_KINDS:
        return recipients
    from app.modules.auth.models import Principal as PrincipalRow

    if not kind_default(kind):
        return await _opted_in(session, recipients, kind)
    disabled = (
        await session.scalars(
            select(PrincipalRow.email)
            .join(
                NotificationPreference,
                NotificationPreference.principal_id == PrincipalRow.id,
            )
            .where(
                NotificationPreference.kind == kind,
                NotificationPreference.enabled.is_(False),
                PrincipalRow.email.in_(recipients),
            )
        )
    ).all()
    blocked = {e.lower() for e in disabled if e}
    return [r for r in recipients if r.lower() not in blocked]


async def _opted_in(session: AsyncSession, recipients: list[str], kind: str) -> list[str]:
    """Keep the addresses without an account and the accounts that switched ``kind`` on."""
    from app.modules.auth.models import Principal as PrincipalRow

    rows = (
        await session.execute(
            select(PrincipalRow.email, NotificationPreference.enabled)
            .outerjoin(
                NotificationPreference,
                and_(
                    NotificationPreference.principal_id == PrincipalRow.id,
                    NotificationPreference.kind == kind,
                ),
            )
            .where(PrincipalRow.email.in_(recipients))
        )
    ).all()
    accounts = {str(email).lower() for email, _enabled in rows if email}
    allowed = {str(email).lower() for email, enabled in rows if email and enabled}
    return [r for r in recipients if r.lower() not in accounts or r.lower() in allowed]


def _filter_kind(reason: str, specs: list[dict[str, Any]]) -> str:
    """Return the preference kind of a ``notify`` send.

    A ``status_update`` send without an ``applicant`` spec goes to the team, so it
    filters on ``status_update_team``. Every other send filters on its own kind.
    """
    if reason == "status_update" and not any(s.get("kind") == "applicant" for s in specs):
        return "status_update_team"
    return reason


@dataclass(frozen=True, slots=True)
class _NotifySend:
    """One send of a ``notify`` action: a template, its specs, its link and its audience."""

    template_key: str
    specs: list[dict[str, Any]]
    link: MailLink | None
    audience: str | None = None


def _notify_sends(
    template_key: str | None,
    specs: list[dict[str, Any]],
    *,
    applicant_link: MailLink | None,
    team_link: MailLink | None,
) -> tuple[_NotifySend, ...]:
    """Split a ``notify`` action into its sends.

    An explicit template to one audience is one send. An explicit template to applicants
    and team is two sends, each with its own link and the audience in its idempotency
    parts. Without a template, applicants get the applicant default and every other
    recipient the team default, and an empty partition sends nothing.
    """
    applicant_specs = [s for s in specs if s.get("kind") == "applicant"]
    team_specs = [s for s in specs if s.get("kind") != "applicant"]
    match template_key, bool(applicant_specs and team_specs):
        case str() as key, False:
            return (_NotifySend(key, specs, applicant_link if applicant_specs else team_link),)
        case str() as key, True:
            return (
                _NotifySend(key, applicant_specs, applicant_link, "applicant"),
                _NotifySend(key, team_specs, team_link, "team"),
            )
        case None, _:
            defaults = (
                _NotifySend(DEFAULT_NOTIFY_TEMPLATE_KEY, applicant_specs, applicant_link),
                _NotifySend(TEAM_NOTIFY_TEMPLATE_KEY, team_specs, team_link),
            )
            return tuple(send for send in defaults if send.specs)


def _idem_parts(base: str | None, *parts: str) -> tuple[str, ...]:
    """Build the idempotency parts with an optional base (for example a flow-action key)."""
    return (base, *parts) if base else parts


def _as_specs(raw: list[Any]) -> list[dict[str, Any]]:
    """Keep only the dict entries of the raw recipient data (JSONB list)."""
    return [r for r in raw if isinstance(r, dict)]


def _builtin_out(spec: MailTemplateSpec) -> MailTemplateOut:
    """Return the editor view of a catalogue builtin without an override."""
    return MailTemplateOut(
        id=None,
        key=spec.key,
        subject_i18n=spec.subject_i18n,
        body_i18n=spec.body_i18n,
        body_html_i18n={},
        placeholders={**spec.placeholders, **COMMON_PLACEHOLDERS},
        source="builtin",
    )


def _template_out(tpl: MailTemplate, *, source: str = "override") -> MailTemplateOut:
    return MailTemplateOut(
        id=tpl.id,
        key=tpl.key,
        subject_i18n=tpl.subject_i18n,
        body_i18n=tpl.body_i18n,
        body_html_i18n=tpl.body_html_i18n,
        placeholders=tpl.placeholders,
        source=source,  # type: ignore[arg-type]
    )
