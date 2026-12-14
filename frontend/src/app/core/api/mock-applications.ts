import type { HttpParams } from '@angular/common/http';
import type {
  AmendAmountBody,
  AmendAmountResult,
  ApplicantCandidate,
  ApplicationCapture,
  ApplicationDecision,
  ApplicationCreatedWire,
  ApplicationListItemWire,
  ApplicationOutWire,
  AttachmentOutWire,
  DecisionProposal,
  EffectiveForm,
  MeetingOutWire,
  Page,
  OnBehalfApplication,
  OutsideDecisionBody,
  ProblemDetail,
  StateOutWire,
  TimelineDecision,
  TimelineEventOutWire,
  TransitionOutWire,
  TypeChangePreview,
  TransitionResult,
  VersionOutWire,
} from './models';

/**
 * Demo applications of the mock backend (`?mock=1`) for the applications page. Dev and
 * tests only; the interceptor loads this module on first use.
 *
 * Sixteen applications over three months in five states, two types, some with an amount,
 * one archived, so the list shows its month groups, its status texts and its filters. The
 * state changes when a transition fires, and archive and delete act on the rows, so the
 * row menu and the detail header can be tried out.
 *
 * The detail gets a form with three sections (Vorhaben, Kosten, Kontakt), cost
 * positions with offers (one without comparison offers), a history of status changes
 * and versions, and an edit that makes a new version. A position without any offer
 * gives the 422 of the server. Three planned meetings of the Gremium serve the agenda
 * dialog; a fire with `meetingId` checks that the meeting is one of them.
 *
 * "Antrag erfassen": the row "Flyer für die Hochschulgruppen-Messe" was captured
 * on behalf of the applicant (per PDF). The search knows three accounts, and a capture
 * adds a new row in "Eingereicht" on top.
 */

/** The id prefix of the demo rows. The interceptor sends these paths here. */
export const DEMO_APP_PREFIX = 'a1000000-';

const TYPE_FUND = '11111111-1111-1111-1111-111111111111';
const TYPE_OTHER = '22222222-2222-2222-2222-222222222222';
const GREMIUM = 'g0000000-0000-0000-0000-000000000001';
const BUDGET = 'b1000000-0000-0000-0000-000000000012';
const FISCAL_YEAR = 'f1000000-0000-0000-0000-000000000001';

const STATES = {
  submitted: { id: '66666666-6666-6666-6666-666666666661', key: 'submitted', label: { de: 'Eingereicht', en: 'Submitted' }, color: '#4a90d9', editAllowed: true },
  review: { id: '66666666-6666-6666-6666-666666666662', key: 'review', label: { de: 'In Prüfung', en: 'In review' }, color: '#e8a33d', editAllowed: false },
  agenda: { id: '66666666-6666-6666-6666-666666666665', key: 'agenda', label: { de: 'Auf Tagesordnung', en: 'On the agenda' }, color: '#72a384', editAllowed: false, kind: 'vote' },
  approved: { id: '66666666-6666-6666-6666-666666666666', key: 'approved', label: { de: 'Bewilligt', en: 'Approved' }, color: '#3f8f5a', editAllowed: false, isApproved: true, isTerminal: true },
  rejected: { id: '66666666-6666-6666-6666-666666666664', key: 'rejected', label: { de: 'Abgelehnt', en: 'Rejected' }, color: '#c0392b', editAllowed: false, isDenied: true, isTerminal: true },
} satisfies Record<string, StateOutWire>;

type StateKey = keyof typeof STATES;

/** One manual transition of the demo flow. */
interface FlowStep {
  readonly id: string;
  readonly to: StateKey;
  readonly de: string;
  readonly en: string;
  readonly color?: string;
  readonly agenda?: boolean;
  readonly decision?: boolean;
}

/**
 * The manual transitions out of each state, as the flow of the demo defines them. A
 * transition into an accepted state takes a decision (approval with deviations).
 */
const FLOW: Readonly<Record<StateKey, readonly FlowStep[]>> = {
  submitted: [
    { id: '77777777-7777-7777-7777-777777777781', to: 'review', de: 'Prüfung beginnen', en: 'Start review' },
    { id: '77777777-7777-7777-7777-777777777782', to: 'rejected', de: 'Ablehnen', en: 'Reject', color: '#c0392b' },
  ],
  review: [
    { id: '77777777-7777-7777-7777-777777777783', to: 'agenda', de: 'Auf Tagesordnung setzen', en: 'Put on the agenda', color: '#72a384', agenda: true },
    { id: '77777777-7777-7777-7777-777777777784', to: 'submitted', de: 'Nachforderung stellen', en: 'Ask for more', color: '#e8a33d' },
    { id: '77777777-7777-7777-7777-777777777786', to: 'approved', de: 'Bewilligen', en: 'Approve', color: '#3f8f5a', decision: true },
    { id: '77777777-7777-7777-7777-777777777785', to: 'rejected', de: 'Ablehnen', en: 'Reject', color: '#c0392b' },
  ],
  agenda: [],
  approved: [],
  rejected: [],
};

