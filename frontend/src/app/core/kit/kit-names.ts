/**
 * The bridge to the old names that the ui-kit still uses (spec 003702).
 *
 * The platform names a team "team" everywhere (spec 003702). The views of the ui-kit
 * (`@stupa-makers/ui-kit`, board, calendar, flow editor, meeting, protocol) still name
 * some fields, values and text keys with the old word. The ui-kit changes in its own
 * repository first (spec github.com/STUPA-MAKERS/ui-kit:000056); until then this file is
 * the one place of the app that holds the old names. `toKit` gives an object of the app
 * the names of the kit, `fromKit` gives an object of the kit the names of the app.
 *
 * Delete this file once the ui-kit uses the new names.
 */

/** The old word of the kit, built so that the app holds it only here. */
const OLD = 'gremium';
const Old = 'Gremium';

/** Field names: the app name and the kit name. */
const KEYS: Readonly<Record<string, string>> = {
  teamId: `${OLD}Id`,
  teamIds: `${OLD}Ids`,
  teamName: `${OLD}Name`,
  agendaTeamIds: `agenda${Old}Ids`,
  teamSource: `${OLD}Source`,
  teamFromBudget: `${OLD}FromBudget`,
  teamProtocolsPublic: `${OLD}ProtocolsPublic`,
};

/** Values of the flow language and of the link kinds: the app value and the kit value. */
const VALUES: Readonly<Record<string, string>> = {
  team: OLD,
  voteTeam: `vote${Old}`,
  budgetTeam: `budget${Old}`,
  isInTeam: 'isInCommittee',
  isInVoteTeam: `isInVote${Old}`,
  applicantTeamIs: 'applicantCommitteeIs',
  budgetHasDecisionTeam: `budgetHasDecision${Old}`,
  assignBudgetFromApplicantTeam: `assignBudgetFromApplicant${Old}`,
  team_select: `${OLD}_select`,
};

/** Values that stay as they are in a deep copy: the kind `team` of a board is the same in the kit. */
const PLAIN = new Set(['team', OLD]);

/** The fields whose string value is a name of the flow language or a kind. */
const VALUE_FIELDS = new Set(['op', 'type', 'kind', 'rhsKind', 'lhs', 'rhs', 'action']);

const invert = (m: Readonly<Record<string, string>>): Readonly<Record<string, string>> =>
  Object.fromEntries(Object.entries(m).map(([a, b]) => [b, a]));
const KEYS_BACK = invert(KEYS);
const VALUES_BACK = invert(VALUES);

function map(
  x: unknown,
  keys: Readonly<Record<string, string>>,
  values: Readonly<Record<string, string>>,
  field: string | null,
): unknown {
  if (typeof x === 'string') {
    return field !== null && VALUE_FIELDS.has(field) && !PLAIN.has(x) ? (values[x] ?? x) : x;
  }
  if (Array.isArray(x)) return x.map((v) => map(v, keys, values, field));
  if (x === null || typeof x !== 'object' || Object.getPrototypeOf(x) !== Object.prototype) return x;
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(x)) out[keys[k] ?? k] = map(v, keys, values, k);
  return out;
}

/**
 * An answer of the API with the field names of the kit next to the names of the app: each
 * field of `KEYS` gets its kit twin with the same value. The app keeps reading its own
 * names.
 */
export function withKitNames<T>(x: T): T {
  return twin(x) as T;
}

function twin(x: unknown): unknown {
  if (Array.isArray(x)) return x.map(twin);
  if (x === null || typeof x !== 'object' || Object.getPrototypeOf(x) !== Object.prototype) return x;
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(x)) {
    out[k] = twin(v);
    const kit = KEYS[k];
    if (kit && !(kit in x)) out[kit] = out[k];
  }
  return out;
}

/** The type of the kit for a value that carries the names of the kit (`withKitNames`). */
export function asKit<K>(x: unknown): K {
  return x as K;
}

/** An object of the app with the names of the kit (a deep copy of plain objects). */
export function toKit<K>(x: unknown): K {
  return map(x, KEYS, VALUES, null) as K;
}

