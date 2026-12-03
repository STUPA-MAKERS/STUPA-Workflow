"""Meeting table that the live votes bind to.

`Meeting` is one meeting of a Gremium. `status` drives the live-vote channel
and runs from `planned` over `live` to `closed`. No other transition exists: a
meeting never goes back, and a meeting that does not take place is deleted.
`active_application_id` is the application that the beamer shows now.
"""

from __future__ import annotations

import uuid
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import time as _time
from typing import Final

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin, TimestampMixin, UUIDPkMixin
from app.modules.gremien.models import DEFAULT_TERM_START_MONTH


class Meeting(UUIDPkMixin, CreatedAtMixin, Base):
    """A meeting of a Gremium and anchor of the live-vote channel `meeting:{id}`."""

    __tablename__ = "meeting"

    gremium_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gremium.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(Text)
    date: Mapped[_date | None] = mapped_column(Date, nullable=True)
    #: Planned start time, not the time the meeting really starts.
    start_time: Mapped[_time | None] = mapped_column(Time, nullable=True)
    #: Planned end time. Without it the iCal feed assumes a default duration of
    #: one hour from `start_time`. With it the value must be after `start_time`.
    end_time: Mapped[_time | None] = mapped_column(Time, nullable=True)
    status: Mapped[str] = mapped_column(Text, server_default="planned")
    #: The kind of the meeting: ``ordinary``, ``extraordinary``, ``repeat``
    #: (Wiederholungssitzung, with its own quorum) or ``constituent``. It changes only
    #: while the meeting is ``planned``.
    kind: Mapped[str] = mapped_column(Text, server_default="ordinary")
    #: The place of the meeting as free text, for the invitation and the protocol.
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The form of the meeting: ``presence``, ``hybrid`` or ``video``.
    form: Mapped[str] = mapped_column(Text, server_default="presence")
    #: The real start. The transition from `planned` to `live` sets it once. It
    #: stays NULL for a meeting that started before the column existed: the audit log
    #: holds no start time for it. A reader then falls back to the planned start.
    started_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: The transition to `closed`, which is terminal, sets this automatically. It
    #: gives the end line on the title page of the protocol.
    closed_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active_application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application.id", ondelete="SET NULL"), nullable=True
    )
    #: The agenda item the room handles now. The protokollant or the session lead
    #: sets it, and the followers and the beamer read it over `meeting_state`. A
    #: deleted item clears the column. Unlike `active_application_id` this also
    #: covers free-text items.
    current_agenda_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("meeting_agenda_item.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
    )
    created_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The current Protokollant of the meeting. This person leads the live session
    #: and writes the protocol. While the meeting is live, it is the principal of the
    #: running `ProtocolKeeperPeriod`, and a handover changes it. A deleted
    #: principal sets the column to NULL.
    protokollant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )
    #: Public participation: persons without an account join with the QR code
    #: and the meeting lead admits them. `guests_mode` tells if admitted guests vote
    #: (`vote`) or only follow the meeting (`watch`). It has an effect only while
    #: `public_join` is on.
    public_join: Mapped[bool] = mapped_column(Boolean, server_default="false")
    guests_mode: Mapped[str] = mapped_column(Text, server_default="watch")
    #: The short code of the join link `/j/<code>`. The first switch-on of
    #: `public_join` creates it, and a rotation replaces it. It is unique among the
    #: meetings that are not closed.
    join_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The first meeting of a Wiederholungssitzung (`kind = repeat`, spec 000940): the
    #: earlier meeting of the same Gremium that had no quorum. NULL for each other kind
    #: and for a repeat meeting from before the column.
    repeat_of_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("meeting.id", ondelete="SET NULL"), nullable=True
    )
    #: `lateExcuseDays` of the settings at the time the meeting was made (spec 000942):
    #: a later change of the setting does not move the window of this meeting. NULL for
    #: a meeting from before the column: a reader then takes the setting.
    late_excuse_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The present count and the number of members with a voting right, fixed at the
    #: close (spec 000946). The protocol reads them, so a new render of an old meeting gives
    #: the same count and the same quorum (spec 000357). NULL for a meeting that is not
    #: closed or that closed before the columns existed: a reader then counts now.
    present_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eligible_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        CheckConstraint("status IN ('planned','live','closed')", name="meeting_status"),
        CheckConstraint("guests_mode IN ('vote','watch')", name="guests_mode"),
        CheckConstraint(
            "kind IN ('ordinary','extraordinary','repeat','constituent')", name="meeting_kind"
        ),
        CheckConstraint("form IN ('presence','hybrid','video')", name="meeting_form"),
        Index("ix_meeting_gremium_id", "gremium_id"),
        Index(
            "uq_meeting_join_code_open",
            "join_code",
            unique=True,
            postgresql_where=text("join_code IS NOT NULL AND status <> 'closed'"),
        ),
    )


