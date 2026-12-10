"""API schemas for the live-vote/meeting module."""

from __future__ import annotations

from datetime import date as _date
from datetime import datetime as _datetime
from datetime import time as _time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from app.modules.applications.decision import DecisionIn
from app.modules.meetings.schemas import AttendanceStatus, KeeperPeriodOut, SelfAttendanceStatus
from app.modules.voting.schemas import (
    ElectionResultOut,
    MyBallot,
    PollIn,
    PollResultOut,
    VoteKind,
)
from app.shared.config_schemas import (
    ELECTION_MAX_CANDIDATES,
    ElectionConfig,
    MajorityRule,
    PollConfig,
    Quorum,
)
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

MeetingStatus = Literal["planned", "live", "closed"]
#: Admitted guests of a public meeting vote (`vote`) or only follow it (`watch`).
GuestsMode = Literal["vote", "watch"]
#: The title of a meeting. Create and patch use the same rule: the server strips the
#: outer blanks, and the rest must hold at least one character.
MEETING_TITLE_MAX = 200
MeetingTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MEETING_TITLE_MAX)
]


#: The kind of a meeting. ``repeat`` is the Wiederholungssitzung with its own quorum.
MeetingKind = Literal["ordinary", "extraordinary", "repeat", "constituent"]
MeetingForm = Literal["presence", "hybrid", "video"]
MEETING_LOCATION_MAX = 200
MeetingLocation = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=MEETING_LOCATION_MAX)
]


class MeetingCreate(FrozenCamelModel, frozen=True):
    """``POST /api/meetings`` — create a meeting (status ``planned``)."""

    gremium_id: UUID = Field(alias="gremiumId")
    title: MeetingTitle
    date: _date
    start_time: _time = Field(alias="startTime")
    #: Without an end time the iCal feed assumes a duration of one hour.
    end_time: _time | None = Field(default=None, alias="endTime")
    #: The protokollant must be a member of the Gremium.
    protokollant_id: UUID | None = Field(default=None, alias="protokollantId")
    kind: MeetingKind = "ordinary"
    #: The first meeting of a Wiederholungssitzung: an earlier meeting of the same
    #: Gremium. A meeting of the kind ``repeat`` needs it (422); each other kind
    #: stores none.
    repeat_of_id: UUID | None = Field(default=None, alias="repeatOfId")
    #: The place as free text. An empty text means no place.
    location: MeetingLocation | None = None
    form: MeetingForm = "presence"
    #: Public participation with the QR code, and what the admitted guests do. Without
    #: a mode the guests vote where the Gremium allows it, and only watch elsewhere.
    public_join: bool = Field(default=False, alias="publicJoin")
    guests_mode: GuestsMode | None = Field(default=None, alias="guestsMode")

    @model_validator(mode="after")
    def _end_after_start(self) -> MeetingCreate:
        if self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("endTime must be after startTime")
        return self