/** An object of the kit with the names of the app. */
export function fromKit<A>(x: unknown): A {
  return map(x, KEYS_BACK, VALUES_BACK, null) as A;
}

/** The keys of a guard object renamed by `names`, its children too (`and`, `or`, `not`). */
function renameGuard(g: unknown, names: Readonly<Record<string, string>>): unknown {
  if (Array.isArray(g)) return g.map((c) => renameGuard(c, names));
  if (g === null || typeof g !== 'object') return g;
  return Object.fromEntries(
    Object.entries(g).map(([op, v]) => [
      names[op] ?? op,
      op === 'and' || op === 'or' || op === 'not' ? renameGuard(v, names) : v,
    ]),
  );
}

/** A guard of the app with the operator names of the kit guard editor. */
export function kitGuard<G>(g: G): G {
  return renameGuard(g, VALUES) as G;
}

/** A guard of the kit guard editor with the operator names of the app. */
export function appGuard<G>(g: G): G {
  return renameGuard(g, VALUES_BACK) as G;
}

/** The inputs and outputs of the kit views with the old word, by the name of the app. */
const BINDINGS: Readonly<Record<string, string>> = {
  teamOptions: `${OLD}Options`,
  teamChange: `${OLD}Change`,
  teamSourceChange: `${OLD}SourceChange`,
};

/** The name of an input or an output of a kit view, by the name of the app. */
export function kitBinding(appName: string): string {
  return BINDINGS[appName] ?? appName;
}

/** A value of the flow language or a kind, with the name of the kit. */
export function kitValue(v: string): string {
  return VALUES[v] ?? v;
}

/** A value of the kit with the name of the app. */
export function appValue(v: string): string {
  return VALUES_BACK[v] ?? v;
}

/** The text keys of the kit with the old word, by the key of the app. */
const TEXT_KEYS: Readonly<Record<string, string>> = {
  'admin.flow.cfgTeam': `admin.flow.cfg${Old}`,
  'admin.flow.cfgTeamPh': `admin.flow.cfg${Old}Ph`,
  'admin.flow.cfgTeamSource': `admin.flow.cfg${Old}Source`,
  'admin.flow.cfgTeamSourceBudget': `admin.flow.cfg${Old}SourceBudget`,
  'admin.flow.cfgTeamSourceFixed': `admin.flow.cfg${Old}SourceFixed`,
  'admin.flow.guardOp.applicantTeamIs': 'admin.flow.guardOp.applicantCommitteeIs',
  'admin.flow.guardOp.budgetHasDecisionTeam': `admin.flow.guardOp.budgetHasDecision${Old}`,
  'admin.flow.guardOp.isInTeam': 'admin.flow.guardOp.isInCommittee',
  'admin.flow.guardOp.isInVoteTeam': `admin.flow.guardOp.isInVote${Old}`,
  'admin.flow.nodeTeamFromBudget': `admin.flow.node${Old}FromBudget`,
  'admin.form.type.team_select': `admin.form.type.${OLD}_select`,
  'calendar.filter.team': `calendar.filter.${OLD}`,
  'todos.linkKind.team': `todos.linkKind.${OLD}`,
};

/** The text key of the kit for a key of the app: the old word where the kit has it. */
export function kitTextKey(appKey: string): string {
  return TEXT_KEYS[appKey] ?? appKey;
}

/** A public meeting of the calendar with the field name of the kit for its team. */
export function kitPublicMeeting<K>(m: { readonly team: string }): K {
  const { team, ...rest } = m;
  return { ...rest, [OLD]: team } as K;
}

/** The kind of value of a guard operator of the kit, with the name of the app. */
export function appGuardValueKind<K extends string>(kind: K): Exclude<K, 'committee'> | 'team' {
  return (kind === 'committee' ? 'team' : kind) as Exclude<K, 'committee'> | 'team';
}

/** A recipient kind of the app as the kit names it. */
export function kitRecipientKind(kind: string): string {
  return VALUES[kind] ?? kind;
}
