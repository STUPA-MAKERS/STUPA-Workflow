"""API schemas for the applications module.

These models shape the requests and the responses for application CRUD, the
timeline, the version history, the list and the comments. The API emits the PII
in ``ApplicationOut.applicant`` only to an authorized principal or to the
applicant.

``ApplicationOut`` names ``CaptureOut``, which this module defines later, so the module
rebuilds the model at the end.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, assert_never
from uuid import UUID

from pydantic import ConfigDict, EmailStr, Field, model_validator

from app.modules.applications.diff import DataDiff
from app.modules.auth.people import PersonRef
from app.modules.files.schemas import MessageAttachmentOut, MessageFilesIn
from app.shared.altcha import AltchaSolutionStr
from app.shared.i18n import DEFAULT_LANG, I18nMap, Lang
from app.shared.mentions import MAX_MENTIONS
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel


class ApplicationCreate(FrozenCamelModel, frozen=True):
    """Create an application.

    The server validates ``data`` against the effective form. An anonymous
    submission must carry ``altcha`` and ``applicantEmail``. The server verifies
    the ALTCHA solution. A logged-in user needs no ALTCHA. The server derives an
    empty ``applicantEmail`` or ``applicantName`` from the account. The router
    enforces the fields that an anonymous submission requires.

    ``attachmentIds`` and ``draftToken`` bind the draft uploads of the wizard.
    With them, every reference in a ``file`` field must be one of
    ``attachmentIds``.

    Attributes:
        applicant_email: Optional in the schema, because the account supplies it for a
            logged-in user. For an anonymous submission the router enforces it and
            answers 422.
        applicant_name: Display name, capped against DoS.
        altcha: The schema validates the structure and answers 422 for a malformed
            value. ``require_altcha`` runs the cryptographic verification.
        attachment_ids: Draft uploads of the wizard. The create binds these drafts of
            the token in its own transaction. A list without a token answers 422. Both
            stay optional, because the upload after the create
            (``POST /applications/{id}/attachments``) still works.
        predecessor_id: The Vorgänger of the new application. It needs a logged-in
            caller who reads it, and the same application type.
    """

    type_id: UUID = Field(alias="typeId")
    data: dict[str, Any]
    applicant_email: EmailStr | None = Field(default=None, alias="applicantEmail")
    applicant_name: str | None = Field(default=None, alias="applicantName", max_length=256)
    lang: Lang = DEFAULT_LANG
    altcha: AltchaSolutionStr | None = None
    attachment_ids: list[UUID] = Field(default_factory=list, alias="attachmentIds", max_length=100)
    draft_token: str | None = Field(default=None, alias="draftToken", min_length=1, max_length=128)
    predecessor_id: UUID | None = Field(default=None, alias="predecessorId")


class OnBehalfCreate(FrozenCamelModel, frozen=True):
    """Capture an application on behalf of an applicant.

    The applicant is EITHER an existing account (``applicantPrincipalId``) OR a guest
    with ``applicantName`` and ``applicantEmail``. The schema rejects a mix and a
    missing applicant with 422. ``data`` goes through the same validation as a normal
    submission. ``receivedOn`` defaults to the day of the capture in the local
    timezone; a date in the future answers 422. ``intake`` is the free-text intake
    channel ("Eingang"), for example "per PDF".

    ``attachmentIds`` and ``draftToken`` bind draft uploads, as on
    ``POST /applications``. ``predecessorId`` names the Vorgänger, which the capturing
    person must read.
    """

    type_id: UUID = Field(alias="typeId")
    data: dict[str, Any]
    applicant_principal_id: UUID | None = Field(default=None, alias="applicantPrincipalId")
    applicant_email: EmailStr | None = Field(default=None, alias="applicantEmail")
    applicant_name: str | None = Field(
        default=None, alias="applicantName", min_length=1, max_length=256
    )
    received_on: date | None = Field(default=None, alias="receivedOn")
    intake: str | None = Field(default=None, max_length=500)
    lang: Lang = DEFAULT_LANG
    attachment_ids: list[UUID] = Field(default_factory=list, alias="attachmentIds", max_length=100)
    draft_token: str | None = Field(default=None, alias="draftToken", min_length=1, max_length=128)
    predecessor_id: UUID | None = Field(default=None, alias="predecessorId")

    @model_validator(mode="after")
    def _one_applicant(self) -> OnBehalfCreate:
        guest = self.applicant_email is not None or self.applicant_name is not None
        if self.applicant_principal_id is not None and guest:
            raise ValueError(
                "Give either applicantPrincipalId or applicantName and applicantEmail."
            )
        if self.applicant_principal_id is None and (
            self.applicant_email is None or not (self.applicant_name or "").strip()
        ):
            raise ValueError("A guest applicant needs applicantName and applicantEmail.")
        return self


class ApplicantCandidateOut(FrozenCamelModel, frozen=True):
    """One account that the capture dialog offers as the applicant."""

    id: UUID
    display_name: str | None = Field(default=None, alias="displayName")
    email: str | None = None


class ApplicationCreated(FrozenCamelModel, frozen=True):
    """201 response of ``POST /applications``, with the new id only."""

    application_id: UUID = Field(alias="applicationId")


class NewVersionCreated(FrozenCamelModel, frozen=True):
    """201 response of ``POST /applications/{id}/new-version``.

    Attributes:
        link_sent: The caller's session does not reach the new draft (a link of one
            Antrag), so a login link to it went out by mail.
    """

    application_id: UUID = Field(alias="applicationId")
    link_sent: bool = Field(default=False, alias="linkSent")


class StateOut(FrozenCamelModel, frozen=True):
    """A flow state as the application shows it.

    Attributes:
        kind: State kind. The frontend shows approve and reject actions for
            ``approval``.
        is_initial: The initial state: an Antrag in it is a draft, not submitted yet.
        is_terminal: A terminal state.
        is_denied: An Antrag in this state is denied.
        is_approved: The state carries the flag ``Bewilligt`` (spec 000571). The list,
            the detail and the export show the approved amount only then (spec 001612).
    """

    id: UUID
    key: str
    label: I18nMap
    color: str | None = None
    edit_allowed: bool = Field(alias="editAllowed")
    kind: str = "normal"
    is_initial: bool = Field(default=False, alias="isInitial")
    is_terminal: bool = Field(default=False, alias="isTerminal")
    is_denied: bool = Field(default=False, alias="isDenied")
    is_approved: bool = Field(default=False, alias="isApproved")


class ApplicantOut(FrozenCamelModel, frozen=True):
    """Applicant PII, visible to an authorized identity only."""

    email: str | None = None
    name: str | None = None
    anonymized: bool = False


class ApplicationOut(FrozenCamelModel, frozen=True):
    """One application with its current state and the view flags of the requester.

    Attributes:
        vote_gremium_id: The Gremium that decides the current vote state (snapshot),
            else null.
        can_edit: The requester may edit or delete: a manager, a holder of
            ``application.edit_any`` or the creator.
        can_edit_locked: The requester holds ``application.edit_any``, so a state with
            ``editAllowed`` false does not lock the edit for this requester.
        is_owner: The requester is the creator, that is the applicant. This gates the
            anonymization request (GDPR Art. 17), because only the data subject may
            ask, never the administration.
        archived_at: When it was archived, or null. The client shows the badge from
            it. Archiving is NOT anonymization: the record is complete and readable,
            it has only left the working list.
        state_since: Time of the last status change: the newest status event, else the
            creation time. The status page shows "since" from it.
        hidden_keys: The ``isPII`` field keys that the server removed from ``data`` for
            this reader. Empty for a reader with the PII right. The edit form leaves
            out these fields, because a patch keeps their stored values, and a missing
            key in ``data`` alone does not tell "removed" from "never answered".
        capture: Set when a person captured the application on behalf of the
            applicant.
        approved_amount: The approved amount of the valid decision, null = as
            requested.
        decision: The valid decision (approval with deviations), null before any
            decision.
        observer: The requester reads the application as an observer: read only,
            without the ``isPII`` fields and without the applicant block.
        submitted_by: The name of the applicant, only in the observer view, for the
            line "Eingereicht von <Name>".
    """

    id: UUID
    type_id: UUID = Field(alias="typeId")
    #: The name of the Antragsart in every language (spec 003456).
    type_name: I18nMap = Field(default_factory=dict, alias="typeName")
    state: StateOut | None = None
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    vote_gremium_id: UUID | None = Field(default=None, alias="voteGremiumId")
    budget_id: UUID | None = Field(default=None, alias="budgetId")
    fiscal_year_id: UUID | None = Field(default=None, alias="fiscalYearId")
    amount: Decimal | None = None
    currency: str | None = None
    data: dict[str, Any]
    version: int
    lang: str | None = None
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    applicant: ApplicantOut | None = None
    can_edit: bool = Field(default=False, alias="canEdit")
    can_edit_locked: bool = Field(default=False, alias="canEditLocked")
    is_owner: bool = Field(default=False, alias="isOwner")
    archived_at: datetime | None = Field(default=None, alias="archivedAt")
    state_since: datetime | None = Field(default=None, alias="stateSince")
    hidden_keys: tuple[str, ...] = Field(default=(), alias="hiddenKeys")
    capture: CaptureOut | None = None
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    decision: DecisionOut | None = None
    observer: bool = False
    submitted_by: str | None = Field(default=None, alias="submittedBy")


class DecisionOut(FrozenCamelModel, frozen=True):
    """The valid decision on an application (approval with deviations).

    ``approvedAmount`` null means "as requested". The applicant view gets the same
    block without ``voteId``. No view carries vote counts.
    """

    requested_amount: Decimal | None = Field(default=None, alias="requestedAmount")
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    amount_deviates: bool = Field(default=False, alias="amountDeviates")
    conditions: list[str] = Field(default_factory=list)
    decided_at: datetime = Field(alias="decidedAt")
    vote_id: UUID | None = Field(default=None, alias="voteId")
    gremium_name: str | None = Field(default=None, alias="gremiumName")
    meeting_title: str | None = Field(default=None, alias="meetingTitle")
    agenda_position: int | None = Field(default=None, alias="agendaPosition")


class TimelineDecisionOut(FrozenCamelModel, frozen=True):
    """The decision that a status event carried, for the history line."""

    requested_amount: Decimal | None = Field(default=None, alias="requestedAmount")
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    amount_deviates: bool = Field(default=False, alias="amountDeviates")
    condition_count: int = Field(default=0, alias="conditionCount")


class TypeChangeIn(FrozenStrictCamelModel, frozen=True):
    """Change the Antragsart of an application (spec 001660).

    ``transitionId`` is required when the new form misses a required value
    (spec 001661) and must be one of ``TypeChangePreviewOut.transitions``; without a
    missing value it must be null. ``note`` adds a text to the note of that transition,
    after the list of the missing fields.
    """

    type_id: UUID = Field(alias="typeId")
    transition_id: UUID | None = Field(default=None, alias="transitionId")
    note: str | None = Field(default=None, max_length=2000)


class TypeChangeFieldOut(FrozenCamelModel, frozen=True):
    """One field of a change of the Antragsart: its key and its label."""

    key: str
    label: I18nMap


class TypeChangeTransitionOut(FrozenCamelModel, frozen=True):
    """A transition that sends the application back to the applicant (spec 001661)."""

    id: UUID
    label: I18nMap
    to_state_id: UUID = Field(alias="toStateId")
    to_state_label: I18nMap = Field(alias="toStateLabel")


class TypeChangePreviewOut(FrozenCamelModel, frozen=True):
    """What a change to the Antragsart ``typeId`` does, before the change.

    Attributes:
        carried: The fields whose value the new form takes (same key, same type).
        missing: The required fields of the new form without a value after the change.
        dropped: The fields with a value that the new form does not take. The old
            version keeps their values (spec 001662).
        transitions: With ``missing``: the manual transitions of the current state that
            the caller may fire and that lead into a state with ``editAllowed``.
        possible: False when ``missing`` is not empty and no transition fits.
    """

    type_id: UUID = Field(alias="typeId")
    carried: tuple[TypeChangeFieldOut, ...] = ()
    missing: tuple[TypeChangeFieldOut, ...] = ()
    dropped: tuple[TypeChangeFieldOut, ...] = ()
    transitions: tuple[TypeChangeTransitionOut, ...] = ()
    possible: bool = True


class VersionTypeChangeOut(FrozenCamelModel, frozen=True):
    """The change of the Antragsart that wrote a version (spec 001663).

    ``fieldLabels`` holds the labels of the old form for the fields that the new form
    does not have, so the history names the removed values.
    """

    from_type_id: UUID | None = Field(default=None, alias="fromTypeId")
    from_type: I18nMap | None = Field(default=None, alias="fromType")
    to_type_id: UUID | None = Field(default=None, alias="toTypeId")
    to_type: I18nMap | None = Field(default=None, alias="toType")
    field_labels: dict[str, I18nMap] = Field(default_factory=dict, alias="fieldLabels")


class ApplicationPatch(FrozenCamelModel, frozen=True):
    """Update the application data.

    A new version follows only when ``state.editAllowed`` is true.
    """

    data: dict[str, Any]


ActorKind = Literal["principal", "applicant", "system", "gremium", "deleted"]


class ActorOut(FrozenCamelModel, frozen=True):
    """The resolved actor of a timeline event, a version or a comment.

    The frontend renders this object and never a raw stored value. ``kind`` tells
    the type of the actor:

    - ``principal``: a member. ``displayName`` holds the name, or the email when
      the account has no name. ``principalId`` is the id of the account, for the
      avatar (``GET /principals/{id}/avatar``).
    - ``applicant``: the applicant through the magic link. No name, because the
      name is PII.
    - ``system``: an automatic action. ``key`` names the source, for example
      ``deadlines`` for ``system:deadlines``. A plain ``system`` gives the key
      ``auto``.
    - ``gremium``: the applicant view shows the Gremium for each action of a
      member. ``displayName`` holds the Gremium name, or null when the
      application has no Gremium.
    - ``deleted``: the stored ``sub`` names no known account, or the account was
      anonymized. No name and no id.

    Attributes:
        principal_id: Only for ``principal``. The applicant view never holds a member
            id, because it shows the Gremium instead of the member.
    """

    kind: ActorKind
    key: str | None = None
    display_name: str | None = Field(default=None, alias="displayName")
    principal_id: UUID | None = Field(default=None, alias="principalId")

    def legacy(self, raw: str) -> str | None:
        """Return the old string value of the ``actor`` field for this actor.

        A principal and a Gremium give the name. The applicant and the system give
        the stored key, for example ``applicant`` or ``system:deadlines``. A
        deleted account gives null, so that no raw ``sub`` leaves the server.
        """
        match self.kind:
            case "principal" | "gremium":
                return self.display_name
            case "applicant" | "system":
                return raw
            case "deleted":
                return None
            case _:
                assert_never(self.kind)


class CaptureOut(FrozenCamelModel, frozen=True):
    """How an application captured on behalf of the applicant came in.

    ``capturedBy`` follows the actor rules of the timeline: the applicant view shows
    the Gremium instead of the member.
    """

    captured_by: ActorOut | None = Field(default=None, alias="capturedBy")
    captured_at: datetime = Field(alias="capturedAt")
    received_on: date | None = Field(default=None, alias="receivedOn")
    intake: str | None = None


class OutsideDecisionOut(FrozenCamelModel, frozen=True):
    """A decision made outside the platform, as the timeline shows it (spec 001602).

    The applicant view leaves out the meeting link, because the applicant cannot open
    a meeting.
    """

    result: Literal["passed", "failed"]
    meeting_date: date = Field(alias="meetingDate")
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    gremium_name: str | None = Field(default=None, alias="gremiumName")
    yes: int | None = None
    no: int | None = None
    abstain: int | None = None
    meeting_id: UUID | None = Field(default=None, alias="meetingId")
    meeting_title: str | None = Field(default=None, alias="meetingTitle")


class AmountChangeOut(FrozenCamelModel, frozen=True):
    """A later change of the approval, as the timeline shows it (spec 001621).

    The applicant view leaves out the reason, because it is an internal note.
    `previous_conditions` is None for a change from before spec 001621, which kept the
    conditions.
    """

    previous_amount: Decimal | None = Field(default=None, alias="previousAmount")
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    previous_conditions: list[str] | None = Field(default=None, alias="previousConditions")
    conditions: list[str] = Field(default_factory=list)
    reason: str | None = None
    decision_date: date | None = Field(default=None, alias="decisionDate")
    gremium_name: str | None = Field(default=None, alias="gremiumName")


class OrderEventOut(FrozenCamelModel, frozen=True):
    """An event of a Bestellung, as the timeline shows it (F/finance/orders/002866).

    Attributes:
        change: ``created``, ``status`` or ``deleted``.
        from_status: The status before a status change, else null.
        to_status: The status after a status change, else null.
    """

    order_id: UUID = Field(alias="orderId")
    number: str
    title: str
    change: Literal["created", "status", "deleted"]
    from_status: str | None = Field(default=None, alias="fromStatus")
    to_status: str | None = Field(default=None, alias="toStatus")


class BudgetSkipOut(FrozenCamelModel, frozen=True):
    """A cost-centre action of the Ablauf that assigned nothing (spec 003287).

    Attributes:
        action: The type of the action, for example ``assignBudget``.
        reason: The code of the cause, for example ``not_in_year``.
        year: The fiscal year that the cause names, else null.
    """

    action: str
    reason: str
    year: str | None = None


class TimelineEventOut(FrozenCamelModel, frozen=True):
    """One status change of the timeline.

    In the applicant view (magic link or creator), ``actor`` names the Gremium of the
    application for every action that the applicant did not do.

    Attributes:
        transition_label: The i18n label of the fired transition. Null for the creation
            event and for a revert, which fire no transition.
        actor: The display string of the actor: a name, ``applicant`` or a
            ``system:*`` key. Never a raw ``sub``. The frontend renders ``actorInfo``.
        vote_id: The vote whose close fired this event. Null for every other event,
            for a deleted vote, and in the applicant view (no vote access).
        vote_deleted: A vote close fired this event (note ``vote:<result>``) and the
            vote is gone: deleted alone (spec 003140, the application then goes back
            into the vote state when it can) or with its meeting (it then keeps the
            status that the vote decided).
        decision: The decision that this status change carried (approved amount,
            number of conditions), else null.
        kind: ``status`` for a status change, ``amountChange`` for a later change of
            the approved amount. Such an entry changes no state: ``fromStateId`` and
            ``toStateId`` both name the current state.
        forced: A person forced this state. ``forceReason`` names the reason key, null
            for an old forced change and in the applicant view.
        outside_decision: The decision made outside the platform that fired this
            branch, else null.
        amount_change: The change of the approved amount of an ``amountChange`` entry.
        order: The event of a Bestellung of an ``order`` entry. Such an entry changes no
            state either.
        budget_skipped: The cause of a ``budgetSkipped`` entry: a cost-centre action of
            the Ablauf that assigned nothing (spec 003287). The applicant view has none.
    """

    from_state_id: UUID | None = Field(default=None, alias="fromStateId")
    to_state_id: UUID = Field(alias="toStateId")
    to_state: StateOut | None = Field(default=None, alias="toState")
    transition_label: I18nMap | None = Field(default=None, alias="transitionLabel")
    actor: str | None = None
    actor_info: ActorOut | None = Field(default=None, alias="actorInfo")
    at: datetime
    note: str | None = None
    vote_id: UUID | None = Field(default=None, alias="voteId")
    vote_deleted: bool = Field(default=False, alias="voteDeleted")
    decision: TimelineDecisionOut | None = None
    kind: Literal["status", "amountChange", "order", "budgetSkipped"] = "status"
    forced: bool = False
    force_reason: str | None = Field(default=None, alias="forceReason")
    outside_decision: OutsideDecisionOut | None = Field(default=None, alias="outsideDecision")
    amount_change: AmountChangeOut | None = Field(default=None, alias="amountChange")
    order: OrderEventOut | None = None
    budget_skipped: BudgetSkipOut | None = Field(default=None, alias="budgetSkipped")


class VersionOut(FrozenCamelModel, frozen=True):
    """One submission version.

    ``changedKeys`` holds the keys of the added, removed and changed fields. The
    applicant view gets the metadata only: ``data`` and ``diff`` are null.
    A reader without the PII right gets ``data``, ``diff`` and ``changedKeys``
    without the ``isPII`` fields.

    Attributes:
        changed_by: Same rules as ``TimelineEventOut.actor``. The frontend renders
            ``changedByInfo``.
        type_change: The change of the Antragsart that wrote this version, else null.
    """

    version: int
    data: dict[str, Any] | None = None
    diff: DataDiff | None = None
    changed_keys: tuple[str, ...] = Field(default=(), alias="changedKeys")
    changed_by: str | None = Field(default=None, alias="changedBy")
    changed_by_info: ActorOut | None = Field(default=None, alias="changedByInfo")
    at: datetime
    type_change: VersionTypeChangeOut | None = Field(default=None, alias="typeChange")


class ApplicationListItem(FrozenCamelModel, frozen=True):
    """One row of the application list.

    Attributes:
        title: Title for the list column, from the system title field
            ``data['title']``.
        approved_amount: The approved amount of the valid decision, null = as
            requested.
    """

    id: UUID
    type_id: UUID = Field(alias="typeId")
    #: The name of the Antragsart in every language (spec 003456).
    type_name: I18nMap = Field(default_factory=dict, alias="typeName")
    title: str | None = None
    state: StateOut | None = None
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    amount: Decimal | None = None
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    currency: str | None = None
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    #: Set when the row is archived, so a combined list can mark it.
    archived_at: datetime | None = Field(default=None, alias="archivedAt")
    #: Time of the last status change, for "waiting since".
    state_since: datetime | None = Field(default=None, alias="stateSince")
    #: The caller observes the application and reads it only through that path.
    observed: bool = False


class ApplicantApplicationItem(FrozenCamelModel, frozen=True):
    """One Antrag on the page of an applicant session (``/my-applications``).

    It carries what a row of the list "Anträge" shows: title, state, type and amount.

    Attributes:
        approved_amount: The approved amount of the valid decision, null = as
            requested or no decision.
        observed: The session observes the Antrag and is not its applicant.
    """

    id: UUID
    title: str | None = None
    state: StateOut | None = None
    type_id: UUID = Field(alias="typeId")
    #: The name of the Antragsart in every language (spec 003456).
    type_name: I18nMap = Field(default_factory=dict, alias="typeName")
    amount: Decimal | None = None
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    currency: str | None = None
    created_at: datetime = Field(alias="createdAt")
    observed: bool = False


class ApplicantApplicationsOut(FrozenCamelModel, frozen=True):
    """The Anträge of an applicant session, newest first.

    Attributes:
        email: The address of an e-mail session; null for the link of one Antrag.
    """

    email: str | None = None
    items: tuple[ApplicantApplicationItem, ...] = ()


class CommentCreate(MessageFilesIn):
    """A new comment. ``attachmentIds`` and ``draftToken`` bind its files.

    The body may be empty only with at least one file. The model is not frozen, because
    its base ``MessageFilesIn`` is not, and a frozen class cannot inherit from it.

    Attributes:
        body: Capped against DoS, so one comment cannot grow without a bound in the
            database and in the mail render. A longer body answers 422.
        mentions: The principal ids of the mentioned members (at most 50, duplicates
            drop). Each one must be in ``GET /applications/{id}/mentionable``, else 422
            ``mention_not_member``. A caller who does not read the internal comments
            (the applicant view) may not mention anybody.
    """

    model_config = ConfigDict(populate_by_name=True)

    body: str = Field(max_length=10_000)
    visibility: Literal["internal", "public"] = "public"
    mentions: list[UUID] = Field(default_factory=list, max_length=MAX_MENTIONS)


class CommentPatch(FrozenCamelModel, frozen=True):
    """Replace the body of a comment in place.

    The visibility is not patchable. A public comment is already out, so
    switching it to internal hides it only from the applicant who read it. The
    delete is the path for that case.

    ``mentions`` null keeps the stored mentions; a list replaces them, with the same
    rules as the create. Only a mention that the list adds gets a mail.
    """

    body: str = Field(min_length=1, max_length=10_000)
    mentions: list[UUID] | None = Field(default=None, max_length=MAX_MENTIONS)


class CommentOut(FrozenCamelModel, frozen=True):
    """One comment as the viewer sees it.

    Attributes:
        is_own: The requesting viewer wrote the comment. The frontend aligns the chat
            bubble by this flag.
        attachments: The files of the comment, oldest first. They are fixed at the
            send.
        mentions: The mentioned members, in the stored order. The applicant view gets
            an empty list, because the applicant never sees a member name. An erased
            account shows as the deleted person (``principalId`` and ``displayName``
            null).
    """

    id: UUID
    author: str | None = None
    author_kind: Literal["principal", "applicant"] = Field(alias="authorKind")
    author_info: ActorOut | None = Field(default=None, alias="authorInfo")
    body: str
    visibility: Literal["internal", "public"]
    at: datetime
    is_own: bool = Field(default=False, alias="isOwn")
    attachments: list[MessageAttachmentOut] = Field(default_factory=list)
    mentions: list[PersonRef] = Field(default_factory=list)


ApplicationOut.model_rebuild()


class LinkedApplicationOut(FrozenCamelModel, frozen=True):
    """One linked application (Vorgänger or Folgeantrag), as the reader may see it.

    Attributes:
        title: The system title ``data['title']``.
        state: The current state, with the color of the active flow.
    """

    id: UUID
    title: str | None = None
    state: StateOut | None = None
    created_at: datetime = Field(alias="createdAt")
    archived: bool = False


class LinkEventOut(FrozenCamelModel, frozen=True):
    """One change of the Vorgänger link, for the history.

    Attributes:
        action: ``set`` or ``removed``.
        predecessor: The Vorgänger that the change set or removed. Null when the reader
            cannot open it or when it was deleted.
    """

    action: Literal["set", "removed"]
    at: datetime
    actor_info: ActorOut | None = Field(default=None, alias="actorInfo")
    predecessor: LinkedApplicationOut | None = None


class ApplicationLinksOut(FrozenCamelModel, frozen=True):
    """The Vorgänger, the Folgeanträge and the link history of one application.

    Only the linked applications that the reader can open appear.

    Attributes:
        successors: The Folgeanträge, oldest first.
        events: The link changes, oldest first.
        replaces: The Antrag that this one is a new version of ("Neue Fassung von").
        replaced_by: The new versions of this Antrag, oldest first ("Ersetzt durch").
    """

    predecessor: LinkedApplicationOut | None = None
    successors: tuple[LinkedApplicationOut, ...] = ()
    events: tuple[LinkEventOut, ...] = ()
    replaces: LinkedApplicationOut | None = None
    replaced_by: tuple[LinkedApplicationOut, ...] = Field(default=(), alias="replacedBy")


class PredecessorSet(FrozenStrictCamelModel, frozen=True):
    """Set or change the Vorgänger of an application."""

    predecessor_id: UUID = Field(alias="predecessorId")


class ApplicationPrefillOut(FrozenCamelModel, frozen=True):
    """The answers of a Vorgänger that fit the current form of its application type.

    Attributes:
        type_id: The application type of the Vorgänger, and so of the Folgeantrag.
        data: The answers whose field key exists in the current form version and whose
            value is valid there. File fields and unreadable ``isPII`` fields are not in
            it.
    """

    type_id: UUID = Field(alias="typeId")
    data: dict[str, Any]


class ObserverCreate(FrozenStrictCamelModel, frozen=True):
    """Add an observer of an application by e-mail address."""

    email: EmailStr = Field(max_length=254)


class ObserverOut(FrozenCamelModel, frozen=True):
    """One observer of an application, for the dialog of the applicant.

    The answer never tells whether the address belongs to an account.
    """

    id: UUID
    email: str
    added_at: datetime = Field(alias="addedAt")


class ObserverEnd(FrozenStrictCamelModel, frozen=True):
    """End an observation with the token of the end link of a mail."""

    token: str = Field(min_length=1, max_length=200)


class BulkCommentCreate(FrozenStrictCamelModel, frozen=True):
    """`POST /bulk/applications/comments`: one public comment on each selected Antrag."""

    application_ids: list[UUID] = Field(alias="applicationIds", min_length=1, max_length=100)
    body: str = Field(min_length=1, max_length=10_000)
