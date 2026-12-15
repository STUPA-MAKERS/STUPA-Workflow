"""The public decisions of the gremien that publish their protocols (spec 000926).

A decision of a meeting is public only as a part of a public protocol. The list reads
the stored public version (`protocol.public_content`) of each visible protocol, so it
holds only closed votes that are no poll, of a TOP that is not internal, of a protocol
that is public (`visible_clause`). It never holds a name: a motion gives its question,
its date, the title of its meeting, its result and the sums of the votes; an election
gives its question, its date and the names of the elected persons only (spec 000926).
A TOP with more than one vote on the same question gives only the last one
(spec 000945).

A circular vote stands in no protocol. The list reads each closed circular vote of a
Gremium with `protocols_public` from its row, from the close of the vote on
(spec 000949). Its result and its sums are read only for a vote of the
returned page. A vote that an objection cancelled is not closed, so it
stays out.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date as _date
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import Field

from app.modules.gremien.models import Gremium
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.public import (
    CircularRow,
    PublicDecision,
    PublicFilter,
    PublicGremiumRef,
    PublicProtocolService,
    PublicSnapshot,
    VoteResult,
    meeting_day,
    semester_of,
)
from app.settings import get_settings
from app.shared.config_schemas import MajorityRule
from app.shared.errors import NotFoundError
from app.shared.schemas import FrozenCamelModel

#: The ID of a decision of a protocol: the protocol ID and the position, counted from 1.
_PROTOCOL_DECISION = re.compile(
    r"^(?P<protocol>[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})-(?P<position>[1-9][0-9]{0,3})$"
)


class PublicDecisionOut(FrozenCamelModel, frozen=True):
    """One public decision.

    An election has no meeting title, result or sums, only the names of the elected
    persons.
    A circular vote has no protocol and no meeting title, and its date is the day of
    its close. The ID of a decision of a protocol is `<protocol id>-<position>`, the
    position among the public decisions of the protocol, counted from 1; the ID of a
    circular decision is the ID of its vote (spec 003503).
    """

    id: str
    protocol_id: UUID | None = Field(default=None, alias="protocolId")
    gremium: PublicGremiumRef
    date: _date
    semester: str
    kind: Literal["motion", "election", "circular"] = "motion"
    question: str | None = None
    meeting_title: str | None = Field(default=None, alias="meetingTitle")
    result: VoteResult | None = None
    counts: dict[str, int] = Field(default_factory=dict)
    majority_rule: MajorityRule | None = Field(default=None, alias="majorityRule")
    elected: list[str] = Field(default_factory=list)


class PublicDecisionPage(FrozenCamelModel, frozen=True):
    """One page of the public decisions."""

    items: list[PublicDecisionOut]
    total: int
    limit: int
    offset: int


def _decision_out(
    decision: PublicDecision, position: int, protocol: Protocol, meeting: Meeting, gremium: Gremium
) -> PublicDecisionOut:
    day = meeting_day(meeting)
    election = decision.kind == "election"
    return PublicDecisionOut(
        id=f"{protocol.id}-{position}",
        protocolId=protocol.id,
        gremium=PublicGremiumRef(id=gremium.id, name=gremium.name, slug=gremium.slug),
        date=day,
        semester=semester_of(day),
        kind=decision.kind,
        question=decision.question,
        meetingTitle=None if election else meeting.title,
        result=None if election else decision.result,
        counts={} if election else dict(decision.counts),
        majorityRule=None if election else decision.majority_rule,
        elected=list(decision.elected) if election else [],
    )


def _matches(decision: PublicDecision, needle: str | None) -> bool:
    return needle is None or needle in (decision.question or "").casefold()


def last_results(decisions: Sequence[PublicDecision]) -> list[PublicDecision]:
    """Keep of the votes of one TOP with the same question only the last one.

    A repeated vote and the rounds of an election have the same question
    (spec 000945). The decisions stand in the order of their close, so
    the last one of a question is its result. A vote without a question always stays.
    """
    last = {
        (decision.kind, decision.question): index
        for index, decision in enumerate(decisions)
        if decision.question
    }
    return [
        decision
        for index, decision in enumerate(decisions)
        if not decision.question or last[(decision.kind, decision.question)] == index
    ]


def decisions_of(
    protocol: Protocol, meeting: Meeting, gremium: Gremium, *, q: str | None = None
) -> list[PublicDecisionOut]:
    """Return the public decisions of one visible protocol, in the agenda order.

    `q` keeps the decisions whose question holds the text. The search of the protocol
    rows also finds a protocol by its title or its TOP text, so the list filters again.
    """
    needle = q.casefold() if q else None
    snapshot = PublicSnapshot.model_validate(protocol.public_content or {})
    of_tops = [
        decision
        for top in snapshot.tops
        if not top.non_public
        for decision in last_results(top.decisions)
    ]
    return [
        _decision_out(decision, position, protocol, meeting, gremium)
        for position, decision in enumerate(of_tops, start=1)
        if _matches(decision, needle)
    ]


def _in_filter(day: _date, question: str | None, flt: PublicFilter) -> bool:
    """Tell if a circular decision of `day` passes the semester, year and text filters."""
    return (
        (flt.semester is None or semester_of(day) == flt.semester)
        and (flt.year is None or day.year == flt.year)
        and (not flt.q or flt.q.strip().casefold() in (question or "").casefold())
    )


def circular_out(row: CircularRow, tz: ZoneInfo) -> PublicDecisionOut | None:
    """Build the public form of one closed circular vote: no name, no meeting.

    The result and the sums are not in it yet: `with_tally` adds them for a vote of
    the page.

    Returns:
        The decision, or `None` for a vote without the time of its close.
    """
    if row.closed_at is None:
        return None
    day = row.closed_at.astimezone(tz).date()
    gremium = row.gremium
    return PublicDecisionOut(
        id=str(row.vote_id),
        gremium=PublicGremiumRef(id=gremium.id, name=gremium.name, slug=gremium.slug),
        date=day,
        semester=semester_of(day),
        kind="circular",
        question=row.question,
    )


def circular_decisions(
    rows: Sequence[CircularRow], flt: PublicFilter, tz: ZoneInfo
) -> list[tuple[PublicDecisionOut, UUID]]:
    """Build the circular decisions that pass the semester, year and text filters.

    Returns:
        Each decision with the id of its vote.
    """
    outs = [(circular_out(row, tz), row.vote_id) for row in rows]
    return [
        (out, vote_id)
        for out, vote_id in outs
        if out is not None and _in_filter(out.date, out.question, flt)
    ]


async def with_tally(
    service: PublicProtocolService, out: PublicDecisionOut, vote_id: UUID | None
) -> PublicDecisionOut:
    """Add the result and the sums to a circular decision. Another decision has them."""
    if vote_id is None:
        return out
    view = await service.circular_view(vote_id)
    return out.model_copy(
        update={
            "result": view.result,
            "counts": dict(view.tally.counts),
            "majority_rule": view.majority_rule,
        }
    )


async def list_public_decisions(
    service: PublicProtocolService, flt: PublicFilter, *, limit: int, offset: int
) -> PublicDecisionPage:
    """List the public decisions, newest day first.

    The page is cut after the read of the visible protocols, because a decision of a
    meeting is a part of the stored public version and has no row of its own. The
    circular decisions join the list by their day; the sort is stable, so the decisions
    of one protocol keep the agenda order. Only the circular votes of the page are
    counted, because the count of a vote costs queries of its own.
    """
    rows = await service.visible_rows(flt)
    of_meetings: list[tuple[PublicDecisionOut, UUID | None]] = [
        (out, None)
        for protocol, meeting, gremium in rows
        for out in decisions_of(protocol, meeting, gremium, q=flt.q)
    ]
    circular = circular_decisions(
        await service.circular_rows(flt), flt, ZoneInfo(get_settings().local_timezone)
    )
    found = sorted([*of_meetings, *circular], key=lambda entry: entry[0].date, reverse=True)
    items = [
        await with_tally(service, out, vote_id) for out, vote_id in found[offset : offset + limit]
    ]
    return PublicDecisionPage(items=items, total=len(found), limit=limit, offset=offset)


async def get_public_decision(
    service: PublicProtocolService, decision_id: str
) -> PublicDecisionOut:
    """Return one public decision by its ID (spec 003503), else 404.

    `<protocol id>-<position>` names a decision of a visible protocol; a bare UUID names
    a closed circular vote of a Gremium with `protocols_public`. Every other ID, and a
    decision that is not public, gives the same 404.
    """
    if match := _PROTOCOL_DECISION.match(decision_id):
        protocol, meeting, gremium = await service.visible(UUID(match["protocol"]))
        found = [d for d in decisions_of(protocol, meeting, gremium) if d.id == decision_id]
        if found:
            return found[0]
        raise NotFoundError("decision not found")
    try:
        vote_id = UUID(decision_id)
    except ValueError:
        raise NotFoundError("decision not found") from None
    row = await service.circular_row(vote_id)
    out = circular_out(row, ZoneInfo(get_settings().local_timezone)) if row else None
    if out is None:
        raise NotFoundError("decision not found")
    return await with_tally(service, out, vote_id)