interface DemoApp {
  readonly n: number;
  readonly title: string;
  readonly type: string;
  readonly state: StateKey;
  readonly amount: number | null;
  readonly created: string;
  readonly archived?: string;
  /** The answers after an edit. Until then `answers(d)` builds them. */
  readonly data?: Record<string, unknown>;
  /** The versions after the first edit of this session. */
  readonly versions?: readonly VersionOutWire[];
  /** Status changes fired in this session. */
  readonly events?: readonly TimelineEventOutWire[];
  /** Captured on behalf of the applicant. */
  readonly capture?: ApplicationCapture;
  /** The decision (approval with deviations). `approved` null means as requested. */
  readonly decision?: { readonly approved: number | null; readonly conditions: readonly string[]; readonly at: string; readonly viaVote?: boolean };
}

const DEMO: readonly DemoApp[] = [
  { n: 1, title: 'Zuschuss Kennenlernwochenende der Fachschaft Wirtschaft', type: TYPE_FUND, state: 'agenda', amount: 1340, created: '2026-09-29T10:25:00Z' },
  {
    n: 2,
    title: 'Flyer für die Hochschulgruppen-Messe',
    type: TYPE_FUND,
    state: 'submitted',
    amount: 395,
    created: '2026-09-25T15:05:00Z',
    capture: {
      capturedBy: { kind: 'principal', displayName: 'Clara Sachbearbeiterin' },
      capturedAt: '2026-09-25T15:05:00Z',
      receivedOn: '2026-09-23',
      intake: 'per PDF',
    },
  },
  { n: 3, title: 'Werkzeugkiste für die Fahrradwerkstatt', type: TYPE_OTHER, state: 'agenda', amount: 1765, created: '2026-09-22T08:40:00Z' },
  { n: 4, title: 'Lesung mit einer Autorin im Foyer', type: TYPE_FUND, state: 'review', amount: 1180, created: '2026-09-17T13:15:00Z' },
  { n: 5, title: 'Seminarreihe Nachhaltigkeit im Studium mit Referierenden und Verpflegung an drei Abenden', type: TYPE_FUND, state: 'submitted', amount: 2260, created: '2026-09-14T09:50:00Z' },
  { n: 6, title: 'Saatgut und Erde für den Campusgarten', type: TYPE_FUND, state: 'submitted', amount: 145, created: '2026-09-10T16:30:00Z' },
  { n: 7, title: 'Brandschutzhelfer-Kurs für Hochschulgruppen', type: TYPE_FUND, state: 'agenda', amount: 610, created: '2026-09-07T11:45:00Z' },
  { n: 8, title: 'Kamera für die Foto-AG', type: TYPE_OTHER, state: 'review', amount: 735, created: '2026-09-02T14:20:00Z' },
  { n: 9, title: 'Turnierbälle Hochschulsport Basketball', type: TYPE_FUND, state: 'review', amount: 455, created: '2026-08-28T10:35:00Z' },
  { n: 10, title: 'Banner für den Tag der offenen Tür', type: TYPE_FUND, state: 'approved', amount: 290, created: '2026-08-20T08:55:00Z' },
  { n: 11, title: 'Quizabend im Studierendencafé', type: TYPE_OTHER, state: 'review', amount: 175, created: '2026-08-13T18:10:00Z', archived: '2026-09-03T09:00:00Z' },
  { n: 12, title: 'Anreise zur Bundeskonferenz der Studierendenschaften', type: TYPE_OTHER, state: 'rejected', amount: 428.6, created: '2026-08-06T12:40:00Z' },
  { n: 13, title: 'Drucker für den Fachschaftsraum', type: TYPE_FUND, state: 'approved', amount: 349, created: '2026-07-30T09:20:00Z' },
  { n: 14, title: 'Bahnfahrt zur Gremienschulung', type: TYPE_OTHER, state: 'review', amount: 187.5, created: '2026-07-22T15:30:00Z' },
  { n: 15, title: 'Infoabend zum Auslandssemester', type: TYPE_OTHER, state: 'submitted', amount: null, created: '2026-07-15T10:45:00Z' },
  {
    n: 16,
    title: 'Beamer für den Seminarraum',
    type: TYPE_FUND,
    state: 'approved',
    amount: 820,
    created: '2026-07-03T13:05:00Z',
    decision: {
      approved: 700,
      conditions: [
        'Abrechnung mit allen Belegen bis 31.12.2026 beim AStA-Finanzreferat.',
        'Das STUPA wird auf dem Gerät als Förderer genannt.',
      ],
      at: '2026-07-09T14:05:00Z',
      viaVote: true,
    },
  },
];

/** The demo rows as they stand now. Transitions, archive and delete change them. */
let rows: readonly DemoApp[] = DEMO.map((d) => ({ ...d }));

const idOf = (n: number): string => `${DEMO_APP_PREFIX}0000-0000-0000-${String(n).padStart(12, '0')}`;
const byId = (id: string): DemoApp | undefined => rows.find((r) => idOf(r.n) === id);

/** Replace a demo row with a changed copy and return the copy. */
function replaceRow(d: DemoApp, patch: Partial<DemoApp>): DemoApp {
  const next = { ...d, ...patch };
  rows = rows.map((r) => (r === d ? next : r));
  return next;
}

/**
 * `localStorage['mockObserver'] = '1'` makes the demo person an observer of the second demo
 * row: the list marks it "Beobachtet" and its detail is the read-only observer view.
 */
const OBSERVED_ROW = 2;
function observes(d: DemoApp): boolean {
  try {
    return d.n === OBSERVED_ROW && localStorage.getItem('mockObserver') === '1';
  } catch {
    return false;
  }
}