class MeetingPatch(FrozenCamelModel, frozen=True):
    """``PATCH /api/meetings/{id}`` — control or plan a meeting.

    At least one field must be set. Any change publishes ``meeting_state``.
    """

    active_application_id: UUID | None = Field(default=None, alias="activeApplicationId")
    #: The agenda item the room handles now. ``null`` clears it. Needs
    #: ``canManageVotes``: the protokollant or the session lead.
    current_agenda_item_id: UUID | None = Field(default=None, alias="currentAgendaItemId")
    #: The item that the room leaves on a move to the next item ("Nächster TOP"). The
    #: server sets its done mark in the same transaction. It needs
    #: ``currentAgendaItemId`` in the same patch and the gate of the done mark.
    complete_agenda_item_id: UUID | None = Field(default=None, alias="completeAgendaItemId")
    status: MeetingStatus | None = None
    #: A new title. Needs ``canManage``, like the date and the time. A closed meeting
    #: takes it until its protocol is final (409 ``protocol_final``, spec 000982).
    title: MeetingTitle | None = None
    date: _date | None = None
    start_time: _time | None = Field(default=None, alias="startTime")
    end_time: _time | None = Field(default=None, alias="endTime")
    protokollant_id: UUID | None = Field(default=None, alias="protokollantId")
    #: The kind changes only while the meeting is ``planned`` (409). The place and the
    #: form change like the title. ``location: null`` clears the place.
    kind: MeetingKind | None = None
    #: The first meeting of a Wiederholungssitzung. A patch that makes the meeting a
    #: ``repeat`` meeting must name it, or the meeting must have one (422).
    repeat_of_id: UUID | None = Field(default=None, alias="repeatOfId")
    location: MeetingLocation | None = None
    form: MeetingForm | None = None
    #: Public participation and the guest mode. Both need ``canManage``. Switching
    #: ``publicJoin`` off voids the open requests and removes the admitted guests.
    public_join: bool | None = Field(default=None, alias="publicJoin")
    guests_mode: GuestsMode | None = Field(default=None, alias="guestsMode")

    @model_validator(mode="after")
    def _at_least_one(self) -> MeetingPatch:
        for name in ("title", "kind", "form"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} must not be null")
        if (
            self.complete_agenda_item_id is not None
            and "current_agenda_item_id" not in self.model_fields_set
        ):
            raise ValueError("completeAgendaItemId needs currentAgendaItemId")
        managed = {
            "title",
            "date",
            "start_time",
            "end_time",
            "protokollant_id",
            "current_agenda_item_id",
            "kind",
            "repeat_of_id",
            "location",
            "form",
        } & self.model_fields_set
        public = self.public_join is not None or self.guests_mode is not None
        if (
            self.status is None
            and self.active_application_id is None
            and not managed
            and not public
        ):
            raise ValueError(
                "at least one of 'status', 'activeApplicationId', 'currentAgendaItemId', "
                "'title', 'date', 'startTime', 'endTime', 'protokollantId', 'kind', 'repeatOfId', "
                "'location', "
                "'form', 'publicJoin' or 'guestsMode' required"
            )
        return self


class MeetingVoteOut(FrozenCamelModel, frozen=True):
    """A vote bound to the meeting (for meeting control)."""

    id: UUID
    #: ``None`` marks a generic question on a free-text agenda item, with no
    #: application behind it.
    application_id: UUID | None = Field(default=None, alias="applicationId")
    #: The frontend groups the votes by this agenda item.
    agenda_item_id: UUID | None = Field(default=None, alias="agendaItemId")
    question: str | None = None
    options: list[str] = Field(default_factory=list)
    #: ``cancelled``: somebody moved the application out of the vote state by hand,
    #: which aborts the vote.
    status: Literal["draft", "open", "closed", "cancelled"]
    result: str | None = None
    #: Current tally, option to count, plus the leading option. Both survive a
    #: reload.
    counts: dict[str, int] | None = None
    leading: str | None = None
    #: Participation progress: voted against present. ``revealed`` tells whether
    #: ``counts`` and ``leading`` are visible. They are visible only after the close.
    voted: int = 0
    present: int = 0
    revealed: bool = True
    #: Reason for the rejection after the close: ``quorum`` for a missed quorum,
    #: ``majority`` for a missed majority. The value stays ``None`` while the vote is
    #: open and on ``passed`` or ``tie``.
    failed_reason: Literal["quorum", "majority"] | None = Field(default=None, alias="failedReason")
    #: The rules of the vote, for the vote card.
    majority_rule: MajorityRule = Field(default="simple", alias="majorityRule")
    secret: bool = False
    quorum: Quorum | None = None
    #: The real open time (``opens_at``) and the real end time (close or cancel).
    opened_at: _datetime | None = Field(default=None, alias="openedAt")
    closed_at: _datetime | None = Field(default=None, alias="closedAt")
    #: The own ballot of the caller. It gives only ``cast``. None when the
    #: payload has no caller (a broadcast).
    my_ballot: MyBallot | None = Field(default=None, alias="myBallot")
    #: True when the caller cast the ballot of a delegator in this vote.
    represented_cast: bool = Field(default=False, alias="representedCast")
    #: The admitted guests vote too (no quorum, majority of the cast ballots).
    guests_vote: bool = Field(default=False, alias="guestsVote")
    #: The present members and the admitted guests, live while the vote runs and
    #: fixed at the close. For a vote with guests ``present`` is their sum.
    present_members: int | None = Field(default=None, alias="presentMembers")
    present_guests: int | None = Field(default=None, alias="presentGuests")
    #: The decision proposal of an application vote, or None.
    proposal: DecisionIn | None = None
    #: An election with its candidates and seats, its stored result once closed,
    #: and for a runoff the parent election and the round.
    kind: VoteKind = "motion"
    election: ElectionConfig | None = None
    election_result: ElectionResultOut | None = Field(default=None, alias="electionResult")
    parent_vote_id: UUID | None = Field(default=None, alias="parentVoteId")
    round: int = 1
    #: A repeat ("erneut abstimmen") names the closed vote of the same agenda item that
    #: it repeats, and its number in that chain (1 for a first vote). The repeated
    #: vote keeps its result.
    repeat_of_id: UUID | None = Field(default=None, alias="repeatOfId")
    attempt: int = 1
    #: A poll with its mode and options, and its counts once closed or revealed.
    poll: PollConfig | None = None
    poll_result: PollResultOut | None = Field(default=None, alias="pollResult")


