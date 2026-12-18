/**
 * The part of the bridge to the old names of the ui-kit that the first page load needs
 * (spec 003702): the field names of the API answers (`kitNamesInterceptor`) and the text
 * keys of the kit (`UI_KIT_APP_KEYS`). The rest is in `kit-names.ts`. Delete both once the
 * ui-kit uses the new names.
 */

/** The old word of the kit, built so that the app holds it only here. */
export const OLD = 'gremium';
export const Old = 'Gremium';

/** Field names: the app name and the kit name. */
export const KEYS: Readonly<Record<string, string>> = {
  teamId: `${OLD}Id`,
  teamIds: `${OLD}Ids`,
  teamName: `${OLD}Name`,
  agendaTeamIds: `agenda${Old}Ids`,
  teamSource: `${OLD}Source`,
  teamFromBudget: `${OLD}FromBudget`,
  teamProtocolsPublic: `${OLD}ProtocolsPublic`,
};

/** The same pairs, read from the second word to the first. */
export const invert = (m: Readonly<Record<string, string>>): Readonly<Record<string, string>> =>
  Object.fromEntries(Object.entries(m).map(([a, b]) => [b, a]));

/** Field names: the kit name and the app name. */
export const KEYS_BACK = invert(KEYS);

/**
 * An answer of the API with the field names of the kit next to the names of the app: each
 * field of `KEYS` gets its kit twin with the same value. The app keeps reading its own
 * names, and the name of the app wins: a twin that the object already has gets the value
 * of the app field again, so a change of the app field never leaves an old twin.
 */
export function withKitNames<T>(x: T): T {
  return walk(x, true) as T;
}

/**
 * A value without the field names of the kit, at each depth. A request body goes through
 * it, so no write sends a name of the kit to the server (spec 003702).
 */
export function withoutKitNames<T>(x: T): T {
  return walk(x, false) as T;
}

/**
 * A deep copy of the plain objects of `x`. With `twins` a kit name leaves only where its
 * app name is present, and each app name gets its twin. Without, each kit name leaves.
 */
function walk(x: unknown, twins: boolean): unknown {
  if (Array.isArray(x)) return x.map((v) => walk(v, twins));
  if (x === null || typeof x !== 'object' || Object.getPrototypeOf(x) !== Object.prototype) return x;
  return Object.fromEntries(
    Object.entries(x)
      .filter(([k]) => !(twins ? (KEYS_BACK[k] ?? '') in x : k in KEYS_BACK))
      .flatMap(([k, v]) => {
        const value = walk(v, twins);
        const kit = twins && KEYS[k];
        return kit ? [[k, value], [kit, value]] : [[k, value]];
      }),
  );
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
