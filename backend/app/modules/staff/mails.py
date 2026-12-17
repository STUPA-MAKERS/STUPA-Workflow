"""The mails of the feature Personal (spec 003622).

A write puts its mails into the outbox of the service. After the commit the router
sends them with a session of their own, and each send is best effort: a mail failure
never fails the write. No mail names the kind of an absence, a remark or a reason, and
nobody gets a mail about the own action. Each mail is of the notification kind
``staff``, so a person can switch it off.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import get_sessionmaker
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.notifications.links import staff_link
from app.modules.notifications.queue import MailQueue
from app.modules.notifications.service import NotificationService
from app.modules.notifications.texts.staff import STAFF_KIND, STAFF_MAILS
from app.modules.staff.access import APPROVE
from app.modules.teams.holders import permission_holder_ids
from app.settings import Settings

logger = logging.getLogger("app.staff")


@dataclass(frozen=True, slots=True)
class StaffMail:
    """One mail of a step.

    Attributes:
        key: The key of the mail template.
        employee_id: The account of the employee of the step.
        actor_id: The account that did the step; it gets no mail.
        to_approvers: Send to each holder of ``org.staff.approve``.
        to_employee: Send to the employee.
        context: The span or the month, as texts. Never a kind, a remark or a reason.
        event_id: Makes the mail of each step unique.
    """

    key: str
    employee_id: UUID
    actor_id: UUID | None
    to_approvers: bool
    to_employee: bool
    context: dict[str, str]
    event_id: UUID = field(default_factory=uuid4)


async def recipients_of(session: AsyncSession, mail: StaffMail) -> set[UUID]:
    """Return the accounts that get a mail: never the account that did the step."""
    approvers = await permission_holder_ids(session, APPROVE) if mail.to_approvers else set()
    employee = {mail.employee_id} if mail.to_employee else set()
    return (approvers | employee) - {mail.actor_id}


async def _addresses(session: AsyncSession, ids: set[UUID]) -> list[str]:
    if not ids:
        return []
    rows = (
        await session.scalars(
            select(PrincipalRow.email).where(
                PrincipalRow.id.in_(list(ids)),
                PrincipalRow.active.is_(True),
                PrincipalRow.email.is_not(None),
            )
        )
    ).all()
    return sorted({str(email) for email in rows if email})


async def send_staff_mail(
    session: AsyncSession, *, queue: MailQueue | None, settings: Settings, mail: StaffMail
) -> bool:
    """Send one mail of a step.

    Returns:
        True when a mail was enqueued.
    """
    ids = await recipients_of(session, mail)
    approvers = await _addresses(session, ids - {mail.employee_id}) if mail.to_approvers else []
    employee = await _addresses(session, ids & {mail.employee_id})
    person = await session.get(PrincipalRow, mail.employee_id)
    name = (person.display_name or person.email or "") if person is not None else ""
    subject, body, _ = STAFF_MAILS[mail.key]
    service = NotificationService(session, queue=queue, settings=settings)

    async def send(recipients: list[str], view: str, part: str) -> bool:
        return bool(recipients) and await service.send_kind_mail(
            recipients,
            kind=STAFF_KIND,
            template_key=mail.key,
            builtin_subject=subject,
            builtin_body=body,
            context={"employee": name, **mail.context},
            idempotency_parts=(mail.key, str(mail.event_id), part),
            link=staff_link(settings, view),
        )

    sent = [
        await send(approvers, "approve", "approvers"),
        await send(employee, "months" if "month" in mail.context else "absences", "employee"),
    ]
    return any(sent)


async def notify_staff_mails(
    *,
    queue: MailQueue | None,
    settings: Settings,
    mails: Sequence[StaffMail],
    sessionmaker: async_sessionmaker[AsyncSession] | None = None,
) -> int:
    """Send the outbox of a request (best effort).

    Returns:
        The number of the steps with an enqueued mail.
    """
    maker = sessionmaker if sessionmaker is not None else get_sessionmaker()

    async def send_one(mail: StaffMail) -> bool:
        try:
            async with maker() as session:
                sent = await send_staff_mail(session, queue=queue, settings=settings, mail=mail)
                await session.commit()
                return sent
        except Exception:
            logger.exception("%s mail failed", mail.key)
            return False

    return sum([await send_one(mail) for mail in mails])
