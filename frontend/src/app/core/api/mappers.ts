/**
 * Wire → view mappers.
 *
 * These pure functions translate the backend JSON (`*Wire`, camelCase via
 * `_CamelModel`) into the FE view models. They resolve the i18n labels for the
 * requested language. They derive convenience fields such as `isPublic`. They
 * normalize optional fields to a fixed `null` default.
 *
 * The module stays free of DI and Angular, so `mappers.spec.ts` can test it in
 * isolation. The `ApiClient` passes `lang` in from the `I18nService`.
 */

import { resolveI18n } from '@shared/forms/i18n-text';
import type {
  Applicant,
  ApplicantOutWire,
  Application,
  ApplicationCreateBody,
  ApplicationCreated,
  ApplicationCreatedWire,
  ApplicationLinks,
  ApplicationLinksWire,
  ApplicationListItem,
  ApplicationListItemWire,
  ApplicationOutWire,
  ApplicationState,
  ApplicationType,
  ApplicationTypeListItemWire,
  ApplicationVersion,
  Attachment,
  AttachmentOutWire,
  CommentOutWire,
  ElectionFields,
  LinkedApplication,
  LinkedApplicationWire,
  ApplicationComment,
  DataDiff,
  DataDiffWire,
  Meeting,
  MeetingOutWire,
  MeetingPage,
  MeetingPageWire,
  MeetingVote,
  MeetingVoteOutWire,
  MessageFiles,
  NewApplication,
  Protocol,
  ProtocolOutWire,
  SignedUrl,
  SignedUrlOutWire,
  StateOutWire,
  TimelineEntry,
  TimelineEventOutWire,
  Transition,
  TransitionOutWire,
  VersionOutWire,
  BulkTransitionOption,
  BulkTransitionOptionWire,
} from './models';

export function mapState(
  wire: StateOutWire | null | undefined,
  lang: string,
): ApplicationState | null {
  if (!wire) return null;
  return {
    id: wire.id,
    key: wire.key,
    label: resolveI18n(wire.label, lang),
    color: wire.color ?? null,
    editAllowed: wire.editAllowed,
    kind: wire.kind ?? 'normal',
    ...(wire.isInitial ? { isInitial: true as const } : {}),
    ...(wire.isTerminal ? { isTerminal: true as const } : {}),
    ...(wire.isDenied ? { isDenied: true as const } : {}),
    isApproved: wire.isApproved === true,
  };
}

function mapApplicant(wire: ApplicantOutWire | null | undefined): Applicant | null {
  if (!wire) return null;
  return {
    email: wire.email ?? null,
    name: wire.name ?? null,
    anonymized: wire.anonymized ?? false,
  };
}

export function mapApplication(wire: ApplicationOutWire, lang: string): Application {
  return {
    id: wire.id,
    typeId: wire.typeId,
    typeName: resolveI18n(wire.typeName, lang),
    state: mapState(wire.state, lang),
    gremiumId: wire.gremiumId ?? null,
    budgetId: wire.budgetId ?? null,
    fiscalYearId: wire.fiscalYearId ?? null,
    amount: wire.amount ?? null,
    currency: wire.currency ?? null,
    data: wire.data ?? {},
    version: wire.version,
    lang: wire.lang ?? null,
    createdAt: wire.createdAt,
    updatedAt: wire.updatedAt,
    applicant: mapApplicant(wire.applicant),
    canEdit: wire.canEdit ?? false,
    canEditLocked: wire.canEditLocked ?? false,
    isOwner: wire.isOwner ?? false,
    archivedAt: wire.archivedAt ?? null,
    stateSince: wire.stateSince ?? null,
    hiddenKeys: wire.hiddenKeys ?? [],
    capture: wire.capture ?? null,
    approvedAmount: wire.approvedAmount ?? null,
    decision: wire.decision ?? null,
    observer: wire.observer ?? false,
    submittedBy: wire.submittedBy ?? null,
  };
}

export function mapApplicationListItem(
  wire: ApplicationListItemWire,
  lang: string,
): ApplicationListItem {
  return {
    id: wire.id,
    typeId: wire.typeId,
    typeName: resolveI18n(wire.typeName, lang),
    title: wire.title ?? null,
    state: mapState(wire.state, lang),
    gremiumId: wire.gremiumId ?? null,
    amount: wire.amount ?? null,
    approvedAmount: wire.approvedAmount ?? null,
    currency: wire.currency ?? null,
    createdAt: wire.createdAt,
    updatedAt: wire.updatedAt,
    archivedAt: wire.archivedAt ?? null,
    stateSince: wire.stateSince ?? null,
    observed: wire.observed ?? false,
  };
}