function listItem(d: DemoApp): ApplicationListItemWire {
  return {
    id: idOf(d.n),
    typeId: d.type,
    title: d.title,
    state: STATES[d.state],
    gremiumId: GREMIUM,
    amount: d.amount === null ? null : d.amount.toFixed(2),
    approvedAmount: d.decision?.approved != null ? d.decision.approved.toFixed(2) : null,
    currency: 'EUR',
    createdAt: d.created,
    updatedAt: d.created,
    archivedAt: d.archived ?? null,
    stateSince: d.created,
    observed: observes(d),
  };
}

function detail(d: DemoApp): ApplicationOutWire {
  return {
    ...listItem(d),
    budgetId: BUDGET,
    fiscalYearId: FISCAL_YEAR,
    data: answers(d),
    version: versionsOf(d).length,
    lang: 'de',
    applicant: { name: 'Erika Beispiel', email: 'erika.beispiel@example.org', anonymized: false },
    canEdit: true,
    isOwner: false,
    hiddenKeys: [],
    capture: d.capture ?? null,
    decision: decisionOf(d),
    ...(observes(d)
      ? { applicant: null, canEdit: false, observer: true, submittedBy: 'Erika Beispiel' }
      : {}),
  };
}

/** The decision of a demo row, as the server sends it. */
function decisionOf(d: DemoApp): ApplicationDecision | null {
  const dec = d.decision;
  if (!dec) return null;
  const requested = d.amount === null ? null : d.amount.toFixed(2);
  const approved = dec.approved === null ? null : dec.approved.toFixed(2);
  return {
    requestedAmount: requested,
    approvedAmount: approved,
    amountDeviates: approved !== null && approved !== requested,
    conditions: dec.conditions,
    decidedAt: dec.at,
    voteId: dec.viaVote ? 'b1000000-0000-0000-0000-000000000016' : null,
    gremiumName: 'Studierendenparlament',
    meetingTitle: dec.viaVote ? '34. Sitzung' : null,
    agendaPosition: dec.viaVote ? 6 : null,
  };
}

/** The decision of a status change, for the timeline. */
function timelineDecision(d: DemoApp): TimelineDecision | null {
  const full = decisionOf(d);
  if (!full) return null;
  return {
    requestedAmount: full.requestedAmount,
    approvedAmount: full.approvedAmount,
    amountDeviates: full.amountDeviates,
    conditionCount: full.conditions.length,
  };
}

function matches(d: DemoApp, params: HttpParams): boolean {
  const states = params.getAll('state') ?? [];
  if (states.length && !states.includes(STATES[d.state].id)) return false;
  const type = params.get('type');
  if (type && d.type !== type) return false;
  const archived = params.get('archived') ?? 'false';
  if (archived === 'false' && d.archived) return false;
  if (archived === 'true' && !d.archived) return false;
  const q = params.get('q')?.trim().toLowerCase();
  if (q && !d.title.toLowerCase().includes(q)) return false;
  const min = params.get('amountMin');
  if (min && (d.amount ?? 0) < Number(min)) return false;
  const max = params.get('amountMax');
  if (max && (d.amount ?? 0) > Number(max)) return false;
  const from = params.get('createdFrom');
  if (from && d.created.slice(0, 10) < from) return false;
  const to = params.get('createdTo');
  if (to && d.created.slice(0, 10) > to) return false;
  return true;
}

function list(params: HttpParams): Page<ApplicationListItemWire> {
  const sort = params.get('sort') === 'amount' ? 'amount' : 'createdAt';
  const dir = params.get('order') === 'asc' ? 1 : -1;
  const hits = rows
    .filter((d) => matches(d, params))
    .sort((a, b) =>
      sort === 'amount'
        ? ((a.amount ?? 0) - (b.amount ?? 0)) * dir
        : a.created.localeCompare(b.created) * dir,
    );
  const limit = Number(params.get('limit') ?? 20);
  const offset = Number(params.get('offset') ?? 0);
  return {
    items: hits.slice(offset, offset + limit).map(listItem),
    total: hits.length,
    limit,
    offset,
  };
}

function transitions(d: DemoApp): readonly TransitionOutWire[] {
  return FLOW[d.state].map((t) => ({
    id: t.id,
    fromStateId: STATES[d.state].id,
    toStateId: STATES[t.to].id,
    label: { de: t.de, en: t.en },
    color: t.color ?? null,
    addsToAgenda: t.agenda === true,
    agendaGremiumId: t.agenda ? GREMIUM : null,
    allowsDecision: t.decision === true,
    requiresAmount: t.decision === true && d.amount !== null,
  }));
}

const ATTACHMENTS: readonly AttachmentOutWire[] = [
  { id: 'att10000-0000-0000-0000-000000000001', filename: 'Angebot_Jugendherberge.pdf', mime: 'application/pdf', size: 236_000, scanned: true },
  { id: 'att10000-0000-0000-0000-000000000002', filename: 'Angebot_Busunternehmen.pdf', mime: 'application/pdf', size: 171_000, scanned: true },
  { id: 'att10000-0000-0000-0000-000000000003', filename: 'Programm_Wochenende.png', mime: 'image/png', size: 127_000, scanned: false },
];

const DETAIL_PATH =
  /\/applications\/(a1000000-[^/]+)(?:\/(transitions|attachments|flow-states|form|timeline|versions|type-change))?$/;

