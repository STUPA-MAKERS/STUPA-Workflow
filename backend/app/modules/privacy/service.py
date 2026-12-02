"""Privacy/GDPR services: principal erasure, erasure-request queue, retention settings.

The router or the worker sends the notifications best-effort after the commit. This
module sends none.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time
from itertools import groupby
from typing import Any, cast
from uuid import UUID

from sqlalchemy import ColumnElement, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.application_types.models import ApplicationType
from app.modules.applications.models import (
    Applicant,
    Application,
    Comment,
    SubmissionVersion,
)
from app.modules.applications.service import ApplicationsService
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.models import AuthSession, Principal
from app.modules.calendar.privacy import appointment_export, erase_appointments
from app.modules.files.models import Attachment
from app.modules.files.service import FilesService
from app.modules.flow.models import State
from app.modules.gremien.membership_sync import sync_principal_memberships
from app.modules.meetings.models import Meeting, MeetingAttendance
from app.modules.nextcloud.models import NextcloudAccount
from app.modules.notifications.push_models import PushSubscription
from app.modules.orders.privacy import clear_buyer_names, erase_buyer, order_export
from app.modules.privacy.models import ErasureRequest, PrivacySettings
from app.modules.protocol.erasure import erase_candidate_names
from app.modules.tickets.models import Ticket, TicketNote
from app.modules.tickets.privacy import mail_ticket_ids_of, public_messages_of
from app.modules.tickets.service import (
    TicketService,
    erase_sender_blocks,
    format_number,
    sender_blocks_of,
)
from app.modules.todos.privacy import erase_todos, lock_personal_todos, todo_export
from app.modules.voting.erasure import erase_candidacies
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem


def _now() -> datetime:
    return datetime.now(UTC)


def _i18n(value: Mapping[str, str] | None, locale: str) -> str:
    """Pick a localized value from an i18n map, with fallback to de then en."""
    data = value or {}
    return data.get(locale) or data.get("de") or data.get("en") or ""


class PrincipalService:
    """Principal erasure (GDPR Art. 17)."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to a database session."""
        self.session = session
        self.storage_keys: list[str] = []

    async def erase(
        self,
        principal_id: UUID,
        *,
        actor: str,
        commit: bool = True,
        files: FilesService | None = None,
    ) -> Principal:
        """Null the PII fields, deactivate the principal, and drop the sessions.

        The `sub` stays as a pseudonym for the audit chain. The IdP deletes the user
        out of band. The pseudonymity that remains depends on that deletion.

        The tickets that the principal reported get the ticket anonymization: no
        reporter, no context, no attachments. This covers the reports of the account
        and the reports without a session under the e-mail of the account. With an
        object storage in `files` the attachment objects go too. Notes and events keep
        the principal id, so they show a deleted person; only the ``created`` event
        loses its actor.

        The to-do assignments of the principal go, and so does the personal board
        with the files of its comments. Cards, comments, their files and events on the
        shared boards keep the principal id and show "Gelöschte Person". The objects
        of those comment files go only after the commit, because a rollback brings the
        rows back and a row without its object is a broken download. With
        ``commit=False`` the keys collect in ``storage_keys``, and the caller removes
        them after its own commit.

        The sender blocks of the account and of its e-mail go too. Without groups the
        principal holds no gremium membership any more. The reason of an excuse is
        personal data and goes; the attendance status stays, because the protocols carry
        it. Only rows with a reason change, so an older (self, absent) row does not meet
        the self-status check. A candidacy name and its copies in the protocol text go,
        unless the principal was elected (a documented resolution).

        The to-do rows and the comment files are locked before the first audit entry,
        because ``finalize_scan`` of an infected file locks its row first and then waits
        for the lock of the audit chain.

        Raises:
            NotFoundError: No principal has this id.
            ConflictError: The actor is the principal itself (`erase_self`), because
                it locks out its own session and can leave the platform without an
                admin. Or the principal is merged into another account
                (`erase_merged`): its rows point to the account that stays.
        """
        principal = await self.session.get(Principal, principal_id)
        if principal is None:
            raise NotFoundError(f"principal {principal_id} not found")
        if principal.sub == actor:
            raise ConflictError(
                "You cannot erase your own account. Ask another administrator.",
                code="erase_self",
            )
        if principal.merged_into is not None:
            raise ConflictError(
                "The account is merged into another account. Erase that account instead.",
                code="erase_merged",
            )
        todo_comment_ids = await lock_personal_todos(self.session, principal_id, files=files)
        address = principal.email
        principal.email = None
        principal.display_name = None
        principal.calendar_token = None
        principal.oidc_groups = None
        principal.active = False
        await sync_principal_memberships(self.session, principal)
        await self.session.execute(
            update(MeetingAttendance)
            .where(
                MeetingAttendance.principal_id == principal_id,
                MeetingAttendance.note.is_not(None),
            )
            .values(note=None)
        )
        erased = await erase_candidacies(self.session, principal_id)
        await erase_candidate_names(self.session, erased)
        await anonymize_reported_tickets(
            self.session, actor=actor, files=files, principal_id=principal_id, email=address
        )
        await erase_sender_blocks(self.session, principal_id=principal_id, email=address)
        storage_keys = await erase_todos(
            self.session, principal_id, files=files, actor=actor, comment_ids=todo_comment_ids
        )
        await erase_appointments(self.session, principal_id)
        await erase_buyer(self.session, principal_id)
        await self.session.execute(
            delete(AuthSession).where(AuthSession.principal_id == principal_id)
        )
        await self.session.execute(
            delete(PushSubscription).where(PushSubscription.principal_id == principal_id)
        )
        await self.session.execute(
            delete(NextcloudAccount).where(NextcloudAccount.principal_id == principal_id)
        )
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.PRINCIPAL_ERASED,
            target_type="principal",
            target_id=str(principal_id),
        )
        if commit:
            await self.session.commit()
            if files is not None:
                await files.remove_objects(storage_keys)
        else:
            await self.session.flush()
            self.storage_keys = [*self.storage_keys, *storage_keys]
        return principal