export function mapApplicationCreated(wire: ApplicationCreatedWire): ApplicationCreated {
  return { applicationId: wire.applicationId };
}

export function mapTimelineEvent(wire: TimelineEventOutWire, lang: string): TimelineEntry {
  const toState = mapState(wire.toState, lang);
  return {
    toStateId: wire.toStateId,
    toState,
    label: toState?.label ?? '',
    transitionLabel: wire.transitionLabel ? resolveI18n(wire.transitionLabel, lang) : null,
    actor: wire.actor ?? null,
    actorInfo: wire.actorInfo ?? null,
    at: wire.at,
    note: wire.note ?? null,
    voteId: wire.voteId ?? null,
    voteDeleted: wire.voteDeleted ?? false,
    decision: wire.decision ?? null,
    kind: wire.kind ?? 'status',
    forced: wire.forced === true,
    forceReason: wire.forceReason ?? null,
    outsideDecision: wire.outsideDecision ?? null,
    amountChange: wire.amountChange ?? null,
    order: wire.order ?? null,
    budgetSkipped: wire.budgetSkipped ?? null,
  };
}

/**
 * The file part of a message create: nothing without files, else the ids and the
 * token. A send without files keeps its old body, so an older server takes it.
 */
export function messageFiles(files: MessageFiles | undefined): MessageFiles {
  const ids = files?.attachmentIds ?? [];
  if (!ids.length) return {};
  return { attachmentIds: [...ids], draftToken: files?.draftToken ?? null };
}

export function mapComment(wire: CommentOutWire): ApplicationComment {
  return {
    id: wire.id,
    author: wire.author ?? null,
    authorKind: wire.authorKind,
    authorInfo: wire.authorInfo ?? null,
    body: wire.body,
    visibility: wire.visibility,
    isPublic: wire.visibility === 'public',
    isOwn: wire.isOwn ?? false,
    at: wire.at,
    editedAt: wire.editedAt ?? null,
    attachments: wire.attachments ?? [],
    mentions: wire.mentions ?? [],
  };
}

export function mapApplicationType(wire: ApplicationTypeListItemWire): ApplicationType {
  return {
    id: wire.id,
    name: wire.name,
    active: wire.active,
    hasBudget: wire.hasBudget,
    activeFormVersionId: wire.activeFormVersionId ?? null,
    key: wire.key ?? null,
    gremiumId: wire.gremiumId ?? null,
    groupId: wire.groupId ?? null,
    usable: wire.usable ?? true,
  };
}

export function mapTransition(wire: TransitionOutWire, lang: string): Transition {
  return {
    id: wire.id,
    fromStateId: wire.fromStateId,
    toStateId: wire.toStateId,
    label: resolveI18n(wire.label, lang),
    color: wire.color ?? null,
    addsToAgenda: wire.addsToAgenda === true,
    agendaGremiumId: wire.agendaGremiumId ?? null,
    allowsDecision: wire.allowsDecision === true,
    ...(wire.toTerminal ? { toTerminal: true as const } : {}),
    requiresAmount: wire.requiresAmount === true,
  };
}

/**
 * Resolve the backend diff maps into iterable lists that carry their key.
 *
 * A `null` diff passes through. The first version has no diff. The function
 * normalizes a missing sub-map to `{}`.
 */
export function mapDiff(wire: DataDiffWire | null | undefined): DataDiff | null {
  if (!wire) return null;
  return {
    added: Object.entries(wire.added ?? {}).map(([key, value]) => ({ key, value })),
    removed: Object.entries(wire.removed ?? {}).map(([key, value]) => ({ key, value })),
    changed: Object.entries(wire.changed ?? {}).map(([key, change]) => ({
      key,
      old: change.old,
      new: change.new,
    })),
  };
}

/** `scanned=true` only means "scan finished"; the download decides clean or finding. */
export function mapAttachment(wire: AttachmentOutWire): Attachment {
  return {
    id: wire.id,
    filename: wire.filename,
    mime: wire.mime,
    size: wire.size,
    scanned: wire.scanned,
    scanState: wire.scanned ? 'clean' : 'scanning',
    ...(wire.fieldKey ? { fieldKey: wire.fieldKey } : {}),
  };
}