class CurrentAgendaItemOut(FrozenCamelModel, frozen=True):
    """The agenda item the room handles now, for the start page and the timeline."""

    #: The 1-based number of the item in the agenda order ("TOP 3").
    position: int
    #: The title of a free-text item, or the title of the application.
    title: str | None = None


HandoverMode = Literal["now", "next_item"]


class ProtokollantHandoverBody(FrozenCamelModel, frozen=True):
    """``POST /meetings/{id}/minute-taker-handover`` — hand the minutes over.

    ``now`` hands over at once. ``next_item`` plans the handover for the next
    forward move of the current agenda item.
    """

    principal_id: UUID = Field(alias="principalId")
    mode: HandoverMode = "now"


class MeetingOut(FrozenCamelModel, frozen=True):
    """Meeting state (``GET /api/meetings/{id}``)."""

    id: UUID
    gremium_id: UUID = Field(alias="gremiumId")
    gremium_name: str | None = Field(default=None, alias="gremiumName")
    title: str
    date: _date | None = None
    start_time: _time | None = Field(default=None, alias="startTime")
    end_time: _time | None = Field(default=None, alias="endTime")
    #: The real start. The start sets it once. ``None`` for a meeting that has not
    #: started, or that started before the field existed: a reader then uses the
    #: planned start.
    started_at: _datetime | None = Field(default=None, alias="startedAt")
    #: The close sets this field. It fills the end line of the protocol title page.
    closed_at: _datetime | None = Field(default=None, alias="closedAt")
    status: MeetingStatus
    kind: MeetingKind = "ordinary"
    location: str | None = None
    form: MeetingForm = "presence"
    active_application_id: UUID | None = Field(default=None, alias="activeApplicationId")
    #: The agenda item the room handles now. Followers and the beamer follow it.
    current_agenda_item_id: UUID | None = Field(default=None, alias="currentAgendaItemId")
    #: Number and title of the current agenda item, and the size of the agenda. The
    #: reader of the meeting also reads its agenda, so both carry no new data.
    current_agenda_item: CurrentAgendaItemOut | None = Field(
        default=None, alias="currentAgendaItem"
    )
    agenda_item_count: int = Field(default=0, alias="agendaItemCount")
    protocol_id: UUID | None = Field(default=None, alias="protocolId")
    created_at: _datetime = Field(alias="createdAt")
    protokollant_id: UUID | None = Field(default=None, alias="protokollantId")
    protokollant_name: str | None = Field(default=None, alias="protokollantName")
    #: The server resolves this flag, because the frontend knows only ``sub`` and not
    #: the internal principal id.
    is_protokollant: bool = Field(default=False, alias="isProtokollant")
    #: Master flag for the frontend: the principal may lead the meeting, which covers
    #: the protocol, the agenda items and the status. It holds for the protokollant
    #: and for a meeting manager. The granular flags follow below.
    can_control: bool = Field(default=False, alias="canControl")
    can_manage: bool = Field(default=False, alias="canManage")
    #: The principal may change the settings and the agenda items of the meeting:
    #: ``canManage`` or the global ``meeting.edit_all`` (spec 003318). The agenda items
    #: are open to ``canWrite`` too.
    can_edit: bool = Field(default=False, alias="canEdit")
    can_write: bool = Field(default=False, alias="canWrite")
    can_manage_votes: bool = Field(default=False, alias="canManageVotes")
    can_vote: bool = Field(default=False, alias="canVote")
    #: The principal may finalize and send the protocol: the write access plus the
    #: gremium permission ``protocol.finalize``.
    can_finalize: bool = Field(default=False, alias="canFinalize")
    #: The principal may delete the meeting: ``canManage``, and for a meeting with a
    #: final protocol also the global ``meeting.delete_finalized``. An open vote still
    #: blocks the delete (409), because it can open after this read.
    can_delete: bool = Field(default=False, alias="canDelete")
    #: The protocol of the meeting is final, which locks every setting of a closed
    #: meeting (spec 000982). The row menu of the list needs it (spec 003417).
    protocol_final: bool = Field(default=False, alias="protocolFinal")
    votes: list[MeetingVoteOut] = Field(default_factory=list)
    #: The periods of the protocol keepers in time order (running and ended),
    #: and the planned handover of the next agenda item.
    keeper_periods: list[KeeperPeriodOut] = Field(default_factory=list, alias="keeperPeriods")
    planned_handover: KeeperPeriodOut | None = Field(default=None, alias="plannedHandover")
    #: Public participation with the QR code. ``joinCode`` goes only to a caller
    #: with ``canManage``, ``pendingGuests`` too (0 for everybody else).
    public_join: bool = Field(default=False, alias="publicJoin")
    guests_mode: GuestsMode = Field(default="vote", alias="guestsMode")
    join_code: str | None = Field(default=None, alias="joinCode")
    admitted_guests: int = Field(default=0, alias="admittedGuests")
    pending_guests: int = Field(default=0, alias="pendingGuests")
    #: The first meeting of a Wiederholungssitzung (spec 000940), else ``None``.
    repeat_of_id: UUID | None = Field(default=None, alias="repeatOfId")
    #: The one present count of the meeting (spec 000946). ``presentCount`` and
    #: ``eligibleCount`` hold the values fixed at the close, ``None`` while the meeting
    #: is not closed. A client then counts the present rows with ``canVote`` and adds
    #: ``presentSeats``, the pool substitutes on a seat who are no present member.
    present_count: int | None = Field(default=None, alias="presentCount")
    eligible_count: int | None = Field(default=None, alias="eligibleCount")
    present_seats: int = Field(default=0, alias="presentSeats")
    #: The Gremium lets admitted guests vote: its switch is on and it has no quorum, or
    #: the setting ``guestsWatchWithQuorum`` is off. When this is false the guests only
    #: watch, and the mode control is locked.
    guests_vote_allowed: bool = Field(default=False, alias="guestsVoteAllowed")
    #: The open window of a planned meeting with a date (UTC). ``opensAt`` is the
    #: earliest open. It is ``None`` for a meeting without a date and for a live or
    #: closed meeting.
    opens_at: _datetime | None = Field(default=None, alias="opensAt")


