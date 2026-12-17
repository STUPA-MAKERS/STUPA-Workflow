"""The message of a Team to its members (spec 001850, 001851, 001852, 001853, 001854).

The send needs the team permission ``team.member.notify`` from the own team role,
without the admin bypass, because a team right comes only from the membership. The
message goes to each member of the Team and to each person in its substitute pool,
with an active account and an address, the sender included. A former member has no
membership row, so it gets none. A person who is member and pool substitute gets one
mail.

Each recipient gets an own mail, so no member sees the addresses of the others. The
Reply-To is the address of the sender, so the answers go to the sender. The template
``team_message`` is in no notification kind, so a member cannot switch it off. Each
send writes one ``team_notify`` audit entry with the subject and the number of
recipients, never an address or the text.
"""

from __future__ import annotations

import uuid
from typing import Final
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.policy import holds_team_permission
from app.modules.auth.principal import Principal
from app.modules.notifications.links import team_link
from app.modules.notifications.queue import MailQueue
from app.modules.notifications.service import NotificationService
from app.modules.notifications.texts.teams import (
    TEAM_MESSAGE_BODY,
    TEAM_MESSAGE_KEY,
    TEAM_MESSAGE_SUBJECT,
)
from app.modules.team_pages.tab_schemas import TeamNotifyIn, TeamNotifyOut
from app.modules.teams import holders
from app.modules.teams.models import Team, TeamMeetingSettings
from app.settings import Settings
from app.shared.errors import ForbiddenError

MEMBERS_NOTIFY: Final = "team.member.notify"


async def member_addresses(db: AsyncSession, team_id: UUID) -> list[tuple[str, str]]:
    """Return ``(sub, email)`` of the members of the team, substitutes included, by sub.

    Only an active account with an address counts. A person in both sets counts once.
    """
    rows = (
        await db.execute(
            select(PrincipalRow.sub, PrincipalRow.email).where(
                PrincipalRow.id.in_(holders.member_ids_stmt([team_id])),
                PrincipalRow.active.is_(True),
                PrincipalRow.email.is_not(None),
            )
        )
    ).all()
    return sorted({str(sub): str(email) for sub, email in rows if email}.items())


async def notify_members(
    db: AsyncSession,
    principal: Principal,
    team_id: UUID,
    body: TeamNotifyIn,
    *,
    queue: MailQueue | None,
    settings: Settings,
) -> TeamNotifyOut:
    """Send the message to every member and write the audit entry, without a commit.

    Raises:
        ForbiddenError: The caller does not hold ``team.member.notify`` in the Team (403).
    """
    if not await holds_team_permission(db, principal, MEMBERS_NOTIFY, team_id):
        raise ForbiddenError("not allowed to notify the members of this team")
    sender = (
        await db.execute(
            select(PrincipalRow.display_name, PrincipalRow.email).where(
                PrincipalRow.sub == principal.sub
            )
        )
    ).one_or_none()
    sender_name = (sender.display_name if sender else None) or principal.display_name or ""
    reply_to = sender.email if sender else None
    team_name = (
        await db.scalar(
            select(Team.name)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .where(Team.id == team_id)
        )
        or ""
    )
    members = await member_addresses(db, team_id)
    service = NotificationService(db, queue=queue, settings=settings)
    send_id = uuid.uuid4().hex
    context: dict[str, object] = {
        "teamName": team_name,
        "senderName": sender_name,
        "subject": body.subject,
        "message": body.message,
    }
    for sub, email in members:
        await service.send_kind_mail(
            [email],
            kind=TEAM_MESSAGE_KEY,
            template_key=TEAM_MESSAGE_KEY,
            builtin_subject=TEAM_MESSAGE_SUBJECT,
            builtin_body=TEAM_MESSAGE_BODY,
            context=context,
            idempotency_parts=(TEAM_MESSAGE_KEY, send_id, sub),
            link=team_link(settings, team_id),
            reply_to=reply_to,
        )
    await audit_record(
        db,
        actor=principal.sub,
        action=AuditAction.TEAM_NOTIFY,
        target_type="team",
        target_id=str(team_id),
        data={
            "teamId": str(team_id),
            "subject": body.subject,
            "recipients": len(members),
        },
    )
    return TeamNotifyOut(recipients=len(members))