export function mapSignedUrl(wire: SignedUrlOutWire): SignedUrl {
  return { url: wire.url, expiresIn: wire.expiresIn };
}

export function mapVersion(wire: VersionOutWire): ApplicationVersion {
  return {
    version: wire.version,
    data: wire.data ?? {},
    diff: mapDiff(wire.diff),
    changedKeys: wire.changedKeys ?? [],
    changedBy: wire.changedBy ?? null,
    changedByInfo: wire.changedByInfo ?? null,
    at: wire.at,
    typeChange: wire.typeChange ?? null,
  };
}

export function mapMeetingVote(wire: MeetingVoteOutWire): MeetingVote {
  return {
    id: wire.id,
    applicationId: wire.applicationId ?? null,
    agendaItemId: wire.agendaItemId ?? null,
    title: wire.title ?? null,
    question: wire.question ?? null,
    options: wire.options ?? [],
    status: wire.status,
    result: wire.result ?? null,
    counts: wire.counts ?? null,
    leading: wire.leading ?? null,
    closesAt: wire.closesAt ?? null,
    voted: wire.voted ?? 0,
    present: wire.present ?? 0,
    revealed: wire.revealed ?? true,
    failedReason: wire.failedReason ?? null,
    myBallot: wire.myBallot ?? null,
    majorityRule: wire.majorityRule ?? 'simple',
    secret: wire.secret ?? false,
    quorum: wire.quorum ?? null,
    openedAt: wire.openedAt ?? null,
    closedAt: wire.closedAt ?? null,
    guestsVote: wire.guestsVote ?? false,
    presentMembers: wire.presentMembers ?? null,
    presentGuests: wire.presentGuests ?? null,
    ...(wire.proposal ? { proposal: wire.proposal } : {}),
    ...(wire.repeatOfId ? { repeatOfId: wire.repeatOfId, attempt: wire.attempt ?? 2 } : {}),
    ...electionFields(wire),
  };
}

/**
 * The election fields of a vote, or the poll fields of a poll. A motion gets
 * none, so a motion keeps its former shape.
 */
export function electionFields(wire: ElectionFields): ElectionFields {
  if (wire.kind === 'poll') {
    return { kind: 'poll', poll: wire.poll ?? null, pollResult: wire.pollResult ?? null };
  }
  if (wire.kind === 'circular') return { kind: 'circular' };
  if (wire.kind !== 'election') return {};
  return {
    kind: 'election',
    election: wire.election ?? null,
    electionResult: wire.electionResult ?? null,
    parentVoteId: wire.parentVoteId ?? null,
    round: wire.round ?? 1,
  };
}

export function mapMeeting(wire: MeetingOutWire): Meeting {
  const canWrite = wire.canWrite ?? wire.canControl ?? false;
  return {
    id: wire.id,
    title: wire.title,
    date: wire.date ?? null,
    startTime: wire.startTime ?? null,
    endTime: wire.endTime ?? null,
    status: wire.status,
    activeApplicationId: wire.activeApplicationId ?? null,
    currentAgendaItemId: wire.currentAgendaItemId ?? null,
    currentAgendaItem: wire.currentAgendaItem ?? null,
    agendaItemCount: wire.agendaItemCount ?? 0,
    startedAt: wire.startedAt ?? null,
    closedAt: wire.closedAt ?? null,
    gremiumId: wire.gremiumId ?? null,
    gremiumName: wire.gremiumName ?? null,
    votes: (wire.votes ?? []).map(mapMeetingVote),
    protocolId: wire.protocolId ?? null,
    createdAt: wire.createdAt,
    protokollantId: wire.protokollantId ?? null,
    protokollantName: wire.protokollantName ?? null,
    isProtokollant: wire.isProtokollant ?? false,
    canControl: wire.canControl ?? canWrite,
    canManage: wire.canManage ?? false,
    canEdit: wire.canEdit ?? wire.canManage ?? false,
    canWrite,
    canManageVotes: wire.canManageVotes ?? false,
    canVote: wire.canVote ?? false,
    canFinalize: wire.canFinalize ?? false,
    canDelete: wire.canDelete ?? false,
    protocolFinal: wire.protocolFinal ?? false,
    keeperPeriods: wire.keeperPeriods ?? [],
    plannedHandover: wire.plannedHandover ?? null,
    publicJoin: wire.publicJoin ?? false,
    guestsMode: wire.guestsMode ?? 'watch',
    joinCode: wire.joinCode ?? null,
    admittedGuests: wire.admittedGuests ?? 0,
    pendingGuests: wire.pendingGuests ?? 0,
    presentCount: wire.presentCount ?? null,
    eligibleCount: wire.eligibleCount ?? null,
    presentSeats: wire.presentSeats ?? 0,
    guestsVoteAllowed: wire.guestsVoteAllowed ?? false,
    kind: wire.kind ?? 'ordinary',
    repeatOfId: wire.repeatOfId ?? null,
    location: wire.location ?? null,
    form: wire.form ?? 'presence',
    opensAt: wire.opensAt ?? null,
  };
}