/** The Antragsart "Projektantrag: QSM" of the demo types: a change to it misses two fields. */
const TYPE_QSM = '22222222-2222-2222-2222-222222222223';
const TYPE_NAMES: Readonly<Record<string, { readonly de: string; readonly en: string }>> = {
  [TYPE_FUND]: { de: 'Finanzantrag', en: 'Funding application' },
  [TYPE_OTHER]: { de: 'Sonstiger Antrag', en: 'Other application' },
  [TYPE_QSM]: { de: 'Projektantrag: QSM', en: 'Project application: QSM' },
};
const BACK_TRANSITION = 'tc000000-0000-0000-0000-000000000001';

/** `GET …/type-change?typeId=`: the demo preview (spec 001661). */
function typeChangePreview(d: DemoApp, typeId: string): TypeChangePreview {
  const sendBack = typeId === TYPE_QSM;
  const label = (de: string, en: string) => ({ de, en });
  return {
    typeId,
    carried: [
      { key: 'title', label: label('Titel', 'Title') },
      { key: 'description', label: label('Beschreibung', 'Description') },
      { key: 'event_date', label: label('Datum', 'Date') },
      ...(d.amount === null ? [] : [{ key: 'costs', label: label('Kostenaufstellung', 'Costs') }]),
    ],
    missing: sendBack
      ? [
          { key: 'funding', label: label('Förderhöhe', 'Funding') },
          { key: 'period', label: label('Projektzeitraum', 'Project period') },
        ]
      : [],
    dropped: [
      { key: 'entry_fee', label: label('Eintritt', 'Entry fee') },
      { key: 'iban', label: label('IBAN', 'IBAN') },
    ],
    transitions:
      sendBack && d.state !== 'submitted'
        ? [
            {
              id: BACK_TRANSITION,
              label: label('Zur Überarbeitung', 'Send back for changes'),
              toStateId: STATES.submitted.id,
              toStateLabel: STATES.submitted.label,
            },
          ]
        : [],
    possible: !sendBack || d.state !== 'submitted',
  };
}

/** `POST …/type-change`: a new version with the old and the new type, maybe sent back. */
function changeType(
  d: DemoApp,
  body: { readonly typeId?: string; readonly transitionId?: string | null; readonly note?: string | null },
): DemoApp {
  const typeId = body.typeId ?? d.type;
  const before = answers(d);
  const data = Object.fromEntries(
    Object.entries(before).filter(([key]) => key !== 'entry_fee' && key !== 'iban'),
  );
  const versions = versionsOf(d);
  const now = new Date().toISOString();
  const version: VersionOutWire = {
    version: versions.length + 1,
    data,
    diff: diffOf(before, data),
    changedBy: 'Demo Mitglied',
    changedByInfo: { kind: 'principal', displayName: 'Demo Mitglied' },
    at: now,
    typeChange: {
      fromTypeId: d.type,
      fromType: TYPE_NAMES[d.type] ?? null,
      toTypeId: typeId,
      toType: TYPE_NAMES[typeId] ?? null,
      fieldLabels: { entry_fee: { de: 'Eintritt', en: 'Entry fee' }, iban: { de: 'IBAN', en: 'IBAN' } },
    },
  };
  const changed = replaceRow(d, { type: typeId, data, versions: [...versions, version] });
  if (!body.transitionId) return changed;
  const event: TimelineEventOutWire = {
    fromStateId: STATES[changed.state].id,
    toStateId: STATES.submitted.id,
    toState: STATES.submitted,
    transitionLabel: { de: 'Zur Überarbeitung', en: 'Send back for changes' },
    actor: 'Demo Mitglied',
    actorInfo: { kind: 'principal', displayName: 'Demo Mitglied' },
    at: now,
    note: ['Nach dem Wechsel der Antragsart fehlen diese Pflichtangaben: Förderhöhe, Projektzeitraum.', body.note]
      .filter(Boolean)
      .join('\n\n'),
  };
  return replaceRow(changed, { events: [...(changed.events ?? []), event], state: 'submitted' });
}

/** GET of a demo path. `undefined`: not a path of this module. */
export function mockApplicationsGet(p: string, params: HttpParams): unknown {
  if (p.endsWith('/applications')) return list(params);
  const m = DETAIL_PATH.exec(p);
  const d = m ? byId(m[1]) : undefined;
  if (!m || !d) return undefined;
  switch (m[2]) {
    case 'transitions':
      return transitions(d);
    case 'attachments':
      return d.n % 2 === 1 ? ATTACHMENTS : [];
    case 'flow-states':
      return Object.values(STATES);
    case 'form':
      return DEMO_FORM;
    case 'timeline':
      return timelineOf(d);
    case 'versions':
      return versionsOf(d);
    case 'type-change':
      return typeChangePreview(d, params.get('typeId') ?? '');
    default:
      return detail(d);
  }
}

const MUTATION_PATH =
  /\/applications\/(a1000000-[^/]+)(?:\/(transition|archive|force-status|outside-decision|approved-amount|type-change))?$/;