TimelineDirection = Literal["past", "upcoming"]


class MeetingPage(FrozenCamelModel, frozen=True):
    """Cursor page of the meeting timeline.

    The page is keyset-paginated around *now*. ``upcoming`` runs forward (earliest
    first). ``past`` runs backward (latest first). ``nextCursor`` is ``None`` when
    no further meeting follows in that direction.
    """

    items: list[MeetingOut]
    next_cursor: str | None = Field(default=None, alias="nextCursor")


class MeetingGremiumOut(FrozenCamelModel, frozen=True):
    """Gremium (id and name) for the meeting-overview filter.

    The source is visibility, not membership. A Gremium appears exactly when the
    principal can read at least one meeting there. A pool substitute or a
    delegation recipient without a membership can therefore filter their Gremium. A
    member of a Gremium without meetings does not get the entry. ``logo_url`` is the
    square logo of the Gremium for the shared picker (spec github.com/STUPA-MAKERS/ui-kit:001074),
    else null.
    """

    id: UUID
    name: str
    logo_url: str | None = Field(default=None, serialization_alias="logoUrl")


#: Upper limit for the reason of an excuse. The reason is personal data, so keep it short.
ATTENDANCE_NOTE_MAX = 500


class _AttendanceNoteBody(FrozenCamelModel, frozen=True):
    """Shared ``note`` field of the attendance bodies.

    ``note`` is the reason of an excuse. It is allowed only with ``excused``, else
    422. An omitted ``note`` keeps the stored reason while the status stays
    ``excused``. An explicit ``null`` or an empty text removes it. Any status other
    than ``excused`` removes the stored reason.
    """

    note: str | None = Field(default=None, max_length=ATTENDANCE_NOTE_MAX)

    @property
    def note_given(self) -> bool:
        """Return True when the body sets ``note``, also when it sets ``null``."""
        return "note" in self.model_fields_set

    def clean_note(self) -> str | None:
        """Return the stripped note, or ``None`` for an empty text."""
        text = (self.note or "").strip()
        return text or None