class MeetingAttendance(UUIDPkMixin, TimestampMixin, Base):
    """Attendance of one member at one meeting.

    `status` is `present`, `excused` or `absent`. `source` says who set the
    value. `self` is the member and `lead` is the meeting lead. A member reports
    only `present` or `excused`. Only the lead records `absent`. Each pair
    of meeting and principal has exactly one row. The unique constraint drives
    the upsert. `note` is the reason of an excuse. It is personal data.

    A self-reported row is `present` or `excused`. The migration `self status` adds this check NOT
    VALID, so the older (self, absent) rows stay as they are.
    """

    __tablename__ = "meeting_attendance"

    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meeting.id", ondelete="CASCADE"))
    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("principal.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, server_default="lead")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("meeting_id", "principal_id", name="uq_attendance_meeting_principal"),
        CheckConstraint("status IN ('present','excused','absent')", name="attendance_status"),
        CheckConstraint("source IN ('self','lead')", name="attendance_source"),
        CheckConstraint("source <> 'self' OR status IN ('present','excused')", name="self_status"),
        Index("ix_attendance_meeting", "meeting_id"),
    )


class MeetingAgendaItem(UUIDPkMixin, CreatedAtMixin, Base):
    """One agenda item of a meeting, in most cases an application.

    `position` orders the applications that the meeting handles. The agenda is
    the source of the agenda items in the protocol and of the live votes. Each
    pair of meeting and application has one row.
    """

    __tablename__ = "meeting_agenda_item"

    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meeting.id", ondelete="CASCADE"))
    #: NULL marks a free-text agenda item with no application. The `title` column
    #: then holds the text of the item.
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application.id", ondelete="CASCADE"), nullable=True
    )
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The to-do card that this item handles (an item of kind to-do). The item then
    #: has no application and carries the card title as its own `title`. A deleted
    #: card leaves a free-text item.
    todo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("todo_card.id", ondelete="SET NULL"), nullable=True
    )
    #: The version of a Haushaltsplan that this item decides (an item of kind plan).
    #: The item has no application, and its `title` names the budget, the fiscal year,
    #: the version and the step. A deleted version leaves a free-text item.
    plan_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("budget_plan_version.id", ondelete="SET NULL"), nullable=True
    )
    #: The PDF of the plan that the protocol of the meeting appends as its Anlage
    #: (spec 000876). The finalize of the protocol sets it.
    plan_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("markdown_document.id", ondelete="SET NULL"), nullable=True
    )
    #: Markdown body of this agenda item. It flows into the final protocol.
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer, server_default="0")
    #: A non-public item becomes a placeholder in the public protocol PDF. The
    #: numbering of the agenda items stays the same.
    non_public: Mapped[bool] = mapped_column(Boolean, server_default="false")
    #: The done mark. A person sets it by hand ("TOP abhaken"), or the move to the next
    #: item sets it for the item that the room leaves. NULL means "not done". The audit
    #: entry `agenda_item_done` records the person who set it.
    done_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: The time at which the live meeting first moved to this item. A move back keeps
    #: the first time. NULL means that the meeting never reached the item. The protocol
    #: PDF shows the time above the TOP.
    started_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: The estimated duration in whole minutes, 1 to 480 (spec 001140). NULL means no
    #: estimate: the time plan of the agenda counts the item as 0 minutes (spec 001141).
    estimated_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint("meeting_id", "application_id", name="uq_agenda_meeting_application"),
        CheckConstraint(
            "estimated_minutes BETWEEN 1 AND 480",
            name="estimated_minutes",
        ),
        Index("ix_agenda_meeting", "meeting_id"),
        Index(
            "uq_agenda_meeting_todo",
            "meeting_id",
            "todo_id",
            unique=True,
            postgresql_where=text("todo_id IS NOT NULL"),
        ),
        Index(
            "uq_agenda_meeting_plan_version",
            "meeting_id",
            "plan_version_id",
            unique=True,
            postgresql_where=text("plan_version_id IS NOT NULL"),
        ),
    )