async def anonymize_reported_tickets(
    session: AsyncSession,
    *,
    actor: str,
    files: FilesService | None = None,
    principal_id: UUID | None = None,
    email: str | None = None,
) -> int:
    """Anonymize the tickets of one reporter, without a commit.

    A ticket matches when the account reported it (``principal_id``) or when a report
    without a session gave the address (``email``, a citext compare). Already
    anonymized tickets do not change.

    The tickets are read ``FOR UPDATE``, in id order, as ``add_note`` and the
    retention cron read them. A note that binds files waits for the anonymization or
    finishes before it, because otherwise its files stay on an anonymized ticket that
    no later step cleans up.

    Returns:
        The number of anonymized tickets.
    """
    reporter: tuple[ColumnElement[bool], ...] = (
        *((Ticket.reporter_principal_id == principal_id,) if principal_id is not None else ()),
        *((Ticket.reporter_email == email,) if email else ()),
    )
    if not reporter:
        return 0
    reported = (
        await session.scalars(
            select(Ticket)
            .where(or_(*reporter), Ticket.anonymized_at.is_(None))
            .order_by(Ticket.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).all()
    tickets = TicketService(session, files=files or FilesService(session))
    for ticket in reported:
        await tickets.anonymize(ticket, actor=actor)
    return len(reported)


async def erase_email(
    session: AsyncSession,
    email: str,
    *,
    actor: str,
    files: FilesService | None = None,
) -> dict[str, Any]:
    """Erase the data of one e-mail address that has no account behind it, and commit.

    A person can reach the platform without an account: as an applicant, or as the
    reporter of a ticket without a session. Neither path files an erasure request
    for a ticket, so this is the erasure for such an address. Every application
    whose applicant has the address gets the applicant anonymization, and every
    ticket with the address as ``reporter_email`` gets the ticket anonymization. The
    compare is citext, as in the Auskunft. Rows that are already anonymized do not
    change. A sender block of the address goes.

    An account under the address stays: its erasure deactivates the account, so it
    stays a separate step. ``principalId`` names that account.

    The audit entry holds the counts and no address, because the address is the data
    that goes.

    Returns:
        ``applications`` and ``tickets`` (the anonymized counts) and ``principalId``.
    """
    app_ids = (
        await session.scalars(
            select(Applicant.application_id).where(
                Applicant.email == email, Applicant.anonymized_at.is_(None)
            )
        )
    ).all()
    applications = ApplicationsService(session)
    for application_id in app_ids:
        await applications.anonymize(application_id, files=files, actor=actor, commit=False)
        await clear_buyer_names(session, application_id)
        await audit_record(
            session,
            actor=actor,
            action=AuditAction.ANONYMIZATION,
            target_type="application",
            target_id=str(application_id),
        )
    tickets = await anonymize_reported_tickets(session, actor=actor, files=files, email=email)
    await erase_sender_blocks(session, email=email)
    principal_id = await session.scalar(select(Principal.id).where(Principal.email == email))
    await audit_record(
        session,
        actor=actor,
        action=AuditAction.ERASURE_EXECUTED,
        target_type="email",
        data={"applications": len(app_ids), "tickets": tickets},
    )
    await session.commit()
    return {
        "applications": len(app_ids),
        "tickets": tickets,
        "principalId": principal_id,
    }


class PrivacySettingsService:
    """Single-row config: global retention default in months."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to a database session."""
        self.session = session

    async def get(self) -> PrivacySettings:
        """Return the settings row, and create it when the seed row is missing."""
        existing = await self.session.get(PrivacySettings, 1)
        if existing is not None:
            return existing
        settings = PrivacySettings(id=1)
        self.session.add(settings)
        await self.session.flush()
        return settings

    async def update(self, *, default_retention_months: int) -> PrivacySettings:
        """Change the global retention default and commit."""
        settings = await self.get()
        settings.default_retention_months = default_retention_months
        await self.session.commit()
        await self.session.refresh(settings)
        return settings


class ErasureRequestService:
    """Erasure-request queue (GDPR Art. 17): open -> executed | rejected."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to a database session."""
        self.session = session

    async def create(
        self,
        *,
        subject_type: str,
        application_id: UUID | None = None,
        principal_id: UUID | None = None,
        email: str | None = None,
        requested_by: str | None = None,
    ) -> ErasureRequest:
        """Open an erasure request.

        The application is checked first, so a bad FK gives 404, not 500 on flush.
        The applicant email is captured now, because the anonymization nulls it and
        the confirmation mail still needs it.

        Raises:
            ValidationProblem: The subject id that the subject type needs is missing.
            NotFoundError: The application does not exist.
        """
        if subject_type == "applicant" and application_id is None:
            raise ValidationProblem("applicant erasure requires an application_id")
        if subject_type == "principal" and principal_id is None:
            raise ValidationProblem("principal erasure requires a principal_id")
        if (
            application_id is not None
            and await self.session.get(Application, application_id) is None
        ):
            raise NotFoundError(f"application {application_id} not found")
        subject_email = (
            await self.session.scalar(
                select(Applicant.email).where(Applicant.application_id == application_id)
            )
            if subject_type == "applicant" and email is None and application_id is not None
            else email
        )
        request = ErasureRequest(
            subject_type=subject_type,
            application_id=application_id,
            principal_id=principal_id,
            email=subject_email,
            status="open",
            requested_by=requested_by,
        )
        self.session.add(request)
        await self.session.flush()
        await audit_record(
            self.session,
            actor=requested_by or "applicant",
            action=AuditAction.ERASURE_REQUESTED,
            target_type="erasure_request",
            target_id=str(request.id),
            data={"subjectType": subject_type},
        )
        await self.session.commit()
        await self.session.refresh(request)
        return request

    async def list(self, *, status: str | None = None) -> list[ErasureRequest]:
        """List the erasure requests, the newest first, optionally by status."""
        newest_first = select(ErasureRequest).order_by(ErasureRequest.created_at.desc())
        stmt = (
            newest_first.where(ErasureRequest.status == status)
            if status is not None
            else newest_first
        )
        return list((await self.session.scalars(stmt)).all())

    async def get(self, request_id: UUID) -> ErasureRequest | None:
        """Return an erasure request by id, or None."""
        return await self.session.get(ErasureRequest, request_id)

    async def _require_open(self, request_id: UUID) -> ErasureRequest:
        request = await self.get(request_id)
        if request is None:
            raise NotFoundError(f"erasure request {request_id} not found")
        if request.status != "open":
            raise ConflictError(
                f"erasure request already {request.status}", code="erasure_not_open"
            )
        return request

    async def execute(
        self, request_id: UUID, *, actor: str, files: FilesService | None = None
    ) -> ErasureRequest:
        """Execute the request and change the status in the same transaction.

        The service anonymizes the application or erases the principal. If `files`
        carries an object storage, the service also removes the attachment objects.
        An applicant request also anonymizes the tickets that the same address reported
        without a session, because the Auskunft lists those tickets.

        Raises:
            NotFoundError: No erasure request has this id.
            ConflictError: The request is not open, or it has no resolvable subject.
        """
        request = await self._require_open(request_id)
        storage_keys = await self._erase_subject(request, actor=actor, files=files)
        request.status = "executed"
        request.handled_by = actor
        request.handled_at = _now()
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.ERASURE_EXECUTED,
            target_type="erasure_request",
            target_id=str(request.id),
        )
        await self.session.commit()
        if files is not None:
            await files.remove_objects(storage_keys)
        await self.session.refresh(request)
        return request

    async def _erase_subject(
        self, request: ErasureRequest, *, actor: str, files: FilesService | None
    ) -> list[str]:
        """Erase the subject of a request without a commit.

        Returns:
            The storage keys whose objects go after the commit.

        Raises:
            ConflictError: The request has no resolvable subject.
        """
        match (request.subject_type, request.application_id, request.principal_id):
            case ("applicant", application_id, _) if application_id is not None:
                await ApplicationsService(self.session).anonymize(
                    application_id, files=files, actor=actor, commit=False
                )
                await clear_buyer_names(self.session, application_id)
                await audit_record(
                    self.session,
                    actor=actor,
                    action=AuditAction.ANONYMIZATION,
                    target_type="application",
                    target_id=str(application_id),
                )
                await anonymize_reported_tickets(
                    self.session, actor=actor, files=files, email=request.email
                )
                await erase_sender_blocks(self.session, email=request.email)
                return []
            case ("principal", _, principal_id) if principal_id is not None:
                principals = PrincipalService(self.session)
                await principals.erase(principal_id, actor=actor, commit=False, files=files)
                return principals.storage_keys
            case _:
                raise ConflictError(
                    "erasure request has no resolvable subject", code="erasure_no_subject"
                )

    async def reject(
        self, request_id: UUID, *, actor: str, reason: str | None = None
    ) -> ErasureRequest:
        """Reject an open request and commit.

        Raises:
            NotFoundError: No erasure request has this id.
            ConflictError: The request is not open.
        """
        request = await self._require_open(request_id)
        request.status = "rejected"
        request.handled_by = actor
        request.handled_at = _now()
        request.reason = reason
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.ERASURE_REJECTED,
            target_type="erasure_request",
            target_id=str(request.id),
        )
        await self.session.commit()
        await self.session.refresh(request)
        return request