def _note_only_when_excused(status: str, note: str | None) -> None:
    if status != "excused" and (note or "").strip():
        raise ValueError("note is allowed only with status 'excused'")


class AttendanceSetBody(_AttendanceNoteBody, frozen=True):
    """``PUT …/attendance/{principalId}`` — the meeting lead sets the attendance."""

    status: AttendanceStatus

    @model_validator(mode="after")
    def _note_with_excused(self) -> AttendanceSetBody:
        _note_only_when_excused(self.status, self.note)
        return self


class AttendanceSelfBody(_AttendanceNoteBody, frozen=True):
    """``PUT …/attendance/me`` — a member reports the own attendance.

    Only ``present`` and ``excused`` are allowed. ``absent`` gives 422.
    """

    status: SelfAttendanceStatus

    @model_validator(mode="after")
    def _note_with_excused(self) -> AttendanceSelfBody:
        _note_only_when_excused(self.status, self.note)
        return self


class LateExcuseBody(FrozenStrictCamelModel, frozen=True):
    """``POST …/attendance/me/late-excuse`` — the reason of an excuse after the meeting."""

    note: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=ATTENDANCE_NOTE_MAX)
    ]


def _same_name(name: str) -> str:
    """Return a candidate name for the duplicate check: single spaces, lower case.

    ``lower()`` and not ``casefold()``: the dialog compares with
    ``toLowerCase()``, and both must agree ("Straße" is not "STRASSE").
    """
    return " ".join(name.split()).lower()


class ElectionCandidateIn(FrozenStrictCamelModel, frozen=True):
    """One candidate of a new election: an account or a name only.

    An unknown key gives 422: the client sets neither the id nor the erasure marker
    (``erased``) of a candidate.
    """

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    principal_id: UUID | None = Field(default=None, alias="principalId")


