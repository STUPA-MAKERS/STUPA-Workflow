"""The meeting settings of a team with ``meetings`` on (spec 003598, 003526).

The settings live in ``team_meeting_settings`` and, for the Vorsitz role, in
``team.chair_role_id``. Only ``org.admin.team.manage`` changes them; the router checks it. No
method commits; the router commits.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.meetings.models import Meeting
from app.modules.meetings.periods import guests_may_vote, statute_rules
from app.modules.meetings.protocol_models import Protocol
from app.modules.team_pages.schemas import (
    TeamMailRecipients,
    TeamMeetingSettingsOut,
    TeamMeetingSettingsPatch,
    TeamPublicPreview,
)
from app.modules.teams.members import meeting_team
from app.modules.teams.models import Role, Team, TeamMeetingSettings
from app.shared.errors import NotFoundError, ValidationProblem

#: The fields of the patch that write a column of ``team_meeting_settings`` when sent.
_PLAIN_FIELDS = (
    "term_start_month",
    "guests_may_vote",
    "allow_vote_delegation",
    "delegation_lead_minutes",
    "delegation_allow_external",
    "delegation_max_per_delegate",
    "delegation_in_elections",
)
#: The fields of the patch that can be cleared to null.
_NULLABLE_FIELDS = ("quorum_percent", "quorum_min_present", "repeat_quorum_percent")


def settings_out(team: Team, row: TeamMeetingSettings) -> TeamMeetingSettingsOut:
    """Build the answer from the team and its settings row."""
    return TeamMeetingSettingsOut(
        chair_role_id=team.chair_role_id,
        term_start_month=row.term_start_month,
        protocols_public=bool(row.protocols_public),
        guests_may_vote=bool(row.guests_may_vote),
        allow_vote_delegation=bool(row.allow_vote_delegation),
        delegation_lead_minutes=row.delegation_lead_minutes,
        delegation_allow_external=bool(row.delegation_allow_external),
        delegation_max_per_delegate=row.delegation_max_per_delegate,
        delegation_in_elections=bool(row.delegation_in_elections),
        quorum_percent=row.quorum_percent,
        quorum_min_present=row.quorum_min_present,
        repeat_quorum_percent=row.repeat_quorum_percent,
    )


def _guests_vote(row: TeamMeetingSettings, watch_with_quorum: bool) -> bool:
    """Tell if guests can get a ballot by the rule of spec 000904 and 000905."""
    return guests_may_vote(bool(row.guests_may_vote), row.quorum_percent, watch_with_quorum)


class TeamMeetingSettingsService:
    """The reads and writes of the meeting settings of one request."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to the session of the request."""
        self.session = session

    async def _rows(self, team_id: UUID) -> tuple[Team, TeamMeetingSettings]:
        """Return the team and its settings row.

        Raises:
            NotFoundError: No team with meeting settings has the id (404).
        """
        team = await meeting_team(self.session, team_id)
        row = await self.session.get(TeamMeetingSettings, team_id)
        if team is None or row is None:
            raise NotFoundError(f"team {team_id} not found", code="team_not_found")
        return team, row

    async def read(self, team_id: UUID) -> TeamMeetingSettingsOut:
        """Return the meeting settings of the team."""
        return settings_out(*await self._rows(team_id))

    async def protocols_public(self, team_id: UUID) -> bool:
        """Return the flag ``protocols_public`` of a team, False when it is missing."""
        value = await self.session.scalar(
            select(TeamMeetingSettings.protocols_public).where(
                TeamMeetingSettings.team_id == team_id
            )
        )
        return bool(value)

    async def patch(
        self, team_id: UUID, payload: TeamMeetingSettingsPatch, actor: str
    ) -> TeamMeetingSettingsOut:
        """Change the meeting settings that the patch sent.

        A change of the publication flag puts the old and the new value into the audit
        entry, because the switch publishes or hides protocols at once.

        Raises:
            NotFoundError: No team with meeting settings has the id (404).
            ValidationProblem: The Vorsitz role is no role of the team (422).
        """
        team, row = await self._rows(team_id)
        sent = payload.model_fields_set
        if "chair_role_id" in sent:
            await self._require_own_role(team.id, payload.chair_role_id)
            team.chair_role_id = payload.chair_role_id
        watch = (await statute_rules(self.session)).guests_watch_with_quorum
        guests_voted = _guests_vote(row, watch)
        for name in _PLAIN_FIELDS:
            value = getattr(payload, name)
            if value is not None:
                setattr(row, name, value)
        for name in _NULLABLE_FIELDS:
            if name in sent:
                setattr(row, name, getattr(payload, name))
        if guests_voted and not _guests_vote(row, watch):
            await self._guests_only_watch(team.id)
        publish = payload.protocols_public
        switch: dict[str, object] = (
            {"field": "protocolsPublic", "old": bool(row.protocols_public), "new": publish}
            if publish is not None and publish != bool(row.protocols_public)
            else {}
        )
        if publish is not None:
            row.protocols_public = publish
        data: dict[str, object] = {"op": "meetingSettings", **switch}
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            target_type="team",
            target_id=str(team.id),
            data=data,
        )
        await self.session.flush()
        return settings_out(team, row)

    async def _guests_only_watch(self, team_id: UUID) -> None:
        """Set the open meetings of the team to the guest mode ``watch``.

        The mode of a meeting must not outlive the rule of its team: a quorum or the
        switch ``guests_may_vote`` off takes the ballot from the guests.
        """
        await self.session.execute(
            update(Meeting)
            .where(
                Meeting.team_id == team_id,
                Meeting.status != "closed",
                Meeting.guests_mode == "vote",
            )
            .values(guests_mode="watch")
        )

    async def _require_own_role(self, team_id: UUID, role_id: UUID | None) -> None:
        """Check that the Vorsitz role is a role of this team (spec 003381).

        Raises:
            ValidationProblem: The role does not exist or is a role of a different
                team (422).
        """
        if role_id is None:
            return
        role = await self.session.get(Role, role_id)
        if role is None or role.team_id != team_id:
            raise ValidationProblem(
                "The Vorsitz role is no role of this team.",
                errors=[{"field": "chairRoleId", "msg": "not_a_role_of_this_team"}],
            )

    async def public_preview(self, team_id: UUID) -> TeamPublicPreview:
        """Count the protocols that a switch to public would publish.

        Raises:
            NotFoundError: No team with meeting settings has the id (404).
        """
        await self._rows(team_id)
        base = (
            select(func.count())
            .select_from(Protocol)
            .where(
                Protocol.team_id == team_id,
                Protocol.status == "final",
                Protocol.public_withheld.is_(False),
            )
        )
        final_count = int(await self.session.scalar(base) or 0)
        missing_count = int(
            await self.session.scalar(
                base.where(
                    or_(
                        Protocol.public_content.is_(None),
                        Protocol.public_pdf_storage_key.is_(None),
                    )
                )
            )
            or 0
        )
        return TeamPublicPreview(final_count=final_count, missing_count=missing_count)

    async def mail_recipients(self, team_id: UUID) -> TeamMailRecipients:
        """Return the extra recipients of the protocol mail."""
        _team, row = await self._rows(team_id)
        return TeamMailRecipients(recipients=list(dict.fromkeys(row.protocol_recipients or [])))

    async def set_mail_recipients(
        self, team_id: UUID, payload: TeamMailRecipients, actor: str
    ) -> TeamMailRecipients:
        """Replace the extra recipients of the protocol mail (idempotent PUT).

        An empty list means no extra recipients. The members still get the protocol.
        """
        _team, row = await self._rows(team_id)
        row.protocol_recipients = list(payload.recipients)
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            target_type="team",
            target_id=str(team_id),
            data={"op": "mailRecipients"},
        )
        await self.session.flush()
        return TeamMailRecipients(recipients=payload.recipients)