/** A write to a demo row. `undefined`: not a path of this module. */
export function mockApplicationsWrite(method: string, p: string, body: unknown): unknown {
  const m = MUTATION_PATH.exec(p);
  const d = m ? byId(m[1]) : undefined;
  if (!m || !d) return undefined;
  if (method === 'DELETE' && !m[2]) {
    rows = rows.filter((r) => r !== d);
    return null;
  }
  if (method === 'PATCH' && !m[2]) {
    const data = (body as { data?: Record<string, unknown> } | null)?.data ?? {};
    const errors = positionErrors(data['costs']);
    if (errors.length) return { status: 422, problem: problem422(errors) } satisfies MockFailure;
    const before = answers(d);
    const versions = versionsOf(d);
    const nextData = { ...data };
    const version: VersionOutWire = {
      version: versions.length + 1,
      data: nextData,
      diff: diffOf(before, nextData),
      changedBy: 'Demo Mitglied',
      changedByInfo: { kind: 'principal', displayName: 'Demo Mitglied' },
      at: new Date().toISOString(),
    };
    const title = data['title'];
    const retitled = typeof title === 'string' && title.trim() ? { title: title.trim() } : {};
    return detail(replaceRow(d, { data: nextData, versions: [...versions, version], ...retitled }));
  }
  if (m[2] === 'archive') {
    const archived = method === 'POST' ? new Date().toISOString() : undefined;
    return detail(replaceRow(d, { archived }));
  }
  if (method === 'POST' && m[2] === 'transition') {
    const req =
      (body as {
        transitionId?: string;
        meetingId?: string | null;
        note?: string | null;
        decision?: DecisionProposal | null;
      } | null) ?? {};
    const t = FLOW[d.state].find((x) => x.id === req.transitionId);
    if (req.meetingId && !agendaMeetings().some((mt) => mt.id === req.meetingId)) {
      return {
        status: 422,
        problem: {
          ...problem422([{ field: 'meetingId', msg: 'The meeting is not planned.' }]),
          code: 'agenda_meeting_invalid',
        },
      } satisfies MockFailure;
    }
    const after = t ? fireTransition(d, t, req) : d;
    const result: TransitionResult = {
      newStateId: STATES[after.state].id,
      statusEventId: 'e1000000-0000-0000-0000-000000000001',
      dispatchedActions: [],
    };
    return result;
  }
  if (method === 'POST' && m[2] === 'outside-decision') {
    return outsideDecision(d, (body ?? {}) as OutsideDecisionBody);
  }
  if (method === 'POST' && m[2] === 'approved-amount') {
    return amendAmount(d, (body ?? {}) as AmendAmountBody);
  }
  if (method === 'POST' && m[2] === 'type-change') {
    return detail(changeType(d, (body ?? {}) as Parameters<typeof changeType>[1]));
  }
  if (method === 'POST' && m[2] === 'force-status') {
    const req = (body ?? {}) as {
      stateId?: string;
      reason?: string;
      note?: string | null;
      decision?: { approvedAmount: string | null; conditions: readonly string[] } | null;
    };
    const key = (Object.keys(STATES) as StateKey[]).find((k) => STATES[k].id === req.stateId);
    const event: TimelineEventOutWire | null = key
      ? {
          fromStateId: STATES[d.state].id,
          toStateId: STATES[key].id,
          toState: STATES[key],
          ...demoActor(),
          at: new Date().toISOString(),
          note: req.note ?? null,
          forced: true,
          forceReason: req.reason ?? null,
        }
      : null;
    const decision =
      key === 'approved' && req.decision
        ? {
            approved: req.decision.approvedAmount !== null ? Number(req.decision.approvedAmount) : null,
            conditions: req.decision.conditions,
            at: new Date().toISOString(),
          }
        : d.decision;
    const after =
      key && event ? replaceRow(d, { state: key, events: [...(d.events ?? []), event], decision }) : d;
    return {
      newStateId: STATES[after.state].id,
      statusEventId: 'e1000000-0000-0000-0000-000000000002',
      dispatchedActions: [],
    };
  }
  return undefined;
}

const demoActor = () => ({
  actor: 'Demo Mitglied',
  actorInfo: { kind: 'principal' as const, displayName: 'Demo Mitglied' },
});

/** `POST …/outside-decision`: fire the branch of the vote state of a demo row (spec 001600). */
function outsideDecision(d: DemoApp, req: OutsideDecisionBody): unknown {
  if (d.state !== 'agenda') {
    return {
      status: 409,
      problem: { type: 'about:blank', title: 'Conflict', status: 409, code: 'not_in_vote_state' },
    } satisfies MockFailure;
  }
  const to: StateKey = req.result === 'passed' ? 'approved' : 'rejected';
  const proposal = to === 'approved' ? req.decision : null;
  const decided = proposal
    ? replaceRow(d, {
        decision: {
          approved:
            proposal.approvedAmount !== null && Number(proposal.approvedAmount) !== d.amount
              ? Number(proposal.approvedAmount)
              : null,
          conditions: proposal.conditions,
          at: new Date().toISOString(),
        },
      })
    : d;
  const event: TimelineEventOutWire = {
    fromStateId: STATES[d.state].id,
    toStateId: STATES[to].id,
    toState: STATES[to],
    ...demoActor(),
    at: new Date().toISOString(),
    note: `outside:${req.result}`,
    decision: proposal ? timelineDecision(decided) : null,
    outsideDecision: {
      result: req.result,
      meetingDate: req.meetingDate,
      gremiumId: req.gremiumId,
      gremiumName: 'Studierendenparlament',
      yes: req.yes ?? null,
      no: req.no ?? null,
      abstain: req.abstain ?? null,
      meetingId: req.meetingId ?? null,
      meetingTitle: req.meetingId ? '34. Sitzung' : null,
    },
  };
  replaceRow(decided, { state: to, events: [...(decided.events ?? []), event] });
  return {
    newStateId: STATES[to].id,
    statusEventId: 'e1000000-0000-0000-0000-000000000003',
    dispatchedActions: [],
  } satisfies TransitionResult;
}

