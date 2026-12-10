"""API schemas for the voting module."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Discriminator, Field, Tag, field_validator, model_validator

from app.modules.applications.decision import DecisionIn
from app.shared.config_schemas import (
    POLL_LABEL_MAX,
    POLL_MAX_OPTIONS,
    POLL_MIN_OPTIONS,
    DateAnswer,
    ElectionConfig,
    MajorityRule,
    PollConfig,
    PollMode,
    Quorum,
    VoteConfig,
)
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

#: The result of a closed vote. A motion gives ``passed``/``rejected``/``tie``. An
#: election gives ``elected``, ``runoff`` (a runoff decides the open seats),
#: ``tie`` (the lot decides), ``rejected`` (quorum missed, or nobody elected) or
#: ``no_majority`` (nobody reached the majority of the members).
VoteResultValue = Literal["passed", "rejected", "tie", "elected", "runoff", "no_majority"]
#: ``circular`` is an Umlaufverfahren: a motion of a Gremium without a meeting.
VoteKind = Literal["motion", "election", "poll", "circular"]
#: The reason of a cancel that the row keeps. An objection ends a circular vote.
CancelReason = Literal["objection"]


class ElectionRunoffOut(FrozenCamelModel, frozen=True):
    """A runoff that a tie at the seat boundary needs.

    ``voteId`` is the runoff vote once ``POST /votes/{id}/runoff`` created it.
    """

    candidate_ids: Sequence[str] = Field(alias="candidateIds")
    seats: int
    vote_id: UUID | None = Field(default=None, alias="voteId")


class ElectionLotOut(FrozenCamelModel, frozen=True):
    """The lot of a tie. ``drawn`` is None while the lot is pending.

    ``at`` is the moment of the draw and ``by`` the ``sub`` of the meeting lead who
    triggered it; ``byName`` is the name at that moment. A tie for several open seats
    (a runoff round) draws several candidates.
    """

    among: Sequence[str]
    seats: int = 1
    drawn: Sequence[str] | None = None
    at: datetime | None = None
    by: str | None = None
    by_name: str | None = Field(default=None, alias="byName")


def _without_sub(lot: ElectionLotOut | None) -> ElectionLotOut | None:
    """Return the lot without the ``sub`` of the lead who drew it."""
    return lot if lot is None or lot.by is None else lot.model_copy(update={"by": None})


class ElectionResultOut(FrozenCamelModel, frozen=True):
    """The stored result of a closed election (``vote.election_result``)."""

    counts: Mapping[str, int]
    abstentions: int = 0
    ballots: int = 0
    #: Only the single-candidate ballot (Ja/Nein/Enthaltung).
    yes: int | None = None
    no: int | None = None
    elected: Sequence[str] = Field(default_factory=tuple)
    runoff: ElectionRunoffOut | None = None
    lot: ElectionLotOut | None = None
    #: The lot for a place in the third Wahlgang, after a tie for the second place
    #: of the second Wahlgang (spec 000971). It elects nobody.
    next_round_lot: ElectionLotOut | None = Field(default=None, alias="nextRoundLot")

    def public(self) -> ElectionResultOut:
        """Return the result without the ``sub`` of the lead who drew the lot.

        The WebSocket channel of a meeting reaches the beamer and the guests, so it
        carries this form. ``byName`` stays for the lot note.
        """
        lots = (self.lot, self.next_round_lot)
        return (
            self
            if all(lot is None or lot.by is None for lot in lots)
            else self.model_copy(
                update={
                    "lot": _without_sub(self.lot),
                    "next_round_lot": _without_sub(self.next_round_lot),
                }
            )
        )


class PollResultOut(FrozenCamelModel, frozen=True):
    """The counts of a poll (``vote.poll_result`` once closed).

    ``counts`` holds the votes per option id (a date poll: the Ja answers), ``maybe``
    the Vielleicht answers of a date poll. ``order`` lists the option ids highest
    first, and ``top`` the options with the most votes (every tied one). Aggregates
    only, never a voter.
    """

    counts: Mapping[str, int]
    maybe: Mapping[str, int] | None = None
    abstentions: int = 0
    ballots: int = 0
    order: Sequence[str] = Field(default_factory=tuple)
    top: Sequence[str] = Field(default_factory=tuple)


class PollOptionIn(FrozenStrictCamelModel, frozen=True):
    """One option of a new poll: a text, or a date with a start and an optional end.

    The server gives the ids (``o1``, ``o2``, ...) in the given order. An unknown key
    gives 422.
    """

    label: str | None = Field(default=None, max_length=POLL_LABEL_MAX)
    start: datetime | None = None
    end: datetime | None = None


class PollIn(FrozenStrictCamelModel, frozen=True):
    """The options of a poll as the creator types them (create and edit)."""

    mode: PollMode
    options: list[PollOptionIn] = Field(min_length=POLL_MIN_OPTIONS, max_length=POLL_MAX_OPTIONS)
    max_choices: int | None = Field(default=None, alias="maxChoices", ge=1)

    def config(self, *, secret: bool, guests_vote: bool = False) -> PollConfig:
        """Build the stored config with the server-side ids (``o1``, ``o2``, ...).

        Raises:
            pydantic.ValidationError: The options do not fit the mode (422).
        """
        return PollConfig.model_validate(
            {
                "mode": self.mode,
                "options": [
                    {
                        "id": f"o{n}",
                        **o.model_dump(by_alias=True, exclude_none=True),
                    }
                    for n, o in enumerate(self.options, start=1)
                ],
                "maxChoices": self.max_choices,
                "secret": secret,
                "guestsVote": guests_vote,
            }
        )


class PollCreate(PollIn, frozen=True):
    """``POST /votes`` - create a poll of a Gremium, without a meeting.

    ``eligibleGroup`` is the Gremium. ``closesAt`` is the planned end (at least one
    hour ahead). ``draft`` keeps the poll a draft; otherwise it opens at once.
    """

    kind: Literal["poll"] = "poll"
    eligible_group: UUID = Field(alias="eligibleGroup")
    question: str = Field(min_length=1, max_length=2000)
    #: A poll is always secret: ``None`` or true; false gives 422
    #: ``open_vote_unavailable``.
    secret: bool | None = None
    closes_at: datetime = Field(alias="closesAt")
    draft: bool = False

    @field_validator("question")
    @classmethod
    def _strip_question(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("the question is empty")
        return stripped


class CircularCreate(FrozenStrictCamelModel, frozen=True):
    """``POST /votes`` - start an Umlaufverfahren of a Gremium, without a meeting.

    ``eligibleGroup`` is the Gremium. ``closesAt`` is the end of the cast window, at
    least ``circularMinDays`` days ahead. ``draft`` keeps the vote a draft; otherwise
    it opens at once. The rules are fixed: Ja / Nein / Enthaltung and the majority of
    the members.
    """

    kind: Literal["circular"]
    eligible_group: UUID = Field(alias="eligibleGroup")
    question: str = Field(min_length=1, max_length=2000)
    closes_at: datetime = Field(alias="closesAt")
    draft: bool = False

    @field_validator("question")
    @classmethod
    def _strip_question(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("the question is empty")
        return stripped


class CircularRulesOut(FrozenCamelModel, frozen=True):
    """``GET /votes/circular-rules`` - what the form of a new Umlaufverfahren needs."""

    #: ``circularMinDays``: the least number of days of the cast window.
    min_days: int = Field(alias="minDays")


def _create_kind(value: object) -> str:
    """Return the kind of a ``POST /votes`` body; a body without ``kind`` is a poll."""
    kind = value.get("kind", "poll") if isinstance(value, dict) else getattr(value, "kind", "poll")
    return kind if kind in ("poll", "circular") else "poll"


#: The body of ``POST /votes``: a poll or an Umlaufverfahren, told apart by ``kind``.
GremiumVoteCreate = Annotated[
    Annotated[PollCreate, Tag("poll")] | Annotated[CircularCreate, Tag("circular")],
    Discriminator(_create_kind),
]


class PollPatch(FrozenStrictCamelModel, frozen=True):
    """``PATCH /votes/{id}`` - change a poll while it holds no ballot.

    ``options`` replaces every option (the server gives new ids), and the mode stays.
    ``closesAt`` moves the end of a poll without a meeting.
    """

    question: str | None = Field(default=None, min_length=1, max_length=2000)
    options: list[PollOptionIn] | None = Field(
        default=None, min_length=POLL_MIN_OPTIONS, max_length=POLL_MAX_OPTIONS
    )
    max_choices: int | None = Field(default=None, alias="maxChoices", ge=1)
    closes_at: datetime | None = Field(default=None, alias="closesAt")


class VoteCreate(FrozenStrictCamelModel, frozen=True):
    """``POST /applications/{id}/votes`` - create a vote (status ``draft``).

    ``eligibleGroup`` is the UUID of the gremium that votes. A free group key is not
    valid (422). The server sets the eligible-voter count from the roster of that
    gremium, so the body has no ``eligibleCount``. An unknown field gives 422.
    """

    config: VoteConfig
    eligible_group: UUID = Field(alias="eligibleGroup")
    #: The resolution question, for the protocol.
    question: str | None = None
    opens_state_id: UUID | None = Field(default=None, alias="opensStateId")
    closes_at: datetime | None = Field(default=None, alias="closesAt")
    result_branch_transition_id: UUID | None = Field(default=None, alias="resultBranchTransitionId")
    #: The decision proposal: approved amount and conditions. Only an application
    #: vote takes it. A passed vote writes it as the decision of the application.
    proposal: DecisionIn | None = None


class VoteCreateInternal(FrozenCamelModel, frozen=True):
    """The server-side create payload with the eligible-voter count.

    ``VotingService.create`` builds it from ``VoteCreate`` and the roster of the
    gremium. The live-vote route builds it from the meeting. No client sends it.
    """

    #: A motion carries a VoteConfig, an election an ElectionConfig, a poll a
    #: PollConfig.
    config: VoteConfig | ElectionConfig | PollConfig
    eligible_group: UUID = Field(alias="eligibleGroup")
    question: str | None = None
    #: An Umlaufverfahren: the row gets ``kind = circular`` (``config`` is a VoteConfig).
    circular: bool = False
    #: The election that a runoff continues, and its round.
    parent_vote_id: UUID | None = Field(default=None, alias="parentVoteId")
    round: int = Field(default=1, ge=1)
    #: The closed meeting vote that this vote repeats, and the number of the vote in
    #: that chain (1 for a first vote).
    repeat_of_id: UUID | None = Field(default=None, alias="repeatOfId")
    attempt: int = Field(default=1, ge=1)
    #: Authoritative eligible-voter count (roster basis) and the denominator of the
    #: percent quorum. It does NOT come from the logged-in users, because that would be
    #: fail-open. A percent quorum requires it. Without it the quorum stays fail-closed.
    eligible_count: int | None = Field(default=None, alias="eligibleCount", ge=0)
    opens_state_id: UUID | None = Field(default=None, alias="opensStateId")
    closes_at: datetime | None = Field(default=None, alias="closesAt")
    result_branch_transition_id: UUID | None = Field(default=None, alias="resultBranchTransitionId")
    #: The decision proposal: approved amount and conditions. Only an application
    #: vote takes it. A passed vote writes it as the decision of the application.
    proposal: DecisionIn | None = None
    #: The version of a Haushaltsplan that the vote decides (the vote of a plan step).
    plan_version_id: UUID | None = Field(default=None, alias="planVersionId")

    @model_validator(mode="after")
    def _percent_quorum_needs_eligible(self) -> VoteCreateInternal:
        """A percent quorum requires an eligible-voter count (fail-closed)."""
        quorum = None if isinstance(self.config, PollConfig) else self.config.quorum
        if quorum is not None and quorum.type == "percent" and self.eligible_count is None:
            raise ValueError("eligibleCount is required when a percent quorum is configured")
        return self


class BallotIn(FrozenCamelModel, frozen=True):
    """``POST /votes/{id}/ballot`` - cast a vote (``choice`` in ``config.options``).

    ``asDelegation=true`` casts the represented vote: own and delegated voting
    rights are two separate ballots.
    """

    #: A motion and the single-candidate election take one option. An election with
    #: several candidates takes the list of the chosen candidate ids (``[]`` = full
    #: abstention, at most ``seats`` ids, no id twice). A single or multi poll takes the
    #: list of the chosen option ids (``[]`` = abstention), a date poll one answer per
    #: option id (``{"o1": "yes", "o2": "maybe"}``).
    choice: str | list[str] | dict[str, DateAnswer]
    as_delegation: bool = Field(default=False, alias="asDelegation")

    @field_validator("choice")
    @classmethod
    def _non_empty_option(
        cls, v: str | list[str] | dict[str, DateAnswer]
    ) -> str | list[str] | dict[str, DateAnswer]:
        if isinstance(v, str) and not v:
            raise ValueError("choice must not be empty")
        return v


class TallyOut(FrozenCamelModel, frozen=True):
    """Aggregated interim/final result. Only ``counts`` when ``secret``."""

    counts: dict[str, int]
    eligible: int
    #: Turnout progress (always visible, even when secret or hidden): how many present
    #: members have already voted.
    voted: int = 0
    present: int = 0
    #: ``counts`` and ``leading`` are visible only when ``revealed``, that is when the
    #: vote is closed. Otherwise they stay hidden.
    revealed: bool = True
    quorum_met: bool = Field(alias="quorumMet")
    leading: str | None = None
    result: VoteResultValue | None = None
    #: Why the vote failed: ``quorum`` = quorum missed (fail-closed), ``majority`` =
    #: quorum met but majority missed. It stays None while the vote is open, and on
    #: passed or tie.
    failed_reason: Literal["quorum", "majority"] | None = Field(default=None, alias="failedReason")
    #: Attendance of a meeting vote: the present members and the admitted guests.
    #: An open vote shows the values of now, a closed vote the values fixed at the
    #: close. None for a vote without a meeting and for a vote that closed before the
    #: values were stored.
    present_members: int | None = Field(default=None, alias="presentMembers")
    present_guests: int | None = Field(default=None, alias="presentGuests")


class MyBallot(FrozenCamelModel, frozen=True):
    """The own ballot of the calling principal in one vote.

    ``cast`` tells whether the principal has cast the own ballot (from the voted
    marker). Every vote is secret and keeps the choice apart from the identity, so
    ``choice``, ``choices`` and ``answers`` are always None.
    """

    cast: bool = False
    #: The chosen option. Always None, because every vote is secret.
    choice: str | None = None
    #: The chosen candidate or option ids. Always None, because every vote is secret.
    choices: tuple[str, ...] | None = None
    #: The answers of a date poll. Always None, because every vote is secret.
    answers: dict[str, DateAnswer] | None = None


class VoteOut(FrozenCamelModel, frozen=True):
    """Vote state + tally (``GET /votes/{id}``)."""

    id: UUID
    #: A None value marks a generic resolution question of a free-text agenda item with
    #: no application.
    application_id: UUID | None = Field(default=None, alias="applicationId")
    #: The meeting that holds the vote (live vote). It is None for a pure async vote.
    meeting_id: UUID | None = Field(default=None, alias="meetingId")
    agenda_item_id: UUID | None = Field(default=None, alias="agendaItemId")
    question: str | None = None
    eligible_group: str = Field(alias="eligibleGroup")
    config: VoteConfig
    #: ``cancelled``: the application left the vote state manually and aborted the vote.
    status: Literal["draft", "open", "closed", "cancelled"]
    opens_at: datetime | None = Field(default=None, alias="opensAt")
    #: The planned end of the cast window (deadline). It is not the real close time.
    closes_at: datetime | None = Field(default=None, alias="closesAt")
    result: VoteResultValue | None = None
    secret: bool
    #: ``election`` carries the candidates and the seats (``config`` then holds
    #: the projection: the candidate ids plus ``abstain`` as options).
    #: ``electionResult`` is set once the election closed. A runoff names its parent
    #: election and its round.
    kind: VoteKind = "motion"
    election: ElectionConfig | None = None
    election_result: ElectionResultOut | None = Field(default=None, alias="electionResult")
    parent_vote_id: UUID | None = Field(default=None, alias="parentVoteId")
    round: int = 1
    #: A repeat ("erneut abstimmen") names the closed vote it repeats and its number
    #: in that chain (1 for a first vote).
    repeat_of_id: UUID | None = Field(default=None, alias="repeatOfId")
    attempt: int = 1
    #: A poll carries its mode and options (``config`` then holds the projection: the
    #: option ids plus ``abstain``). ``pollResult`` holds the counts once the poll
    #: closed, and while it runs as soon as the counts are revealed.
    poll: PollConfig | None = None
    poll_result: PollResultOut | None = Field(default=None, alias="pollResult")
    #: Copies of ``config`` for the vote card, so a client needs no config parse.
    majority_rule: MajorityRule = Field(default="simple", alias="majorityRule")
    quorum: Quorum | None = None
    #: The real moment when the vote opened (``open`` sets ``opens_at``).
    opened_at: datetime | None = Field(default=None, alias="openedAt")
    #: The real moment when the vote ended (close or cancel). None while it runs.
    closed_at: datetime | None = Field(default=None, alias="closedAt")
    #: Why the vote was cancelled, when the row keeps it: ``objection`` for an
    #: Umlaufverfahren that a member objected to.
    cancel_reason: CancelReason | None = Field(default=None, alias="cancelReason")
    tally: TallyOut
    #: A vote with guests: no quorum, only the majority of the cast ballots. A
    #: copy of ``config.guestsVote`` for the vote card.
    guests_vote: bool = Field(default=False, alias="guestsVote")
    #: The own ballot of the caller. Only ``GET /votes/{id}`` sets it. Other responses
    #: and the live-vote events leave it None.
    my_ballot: MyBallot | None = Field(default=None, alias="myBallot")
    #: True when the caller holds a voting delegation for this vote and has cast the
    #: represented ballot. Only ``GET /votes/{id}`` sets it.
    represented_cast: bool = Field(default=False, alias="representedCast")
    #: What the calling principal may do with this vote. Only ``GET /votes/{id}`` sets
    #: them. Every other response and the live-vote events leave them False.
    #: ``canManage``: open, close, cancel and delete (``assert_can_manage``).
    #: ``canCast``: cast an OWN ballot (roster of the gremium, human session). A
    #: delegated ballot has its own check.
    can_manage: bool = Field(default=False, alias="canManage")
    can_cast: bool = Field(default=False, alias="canCast")
    #: The decision proposal of an application vote, or None.
    proposal: DecisionIn | None = None
    #: The version of a Haushaltsplan that the vote decides a step of, or None.
    plan_version_id: UUID | None = Field(default=None, alias="planVersionId")


VoteStatus = Literal["draft", "open", "closed", "cancelled"]


class VoteListItem(FrozenCamelModel, frozen=True):
    """One row of the vote list (``GET /votes``).

    The row carries no tally. The client reads the tally from ``GET /votes/{id}``.
    ``myBallot`` and ``canCast`` give the own ballot state of the caller: a secret vote
    gives only ``cast``, never the choice. ``meetingTitle`` and ``agendaPosition``
    (the 1-based number of the agenda item, "TOP 3") are None for a vote without a
    meeting. ``gremiumName`` is None when the vote names no gremium (an old row with a
    free group key).
    """

    id: UUID
    question: str | None = None
    status: VoteStatus
    result: VoteResultValue | None = None
    secret: bool
    kind: VoteKind = "motion"
    application_id: UUID | None = Field(default=None, alias="applicationId")
    meeting_id: UUID | None = Field(default=None, alias="meetingId")
    meeting_title: str | None = Field(default=None, alias="meetingTitle")
    agenda_item_id: UUID | None = Field(default=None, alias="agendaItemId")
    agenda_position: int | None = Field(default=None, alias="agendaPosition")
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    gremium_name: str | None = Field(default=None, alias="gremiumName")
    created_at: datetime = Field(alias="createdAt")
    opened_at: datetime | None = Field(default=None, alias="openedAt")
    closed_at: datetime | None = Field(default=None, alias="closedAt")
    #: The planned end of the cast window, not the real end.
    closes_at: datetime | None = Field(default=None, alias="closesAt")
    can_cast: bool = Field(default=False, alias="canCast")
    #: The ``canManage`` of the read of one vote (spec 003430).
    can_manage: bool = Field(default=False, alias="canManage")
    my_ballot: MyBallot = Field(default_factory=MyBallot, alias="myBallot")


class BallotAccepted(FrozenCamelModel, frozen=True):
    """Response for an accepted ballot.

    A ballot never changes after the cast. A second cast gives 409
    ``already_voted``, so the only status is ``cast``.
    """

    status: Literal["cast"] = "cast"
    #: The number of ballots that the cast wrote: the own ballot and one for each
    #: represented member.
    ballots: int = 1


class VoteClosed(FrozenCamelModel, frozen=True):
    """Result of a vote close (``POST /votes/{id}/close``).

    The close always ends the vote. ``branchFired`` tells whether the pass or fail
    transition of the application also fired. It is False when the guard of that
    transition failed, when the current state has no such transition, or when the
    vote has no application (``applicationId`` is None). In the first two cases the
    audit log holds a ``vote_branch_blocked`` entry, and a person must move the
    application by hand.
    """

    id: UUID
    meeting_id: UUID | None = Field(default=None, alias="meetingId")
    application_id: UUID | None = Field(default=None, alias="applicationId")
    #: None for a poll: a poll only counts.
    result: VoteResultValue | None
    tally: TallyOut
    #: The result of an election (None for a motion).
    kind: VoteKind = "motion"
    election_result: ElectionResultOut | None = Field(default=None, alias="electionResult")
    poll_result: PollResultOut | None = Field(default=None, alias="pollResult")
    closed_at: datetime | None = Field(default=None, alias="closedAt")
    fired_transition_id: UUID | None = Field(default=None, alias="firedTransitionId")
    new_state_id: UUID | None = Field(default=None, alias="newStateId")
    branch_fired: bool = Field(default=False, alias="branchFired")