def _application_row(
    application: Application, applicant: Applicant | None, *, type_name: str, status: str
) -> dict[str, Any]:
    """Return the export row of one application."""
    return {
        "id": application.id,
        "typeName": type_name,
        "status": status,
        "createdAt": application.created_at,
        "applicantName": applicant.name if applicant else "",
        "data": application.data,
    }


def _names_by_owner(rows: Sequence[tuple[UUID | None, str]]) -> dict[UUID, list[str]]:
    """Group the file names by the row that owns the file, in the order of the rows.

    The sort is stable, so each group keeps the upload order of the query.
    """
    by_owner = groupby(sorted(rows, key=lambda row: str(row[0])), key=lambda row: row[0])
    return {cast(UUID, owner): [name for _, name in group] for owner, group in by_owner}


class AuskunftService:
    """GDPR access request (Art. 15): gather all PII stored for an email."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to a database session."""
        self.session = session

    async def collect(self, email: str, *, locale: str = "de") -> dict[str, Any]:
        """Gather every record that the platform stores for one email address.

        The result holds the applicants and their applications with data and version
        history. It also holds the comments that the subject can see (the own comments
        and the public ones, never internal notes), the attachment metadata (no binary,
        no filename, because a filename can be PII), and the matching principal.

        Several principals can share the address, because a merged account keeps its
        email. The live account comes first: not merged, then active, then the newest
        login. The result also holds its attendance with excuse reasons, the tickets
        that the address reported (without a session or through the account) with
        their attachment metadata, and the own ticket messages with file names. A ticket
        from a mail whose sender or ``Cc`` address is the address is part of the export
        with its public messages and never with an internal message
        (spec 002748).
        Deleted messages keep their text until the anonymization, so they are part of
        the export.

        Returns:
            Rows ready for `build_auskunft_workbook`.
        """
        applicants = (
            await self.session.scalars(select(Applicant).where(Applicant.email == email))
        ).all()
        applicant_by_app = {a.application_id: a for a in applicants}
        app_ids = list(applicant_by_app.keys())
        applications = (
            await self._applications(app_ids, applicant_by_app, locale) if app_ids else []
        )
        versions = await self._versions(app_ids) if app_ids else []
        comments = await self._comments(app_ids) if app_ids else []
        application_files = await self._application_attachments(app_ids) if app_ids else []
        principal_row = await self.session.scalar(
            select(Principal)
            .where(Principal.email == email)
            .order_by(
                Principal.merged_into.is_not(None),
                Principal.active.is_(False),
                Principal.last_login.desc().nulls_last(),
            )
            .limit(1)
        )
        attendance = await self._attendance(principal_row) if principal_row is not None else []
        reporter = (
            Ticket.reporter_email == email,
            *(
                (Ticket.reporter_principal_id == principal_row.id,)
                if principal_row is not None
                else ()
            ),
        )
        mail_tickets = await mail_ticket_ids_of(self.session, email)
        trows = (
            await self.session.scalars(
                select(Ticket)
                .where(or_(*reporter, Ticket.id.in_(mail_tickets)))
                .order_by(Ticket.number)
            )
        ).all()
        tickets = [
            {
                "number": format_number(t.number),
                "title": t.title,
                "status": t.status,
                "createdAt": t.created_at,
                "body": t.body,
                "context": t.context,
            }
            for t in trows
        ]
        ticket_files = await self._ticket_attachments(trows) if trows else []
        own_notes = await self._ticket_notes(principal_row) if principal_row is not None else []
        ticket_notes = [
            *(row for _note_id, row in own_notes),
            *await public_messages_of(
                self.session, mail_tickets, skip=[note_id for note_id, _row in own_notes]
            ),
        ]
        todos = await todo_export(
            self.session, [principal_row.id] if principal_row is not None else []
        )
        termine = await appointment_export(
            self.session, [principal_row.id] if principal_row is not None else []
        )
        orders = await order_export(
            self.session, [principal_row.id] if principal_row is not None else []
        )
        blocks = [
            {
                "kind": "principal" if b.principal_id is not None else "email",
                "createdAt": b.created_at,
                "hitCount": b.hit_count,
                "lastHitAt": b.last_hit_at,
            }
            for b in await sender_blocks_of(
                self.session,
                principal_id=principal_row.id if principal_row is not None else None,
                email=email,
            )
        ]
        principal = (
            {
                "sub": principal_row.sub,
                "email": principal_row.email,
                "displayName": principal_row.display_name,
                "active": principal_row.active,
                "lastLogin": principal_row.last_login,
            }
            if principal_row is not None
            else None
        )
        return {
            "email": email,
            "applications": applications,
            "versions": versions,
            "comments": comments,
            "attachments": [*application_files, *ticket_files],
            "attendance": attendance,
            "tickets": tickets,
            "ticket_notes": ticket_notes,
            "todos": todos["cards"],
            "todo_comments": todos["comments"],
            "appointments": termine["appointments"],
            "appointment_answers": termine["answers"],
            "orders": orders,
            "sender_blocks": blocks,
            "principal": principal,
        }

    async def _applications(
        self,
        app_ids: Sequence[UUID],
        applicant_by_app: Mapping[UUID, Applicant],
        locale: str,
    ) -> list[dict[str, Any]]:
        """Return the applications with their localized type name and state label."""
        apps = (
            await self.session.scalars(select(Application).where(Application.id.in_(app_ids)))
        ).all()
        type_ids = {a.type_id for a in apps}
        type_names = dict(
            (
                await self.session.execute(
                    select(ApplicationType.id, ApplicationType.name_i18n).where(
                        ApplicationType.id.in_(type_ids)
                    )
                )
            ).all()
        )
        state_ids = {a.current_state_id for a in apps if a.current_state_id}
        state_labels = (
            dict(
                (
                    await self.session.execute(
                        select(State.id, State.label_i18n).where(State.id.in_(state_ids))
                    )
                ).all()
            )
            if state_ids
            else {}
        )
        return [
            _application_row(
                a,
                applicant_by_app.get(a.id),
                type_name=_i18n(type_names.get(a.type_id), locale),
                status=_i18n(
                    state_labels.get(a.current_state_id)
                    if a.current_state_id is not None
                    else None,
                    locale,
                ),
            )
            for a in apps
        ]

    async def _versions(self, app_ids: Sequence[UUID]) -> list[dict[str, Any]]:
        """Return the submission versions of the applications."""
        vrows = (
            await self.session.scalars(
                select(SubmissionVersion)
                .where(SubmissionVersion.application_id.in_(app_ids))
                .order_by(SubmissionVersion.application_id, SubmissionVersion.version)
            )
        ).all()
        return [
            {
                "applicationId": v.application_id,
                "version": v.version,
                "changedBy": v.changed_by,
                "at": v.at,
                "data": v.data,
            }
            for v in vrows
        ]

    async def _comments(self, app_ids: Sequence[UUID]) -> list[dict[str, Any]]:
        """Return the comments that the subject can see, with the names of their files."""
        crows = (
            await self.session.scalars(
                select(Comment)
                .where(
                    Comment.application_id.in_(app_ids),
                    or_(
                        Comment.author_kind == "applicant",
                        Comment.visibility == "public",
                    ),
                )
                .order_by(Comment.application_id, Comment.at)
            )
        ).all()
        names = (
            _names_by_owner(
                (
                    await self.session.execute(
                        select(Attachment.comment_id, Attachment.filename)
                        .where(Attachment.comment_id.in_([c.id for c in crows]))
                        .order_by(Attachment.created_at, Attachment.id)
                    )
                ).all()
            )
            if crows
            else {}
        )
        return [
            {
                "applicationId": c.application_id,
                "authorKind": c.author_kind,
                "visibility": c.visibility,
                "body": c.body,
                "at": c.at,
                "attachments": names.get(c.id, []),
            }
            for c in crows
        ]

    async def _application_attachments(self, app_ids: Sequence[UUID]) -> list[dict[str, Any]]:
        """Return the attachment metadata of the applications."""
        arows = (
            await self.session.scalars(
                select(Attachment)
                .where(
                    Attachment.application_id.is_not(None),
                    Attachment.application_id.in_(app_ids),
                )
                .order_by(Attachment.application_id, Attachment.created_at)
            )
        ).all()
        return [
            {
                "applicationId": at.application_id,
                "filename": at.filename,
                "mime": at.mime,
                "size": at.size,
                "createdAt": at.created_at,
            }
            for at in arows
        ]

    async def _attendance(self, principal_row: Principal) -> list[dict[str, Any]]:
        """Return the meeting attendance of the principal with the reason of an excuse."""
        rows = (
            await self.session.execute(
                select(MeetingAttendance, Meeting)
                .join(Meeting, Meeting.id == MeetingAttendance.meeting_id)
                .where(MeetingAttendance.principal_id == principal_row.id)
                .order_by(Meeting.date, Meeting.id)
            )
        ).all()
        return [
            {
                "meetingId": meeting.id,
                "meetingTitle": meeting.title,
                "meetingDate": meeting.date,
                "status": rec.status,
                "source": rec.source,
                "note": rec.note,
            }
            for rec, meeting in rows
        ]

    async def _ticket_attachments(self, trows: Sequence[Ticket]) -> list[dict[str, Any]]:
        """Return the attachment metadata of the tickets, keyed by the ticket number."""
        number_by_ticket = {t.id: format_number(t.number) for t in trows}
        tarows = (
            await self.session.scalars(
                select(Attachment)
                .where(Attachment.ticket_id.in_(list(number_by_ticket)))
                .order_by(Attachment.ticket_id, Attachment.created_at)
            )
        ).all()
        return [
            {
                "ticketNumber": number_by_ticket.get(at.ticket_id) if at.ticket_id else None,
                "filename": at.filename,
                "mime": at.mime,
                "size": at.size,
                "createdAt": at.created_at,
            }
            for at in tarows
        ]

    async def _ticket_notes(self, principal_row: Principal) -> list[tuple[UUID, dict[str, Any]]]:
        """Return the own ticket notes of the principal by id, with the names of their files."""
        nrows = (
            await self.session.execute(
                select(TicketNote, Ticket.number)
                .join(Ticket, Ticket.id == TicketNote.ticket_id)
                .where(TicketNote.author_id == principal_row.id)
                .order_by(Ticket.number, TicketNote.created_at, TicketNote.id)
            )
        ).all()
        note_files = (
            _names_by_owner(
                (
                    await self.session.execute(
                        select(Attachment.ticket_note_id, Attachment.filename)
                        .where(Attachment.ticket_note_id.in_([n.id for n, _ in nrows]))
                        .order_by(Attachment.created_at, Attachment.id)
                    )
                ).all()
            )
            if nrows
            else {}
        )
        return [
            (
                note.id,
                {
                    "ticketNumber": format_number(number),
                    "visibility": note.visibility,
                    "createdAt": note.created_at,
                    "deletedAt": note.deleted_at,
                    "body": note.body,
                    "attachments": note_files.get(note.id, []),
                },
            )
            for note, number in nrows
        ]