/** `POST …/approved-amount`: change the approval of a demo row (spec 001620). */
function amendAmount(d: DemoApp, req: AmendAmountBody): unknown {
  if (d.state !== 'approved') {
    return {
      status: 409,
      problem: { type: 'about:blank', title: 'Conflict', status: 409, code: 'application_not_approved' },
    } satisfies MockFailure;
  }
  const previous = d.decision?.approved ?? d.amount;
  const previousConditions = [...(d.decision?.conditions ?? [])];
  const conditions = [...(req.conditions ?? previousConditions)];
  const at = new Date().toISOString();
  const event: TimelineEventOutWire = {
    fromStateId: STATES[d.state].id,
    toStateId: STATES[d.state].id,
    toState: STATES[d.state],
    ...demoActor(),
    at,
    note: null,
    kind: 'amountChange',
    amountChange: {
      previousAmount: previous === null ? null : previous.toFixed(2),
      approvedAmount: req.approvedAmount,
      previousConditions,
      conditions,
      reason: req.reason,
      decisionDate: req.decisionDate,
      gremiumName: 'Studierendenparlament',
    },
  };
  replaceRow(d, {
    decision: { approved: Number(req.approvedAmount), conditions, at },
    events: [...(d.events ?? []), event],
  });
  return {
    previousAmount: previous === null ? null : previous.toFixed(2),
    approvedAmount: req.approvedAmount,
    previousConditions,
    conditions,
    decidedAt: at,
  } satisfies AmendAmountResult;
}

/** Fire transition `t` on a demo row: record the decision and the event, move the state. */
function fireTransition(
  d: DemoApp,
  t: FlowStep,
  req: {
    readonly meetingId?: string | null;
    readonly note?: string | null;
    readonly decision?: DecisionProposal | null;
  },
): DemoApp {
  const meeting = agendaMeetings().find((mt) => mt.id === req.meetingId);
  const proposal = t.decision ? req.decision : null;
  const decided = proposal
    ? replaceRow(d, {
        decision: {
          approved: proposal.approvedAmount !== null ? Number(proposal.approvedAmount) : null,
          conditions: proposal.conditions,
          at: new Date().toISOString(),
        },
      })
    : d;
  const event: TimelineEventOutWire = {
    fromStateId: STATES[decided.state].id,
    toStateId: STATES[t.to].id,
    toState: STATES[t.to],
    transitionLabel: { de: t.de, en: t.en },
    actor: 'Demo Mitglied',
    actorInfo: { kind: 'principal', displayName: 'Demo Mitglied' },
    at: new Date().toISOString(),
    note: [meeting?.title, req.note].filter(Boolean).join(' · ') || null,
    decision: proposal ? timelineDecision(decided) : null,
  };
  return replaceRow(decided, { events: [...(decided.events ?? []), event], state: t.to });
}

/** The accounts that the capture search knows. */
const ACCOUNTS: readonly ApplicantCandidate[] = [
  { id: 'p1000000-0000-0000-0000-000000000001', displayName: 'Anna Antrag', email: 'anna.antrag@example.org' },
  { id: 'p1000000-0000-0000-0000-000000000002', displayName: 'Anton Albers', email: 'anton.albers@example.org' },
  { id: 'p1000000-0000-0000-0000-000000000003', displayName: 'Bea Beispiel', email: 'bea@example.org' },
];

/** `GET /applications/on-behalf/applicants`: the accounts whose name or e-mail holds `q`. */
export function mockApplicantSearch(q: string): readonly ApplicantCandidate[] {
  const needle = q.trim().toLowerCase();
  return ACCOUNTS.filter((a) => `${a.displayName} ${a.email}`.toLowerCase().includes(needle));
}

/** `POST /applications/on-behalf`: a new row on top, captured by the demo member. */
export function mockCapture(body: OnBehalfApplication): ApplicationCreatedWire {
  const n = Math.max(...rows.map((r) => r.n)) + 1;
  const now = new Date().toISOString();
  const row: DemoApp = {
    n,
    title: String(body.data['title']),
    type: body.typeId,
    state: 'submitted',
    amount: null,
    created: now,
    data: { ...body.data },
    capture: {
      capturedBy: { kind: 'principal', displayName: 'Demo Mitglied' },
      capturedAt: now,
      receivedOn: body.receivedOn ?? null,
      intake: body.intake ?? null,
    },
  };
  rows = [row, ...rows];
  return { applicationId: idOf(n) };
}

/** Back to the start rows (tests). */
export function resetMockApplications(): void {
  rows = DEMO.map((d) => ({ ...d }));
}

/** A refused write: the interceptor answers with this status and problem. */
export interface MockFailure {
  readonly status: number;
  readonly problem: ProblemDetail;
}

/** True for a refused write of this module. */
export function isMockFailure(body: unknown): body is MockFailure {
  return typeof body === 'object' && body !== null && 'problem' in body && 'status' in body;
}

function problem422(errors: readonly { readonly field: string; readonly msg: string }[]): ProblemDetail {
  return {
    type: 'about:blank',
    title: 'Unprocessable Entity',
    status: 422,
    code: 'validation_error',
    detail: 'Invalid application data.',
    errors: [...errors],
  };
}