class MeetingVoteBody(FrozenCamelModel, frozen=True):
    """The question, the rules and the options of a meeting vote.

    ``POST /meetings/{id}/votes`` creates a vote from it (``MeetingVoteOpenBody``),
    and ``PUT /meetings/{id}/votes/{voteId}`` replaces them in a prepared draft.
    ``question`` goes into the protocol snippet.

    The body has no ``tieBreak``: a meeting vote has no casting vote, and the route
    always stores ``tieBreak=rejected``.
    """

    agenda_item_id: UUID = Field(alias="agendaItemId")
    question: str | None = None
    options: list[str] = Field(default_factory=lambda: ["yes", "no", "abstain"])
    majority_rule: MajorityRule = Field(default="simple", alias="majorityRule")
    #: Every vote is always secret (motion, election, poll): ``None`` or true; false
    #: gives 422 ``open_vote_unavailable``.
    secret: bool | None = None
    #: Personnel elections. ``kind = election`` takes ``seats`` and
    #: ``candidates`` and ignores ``options``. Of ``majorityRule`` it takes only
    #: ``members_majority`` (one seat); every other rule means the relative majority.
    #: ``question`` is the name of the ballot ("Wahlgang") and is required. The server gives each
    #: candidate its id (``c1``, ``c2``, ...) in the given order.
    kind: VoteKind = "motion"
    seats: int = Field(default=1, ge=1, le=ELECTION_MAX_CANDIDATES)
    candidates: list[ElectionCandidateIn] = Field(
        default_factory=list, max_length=ELECTION_MAX_CANDIDATES
    )
    #: The body has no quorum. The quorum in percent comes from the settings of the
    #: Gremium, and the server derives the denominator from the current roster through
    #: ``vote_eligible_count``, so nobody can set either against the Satzung
    #: (spec 000935).
    #: The admitted guests vote too. ``None`` picks the default: on in a meeting
    #: where guests vote, on a public agenda item; else off. Such a vote has no quorum.
    guests_vote: bool | None = Field(default=None, alias="guestsVote")
    #: The decision proposal (approved amount, conditions). Only an application
    #: agenda item takes it (422 `decision_not_allowed` otherwise).
    proposal: DecisionIn | None = None
    #: A poll (``kind = poll``): the mode and the options as the lead types them. The
    #: server gives the option ids. ``question`` is required, ``options`` and
    #: ``majorityRule`` do not apply, and a poll has no quorum.
    poll: PollIn | None = None

    @model_validator(mode="before")
    @classmethod
    def _no_quorum(cls, data: object) -> object:
        """Refuse a quorum in percent on one vote (spec 000935)."""
        if isinstance(data, dict) and ({"quorumPercent", "quorum_percent"} & data.keys()):
            raise ValueError("a vote takes its quorum from the Gremium")
        return data

    @model_validator(mode="after")
    def _min_options(self) -> MeetingVoteBody:
        """Check the options, the poll and the election candidates.

        A candidate name without an account must not repeat any other candidate name, else the
        ballot shows two rows nobody can tell apart. Two accounts may share a display name, because
        they are different people.
        """
        if len(self.options) < 2:
            raise ValueError("at least two options are required")
        if (self.kind == "poll") != (self.poll is not None):
            raise ValueError("a poll (kind poll) takes its options in poll, and only a poll")
        if self.kind == "poll" and not (self.question or "").strip():
            raise ValueError("a poll needs its question")
        if self.kind == "circular":
            raise ValueError("an Umlaufverfahren has no meeting")
        if self.kind == "election":
            if not (self.question or "").strip():
                raise ValueError("an election needs the name of the ballot (question)")
            if self.majority_rule == "members_majority" and self.seats != 1:
                raise ValueError("the majority of the members elects one seat only")
            if len(self.candidates) < self.seats:
                raise ValueError("an election needs at least as many candidates as seats")
            people = [c.principal_id for c in self.candidates if c.principal_id is not None]
            if len(set(people)) != len(people):
                raise ValueError("a person can stand only once")
            names = [_same_name(c.name) for c in self.candidates]
            for c in self.candidates:
                if c.principal_id is None and names.count(_same_name(c.name)) > 1:
                    raise ValueError("a candidate name without an account can stand only once")
        return self

    def election_candidates(self) -> list[dict[str, object]]:
        """Return the candidates with their server-side ids (``c1``, ``c2``, ...)."""
        return [
            {"id": f"c{n}", "name": c.name, "principalId": c.principal_id}
            for n, c in enumerate(self.candidates, start=1)
        ]