def build_auskunft_workbook(
    *,
    email: str,
    applications: Sequence[Mapping[str, Any]],
    versions: Sequence[Mapping[str, Any]],
    principal: Mapping[str, Any] | None,
    comments: Sequence[Mapping[str, Any]] = (),
    attachments: Sequence[Mapping[str, Any]] = (),
    attendance: Sequence[Mapping[str, Any]] = (),
    tickets: Sequence[Mapping[str, Any]] = (),
    ticket_notes: Sequence[Mapping[str, Any]] = (),
    todos: Sequence[Mapping[str, Any]] = (),
    todo_comments: Sequence[Mapping[str, Any]] = (),
    sender_blocks: Sequence[Mapping[str, Any]] = (),
    appointments: Sequence[Mapping[str, Any]] = (),
    appointment_answers: Sequence[Mapping[str, Any]] = (),
    paperless_documents: Sequence[Mapping[str, Any]] = (),
    orders: Sequence[Mapping[str, Any]] = (),
    nextcloud_accounts: Sequence[Mapping[str, Any]] = (),
) -> bytes:
    """Build the GDPR access request (Art. 15) as `.xlsx` bytes.

    This function extends the shared `app.shared.xlsx.build_auskunft_workbook`. It adds
    eleven sheets: the comments that the subject can see (with the names of their
    files), the attachment metadata of the applications and the reported tickets, the
    meeting attendance with the reason of an excuse, the reported tickets with their
    text and technical context, the own ticket messages (with the names of their
    files), the to-dos that the subject created or is assigned to
    (with the description of the own cards), the own to-do comments (with the names of
    their files), the sender blocks of the account or the address, the Termine that the
    subject created and the answers of the subject to Termine. An eleventh sheet names
    the Paperless documents that the platform filed for the Anträge of the subject, with
    the number and the date of the filing (spec 002533). A twelfth
    sheet lists the Bestellungen that name the subject as the buyer. The sheet
    `Nextcloud-Konten` lists the linked Nextcloud accounts, without a token
    (spec 003262).
    """
    from io import BytesIO

    from openpyxl import load_workbook

    from app.shared.xlsx import _append, _autosize, _fmt_dt, _header_row
    from app.shared.xlsx import build_auskunft_workbook as _build_base

    base = _build_base(
        email=email,
        applications=applications,
        versions=versions,
        principal=principal,
    )
    wb = load_workbook(BytesIO(base))

    def _add_sheet(
        title: str,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
    ) -> None:
        """Add a sheet with the helpers of the shared base sheets.

        Applicant text such as a comment body or a filename can start a formula.
        ``app.shared.xlsx._append`` neutralizes formula injection in every cell.
        """
        ws = wb.create_sheet(title=title)
        _header_row(ws, headers)
        for row in rows:
            _append(ws, row)
        _autosize(ws, headers)

    _add_sheet(
        "Kommentare",
        ["Antrags-ID", "Autor-Art", "Sichtbarkeit", "Zeitpunkt", "Text", "Anhänge"],
        [
            [
                str(c.get("applicationId") or ""),
                c.get("authorKind") or "",
                c.get("visibility") or "",
                _fmt_dt(c.get("at")),
                c.get("body") or "",
                "; ".join(c.get("attachments") or []),
            ]
            for c in comments
        ],
    )
    _add_sheet(
        "Anhänge",
        ["Antrag / Ticket", "Dateiname", "Typ", "Größe (Bytes)", "Hochgeladen"],
        [
            [
                str(at.get("applicationId") or at.get("ticketNumber") or ""),
                at.get("filename") or "",
                at.get("mime") or "",
                at.get("size"),
                _fmt_dt(at.get("createdAt")),
            ]
            for at in attachments
        ],
    )
    _add_sheet(
        "Anwesenheit",
        ["Sitzungs-ID", "Sitzung", "Datum", "Status", "Erfasst durch", "Grund"],
        [
            [
                str(a.get("meetingId") or ""),
                a.get("meetingTitle") or "",
                a["meetingDate"].isoformat() if a.get("meetingDate") else "",
                a.get("status") or "",
                a.get("source") or "",
                a.get("note") or "",
            ]
            for a in attendance
        ],
    )

    _add_sheet(
        "Tickets",
        ["Nummer", "Titel", "Status", "Gemeldet", "Text", "Technischer Kontext"],
        [
            [
                t.get("number") or "",
                t.get("title") or "",
                t.get("status") or "",
                _fmt_dt(t.get("createdAt")),
                t.get("body") or "",
                json.dumps(t["context"], ensure_ascii=False, sort_keys=True)
                if t.get("context")
                else "",
            ]
            for t in tickets
        ],
    )
    _add_sheet(
        "Ticket-Nachrichten",
        ["Ticket", "Sichtbarkeit", "Zeitpunkt", "Gelöscht", "Text", "Anhänge"],
        [
            [
                n.get("ticketNumber") or "",
                n.get("visibility") or "",
                _fmt_dt(n.get("createdAt")),
                _fmt_dt(n.get("deletedAt")),
                n.get("body") or "",
                "; ".join(n.get("attachments") or []),
            ]
            for n in ticket_notes
        ],
    )
    _add_sheet(
        "To-Dos",
        ["Board", "Titel", "Spalte", "Fällig", "Erstellt", "Beschreibung"],
        [
            [
                t.get("board") or "",
                t.get("title") or "",
                t.get("column") or "",
                t["dueDate"].isoformat() if t.get("dueDate") else "",
                _fmt_dt(t.get("createdAt")),
                t.get("description") or "",
            ]
            for t in todos
        ],
    )
    _add_sheet(
        "To-Do-Kommentare",
        ["To-Do", "Zeitpunkt", "Gelöscht", "Text", "Anhänge"],
        [
            [
                c.get("card") or "",
                _fmt_dt(c.get("createdAt")),
                _fmt_dt(c.get("deletedAt")),
                c.get("body") or "",
                "; ".join(c.get("attachments") or []),
            ]
            for c in todo_comments
        ],
    )
    _add_sheet(
        "Ticket-Sperren",
        ["Art", "gesperrt am", "abgefangene Meldungen", "letzter Versuch"],
        [
            [
                "Konto" if b.get("kind") == "principal" else "E-Mail-Adresse",
                _fmt_dt(b.get("createdAt")),
                b.get("hitCount") or 0,
                _fmt_dt(b.get("lastHitAt")),
            ]
            for b in sender_blocks
        ],
    )
    _add_sheet(
        "Termine",
        ["Titel", "Beginn", "Ende", "Ort", "Beschreibung", "Erstellt"],
        [
            [
                a.get("title") or "",
                _fmt_day(a.get("startsOn"), a.get("startTime")),
                _fmt_day(a.get("endsOn"), a.get("endTime")),
                a.get("place") or "",
                a.get("description") or "",
                _fmt_dt(a.get("createdAt")),
            ]
            for a in appointments
        ],
    )
    _add_sheet(
        "Termin-Antworten",
        ["Termin", "Beginn", "Antwort", "Zeitpunkt"],
        [
            [
                a.get("title") or "",
                _fmt_day(a.get("startsOn"), None),
                _ANSWER_LABELS.get(str(a.get("answer")), ""),
                _fmt_dt(a.get("answeredAt")),
            ]
            for a in appointment_answers
        ],
    )
    _add_sheet(
        "Bestellungen",
        ["Nummer", "Titel", "Art", "Status", "Bestellt am", "Geliefert am", "Angelegt"],
        [
            [
                o.get("number") or "",
                o.get("title") or "",
                _ORDER_KIND_LABELS.get(str(o.get("kind")), ""),
                str(o.get("statusName") or o.get("status") or ""),
                _fmt_day(o.get("orderedOn"), None),
                _fmt_day(o.get("deliveredOn"), None),
                _fmt_dt(o.get("createdAt")),
            ]
            for o in orders
        ],
    )
    _add_sheet(
        "Paperless-Dokumente",
        ["Antrag-ID", "Dokumentnummer", "Titel", "Abgelegt am"],
        [
            [
                str(d.get("applicationId") or ""),
                d.get("documentId"),
                d.get("title") or "",
                _fmt_dt(d.get("filedAt")),
            ]
            for d in paperless_documents
        ],
    )
    _add_sheet(
        "Nextcloud-Konten",
        ["Cloud", "Benutzer in Nextcloud", "Verknüpft am"],
        [
            [str(a.get("cloud") or ""), str(a.get("userId") or ""), _fmt_dt(a.get("linkedAt"))]
            for a in nextcloud_accounts
        ],
    )

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


#: The kinds of a Bestellung as the German UI names them.
_ORDER_KIND_LABELS: dict[str, str] = {"order": "Bestellung", "outlay": "Auslage"}

#: The answers to a Termin as the German UI names them.
_ANSWER_LABELS: dict[str, str] = {
    "accept": "Zusage",
    "tentative": "Vorbehalt",
    "decline": "Absage",
}


def _fmt_day(day: date | None, clock: time | None) -> str:
    """A day with an optional time as ``2026-11-20 14:00``."""
    if day is None:
        return ""
    return f"{day.isoformat()} {clock:%H:%M}" if clock is not None else str(day.isoformat())