const OPTIONS_CATEGORY = [
  { value: 'event', label: { de: 'Veranstaltung', en: 'Event' } },
  { value: 'firstyear', label: { de: 'Erstsemester', en: 'First year' } },
  { value: 'culture', label: { de: 'Kultur', en: 'Culture' } },
];

/**
 * The form of the demo applications: three sections. The room question
 * sits mid-section, so a hidden room shows whether the next field moves up into its cell.
 */
const DEMO_FORM: EffectiveForm = {
  applicationTypeId: TYPE_FUND,
  formVersionId: 'f0000000-0000-0000-0000-0000000000f1',
  hasBudget: true,
  sections: [
    {
      key: 'plan',
      label: { de: 'Vorhaben', en: 'Project' },
      fields: [
        { key: 'title', type: 'text', label: { de: 'Titel', en: 'Title' }, required: true },
        { key: 'description', type: 'textarea', label: { de: 'Beschreibung', en: 'Description' }, required: true },
        { key: 'event_date', type: 'date', label: { de: 'Veranstaltungsdatum', en: 'Event date' } },
        { key: 'participants', type: 'number', label: { de: 'Erwartete Teilnehmende', en: 'Expected participants' } },
        { key: 'needs_room', type: 'checkbox', label: { de: 'Raum der Hochschule nötig', en: 'Needs a university room' } },
        {
          key: 'room',
          type: 'text',
          label: { de: 'Raum', en: 'Room' },
          visibleIf: { '==': [{ var: 'needs_room' }, true] },
        },
        {
          key: 'gremium',
          type: 'gremium_select',
          label: { de: 'Zuständiges Gremium', en: 'Responsible committee' },
          options: [{ value: GREMIUM, label: { de: 'Studierendenparlament', en: 'Studierendenparlament' } }],
        },
        { key: 'category', type: 'multiselect', label: { de: 'Kategorie', en: 'Category' }, options: OPTIONS_CATEGORY },
      ],
    },
    {
      key: 'costs_section',
      label: { de: 'Kosten', en: 'Costs' },
      fields: [
        { key: 'costs', type: 'positions', label: { de: 'Kostenaufstellung', en: 'Cost breakdown' }, required: true, validation: { minOffers: 2 } },
        { key: 'entry_fee', type: 'currency', label: { de: 'Eintritt je Person', en: 'Entry fee per person' } },
        {
          key: 'income',
          type: 'computed',
          label: { de: 'Einnahmen aus Eintritt', en: 'Income from entry fees' },
          compute: { '*': [{ var: 'entry_fee' }, { var: 'participants' }] },
        },
      ],
    },
    {
      key: 'contact',
      label: { de: 'Kontakt', en: 'Contact' },
      fields: [
        { key: 'payout_note', type: 'markdown', label: { de: 'Hinweis', en: 'Note' }, help: { de: 'Die Auszahlung geht an dieses Konto.', en: 'The payout goes to this account.' } },
        { key: 'iban', type: 'iban', label: { de: 'IBAN für die Auszahlung', en: 'IBAN for the payout' }, isPII: true },
      ],
    },
  ],
};

/** The form of the demo type "Finanzantrag", for the apply wizard of the mock API. */
export function demoForm(): EffectiveForm {
  return DEMO_FORM;
}

/** The cost positions of a demo amount: three positions with the fixed id that the server
 *  gives each one, the last without offers. */
function positionsFor(amount: number): readonly Record<string, unknown>[] {
  const a = Math.round(amount * 45) / 100;
  const b = Math.round(amount * 35) / 100;
  const c = Math.round((amount - a - b) * 100) / 100;
  return [
    {
      id: 'pos-1',
      label: 'Raummiete inkl. Reinigung',
      offers: [
        { label: 'Studierendenwerk', value: a, preferred: true },
        { label: 'Stadthalle', value: Math.round(a * 118) / 100, preferred: false },
        { label: 'Gemeindezentrum Nord', value: Math.round(a * 131) / 100, preferred: false },
      ],
    },
    {
      id: 'pos-2',
      label: 'Verpflegung',
      offers: [
        { label: 'Mensa-Catering', value: b, preferred: true },
        { label: 'https://www.baeckerei-am-campus.example/catering/angebote/sommerfest-2026',
          value: Math.round(b * 109) / 100, preferred: false },
      ],
    },
    {
      id: 'pos-3',
      label: 'Technik und Ton',
      noOffers: true,
      noOffersReason: 'Rahmenvertrag mit dem Technik-Team der Hochschule; andere Anbieter dürfen die Anlage nicht bedienen.',
      offers: [{ label: 'Technik-Team der Hochschule', value: c, preferred: true }],
    },
  ];
}

/** The answers of a demo application as the server stores them. */
function answers(d: DemoApp): Record<string, unknown> {
  if (d.data) return d.data;
  return {
    title: d.title,
    description:
      'Ein Abend zum Kennenlernen mit **Workshops**, Musik und Verpflegung.\n\nDer Antrag deckt Raum, Verpflegung und Technik.',
    event_date: '2026-10-16',
    participants: 120,
    gremium: GREMIUM,
    category: ['event', 'firstyear'],
    needs_room: false,
    ...(d.amount === null ? {} : { costs: positionsFor(d.amount) }),
    entry_fee: 3,
    iban: 'DE89 3704 0044 0532 0130 00',
  };
}

