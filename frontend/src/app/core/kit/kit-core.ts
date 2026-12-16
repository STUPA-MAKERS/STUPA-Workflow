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
  return Object.fromEntries(
    Object.entries(x).flatMap(([k, v]) => {
      const value = twin(v);
      const kit = KEYS[k];
      return kit && !(kit in x) ? [[k, value], [kit, value]] : [[k, value]];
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
