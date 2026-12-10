"""Versioned data edits: patch with diff, version history, deletion."""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.modules.application_types.models import ApplicationType
from app.modules.applications.decision import CODE_AMOUNT_EXCEEDS
from app.modules.applications.diff import DataDiff, compute_diff, is_empty_diff
from app.modules.applications.models import MagicLink, SubmissionVersion
from app.modules.applications.position_ids import with_position_ids
from app.modules.applications.schemas import (
    ActorOut,
    ApplicationOut,
    VersionOut,
    VersionTypeChangeOut,
)
from app.modules.applications.service.form_checks import (
    check_form_rules,
    check_internal_cost_centres,
)
from app.modules.applications.service.service_base import (
    ApplicationsServiceBase,
    _amount_currency,
    _scrub_diff,
    _whitelist,
    _without_keys,
)
from app.modules.applications.webhook_fields import emit_application_event
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.budget.form_options import budget_field_options
from app.modules.document_store.service import remove_element_documents
from app.modules.forms.models import FormField
from app.modules.forms.service import FormsService
from app.modules.forms.validation import (
    SYSTEM_TITLE_KEY,
    AnswerValidationError,
    system_title_field,
    validate_answers,
    with_computed,
)
from app.shared.errors import ConflictError, ValidationProblem


class EditOps(ApplicationsServiceBase):
    """Versioned ``data`` edits, version history and deletion."""

    async def patch(
        self,
        application_id: UUID,
        data: dict[str, Any],
        *,
        changed_by: str,
        bypass_state_lock: bool = False,
        allow_unconfirmed: bool = True,
        preserve_pii: bool = False,
    ) -> ApplicationOut:
        """Update ``data`` and write a new version with a diff.

        A locked state raises 409, unless ``bypass_state_lock`` is true. The
        caller sets that flag when it holds ``application.edit_any``.

        ``preserve_pii`` is for an editor without the PII right. That editor
        read ``data`` without the ``isPII`` fields, so the patch keeps the stored
        values of these fields and ignores the sent ones. A validation error on an
        ``isPII`` field does not stop that patch, because the editor cannot fix it.
        The response then also holds no ``isPII`` field.

        The edit writes an ``application_update`` audit entry with the version
        number and the keys of the changed fields, never the values.

        After a decision the requested amount must stay at or above the approved
        amount; else 422 ``approved_amount_exceeds_requested``.

        The method validates against the pinned form before the write, so a bad answer gives
        422, not 500. It prepends the system title field, as ``effective_form`` does, because
        the pinned rows lack it and ``_whitelist`` would otherwise drop the title on every
        PATCH. ``has_budget`` comes from the type, as on create. For an editor without the PII
        right, an ``isPII`` value that is missing or no longer valid (the field became required
        or PII later, or anonymization removed it) is no error of this edit. The audit entry
        holds keys only, because a field value can hold PII. A concurrent PATCH that wrote the
        same version number breaks the unique index on (application_id, version); the method
        answers 409 instead of 500, and the client retries. At the end it reloads
        ``updated_at``, a server-side onupdate column, to avoid lazy IO outside an await.
        """
        app = await self._get_app(application_id, allow_unconfirmed=allow_unconfirmed)
        state = await self._get_state(app.current_state_id)
        if state is not None and not state.edit_allowed and not bypass_state_lock:
            raise ConflictError(
                "Application is locked for editing in its current state.",
                code="application_locked",
            )

        pinned = await self._pinned_fields(app)
        fields = (
            pinned
            if any(f.key == SYSTEM_TITLE_KEY for f in pinned)
            else [system_title_field(), *pinned]
        )
        app_type = await self.session.get(ApplicationType, app.type_id)
        pii_keys = await self._pii_keys_for_type(app.type_id) if preserve_pii else set[str]()
        sent = _with_stored_pii(data, app.data or {}, pii_keys) if preserve_pii else data
        context = {"has_budget": app_type.has_budget if app_type is not None else False}
        clean = with_position_ids(
            with_computed(fields, _whitelist(fields, sent), context), app.data or {}
        )
        try:
            validate_answers(fields, clean, context)
        except AnswerValidationError as exc:
            errors = [e for e in exc.errors if e.field not in pii_keys]
            if errors:
                raise ValidationProblem(
                    "Invalid application data.",
                    errors=[{"field": e.field, "msg": e.msg} for e in errors],
                ) from exc

        effective = await FormsService(self.session, budget_field_options).get_effective_form(
            app.type_id, form_version_id=app.form_version_id
        )
        diff: DataDiff = compute_diff(app.data, clean)
        changed = frozenset({*diff["added"], *diff["removed"], *diff["changed"]})
        check_form_rules(effective, clean, changed=changed)
        await check_internal_cost_centres(self.session, effective, clean, changed=changed)

        new_amount, new_currency = _amount_currency(fields, clean)
        if app.approved_amount is not None and (
            new_amount is None or new_amount < app.approved_amount
        ):
            raise ValidationProblem(
                "The requested amount must not fall below the approved amount.",
                code=CODE_AMOUNT_EXCEEDS,
                errors=[{"field": "amount", "msg": "below the approved amount"}],
            )

        next_version = await self._current_version(application_id) + 1
        self.session.add(
            SubmissionVersion(
                application_id=app.id,
                version=next_version,
                data=clean,
                changed_by=changed_by,
                diff=None if is_empty_diff(diff) else dict(diff),
            )
        )
        app.data = clean
        app.amount, app.currency = new_amount, new_currency
        await audit_record(
            self.session,
            actor=changed_by,
            action=AuditAction.APPLICATION_UPDATE,
            target_type="application",
            target_id=str(app.id),
            data={
                "version": next_version,
                "changedFields": sorted({*diff["added"], *diff["removed"], *diff["changed"]}),
            },
        )
        await emit_application_event(self.session, "application.updated", app)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(
                "Concurrent update detected; please retry.", code="concurrent_update"
            ) from exc
        await self.session.refresh(app)
        return await self._to_out(app, include_pii=False, strip_pii_fields=preserve_pii)

    async def set_archived(
        self,
        application_id: UUID,
        *,
        archived: bool,
        actor: str | None,
        strip_pii_fields: bool = False,
    ) -> ApplicationOut:
        """Move an application out of the working list, or bring it back.

        Archiving is orthogonal to the flow: it can happen in any state, because the flow
        records where a decision stands and this records whether anyone still needs to
        look. It is also NOT anonymization — nothing is hidden and nothing is deleted, and
        `be-privacy` owns the DSGVO erasure that people will confuse this with.

        A plain column change writes no timeline entry and no audit entry by itself, which
        a flow transition would have done for free. Both directions are therefore recorded
        explicitly. The entry carries id references and the direction, never raw PII.

        Setting the state it already has is a no-op rather than an error: two clicks on
        the same row should not fail, and re-archiving must not overwrite who archived it
        first.

        Archiving also expires every magic link of the application. A link can
        live without an expiry, so the archive is one of the events that end it.
        Bringing the application back does not revive the links. Archiving ends the
        existing links only, not the access: an archived application stays readable,
        so the applicant can still request a new link to the same mailbox, with or
        without the application being brought back.
        """
        app = await self._get_app(application_id)
        already = app.archived_at is not None
        if already == archived:
            return await self._to_out(app, include_pii=False, strip_pii_fields=strip_pii_fields)

        await audit_record(
            self.session,
            actor=actor,
            action=(
                AuditAction.APPLICATION_ARCHIVE if archived else AuditAction.APPLICATION_UNARCHIVE
            ),
            target_type="application",
            target_id=str(app.id),
            data={
                "typeId": str(app.type_id),
                "gremiumId": str(app.gremium_id) if app.gremium_id else None,
                "currentStateId": (str(app.current_state_id) if app.current_state_id else None),
            },
        )
        now = datetime.now(UTC)
        if archived:
            await self.session.execute(
                update(MagicLink)
                .where(
                    MagicLink.application_id == app.id,
                    or_(MagicLink.expires_at.is_(None), MagicLink.expires_at > now),
                )
                .values(expires_at=now)
            )
        app.archived_at = now if archived else None
        if archived:
            await emit_application_event(self.session, "application.archived", app)
        await self.session.commit()
        await self.session.refresh(app)
        return await self._to_out(app, include_pii=False, strip_pii_fields=strip_pii_fields)

    async def delete(self, application_id: UUID, *, actor: str | None) -> list[str]:
        """Delete an application and cascade to the dependent rows.

        The documents of the Antrag leave with it (spec 003364); the method returns the
        storage keys of their PDFs, which the caller drops after the commit.

        The cascade covers the PII, the versions, the events and the budget rows.
        The delete is irreversible, so the method audits it. It writes an
        ``APPLICATION_DELETE`` entry in the same transaction before the delete.
        That entry holds id references and metadata only, never raw PII.
        """
        app = await self._get_app(application_id)
        version_count = await self.session.scalar(
            select(func.count())
            .select_from(SubmissionVersion)
            .where(SubmissionVersion.application_id == application_id)
        )
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.APPLICATION_DELETE,
            target_type="application",
            target_id=str(app.id),
            data={
                "typeId": str(app.type_id),
                "gremiumId": str(app.gremium_id) if app.gremium_id else None,
                "currentStateId": (str(app.current_state_id) if app.current_state_id else None),
                "fiscalYearId": (str(app.fiscal_year_id) if app.fiscal_year_id else None),
                "budgetId": str(app.budget_id) if app.budget_id else None,
                "versionCount": int(version_count or 0),
            },
        )
        keys = await remove_element_documents(self.session, "application", [app.id], None)
        await self.session.delete(app)
        await self.session.commit()
        return keys

    async def versions(
        self,
        application_id: UUID,
        *,
        allow_unconfirmed: bool = True,
        applicant_view: bool = False,
        magic_link_view: bool = False,
        strip_pii: bool = False,
    ) -> list[VersionOut]:
        """Return the version history, oldest version first.

        A full reader gets ``data``, ``diff`` and ``changedKeys``. With
        ``strip_pii`` the ``isPII`` fields leave all three. The
        ``applicant_view`` gets the metadata only: number, time and
        changed keys, no values. Its ``changedBy`` names the Gremium for every edit
        that the applicant did not do. ``magic_link_view`` marks the
        magic-link reader; see `_applicant_actors`.

        All editors resolve in one batch. The UI never shows a raw sub or key.
        """
        app = await self._get_app(application_id, allow_unconfirmed=allow_unconfirmed)
        rows = (
            await self.session.scalars(
                select(SubmissionVersion)
                .where(SubmissionVersion.application_id == application_id)
                .order_by(SubmissionVersion.version)
            )
        ).all()
        hidden = await self._pii_keys_for_type(app.type_id) if strip_pii else set()
        actors = await self._resolve_actors(
            app,
            (r.changed_by for r in rows),
            applicant_view=applicant_view,
            magic_link_view=magic_link_view,
        )
        changes = await self._type_changes(rows, hidden)
        return [
            _version_out(
                r,
                actors.get(r.changed_by) if r.changed_by else None,
                hidden,
                applicant_view=applicant_view,
                type_change=changes.get(r.version),
            )
            for r in rows
        ]

    async def _type_changes(
        self, rows: Sequence[SubmissionVersion], hidden: Set[str]
    ) -> dict[int, VersionTypeChangeOut]:
        """Map each version that changed the Antragsart to its old and new type (spec 001663).

        ``fieldLabels`` holds the labels of the old form for the removed fields, because the
        form of the application no longer has them. A hidden ``isPII`` key stays out.
        """
        changed = [r for r in rows if r.to_type_id is not None or r.from_type_id is not None]
        if not changed:
            return {}
        type_ids = {t for r in changed for t in (r.from_type_id, r.to_type_id) if t is not None}
        names = dict(
            (
                await self.session.execute(
                    select(ApplicationType.id, ApplicationType.name_i18n).where(
                        ApplicationType.id.in_(type_ids)
                    )
                )
            ).all()
        )
        form_ids = {r.from_form_version_id for r in changed if r.from_form_version_id}
        label_rows = (
            await self.session.execute(
                select(FormField.form_version_id, FormField.key, FormField.label_i18n).where(
                    FormField.form_version_id.in_(form_ids)
                )
            )
        ).all()
        labels: dict[UUID, dict[str, Any]] = {
            form_id: {key: label for fid, key, label in label_rows if fid == form_id}
            for form_id in form_ids
        }
        return {
            r.version: VersionTypeChangeOut(
                fromTypeId=r.from_type_id,
                fromType=names.get(r.from_type_id) if r.from_type_id else None,
                toTypeId=r.to_type_id,
                toType=names.get(r.to_type_id) if r.to_type_id else None,
                fieldLabels={
                    key: label
                    for key, label in labels.get(r.from_form_version_id, {}).items()
                    if key in (r.diff or {}).get("removed", {}) and key not in hidden
                }
                if r.from_form_version_id
                else {},
            )
            for r in changed
        }


def _with_stored_pii(
    sent: Mapping[str, Any], stored: Mapping[str, Any], pii_keys: Set[str]
) -> dict[str, Any]:
    """Return the sent data with the stored values of the ``isPII`` fields in their place."""
    return {
        **_without_keys(sent, pii_keys),
        **{k: v for k, v in stored.items() if k in pii_keys},
    }


def _version_out(
    row: SubmissionVersion,
    info: ActorOut | None,
    hidden: Set[str],
    *,
    applicant_view: bool,
    type_change: VersionTypeChangeOut | None = None,
) -> VersionOut:
    """Build one version of the history from its row and its resolved editor."""
    diff = _scrub_diff(row.diff, hidden) if row.diff else None
    changed = sorted({k for bucket in (diff or {}).values() for k in (bucket or {})})
    return VersionOut(
        version=row.version,
        data=None if applicant_view else _without_keys(row.data, hidden),
        diff=None if applicant_view else diff,  # type: ignore[arg-type] — stored DataDiff
        changedKeys=tuple(changed),
        changedBy=info.legacy(row.changed_by) if info and row.changed_by else None,
        changedByInfo=info,
        at=row.at,
        typeChange=type_change,
    )
