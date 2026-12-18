"""The rules of a meeting: who reads it, who writes it and who runs its votes.

The server scopes management, write access, vote management and finalization per
team role (`team.meeting.run`, `team.protocol.edit`, `team.vote.run`,
`team.protocol.finalize`). The admin role bypasses the team check. The OAuth scope cap
applies to all of these rights, the admin bypass included. The `team.meeting.view`
permission is global, read-only, and purely additive. The root-team `team.meeting.edit`
creates meetings, changes their settings and agenda items and reads every meeting;
it never runs a meeting (spec 003576).

`MeetingRules` is the class for a caller that needs only the rules (`voting`, `flow`).
`livevote.service.MeetingService` takes the same methods through `MeetingRuleOps`
(spec 000652).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.policy import (
    admin_bypass,
    has_team_permission,
    held_team_ids,
)
from app.modules.auth.principal import Principal
from app.modules.delegations.models import MeetingDelegation
from app.modules.meetings.models import Meeting
from app.modules.site_config.features import Feature, feature_on
from app.modules.teams import holders
from app.modules.teams.held_roles import team_ids_with_permission
from app.modules.teams.substitutes import substitute_team_ids_for_sub
from app.modules.voting.service import manages_votes_in_team
from app.shared.errors import ForbiddenError, NotFoundError


def _reads_all(principal: Principal) -> bool:
    """Check for a read of every meeting: root-team `team.meeting.view` or `team.meeting.edit`.

    The holder of `team.meeting.edit` reads every meeting, because the right edits
    them (spec 003576). Both go through `Principal.has`, so the OAuth scope
    cap applies.
    """
    return principal.has("team.meeting.view") or principal.has("team.meeting.edit")


class MeetingReads:
    """The reads of one meeting that the rules and the meeting service share."""

    session: AsyncSession

    async def _principal_id(self, sub: str) -> UUID | None:
        """Return the `principal.id` for an OIDC `sub`, used for the protokollant check."""
        return (
            await self.session.execute(select(PrincipalRow.id).where(PrincipalRow.sub == sub))
        ).scalar_one_or_none()

    async def _get(self, meeting_id: UUID, *, for_update: bool = False) -> Meeting:
        """Load a meeting by id.

        ``for_update`` locks the meeting row until the commit and reads the current
        values again. A status change, an agenda change and a vote open all take this
        lock first, so they run one after the other.

        Raises:
            NotFoundError: No meeting has this id.
        """
        query = select(Meeting).where(Meeting.id == meeting_id)
        stmt = (
            query.with_for_update().execution_options(populate_existing=True)
            if for_update
            else query
        )
        meeting = (await self.session.execute(stmt)).scalar_one_or_none()
        if meeting is None:
            raise NotFoundError(f"meeting {meeting_id} not found")
        return meeting


class MeetingRuleOps(MeetingReads):
    """Per-principal permission checks and visibility scoping."""

    async def can_manage(self, team_id: UUID, principal: Principal) -> bool:
        """Check for meeting management: team `team.meeting.run` or the admin role.

        The scope cap applies: a token without `team.meeting.run` in its scope cannot
        manage, not even an admin token.
        """
        return await has_team_permission(self.session, principal, "team.meeting.run", team_id)

    async def meeting_team_id(self, meeting_id: UUID) -> UUID:
        """Return the team of a meeting.

        Raises:
            NotFoundError: The meeting does not exist.
        """
        return (await self._get(meeting_id)).team_id

    async def _is_protokollant(self, meeting: Meeting, principal: Principal) -> bool:
        if meeting.protokollant_id is None:
            return False
        return meeting.protokollant_id == await self._principal_id(principal.sub)

    async def can_write(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who runs the protocol, the agenda items, and the meeting status.

        The manager, the assigned protokollant, and a team role with
        `team.protocol.edit` all pass this check. The admin role bypasses the team
        check. The scope cap applies to every path: a token without
        `team.protocol.edit` in its scope cannot write through the protokollant path,
        the team role, or the admin bypass.
        """
        if await self.can_manage(meeting.team_id, principal):
            return True
        if admin_bypass(principal, "team.protocol.edit"):
            return True
        if principal.scope_allows("team.protocol.edit") and await self._is_protokollant(
            meeting, principal
        ):
            return True
        return await has_team_permission(
            self.session, principal, "team.protocol.edit", meeting.team_id
        )

    async def can_edit_settings(self, team_id: UUID, principal: Principal) -> bool:
        """Check who creates a meeting of a Team and changes its settings.

        The meeting manager (`can_manage`) passes, and so does the holder of
        `team.meeting.edit` in the team, by a role of the team or of the root team
        (spec 003576, 003538). The OAuth scope cap applies.
        """
        if await has_team_permission(self.session, principal, "team.meeting.edit", team_id):
            return True
        return await self.can_manage(team_id, principal)

    async def can_edit_agenda(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who adds, changes, moves and removes the agenda items of a meeting.

        A writer of the meeting (`can_write`) passes, and so does the holder of
        `team.meeting.edit` in the team of the meeting, by a role of the team or of the
        root team (spec 003576, 003538). The OAuth scope cap applies. The windows
        of the agenda and the live rule of the item text are separate checks.
        """
        if await has_team_permission(self.session, principal, "team.meeting.edit", meeting.team_id):
            return True
        return await self.can_write(meeting, principal)

    async def can_write_meeting(self, meeting_id: UUID, principal: Principal) -> bool:
        """Load the meeting and run `can_write` (the meeting lead check).

        Raises:
            NotFoundError: The meeting does not exist.
        """
        return await self.can_write(await self._get(meeting_id), principal)

    async def can_set_current_item(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who sets the current agenda item: the protokollant of the meeting only.

        The session lead, a team role and the admin role do not pass, because the
        current item moves the beamer and every follower. The scope cap applies: a
        token without `team.protocol.edit` in its scope cannot set it.
        """
        return principal.scope_allows("team.protocol.edit") and await self._is_protokollant(
            meeting, principal
        )

    async def can_mark_done(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who sets the done mark of an agenda item: the writer of its text.

        This is the gate of the agenda-item text (`set_agenda_body`): `can_write`, and
        in a live meeting with a protokollant only the protokollant. The protocol state
        is a separate check of the agenda service.
        """
        if not await self.can_write(meeting, principal):
            return False
        if meeting.status == "live" and meeting.protokollant_id is not None:
            return await self._is_protokollant(meeting, principal)
        return True

    async def can_run_votes(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who opens and closes the votes of a meeting: the protokollant only.

        The session lead, a team role with `team.vote.run` and the admin role still
        prepare, cancel and delete votes (`can_manage_votes`), but the open and the
        close follow the minutes. The scope cap applies: a token without `team.vote.run`
        in its scope cannot open or close.
        """
        return principal.scope_allows("team.vote.run") and await self._is_protokollant(
            meeting, principal
        )

    async def assert_can_run_votes(self, meeting_id: UUID, principal: Principal) -> None:
        """Load the meeting and refuse anybody but its protokollant (`can_run_votes`).

        Raises:
            NotFoundError: The meeting does not exist.
            ForbiddenError: The principal is not the protokollant of the meeting.
        """
        if not await self.can_run_votes(await self._get(meeting_id), principal):
            raise ForbiddenError("only the protokollant may open or close a vote")

    async def can_manage_votes(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who manages the votes of a meeting: manager, team rule, protokollant.

        The meeting rule adds the session lead (`can_manage`) and the protokollant to
        the team rule of vote management (`voting.service.manages_votes_in_team`:
        the admin role or a team role with `team.vote.run` or `team.meeting.run`).
        `VotingService.can_manage_group` asks this method for a meeting-bound vote, so
        the enforced right equals the advertised `canManageVotes` flag. The batched
        flags of the meeting list (`ListingOps`) compute the same union. The
        protokollant path, the team role, and the admin bypass are scope-capped:
        through them, a token without `team.vote.run` in its scope cannot manage votes.

        The manager path needs only `team.meeting.run`. The meeting lead includes
        vote management and the agenda-item change, so a `meetings:write` token
        of a manager can manage votes without `votes:write`. Nobody manages a vote while
        `Abstimmungen` is off (spec 000757).
        """
        if not await feature_on(self.session, Feature.VOTING):
            return False
        if await self.can_manage(meeting.team_id, principal):
            return True
        if await manages_votes_in_team(self.session, meeting.team_id, principal):
            return True
        return principal.scope_allows("team.vote.run") and await self._is_protokollant(
            meeting, principal
        )

    async def can_finalize(self, meeting: Meeting, principal: Principal) -> bool:
        """Check who finalizes and sends the protocol of a meeting.

        The principal needs the write access (`can_write`) AND the team permission
        `team.protocol.finalize` in the team of the meeting. The admin role bypasses the
        team check. The scope cap applies to both parts.
        """
        if not await self.can_write(meeting, principal):
            return False
        return await has_team_permission(
            self.session, principal, "team.protocol.finalize", meeting.team_id
        )

    async def can_vote(self, meeting: Meeting, principal: Principal) -> bool:
        """Check if the principal can vote in this meeting.

        A team role with `team.vote.cast` passes. A voting delegation of this meeting
        that names the principal also passes. The last case covers an external
        substitute.

        The flag mirrors the cast gate of `VotingService`, which admits the team
        roster of the vote and nobody else. The admin role is therefore not enough on
        its own: an admin without a membership in this team would see a ballot UI
        that the API then refuses with 403. The quorum counts
        that admin as little as the gate admits them.

        Voting also stays human. `team.vote.cast` sits in FORBIDDEN_PERMISSIONS, and the
        cast gate refuses every scoped OAuth token.

        Nobody votes while `Abstimmungen` is off (spec 000757).
        """
        if not await feature_on(self.session, Feature.VOTING):
            return False
        if meeting.team_id in await self._vote_cast_team_ids(principal):
            return True
        return meeting.id in await self._delegated_meeting_ids(principal.sub, voting_only=True)

    async def _vote_cast_team_ids(self, principal: Principal) -> set[UUID]:
        """Return the teams whose roster admits this principal to a ballot.

        This is the roster side of the cast gate, and the same set that
        `vote_eligible_count` counts for the quorum. A scoped OAuth token gets the
        empty set: `team.vote.cast` sits in FORBIDDEN_PERMISSIONS, and voting stays human.
        """
        if principal.scope_permissions is not None:
            return set()
        return await team_ids_with_permission(self.session, principal.sub, "team.vote.cast")

    async def is_member(self, team_id: UUID, principal: Principal) -> bool:
        """Check for the read of the meetings of the team: `team.meeting.view` there.

        A role of the team or of the root team gives the right (spec 003576, 003538).
        A membership alone does not: `team.view` gives no read of the meetings
        (spec 003574). The check goes through the policy, so the OAuth scope cap
        applies: a narrowly scoped token does not get the roster, which carries names
        and email addresses.
        """
        if _reads_all(principal):
            return True
        return team_id in await held_team_ids(self.session, principal, "team.meeting.view")

    async def is_participant(self, meeting_id: UUID, team_id: UUID, principal: Principal) -> bool:
        """Check if the principal is a member or a delegation recipient of this meeting.

        Both can follow the meeting live. An external substitute is not a team
        member but still needs the live channel for the delegation. The
        `team.meeting.view` permission opens the live read channel across all teams.
        It stays read-only. The `can_vote` check and `team.vote.cast` still gate voting.
        """
        if await self.is_member(team_id, principal):
            return True
        if _reads_all(principal):
            return True
        return meeting_id in await self._delegated_meeting_ids(principal.sub)

    async def _delegated_meeting_ids(self, sub: str, *, voting_only: bool = False) -> set[UUID]:
        """Return the meetings in which `sub` receives a delegation.

        With `voting_only`, the result holds only the delegations that transfer the
        vote.
        """
        pid_subq = select(PrincipalRow.id).where(PrincipalRow.sub == sub).scalar_subquery()
        query = select(MeetingDelegation.meeting_id).where(
            MeetingDelegation.delegate_principal_id == pid_subq
        )
        stmt = query.where(MeetingDelegation.delegate_voting.is_(True)) if voting_only else query
        return set((await self.session.execute(stmt)).scalars().all())

    async def assert_can_read(self, meeting_id: UUID, principal: Principal) -> None:
        """Guard read access to the meeting detail, the roster, and the agenda.

        A holder of `team.meeting.view` in the team of the meeting (by a role of the
        team or of the root team), a pool substitute of the team, and a delegation
        recipient of this meeting can read. This matches the visibility of the
        timeline. The guard blocks cross-tenant reads, because the roster carries
        names and email addresses. The answer for a meeting of a different team is
        404, so it does not tell that the meeting exists (spec 003576).

        Raises:
            NotFoundError: The meeting does not exist, or the principal cannot view it.
        """
        meeting = await self._get(meeting_id)
        visible = await self._visible_team_ids(principal)
        if visible is None or meeting.team_id in visible:
            return
        if meeting_id in await self._delegated_meeting_ids(principal.sub):
            return
        raise NotFoundError(f"meeting {meeting_id} not found")

    async def meeting_read_scope(self, principal: Principal) -> tuple[set[UUID] | None, set[UUID]]:
        """Return the read scope of `assert_can_read` as two id sets.

        The first set holds the teams whose meetings the principal can read. `None`
        means all teams. The second set holds the meetings in which the principal
        receives a delegation. It is empty when the first set is `None`, because the
        principal then reads every meeting. The vote list (`GET /votes`) filters the
        meeting votes with this scope, so the list and the single read agree.
        """
        visible = await self._visible_team_ids(principal)
        if visible is None:
            return None, set()
        return visible, await self._delegated_meeting_ids(principal.sub)

    async def _visible_team_ids(self, principal: Principal) -> set[UUID] | None:
        """Return the teams whose meetings the principal can see.

        An admin and a holder of `team.meeting.view` see everything. The admin path
        needs `team.meeting.run` or `team.meeting.view` in the token scope. Every other
        principal sees the teams in which an own role gives `team.meeting.view`
        (spec 003576, 003574), plus the substitute-pool teams. `team.view` alone
        gives no read of the meetings. Pool standing grants timeline visibility only. The
        live channel needs a concrete delegation. See `is_participant`. The
        `team.meeting.view` permission is global, read-only, and purely additive. The
        server gates management, write access, and voting separately.

        Both checks apply the OAuth scope cap. `Principal.has` grants the admin role every
        in-scope right. A read of `principal.roles` here would return `None`, that is every
        team, for a token scoped to far less.

        Returns:
            The visible team ids, or `None` for all teams.
        """
        if _reads_all(principal) or admin_bypass(principal, "team.meeting.run"):
            return None
        readable = await held_team_ids(self.session, principal, "team.meeting.view")
        pool = await self._substitute_pool_team_ids(principal.sub)
        return readable | pool

    async def _substitute_pool_team_ids(self, sub: str) -> set[UUID]:
        """Return the teams whose substitute pool contains `sub`."""
        return await substitute_team_ids_for_sub(self.session, sub)

    async def vote_eligible_count(self, team_id: UUID) -> int:
        """Return the roster size for the quorum: active members with a `team.vote.cast` role."""
        return len(
            set(
                (await self.session.execute(holders.voting_member_ids_stmt(team_id)))
                .scalars()
                .all()
            )
        )


class MeetingRules(MeetingRuleOps):
    """The meeting rules bound to one `AsyncSession`."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the rules to the session of the request."""
        self.session = session