class ProtocolKeeperPeriod(UUIDPkMixin, CreatedAtMixin, Base):
    """One period in which one principal keeps the minutes of a meeting.

    A period has three states:

    * planned: `from_at` is NULL. A handover with `mode=next_item` plans it, and
      the next forward move of the current agenda item starts it.
    * running: `from_at` is set and `to_at` is NULL. The start of the meeting opens
      the first period. A handover with `mode=now` ends the running period and opens
      the next one.
    * ended: `to_at` is set. The next period or the close of the meeting ends it.

    Each meeting has at most one running and at most one planned period (partial
    unique indexes). The agenda items mark where a period starts and ends. The
    protocol shows their number in the current agenda order, or the time when the
    item no longer exists (`SET NULL`). `principal_id` has no cascade: principal
    rows are never deleted, so the history stays. The audit entry
    `protokollant_handover` records the actor of a handover.
    """

    __tablename__ = "protocol_keeper_period"

    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meeting.id", ondelete="CASCADE"))
    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("principal.id"))
    from_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    to_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: An explicit name: the generated one is longer than the 63 characters of Postgres.
    from_agenda_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "meeting_agenda_item.id",
            ondelete="SET NULL",
            name="fk_protocol_keeper_period_from_item",
        ),
        nullable=True,
    )
    #: An explicit name: the generated one is longer than the 63 characters of Postgres.
    to_agenda_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "meeting_agenda_item.id",
            ondelete="SET NULL",
            name="fk_protocol_keeper_period_to_item",
        ),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "to_at IS NULL OR (from_at IS NOT NULL AND to_at >= from_at)", name="period_range"
        ),
        Index("ix_protocol_keeper_period_meeting", "meeting_id"),
        Index(
            "uq_protocol_keeper_period_running",
            "meeting_id",
            unique=True,
            postgresql_where=text("from_at IS NOT NULL AND to_at IS NULL"),
        ),
        Index(
            "uq_protocol_keeper_period_planned",
            "meeting_id",
            unique=True,
            postgresql_where=text("from_at IS NULL"),
        ),
    )


class MeetingGuest(UUIDPkMixin, CreatedAtMixin, Base):
    """A person without an account who takes part in a public meeting.

    A guest is not a principal: no OIDC identity, no role, no membership and no
    delegation. The guest proves the identity with a random token in an HttpOnly
    cookie. The table keeps only the SHA-256 hash of the token.

    `status` runs `pending` to `admitted` or `rejected`. An admitted guest becomes
    `removed` (the lead removes the guest, or public participation goes off) or
    `left` (the guest leaves). A withdrawn request is `left` too. `seq` is the
    per-meeting number of the pseudonym "Gast n". `display_name` is NULL after the
    pseudonymization: at once when the guest leaves or withdraws, and for all guests
    when the protocol is finalized. `admitted_at` marks a guest who took part. The
    close of the meeting deletes the rows without it.
    """

    __tablename__ = "meeting_guest"

    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meeting.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    #: SHA-256 of the device token, never the token itself. NULL after the close.
    token_hash: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    requested_at: Mapped[_datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: The meeting lead who decided last. Principal rows are never deleted, but a
    #: merge or an erasure must not fail on this reference.
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )
    admitted_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[_datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','admitted','rejected','removed','left')",
            name="status",
        ),
        Index("ix_meeting_guest_meeting_status", "meeting_id", "status"),
        Index(
            "uq_meeting_guest_token_hash",
            "token_hash",
            unique=True,
            postgresql_where=text("token_hash IS NOT NULL"),
        ),
    )


#: The open window of a meeting: the earliest open is `open_lead_minutes` before the
#: planned start. It is a default that the deadlines page changes.
DEFAULT_OPEN_LEAD_MINUTES = 60
#: One week. A larger lead time makes the window useless.
MAX_LEAD_MINUTES = 10080
#: The values that the form of a new Gremium starts with. They come from the
#: Organisationssatzung and the Geschäftsordnung, and the deadlines page changes them.
DEFAULT_GREMIUM_QUORUM_PERCENT = 40
DEFAULT_GREMIUM_REPEAT_QUORUM_PERCENT = 25
DEFAULT_GREMIUM_DELEGATION_LEAD_MINUTES = 120
DEFAULT_GREMIUM_DELEGATION_MAX_PER_DELEGATE = 2
#: The least number of days that an Umlaufverfahren runs (`circularMinDays`).
DEFAULT_CIRCULAR_MIN_DAYS = 3
#: The periods of the Geschäftsordnung (spec 000917).
DEFAULT_INVITE_DAYS_ORDINARY = 7
DEFAULT_INVITE_DAYS_EXTRAORDINARY = 3
DEFAULT_LATE_EXCUSE_DAYS = 7
DEFAULT_ABSENCE_LIMIT = 3
MAX_PERIOD_DAYS = 365
MAX_ABSENCE_LIMIT = 50
#: The rules of the statute (spec 003285). The start values keep the behaviour before
#: the settings: the members majority for a plan and an Umlaufverfahren, guests of a
#: Gremium with a quorum only watch, and the attendance counts the ordinary meetings.
DEFAULT_PLAN_VOTE_RULE: Final = "members_majority"
DEFAULT_CIRCULAR_VOTE_RULE: Final = "members_majority"
DEFAULT_GUESTS_WATCH_WITH_QUORUM = True
DEFAULT_ATTENDANCE_KINDS: tuple[str, ...] = ("ordinary",)


