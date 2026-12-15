"""Detail read, meeting list, filter gremien, and the keyset/search timeline."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import ColumnElement, and_, exists, or_, select

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.policy import expand, gremium_ids_with
from app.modules.auth.principal import Principal
from app.modules.livevote.schemas import MeetingGremiumOut, MeetingOut, MeetingPage
from app.modules.livevote.service.paging import (
    _decode_cursor,
    _decode_offset,
    _encode_cursor,
    _encode_offset,
    _sort_ts_expr,
)
from app.modules.livevote.service.permissions import PermissionOps
from app.modules.livevote.service.votes import VoteReadOps
from app.modules.meetings.keepers import keeper_summaries
from app.modules.meetings.models import Meeting
from app.modules.meetings.periods import guests_may_vote, statute_rules
from app.modules.meetings.protocol_models import Protocol
from app.modules.site_config.square_logos import logo_url_of, square_logo_variants
from app.modules.teams.features import MEETINGS, on_clause
from app.modules.teams.models import Team, TeamMeetingSettings
from app.shared.search import dialect_of, trigram_rank

#: A tuple of SQL filters that a query applies with `where(*filters)`.
_Filters = tuple[ColumnElement[bool], ...]


def _gremium_filter(gremium_id: UUID | None) -> _Filters:
    """Return the filter to one gremium, or none without a gremium."""
    return () if gremium_id is None else (Meeting.gremium_id == gremium_id,)


def _after_cursor(
    cursor: tuple[datetime, UUID] | None, sort_ts: ColumnElement[datetime], *, upcoming: bool
) -> _Filters:
    """Return the keyset filter behind the cursor in the sort direction of the bucket."""
    if cursor is None:
        return ()
    cts, cid = cursor
    return (
        (
            or_(sort_ts > cts, and_(sort_ts == cts, Meeting.id > cid))
            if upcoming
            else or_(sort_ts < cts, and_(sort_ts == cts, Meeting.id < cid))
        ),
    )


class ListingOps(PermissionOps, VoteReadOps):
    """Detail view, list, gremium filter, and paginated timeline."""

    async def get(self, meeting_id: UUID, principal: Principal | None = None) -> MeetingOut:
        """Meeting state (404 if unknown).

        ``principal`` is optional. The WebSocket path (reconnect state) does not
        need the flags and calls without one.
        """
        meeting = await self._get(meeting_id)
        votes = (await self._votes_for([meeting.id], principal)).get(meeting.id, [])
        return await self._emit(
            meeting,
            principal,
            protocol_id=await self._protocol_id(meeting.id),
            votes=votes,
        )

    async def list(
        self,
        principal: Principal,
        gremium_id: UUID | None = None,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[MeetingOut]:
        """List the meetings, newest first, optionally filtered to one Gremium.

        ``date_from`` and ``date_to`` limit the list to the meetings whose planned
        date is in this range (both ends included), for example one month of the
        calendar view. A meeting without a date is then not in the list.

        Delegation recipients see their meetings even without a membership.
        """
        filters = (
            *_gremium_filter(gremium_id),
            *(() if date_from is None else (Meeting.date >= date_from,)),
            *(() if date_to is None else (Meeting.date <= date_to,)),
            *await self._visibility(principal),
        )
        stmt = select(Meeting).order_by(Meeting.created_at.desc()).where(*filters)
        meetings = list((await self.session.execute(stmt)).scalars().all())
        return await self._decorate(meetings, principal)

    async def list_filter_gremien(self, principal: Principal) -> list[MeetingGremiumOut]:
        """Gremien (id and name) for the meeting-overview filter.

        The result holds exactly the Gremien where the principal sees AT LEAST ONE
        meeting. It is not the membership list. The visibility matches the timeline
        and the list: ``_visible_gremium_ids`` plus the individually delegated
        meetings.

        Delegation recipients see their meetings even without a membership, so their Team
        also belongs in the filter.
        """
        stmt = (
            select(Meeting.gremium_id, Team.name, Team.cd_variant_id)
            .join(Team, Team.id == Meeting.gremium_id)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .where(*await self._visibility(principal))
        )
        rows = (await self.session.execute(stmt.distinct())).all()
        logos = await square_logo_variants(self.session, (variant for _g, _n, variant in rows))
        return sorted(
            (
                MeetingGremiumOut(
                    id=gid, name=name or "", logo_url=logo_url_of(gid, variant, logos)
                )
                for gid, name, variant in rows
            ),
            key=lambda g: g.name.casefold(),
        )

    async def _visibility(self, principal: Principal) -> _Filters:
        """Return the visibility filter: the visible gremien plus the delegated meetings.

        A principal who sees every gremium gets only the filter of the feature: the
        meetings of a team without ``meetings`` show to nobody (spec 003536).
        """
        feature = on_clause(Meeting.gremium_id, MEETINGS)
        visible = await self._visible_gremium_ids(principal)
        if visible is None:
            return (feature,)
        delegated = await self._delegated_meeting_ids(principal.sub)
        return (feature, or_(Meeting.gremium_id.in_(visible), Meeting.id.in_(delegated)))

    async def any_live(self, principal: Principal) -> bool:
        """Tell whether a meeting that ``principal`` can read in the timeline runs now.

        The dot of the navigation reads it (spec 002001), with the visibility of the
        timeline, so the dot shows only when the timeline shows a live meeting.
        """
        filters = await self._visibility(principal)
        return bool(
            await self.session.scalar(select(exists().where(Meeting.status == "live", *filters)))
        )

    async def list_timeline(
        self,
        principal: Principal,
        *,
        direction: Literal["past", "upcoming"],
        cursor: str | None = None,
        limit: int = 20,
        gremium_id: UUID | None = None,
        q: str | None = None,
    ) -> MeetingPage:
        """Keyset-paginated meeting timeline around *now*.

        ``upcoming`` runs forward from now (earliest first, undated meetings last).
        ``past`` runs backward (latest first). The cursor carries the sort timestamp
        and the id of the last delivered meeting. That keeps the order stable even
        on equal dates.

        With an active search (``q``) the timeline COLLAPSES into a single
        relevance-sorted list, without a past and upcoming split and without a now
        marker. The buckets cannot carry a relevance rank. The visibility scope and
        the ``gremium_id`` filter stay. The cursor then carries an offset.

        The timestamp of *now* is naive, because it compares with the date-based sort key.
        The buckets follow the status, not only the time. ``live`` is always upcoming, so a
        meeting that runs since the morning does not slip into the past. ``closed`` is
        always past. The date decides for ``planned``. Delegation recipients see their
        meetings even without a membership. The query loads one row past the limit to learn
        whether a next page exists.
        """
        if q and q.strip():
            return await self._search_timeline(
                principal, q=q.strip(), cursor=cursor, limit=limit, gremium_id=gremium_id
            )
        sort_ts = _sort_ts_expr()
        now_ts = datetime.now(UTC).replace(tzinfo=None)
        cur = _decode_cursor(cursor)
        is_upcoming = or_(
            Meeting.status == "live",
            and_(Meeting.status == "planned", sort_ts >= now_ts),
        )
        is_past = and_(
            Meeting.status != "live",
            or_(Meeting.status == "closed", sort_ts < now_ts),
        )
        upcoming = direction == "upcoming"
        filters = (
            *_gremium_filter(gremium_id),
            *await self._visibility(principal),
            is_upcoming if upcoming else is_past,
            *_after_cursor(cur, sort_ts, upcoming=upcoming),
        )
        order = (
            (sort_ts.asc(), Meeting.id.asc()) if upcoming else (sort_ts.desc(), Meeting.id.desc())
        )
        stmt = select(Meeting, sort_ts).where(*filters).order_by(*order)
        fetched = (await self.session.execute(stmt.limit(limit + 1))).all()
        has_more = len(fetched) > limit
        rows = fetched[:limit]
        items = await self._decorate([row[0] for row in rows], principal)
        next_cursor = _encode_cursor(rows[-1][1], rows[-1][0].id) if has_more and rows else None
        return MeetingPage(items=items, nextCursor=next_cursor)

    async def _search_timeline(
        self,
        principal: Principal,
        *,
        q: str,
        cursor: str | None,
        limit: int,
        gremium_id: UUID | None,
    ) -> MeetingPage:
        """Relevance-sorted meeting search (collapsed timeline, offset paging).

        The trigram rank covers the title, the Gremium name and the display name of
        the protokollant. The visibility (``_visible_gremium_ids`` plus delegations)
        and the ``gremium_id`` filter stay identical to the keyset path. Only the
        bucket split and the now marker drop out. The cursor carries an offset here,
        because the relevance rank gives no keyset.

        The id is a deterministic tiebreak after the relevance, which keeps the offset
        paging stable. The query loads one row past the limit to learn whether a next page
        exists.
        """
        offset = _decode_offset(cursor)
        where, rank = trigram_rank(
            q,
            [Meeting.title, Team.name, PrincipalRow.display_name],
            dialect=dialect_of(self.session),
        )
        filters = (where, *_gremium_filter(gremium_id), *await self._visibility(principal))
        stmt = (
            select(Meeting)
            .join(Team, Team.id == Meeting.gremium_id)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .outerjoin(PrincipalRow, PrincipalRow.id == Meeting.protokollant_id)
            .where(*filters)
            .order_by(rank.desc(), Meeting.id.desc())
            .offset(offset)
        )
        rows = (await self.session.execute(stmt.limit(limit + 1))).scalars().all()
        has_more = len(rows) > limit
        page_rows = list(rows[:limit])
        items = await self._decorate(page_rows, principal)
        next_cursor = _encode_offset(offset + limit) if has_more else None
        return MeetingPage(items=items, nextCursor=next_cursor)

    async def _decorate(self, meetings: list[Meeting], principal: Principal) -> list[MeetingOut]:
        """Enrich meetings with the protocol id, the votes, the agenda summary and the flags.

        `list` and `list_timeline` share this helper. It loads everything in batches
        and creates no N+1 queries. It filters NO meetings: the visibility rule is
        module-wide, and the flags are per principal only.

        Batched queries load the protocol ids, the Gremium names, the protokollant names and
        the Gremium scopes of the principal once, to avoid N+1. Without the protokollant
        names the timeline shows no protokollant, because ``protokollantName`` stays null
        although the database holds the id. Public participation is allowed only in a
        gremium without a quorum.

        The flags follow the same rules as `PermissionOps.can_manage`, `can_write`,
        `can_manage_votes` and `can_finalize`, batched. `votes_mgmt_ids` is the session lead
        plus the gremium rule `manages_votes_in_gremium`; its `session.manage` part sits in
        `manage_ids`. Each right has the admin bypass and applies the OAuth scope cap,
        because a raw role read would hand a narrowly scoped token the full cross-gremium
        view. Keep this method and `PermissionOps` in step: the router gates on the detail
        flags, so a list flag that differs offers an action that the API refuses.

        A management right never grants a ballot. Only an active gremium role with
        `vote.cast` passes the cast gate, so `canVote` reads that roster for every
        principal, the admin included. `PermissionOps.can_vote` applies the same rule to the
        meeting detail.
        """
        if not meetings:
            return []
        proto_rows = (
            await self.session.execute(
                select(Protocol.meeting_id, Protocol.id, Protocol.status).where(
                    Protocol.meeting_id.in_([m.id for m in meetings])
                )
            )
        ).all()
        proto_by_meeting = {meeting_id: pid for meeting_id, pid, _ in proto_rows}
        final_ids = {meeting_id for meeting_id, _, st in proto_rows if st == "final"}
        all_gids = {m.gremium_id for m in meetings}
        gremium_rows = (
            await self.session.execute(
                select(
                    Team.id,
                    Team.name,
                    TeamMeetingSettings.quorum_percent,
                    TeamMeetingSettings.guests_may_vote,
                )
                .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                .where(Team.id.in_(all_gids))
            )
        ).all()
        gremium_names: dict[UUID, str] = {row[0]: row[1] or "" for row in gremium_rows}
        with_quorum = any(len(row) > 3 and row[2] is not None and row[3] for row in gremium_rows)
        watch = with_quorum and (await statute_rules(self.session)).guests_watch_with_quorum
        guest_vote_gids = {
            row[0]
            for row in gremium_rows
            if len(row) > 3 and guests_may_vote(bool(row[3]), row[2], watch)
        }
        prot_ids = {m.protokollant_id for m in meetings if m.protokollant_id is not None}
        prot_names: dict[UUID, str | None] = (
            {
                pid: (display_name or email)
                for pid, display_name, email in (
                    await self.session.execute(
                        select(
                            PrincipalRow.id,
                            PrincipalRow.display_name,
                            PrincipalRow.email,
                        ).where(PrincipalRow.id.in_(prot_ids))
                    )
                ).all()
            }
            if prot_ids
            else {}
        )

        async def ids_for(perm: str) -> set[UUID]:
            return expand(await gremium_ids_with(self.session, principal, perm), all_gids)

        manage_ids = await ids_for("session.manage")
        write_ids = manage_ids | await ids_for("protocol.write")
        votes_mgmt_ids = manage_ids | await ids_for("vote.manage")
        finalize_ids = await ids_for("protocol.finalize")
        my_id = await self._principal_id(principal.sub)
        prot_writes = principal.scope_allows("protocol.write")
        prot_votes = principal.scope_allows("vote.manage")
        vote_ids = await self._vote_cast_gremium_ids(principal)
        votes_by_meeting = await self._votes_for([m.id for m in meetings], principal)
        agenda_by_meeting = await self._agenda_summaries(meetings)
        keepers_by_meeting = await keeper_summaries(self.session, [m.id for m in meetings])
        guests_by_meeting = await self._guest_counts([m.id for m in meetings])
        windows = await self._open_windows(meetings)
        seats_by_meeting = await self._present_seats(meetings)

        edits_all = principal.has("agenda.write")

        def decorated(m: Meeting) -> MeetingOut:
            is_prot = m.protokollant_id is not None and m.protokollant_id == my_id
            can_write = (m.gremium_id in write_ids) or (is_prot and prot_writes)
            return self._to_out(
                m,
                proto_by_meeting.get(m.id),
                can_manage=m.gremium_id in manage_ids,
                can_edit=edits_all,
                can_delete=self._can_delete(
                    principal,
                    can_manage=m.gremium_id in manage_ids,
                    final=m.id in final_ids,
                ),
                protocol_final=m.id in final_ids,
                can_write=can_write,
                can_manage_votes=(m.gremium_id in votes_mgmt_ids) or (is_prot and prot_votes),
                can_vote=m.gremium_id in vote_ids,
                can_finalize=can_write and m.gremium_id in finalize_ids,
                is_protokollant=is_prot,
                gremium_name=gremium_names.get(m.gremium_id),
                protokollant_name=(
                    prot_names.get(m.protokollant_id) if m.protokollant_id is not None else None
                ),
                votes=votes_by_meeting.get(m.id, []),
                agenda=agenda_by_meeting[m.id],
                keepers=keepers_by_meeting[m.id],
                guests=guests_by_meeting.get(m.id, (0, 0)),
                seats=seats_by_meeting.get(m.id, 0),
                guests_vote_allowed=m.gremium_id in guest_vote_gids,
                window=windows[m.id],
            )

        return [decorated(m) for m in meetings]