export function mapMeetingPage(wire: MeetingPageWire): MeetingPage {
  return {
    items: (wire.items ?? []).map(mapMeeting),
    nextCursor: wire.nextCursor ?? null,
  };
}

export function mapProtocol(wire: ProtocolOutWire): Protocol {
  return {
    id: wire.id,
    meetingId: wire.meetingId,
    markdown: wire.markdown ?? '',
    status: wire.status,
    isFinal: wire.status === 'final',
    isLocked: wire.status !== 'draft',
    pdfUrl: wire.pdfUrl ?? null,
    publicPdfUrl: wire.publicPdfUrl ?? null,
    sentAt: wire.sentAt ?? null,
    isSent: wire.isSent ?? false,
    publicWithheld: wire.publicWithheld ?? false,
    gremiumProtocolsPublic: wire.gremiumProtocolsPublic ?? false,
    approvedAt: wire.approvedAt ?? null,
    approvedMeetingId: wire.approvedMeetingId ?? null,
    approvedMeetingTitle: wire.approvedMeetingTitle ?? null,
    approvedMeetingDate: wire.approvedMeetingDate ?? null,
    draftSentAt: wire.draftSentAt ?? null,
  };
}

/**
 * FE input → camelCase request body for `POST /applications`.
 *
 * The draft fields go out only with draft uploads: the server reads an empty list without a token
 * as "no drafts", but a token without ids is still valid.
 */
export function toApplicationCreateBody(input: NewApplication): ApplicationCreateBody {
  return {
    typeId: input.typeId,
    data: input.data,
    applicantEmail: input.applicantEmail ?? null,
    applicantName: input.applicantName ?? null,
    lang: input.lang,
    altcha: input.altcha ?? null,
    ...(input.attachmentIds?.length && input.draftToken
      ? { attachmentIds: input.attachmentIds, draftToken: input.draftToken }
      : {}),
    ...(input.predecessorId ? { predecessorId: input.predecessorId } : {}),
  };
}

/** Map a linked application of `GET /applications/{id}/links`. */
export function mapLinkedApplication(wire: LinkedApplicationWire, lang: string): LinkedApplication {
  return {
    id: wire.id,
    title: wire.title ?? null,
    state: mapState(wire.state, lang),
    createdAt: wire.createdAt,
    archived: wire.archived ?? false,
  };
}

/** Map `GET /applications/{id}/links`: the Vorgänger, the Folgeanträge and the history. */
export function mapApplicationLinks(wire: ApplicationLinksWire, lang: string): ApplicationLinks {
  const linked = (w: LinkedApplicationWire | null | undefined): LinkedApplication | null =>
    w ? mapLinkedApplication(w, lang) : null;
  return {
    predecessor: linked(wire.predecessor),
    successors: (wire.successors ?? []).map((w) => mapLinkedApplication(w, lang)),
    events: (wire.events ?? []).map((e) => ({
      action: e.action,
      at: e.at,
      actorInfo: e.actorInfo ?? null,
      predecessor: linked(e.predecessor),
    })),
    ...(wire.replaces ? { replaces: mapLinkedApplication(wire.replaces, lang) } : {}),
    ...(wire.replacedBy?.length
      ? { replacedBy: wire.replacedBy.map((w) => mapLinkedApplication(w, lang)) }
      : {}),
  };
}

/** Map a bulk target of `POST /bulk/applications/transitions`. */
export function mapBulkOption(wire: BulkTransitionOptionWire, lang: string): BulkTransitionOption {
  return {
    toStateId: wire.toStateId,
    label: resolveI18n(wire.label, lang),
    color: wire.color ?? null,
    approves: wire.approves === true,
    amounts: wire.amounts ?? [],
    applicationIds: wire.applicationIds ?? [],
  };
}