class MeetingSettings(Base):
    """Platform settings of meetings (single row id=1).

    `open_lead_minutes` is the earliest open of a meeting, in minutes before its
    planned start.

    The `default_*` columns are the values that the form of a new Gremium starts
    with. A change never touches a Gremium that exists.
    """

    __tablename__ = "meeting_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    open_lead_minutes: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_OPEN_LEAD_MINUTES), default=DEFAULT_OPEN_LEAD_MINUTES
    )
    default_quorum_percent: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        server_default=str(DEFAULT_GREMIUM_QUORUM_PERCENT),
        default=DEFAULT_GREMIUM_QUORUM_PERCENT,
    )
    default_repeat_quorum_percent: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        server_default=str(DEFAULT_GREMIUM_REPEAT_QUORUM_PERCENT),
        default=DEFAULT_GREMIUM_REPEAT_QUORUM_PERCENT,
    )
    default_guests_may_vote: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False
    )
    default_allow_vote_delegation: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False
    )
    #: The least number of days of the cast window of an Umlaufverfahren.
    circular_min_days: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_CIRCULAR_MIN_DAYS), default=DEFAULT_CIRCULAR_MIN_DAYS
    )
    #: The invitation period of an ordinary meeting, in days.
    invite_days_ordinary: Mapped[int] = mapped_column(
        Integer,
        server_default=str(DEFAULT_INVITE_DAYS_ORDINARY),
        default=DEFAULT_INVITE_DAYS_ORDINARY,
    )
    #: The invitation period of every other meeting kind, in days.
    invite_days_extraordinary: Mapped[int] = mapped_column(
        Integer,
        server_default=str(DEFAULT_INVITE_DAYS_EXTRAORDINARY),
        default=DEFAULT_INVITE_DAYS_EXTRAORDINARY,
    )
    #: The days after the close in which a member can still give an excuse.
    late_excuse_days: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_LATE_EXCUSE_DAYS), default=DEFAULT_LATE_EXCUSE_DAYS
    )
    #: The number of unexcused absences in one term that ends a Mandat.
    absence_limit: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_ABSENCE_LIMIT), default=DEFAULT_ABSENCE_LIMIT
    )
    #: The month (1 to 12) on whose first day a term starts.
    term_start_month: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_TERM_START_MONTH), default=DEFAULT_TERM_START_MONTH
    )
    #: The rule of a vote on a Haushaltsplan or a Nachtrag (spec 000899).
    plan_vote_rule: Mapped[str] = mapped_column(
        Text, server_default=DEFAULT_PLAN_VOTE_RULE, default=DEFAULT_PLAN_VOTE_RULE
    )
    #: The rule of an Umlaufverfahren (spec 000914).
    circular_vote_rule: Mapped[str] = mapped_column(
        Text, server_default=DEFAULT_CIRCULAR_VOTE_RULE, default=DEFAULT_CIRCULAR_VOTE_RULE
    )
    #: Guests of a meeting of a Gremium with a quorum only watch (spec 000905).
    guests_watch_with_quorum: Mapped[bool] = mapped_column(
        Boolean, server_default="true", default=DEFAULT_GUESTS_WATCH_WITH_QUORUM
    )
    #: The meeting kinds that the attendance counts and exports (spec 000920, 000923).
    attendance_kinds: Mapped[list[str]] = mapped_column(
        JSONB, server_default='["ordinary"]', default=lambda: list(DEFAULT_ATTENDANCE_KINDS)
    )
    default_delegation_lead_minutes: Mapped[int] = mapped_column(
        Integer,
        server_default=str(DEFAULT_GREMIUM_DELEGATION_LEAD_MINUTES),
        default=DEFAULT_GREMIUM_DELEGATION_LEAD_MINUTES,
    )
    default_delegation_max_per_delegate: Mapped[int] = mapped_column(
        Integer,
        server_default=str(DEFAULT_GREMIUM_DELEGATION_MAX_PER_DELEGATE),
        default=DEFAULT_GREMIUM_DELEGATION_MAX_PER_DELEGATE,
    )
    updated_at: Mapped[_datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_by: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint(f"open_lead_minutes BETWEEN 0 AND {MAX_LEAD_MINUTES}", name="open_lead"),
    )