class MeetingVoteOpenBody(MeetingVoteBody, frozen=True):
    """``POST /meetings/{id}/votes`` — open a live vote on an agenda item.

    The route binds a new vote to the agenda item (``agendaItemId``) and opens it at
    once. ``draft`` only prepares the vote: it stays a ``draft``, also in a planned
    meeting, until the open route of the meeting opens it. An application agenda
    item allows exactly one vote, because that vote fires the pass or fail branch
    of the application on close. A free-text agenda item allows several generic
    questions.
    """

    #: Prepare the question only: the vote stays a draft and does not open.
    draft: bool = False
    #: Repeat this closed vote of the same agenda item ("erneut abstimmen"). The new
    #: vote counts on (``attempt``), and the closed vote keeps its result.
    repeat_of: UUID | None = Field(default=None, alias="repeatOf")


#: The longest Markdown text of one agenda item that a live draft frame carries
#: (`body_draft`). It is the cap of the protocol Markdown (`ProtocolPatch.markdown`),
#: because the item texts go into that protocol. The REST route sets no cap of its own.
AGENDA_BODY_MAX = 512_000


#: The bounds of the estimated duration of an agenda item in minutes (spec 001140).
AGENDA_MINUTES_MIN = 1
AGENDA_MINUTES_MAX = 480


