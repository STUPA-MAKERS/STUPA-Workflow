"""WebSocket connection handler for the live-vote channel.

The handler keeps three concerns apart. The first is handshake authentication
and RBAC. The second is the client messages `cast` and `subscribe`. The third
is the broker fan-out from the server to the client.

Authentication at the handshake: the session cookie resolves to a principal.
Without a valid cookie the handler closes with `4401`. The voter channel needs
Team membership. The beamer channel needs `team.meeting.run` in the Team
of the meeting, or the admin role. On a violation the handler sends
`not_eligible` and closes with `4403`.

The beamer is read-only. It receives only `meeting_state`, `vote_opened`,
`vote_tally` and `vote_closed` through the filtered fan-out. A cast from the
beamer gets `read_only`.

Body draft: while the protokollant of a live meeting types the text of an agenda
item, the client sends `body_draft` frames. The handler checks the sender against
the current protokollant on every frame (so a handover takes effect at once), the
agenda item against the meeting and the UTF-8 size against `AGENDA_BODY_MAX`. It then
publishes the frame on the meeting channel. It writes nothing to the database and
no audit entry. More than `_DRAFT_MAX_PER_SECOND` drafts in one second are dropped
without an answer, and the drafts do not take tokens of the general throttle, so
typing cannot block a cast.

Cast: the distributed lock `vote:{id}:cast:{sub}` serializes the casts of one
voter. `VotingService.cast` then runs. A unique constraint in the database backs
the cast. A ballot never changes after the cast: a second cast gets the error
frame `already_voted`, the same code as the REST 409. The handler broadcasts
`vote_tally`.

Disconnect: `WebSocketDisconnect` tears both tasks down. The broker context
manager closes the subscription.

The handshake helpers live in `app.modules.auth.ws`, because the to-do channel uses them too. The
names stay importable from here, so the routers and the tests keep their imports.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.auth.rbac import resolve_principal
from app.modules.auth.ws import WS_FORBIDDEN as WS_FORBIDDEN
from app.modules.auth.ws import WS_NOT_FOUND as WS_NOT_FOUND
from app.modules.auth.ws import WS_UNAUTHENTICATED as WS_UNAUTHENTICATED
from app.modules.auth.ws import origin_allowed as origin_allowed
from app.modules.auth.ws import resolve_ws_principal as resolve_ws_principal
from app.modules.livevote.broker import MeetingBroker
from app.modules.livevote.events import (
    BodyDraftEvent,
    BodyDraftMessage,
    CastMessage,
    ErrorEvent,
    MeetingStateEvent,
    ViewerOut,
    ViewersEvent,
    VoteOpenedEvent,
    VoteTallyEvent,
)
from app.modules.livevote.locks import Locker
from app.modules.livevote.presence import PRESENCE, Viewer
from app.modules.livevote.schemas import AGENDA_BODY_MAX
from app.modules.livevote.service import BrokerPublisher, MeetingService, meeting_channel
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.voting.schemas import VoteOut
from app.modules.voting.service import VotingService
from app.shared.errors import AppError, ForbiddenError

logger = logging.getLogger("app.livevote")

#: Events the read-only beamer stream lets through. `guest_counts` carries counts and
#: the join code only, never a name.
_BEAMER_EVENTS = frozenset(
    {"meeting_state", "vote_opened", "vote_tally", "vote_closed", "vote_lot_drawn", "guest_counts"}
)
#: Guest events with names. Only a connection of the meeting lead gets them.
_LEAD_EVENTS = frozenset({"guest_requested", "guest_updated"})

#: Inbound throttle against denial of service. Every client message hits the
#: database or takes a distributed lock. A per-connection token bucket allows
#: `_THROTTLE_BURST` frames at once and refills at `_THROTTLE_RATE` tokens per
#: second. The handler answers an excess frame with `rate_limited` and drops it
#: before any database or lock work.
_THROTTLE_RATE = 5.0
_THROTTLE_BURST = 10.0
#: Body drafts of one connection per one-second window. The client sends at most one
#: frame per 300 ms, so only a faulty or hostile client reaches the cap.
_DRAFT_MAX_PER_SECOND = 10


def account_stmt(sub: str) -> Select[PrincipalRow]:
    """Select the account of ``sub`` while it is active and not merged."""
    return (
        select(PrincipalRow)
        .where(
            PrincipalRow.sub == sub,
            PrincipalRow.active.is_not(False),
            PrincipalRow.merged_into.is_(None),
        )
        .execution_options(populate_existing=True)
    )


async def acting_principal(db: AsyncSession, held: Principal) -> Principal | None:
    """Resolve the principal of the handshake again, with the rights of this moment.

    Returns:
        None when the account is no longer active or is merged into another one.
    """
    row = await db.scalar(account_stmt(held.sub))
    if row is None:
        return None
    return replace(
        await resolve_principal(db, row, datetime.now(UTC)),
        scope_permissions=held.scope_permissions,
        grant=held.grant,
    )


def _viewers_event(viewers: list[Viewer]) -> ViewersEvent:
    """Build the `viewers` event with id and name per viewer (spec 000574)."""
    return ViewersEvent(viewers=[ViewerOut(id=v.id, name=v.name) for v in viewers])


class LiveVoteConnection:
    """One WebSocket session, voter or beamer, on the `meeting:{id}` channel."""

    def __init__(
        self,
        websocket: WebSocket,
        meeting_id: UUID,
        *,
        beamer: bool,
        principal: Principal,
        meetings: MeetingService,
        voting: VotingService,
        broker: MeetingBroker,
        locker: Locker,
        can_manage: bool = False,
    ) -> None:
        """Bind the socket to the meeting, the principal and the services.

        `can_manage` marks the meeting lead, who gets the guest events with names and the
        join code. The token bucket of the throttle starts with the full burst at connect.
        It reads `time.monotonic`, which a jump of the wall clock does not affect. The body
        draft cap uses a fixed one-second window.
        """
        self.ws = websocket
        self.can_manage = can_manage
        self.meeting_id = meeting_id
        self.beamer = beamer
        self.principal = principal
        self.broker = broker
        self.locker = locker
        self.publisher = BrokerPublisher(broker)
        self.meetings = meetings
        self.voting = voting
        self._tokens = _THROTTLE_BURST
        self._last_refill = time.monotonic()
        self._draft_window = time.monotonic()
        self._draft_count = 0

    def _allow_frame(self) -> bool:
        """Take one token of the bucket for an inbound frame.

        The bucket refills in proportion to the elapsed time, up to the burst
        size.

        Returns:
            True when a token was free. On False the caller drops the frame.
        """
        now = time.monotonic()
        refilled = min(_THROTTLE_BURST, self._tokens + (now - self._last_refill) * _THROTTLE_RATE)
        allowed = refilled >= 1.0
        self._last_refill = now
        self._tokens = refilled - 1.0 if allowed else refilled
        return allowed

    def _allow_draft(self) -> bool:
        """Count one body draft in the current one-second window.

        Returns:
            True while the window holds at most `_DRAFT_MAX_PER_SECOND` drafts. On
            False the caller drops the draft without an answer.
        """
        now = time.monotonic()
        fresh = now - self._draft_window >= 1.0
        self._draft_window = now if fresh else self._draft_window
        self._draft_count = (0 if fresh else self._draft_count) + 1
        return self._draft_count <= _DRAFT_MAX_PER_SECOND

    async def _send(self, payload: dict[str, object]) -> None:
        await self.ws.send_json(payload)

    async def _send_error(self, code: str) -> None:
        await self._send(ErrorEvent(code=code).dump())

    async def _end_transaction(self) -> None:
        """End the transaction of one read cycle and give the connection back.

        The socket lives for the whole meeting, and so does its request session.
        A read that does not end its transaction keeps a pool connection "idle in
        transaction" until the disconnect, and a few sockets drain the pool. The
        reads of a cycle write nothing (``VotingService.cast`` commits its own
        write), so a rollback ends the transaction. The rollback also expires every
        loaded row, so the next cycle reads the current values and not the copies
        of the identity map (the session does not expire them on commit). Both
        services share the request session of the socket.
        """
        await self.voting.session.rollback()

    async def _send_state(self) -> None:
        """Send the current state on connect and on a `subscribe` reconnect.

        `from_vote` applies the rule that a secret vote reveals the counts only after the
        close.
        """
        try:
            meeting = await self.meetings.get(self.meeting_id)
            vote = await self.meetings.open_vote(self.meeting_id)
            vote_out = None if vote is None else await self.voting.get(vote.id)
        finally:
            await self._end_transaction()
        await self._send(
            MeetingStateEvent(
                activeApplicationId=meeting.active_application_id,
                currentAgendaItemId=meeting.current_agenda_item_id,
                status=meeting.status,
            ).dump()
        )
        if vote_out is None:
            return
        await self._send(VoteOpenedEvent.from_vote(vote_out, replay=True).dump())
        await self._send(VoteTallyEvent.from_vote(vote_out).dump())

    async def _handle_cast(self, raw: dict[str, object]) -> None:
        """Validate one cast frame, run the cast and publish the tally.

        Every path of the cast reads the database: the vote, the account and the tally after
        the cast. The handler ends that transaction on every path, also after a refused
        cast, whose partial work the rollback discards.
        """
        if self.beamer:
            await self._send_error("read_only")
            return
        try:
            msg = CastMessage.model_validate(raw)
        except ValidationError:
            await self._send_error("invalid_message")
            return
        try:
            vote_out = await self._cast(msg)
        finally:
            await self._end_transaction()
        if vote_out is not None:
            await self.publisher.vote_tally(vote_out)

    async def _cast(self, msg: CastMessage) -> VoteOut | None:
        """Run one cast and return the vote after it, or None after an error frame.

        The vote must belong to the meeting of this connection (channel binding as defense
        in depth). The handler rejects a vote of another meeting, and an unknown vote,
        before the lock and the database. `VotingService.cast` checks the eligibility again.
        The own cast and the represented cast take the same lock, because the own cast
        writes the represented ballots too (spec 000932).

        The socket resolved the principal at the handshake. Since then an admin may have
        deactivated the account, merged it into another one or ended the membership that
        gives the vote right. The handler resolves the principal again before every cast, so
        an open socket cannot vote for a locked account, twice for a person or without the
        right.
        """
        try:
            target = await self.voting.get(msg.vote_id)
        except AppError:
            await self._send_error("not_eligible")
            return None
        if target.meeting_id != self.meeting_id:
            await self._send_error("not_eligible")
            return None
        lock_key = f"vote:{msg.vote_id}:cast:{self.principal.sub}"
        async with self.locker.acquire(lock_key) as acquired:
            if not acquired:
                await self._send_error("locked")
                return None
            principal = await acting_principal(self.voting.session, self.principal)
            if principal is None:
                await self._send_error("account_inactive")
                return None
            try:
                await self.voting.cast(
                    msg.vote_id,
                    principal,
                    msg.choice,
                    now=datetime.now(UTC),
                    as_delegation=msg.as_delegation,
                )
            except ForbiddenError as exc:
                known = exc.code == "delegation_not_in_election"
                await self._send_error(exc.code if known and exc.code else "not_eligible")
                return None
            except AppError as exc:
                await self._send_error(exc.code or "error")
                return None
        return await self.voting.get(msg.vote_id)

    async def _is_live_protokollant(self) -> bool:
        """Read whether the principal keeps the minutes of this live meeting now.

        The check reads the meeting row for every draft, so the old protokollant
        loses the right with the commit of a handover. A deactivated or merged
        account does not pass. The scope cap of ``team.protocol.edit`` applies.
        """
        if not self.principal.scope_allows("team.protocol.edit"):
            return False
        count = await self.voting.session.scalar(
            select(func.count())
            .select_from(Meeting)
            .join(PrincipalRow, PrincipalRow.id == Meeting.protokollant_id)
            .where(
                Meeting.id == self.meeting_id,
                Meeting.status == "live",
                PrincipalRow.sub == self.principal.sub,
                PrincipalRow.active.is_not(False),
                PrincipalRow.merged_into.is_(None),
            )
        )
        return bool(count)

    async def _item_in_meeting(self, item_id: UUID) -> bool:
        """Read whether the agenda item belongs to the meeting of this connection."""
        count = await self.voting.session.scalar(
            select(func.count())
            .select_from(MeetingAgendaItem)
            .where(
                MeetingAgendaItem.id == item_id,
                MeetingAgendaItem.meeting_id == self.meeting_id,
            )
        )
        return bool(count)

    async def _handle_body_draft(self, raw: dict[str, object]) -> None:
        """Check one body draft and publish it on the meeting channel.

        The cap counts UTF-8 bytes, not characters, because a character can take up to 4
        bytes and the frame travels as bytes to every viewer.
        """
        if not self._allow_draft():
            return
        if self.beamer:
            await self._send_error("read_only")
            return
        try:
            msg = BodyDraftMessage.model_validate(raw)
        except ValidationError:
            await self._send_error("invalid_message")
            return
        if len(msg.body.encode("utf-8", "surrogatepass")) > AGENDA_BODY_MAX:
            await self._send_error("too_large")
            return
        try:
            if not await self._is_live_protokollant():
                await self._send_error("not_protokollant")
                return
            if not await self._item_in_meeting(msg.agenda_item_id):
                await self._send_error("unknown_agenda_item")
                return
        finally:
            await self._end_transaction()
        await self.broker.publish(
            meeting_channel(self.meeting_id),
            BodyDraftEvent(agendaItemId=msg.agenda_item_id, body=msg.body, seq=msg.seq).dump(),
        )

    async def _handle_message(self, raw: dict[str, object]) -> None:
        match raw.get("type"):
            case "subscribe":
                await self._send_state()
            case "cast":
                await self._handle_cast(raw)
            case _:
                await self._send_error("unknown_type")

    def _filter(self, message: dict[str, object]) -> dict[str, object] | None:
        """Return the message as this connection may see it, or None to drop it.

        The beamer gets its fixed event set. A guest event with names goes to the
        meeting lead only. A member without ``canManage`` gets the guest counts
        without the join code and without the open requests.
        """
        kind = message.get("type")
        if self.beamer:
            return message if kind in _BEAMER_EVENTS else None
        if kind in _LEAD_EVENTS:
            return message if self.can_manage else None
        if kind == "guest_counts" and not self.can_manage:
            return {**message, "joinCode": None, "pendingGuests": 0}
        return message

    async def _pump(self, subscription: object) -> None:
        async for message in subscription:  # type: ignore[attr-defined]
            filtered = self._filter(message)
            if filtered is not None:
                await self._send(filtered)

    async def _receive(self) -> None:
        """Read client frames until the disconnect.

        A frame that is not JSON keeps the connection open. A body draft has its own cap and
        takes no token of the general throttle, so a long run of typing cannot block a cast.
        Every other frame passes the throttle before any database or lock work. The handler
        drops the excess frames of a flooding client and keeps the connection open.
        """
        while True:
            try:
                raw = await self.ws.receive_json()
            except json.JSONDecodeError:
                await self._send_error("invalid_message")
                continue
            if isinstance(raw, dict) and raw.get("type") == "body_draft":
                await self._handle_body_draft(raw)
                continue
            if not self._allow_frame():
                await self._send_error("rate_limited")
                continue
            if isinstance(raw, dict):
                await self._handle_message(raw)
            else:
                await self._send_error("invalid_message")

    async def _join_presence(self, channel: str) -> str | None:
        """Register a voter connection and broadcast the roster.

        A beamer does not count, because it is a display and not a person.

        Returns:
            The connection id in the roster, or None for a beamer.
        """
        if self.beamer:
            return None
        name = self.principal.display_name or self.principal.email or self.principal.sub
        principal_id = await self.voting.session.scalar(
            select(PrincipalRow.id).where(PrincipalRow.sub == self.principal.sub)
        )
        connection_id, viewers = PRESENCE.join(
            self.meeting_id, self.principal.sub, name, principal_id
        )
        await self.broker.publish(channel, _viewers_event(viewers).dump())
        return connection_id

    async def run(self) -> None:
        """Open the subscription and send the initial state.

        The connection then fans out and receives until the disconnect.

        A voter connection registers and broadcasts the roster. The subscription already
        exists, so this broadcast is also the first snapshot for the new client. A beamer
        does not count, because it is a display and not a person; the event filter of the
        beamer hides `viewers`.

        The pump and the receive task race with FIRST_COMPLETED. `_pump` can end first on a
        send error or on a serialization error, and the connection then goes down, because a
        client must never stop receiving broadcasts on an open socket. An end of `_receive`
        first is a normal disconnect. The handler reads the exception of the finished task,
        because it stays hidden otherwise: a disconnect is expected, a dead pump is logged
        and tears the connection down. A failure to leave the roster does not break the
        close.
        """
        channel = meeting_channel(self.meeting_id)
        async with self.broker.subscribe(channel) as subscription:
            await self._send_state()
            connection_id = await self._join_presence(channel)
            pump = asyncio.create_task(self._pump(subscription))
            receive = asyncio.create_task(self._receive())
            try:
                done, _pending = await asyncio.wait(
                    {pump, receive}, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    try:
                        task.result()
                    except WebSocketDisconnect:
                        pass
                    except Exception:
                        logger.warning("live-vote pump/receive task failed", exc_info=True)
            finally:
                pump.cancel()
                receive.cancel()
                if connection_id is not None:
                    left = PRESENCE.leave(self.meeting_id, connection_id)
                    try:
                        await self.broker.publish(channel, _viewers_event(left).dump())
                    except Exception:
                        logger.debug("viewers broadcast on leave failed", exc_info=True)