/** The versions: one, or two when the applicant changed the participants once. */
function versionsOf(d: DemoApp): readonly VersionOutWire[] {
  if (d.versions) return d.versions;
  const first: VersionOutWire = {
    version: 1,
    data: { ...answers(d), participants: 100 },
    diff: null,
    changedBy: 'applicant',
    changedByInfo: { kind: 'applicant' },
    at: d.created,
  };
  if (d.n % 3 === 0) return [first];
  return [
    first,
    {
      version: 2,
      data: answers(d),
      diff: { added: {}, removed: {}, changed: { participants: { old: 100, new: 120 } } },
      ...(d.n % 2
        ? { changedBy: null, changedByInfo: { kind: 'deleted' as const } }
        : { changedBy: 'applicant', changedByInfo: { kind: 'applicant' as const } }),
      at: new Date(new Date(d.created).getTime() + 26 * 3600_000).toISOString(),
    },
  ];
}

/** The way of a state through the demo flow, from the submission on. */
const PATH: Record<StateKey, readonly StateKey[]> = {
  submitted: ['submitted'],
  review: ['submitted', 'review'],
  agenda: ['submitted', 'review', 'agenda'],
  approved: ['submitted', 'review', 'agenda', 'approved'],
  rejected: ['submitted', 'rejected'],
};

/**
 * The actor of the i-th status change of the demo timeline: the applicant submits, a
 * member moves it on, the deadline cron fires the third step (`system:deadlines`).
 */
function actorOf(i: number): Pick<TimelineEventOutWire, 'actor' | 'actorInfo'> {
  if (i === 0) return { actor: 'applicant', actorInfo: { kind: 'applicant' } };
  if (i === 2) return { actor: 'system:deadlines', actorInfo: { kind: 'system', key: 'deadlines' } };
  return { actor: 'Mara Keller', actorInfo: { kind: 'principal', displayName: 'Mara Keller' } };
}

/** The status changes: the submission, the way to the start state, then this session. */
function timelineOf(d: DemoApp): readonly TimelineEventOutWire[] {
  const start = (d.events ?? []).length ? PATH[stateBefore(d)] : PATH[d.state];
  const base = new Date(d.created).getTime();
  const events: TimelineEventOutWire[] = start.map((key, i) => {
    const prev = i ? start[i - 1] : null;
    const t = prev ? FLOW[prev].find((x) => x.to === key) : undefined;
    return {
      fromStateId: prev ? STATES[prev].id : null,
      toStateId: STATES[key].id,
      toState: STATES[key],
      transitionLabel: t ? { de: t.de, en: t.en } : key === 'approved' ? { de: 'Bewilligen', en: 'Approve' } : null,
      ...actorOf(i),
      at: new Date(base + i * 2 * 86_400_000 + 3_600_000).toISOString(),
      note: null,
      decision: key === 'approved' && !(d.events ?? []).length ? timelineDecision(d) : null,
    };
  });
  return [...events, ...(d.events ?? [])];
}

/** The state before the first transition of this session. */
function stateBefore(d: DemoApp): StateKey {
  const first = d.events?.[0]?.fromStateId;
  return (Object.keys(STATES) as StateKey[]).find((k) => STATES[k].id === first) ?? d.state;
}

/** The changed keys between two answer sets, as the server's diff. */
function diffOf(
  before: Record<string, unknown>,
  after: Record<string, unknown>,
): NonNullable<VersionOutWire['diff']> {
  const afterEntries = Object.entries(after);
  const changed = afterEntries.filter(
    ([k, v]) => k in before && JSON.stringify(before[k]) !== JSON.stringify(v),
  );
  return {
    added: Object.fromEntries(afterEntries.filter(([k]) => !(k in before))),
    removed: Object.fromEntries(Object.entries(before).filter(([k]) => !(k in after))),
    changed: Object.fromEntries(changed.map(([k, v]) => [k, { old: before[k], new: v }])),
  };
}

/** The server's rule for a position without comparison offers: still one offer. */
function positionErrors(raw: unknown): readonly { readonly field: string; readonly msg: string }[] {
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((p: { noOffers?: boolean; offers?: unknown[] }, i) =>
    p?.noOffers === true && (!Array.isArray(p.offers) || p.offers.length < 1)
      ? [{ field: `costs[${i}]`, msg: 'needs at least 1 comparison offer(s)' }]
      : [],
  );
}

/** A local `YYYY-MM-DD`, `days` away from today. */
function dayFromToday(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** The planned meetings of the demo Gremium, for the agenda dialog. */
export function agendaMeetings(): readonly MeetingOutWire[] {
  const meeting = (n: number, title: string, days: number, items: number): MeetingOutWire => ({
    id: `d1000000-0000-0000-0000-00000000000${n}`,
    title,
    date: dayFromToday(days),
    startTime: '18:00:00',
    endTime: '21:00:00',
    status: 'planned',
    gremiumId: GREMIUM,
    gremiumName: 'Studierendenparlament',
    agendaItemCount: items,
    votes: [],
    createdAt: '2026-09-01T10:00:00Z',
  });
  return [
    meeting(1, '34. Sitzung des Studierendenparlaments', 6, 7),
    meeting(2, '35. Sitzung des Studierendenparlaments', 20, 6),
    meeting(3, 'Sondersitzung des Studierendenparlaments', 27, 1),
  ];
}