class AgendaAddBody(FrozenCamelModel, frozen=True):
    """``POST /meetings/{id}/agenda`` — add an agenda item: application, free text, to-do or plan.

    Supply exactly one of ``applicationId``, ``title``, ``todoId`` and
    ``planVersionId``. ``description`` goes only with ``title``: the text of the new
    free-text item starts with it as a Markdown block quote (spec 000861).
    """

    application_id: UUID | None = Field(default=None, alias="applicationId")
    title: str | None = Field(default=None, min_length=1)
    todo_id: UUID | None = Field(default=None, alias="todoId")
    plan_version_id: UUID | None = Field(default=None, alias="planVersionId")
    non_public: bool = Field(default=False, alias="nonPublic")
    description: str | None = Field(default=None, max_length=AGENDA_BODY_MAX // 2)
    #: The estimated duration of the new item in minutes (spec 001140).
    estimated_minutes: int | None = Field(
        default=None, ge=AGENDA_MINUTES_MIN, le=AGENDA_MINUTES_MAX, alias="estimatedMinutes"
    )

    @model_validator(mode="after")
    def _one_of(self) -> AgendaAddBody:
        given = [
            v
            for v in (self.application_id, self.title, self.todo_id, self.plan_version_id)
            if v is not None
        ]
        if len(given) != 1:
            raise ValueError(
                "exactly one of applicationId, title, todoId or planVersionId is required"
            )
        if self.description is not None and self.title is None:
            raise ValueError("description is only allowed with title")
        return self


class AgendaBodyBody(FrozenCamelModel, frozen=True):
    """``PATCH …/agenda/{itemId}`` — set the markdown body or the title of an item.

    ``title`` renames the item. An application item shows the title of its
    application until a rename. ``body`` sets the markdown text. Both fields are
    optional.
    """

    body: str | None = None
    title: str | None = Field(default=None, min_length=1)
    non_public: bool | None = Field(default=None, alias="nonPublic")


class AgendaDurationBody(FrozenCamelModel, frozen=True):
    """``PUT …/agenda/{itemId}/duration`` — set or clear the estimate of an item.

    ``minutes`` is a whole number from 1 to 480 (spec 001140). ``null`` clears it.
    """

    minutes: int | None = Field(ge=AGENDA_MINUTES_MIN, le=AGENDA_MINUTES_MAX)


class AgendaDoneBody(FrozenCamelModel, frozen=True):
    """``PUT …/agenda/{itemId}/done`` — set or remove the done mark of an item."""

    done: bool


class AgendaReorderBody(FrozenCamelModel, frozen=True):
    """``PUT …/agenda/order`` — order the agenda items as supplied."""

    item_ids: list[UUID] = Field(alias="itemIds")


GuestStatus = Literal["pending", "admitted", "rejected", "removed", "left"]
#: A guest name: trimmed, 2 to 80 characters. No check for duplicates.
GUEST_NAME_MIN = 2
GUEST_NAME_MAX = 80


def clean_guest_name(value: str) -> str:
    """Clean a guest name and check its length (2 to 80 characters).

    The function removes the control, format (zero-width, bidi override) and
    surrogate characters, so a name cannot hide or reorder text in the lead list. It
    then folds the white space.
    """
    import unicodedata

    visible = "".join(
        ch for ch in value if unicodedata.category(ch) not in ("Cc", "Cf", "Cs", "Co", "Cn")
    )
    name = " ".join(visible.split())
    if not GUEST_NAME_MIN <= len(name) <= GUEST_NAME_MAX:
        raise ValueError(f"displayName must have {GUEST_NAME_MIN} to {GUEST_NAME_MAX} characters")
    return name


class GuestNameBody(FrozenStrictCamelModel, frozen=True):
    """``…/rename`` and ``PATCH /public/meetings/{code}/me`` — set the guest name."""

    display_name: str = Field(alias="displayName", max_length=400)

    @model_validator(mode="after")
    def _clean(self) -> GuestNameBody:
        # A frozen model has no field setter, so the validator writes past it.
        object.__setattr__(self, "display_name", clean_guest_name(self.display_name))
        return self


class MeetingGuestOut(FrozenCamelModel, frozen=True):
    """A guest of a public meeting, as the meeting lead sees it.

    ``displayName`` is ``None`` after the pseudonymization; the client then shows
    "Gast {number}".
    """

    id: UUID
    number: int
    display_name: str | None = Field(default=None, alias="displayName")
    #: ``expired`` appears only in a ``guest_updated`` event: the row is gone (a voided
    #: request).
    status: Literal["pending", "admitted", "rejected", "removed", "left", "expired"]
    requested_at: _datetime = Field(alias="requestedAt")
    decided_at: _datetime | None = Field(default=None, alias="decidedAt")
    decided_by_name: str | None = Field(default=None, alias="decidedByName")
    admitted_at: _datetime | None = Field(default=None, alias="admittedAt")


class QrMatrixOut(FrozenCamelModel, frozen=True):
    """A QR code as a module matrix without the quiet zone (rows of ``0``/``1``)."""

    size: int
    rows: list[str]


class JoinLinkOut(FrozenCamelModel, frozen=True):
    """The join link of a public meeting: code, absolute URL and its QR code."""

    join_code: str = Field(alias="joinCode")
    join_url: str = Field(alias="joinUrl")
    qr: QrMatrixOut


class JoinTargetOut(FrozenCamelModel, frozen=True):
    """``GET /meetings/join/{code}`` — the meeting of a join code, for a member."""

    meeting_id: UUID = Field(alias="meetingId")


class MeetingDefaultsOut(FrozenCamelModel, frozen=True):
    """``GET /committees/{id}/meeting-defaults`` — what a new meeting of the gremium allows."""

    #: Admitted guests may vote: the switch of the Gremium is on and it has no quorum, or
    #: the setting ``guestsWatchWithQuorum`` is off.
    guests_vote_allowed: bool = Field(alias="guestsVoteAllowed")
    quorum_percent: int | None = Field(default=None, alias="quorumPercent")
    #: The invitation periods in days (spec 000917): the first for
    #: an ``ordinary`` meeting, the second for every other kind.
    invite_days_ordinary: int = Field(alias="inviteDaysOrdinary")
    invite_days_extraordinary: int = Field(alias="inviteDaysExtraordinary")
