/**
 * The values of the own page of a team in the Verwaltung (spec 003598): the flat form value
 * of the kit form, and the bodies of `/api/teams` that a save sends.
 */
import type { Uuid } from '@core/api/models';
import type {
  Team,
  TeamCreate,
  TeamFeature,
  TeamMeetingSettings,
  TeamPatch,
} from '@core/api/teams.service';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import type { TeamDefaults } from '../../admin.models';

/** The largest lead time in minutes that the server accepts (30 days). */
export const MAX_DELEGATION_LEAD_MINUTES = 60 * 24 * 30;
/** The limits of `delegationMaxPerDelegate` (`MAX_DELEGATIONS_PER_DELEGATE` of the backend). */
export const MAX_DELEGATIONS_PER_DELEGATE = 20;
export const DEFAULT_DELEGATIONS_PER_DELEGATE = 2;
/** The features of a team, in the order of spec 003515. */
export const TEAM_FEATURES: readonly TeamFeature[] = ['meetings', 'substitutes', 'board', 'info', 'calendar'];

/** The lead time of a delegation: empty or invalid gives 0, else whole minutes from 0 to 30 days. */
export function delegationLeadOf(value: unknown): number {
  const n = Math.round(Number(value));
  return Number.isFinite(n) ? Math.min(MAX_DELEGATION_LEAD_MINUTES, Math.max(0, n)) : 0;
}

/** The most delegations per person: empty or invalid gives the default, else 1 to 20. */
export function delegationMaxOf(value: unknown): number {
  const n = Math.round(Number(value));
  return Number.isFinite(n) && String(value ?? '').trim() !== ''
    ? Math.min(MAX_DELEGATIONS_PER_DELEGATE, Math.max(1, n))
    : DEFAULT_DELEGATIONS_PER_DELEGATE;
}

/** A percent field: empty or invalid gives `null`, else a whole percent from 0 to 100. */
export function percentOrNull(value: unknown): number | null {
  if (value === null || value === undefined || String(value).trim() === '') return null;
  const n = Math.round(Number(value));
  return Number.isFinite(n) ? Math.min(100, Math.max(0, n)) : null;
}

/** A count field: empty or invalid gives `null`, else a whole number from 1. */
function countOrNull(value: unknown): number | null {
  if (value === null || value === undefined || String(value).trim() === '') return null;
  const n = Math.round(Number(value));
  return Number.isFinite(n) && n >= 1 ? n : null;
}

/** Split the recipient text into addresses. A newline, a comma or a semicolon separates. */
export function parseRecipients(raw: unknown): readonly string[] {
  return String(raw ?? '')
    .split(/[\n,;]+/)
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

/** The meeting settings of a team that has none yet: the defaults of new teams (spec 000906). */
export function settingsOfDefaults(d: TeamDefaults | null): TeamMeetingSettings {
  return {
    chairRoleId: null,
    termStartMonth: 10,
    protocolsPublic: false,
    guestsMayVote: d?.guestsMayVote ?? false,
    allowVoteDelegation: d?.allowVoteDelegation ?? false,
    delegationLeadMinutes: d?.delegationLeadMinutes ?? 0,
    delegationAllowExternal: false,
    delegationMaxPerDelegate: d?.delegationMaxPerDelegate ?? DEFAULT_DELEGATIONS_PER_DELEGATE,
    delegationInElections: false,
    quorumPercent: d?.quorumPercent ?? null,
    quorumMinPresent: null,
    repeatQuorumPercent: d?.repeatQuorumPercent ?? null,
  };
}

/** The form value of a team, its meeting settings and its extra protocol recipients. */
export function teamValue(
  team: Pick<Team, 'name' | 'parentId' | 'features' | 'defaultLang' | 'cdVariantId'>,
  settings: TeamMeetingSettings,
  recipients: readonly string[],
): FormValue {
  return {
    name: team.name,
    parentId: team.parentId ?? '',
    features: [...team.features],
    defaultLang: team.defaultLang,
    cdVariantId: team.cdVariantId ?? '',
    chairRoleId: settings.chairRoleId ?? '',
    termStartMonth: String(settings.termStartMonth),
    protocolsPublic: settings.protocolsPublic,
    guestsMayVote: settings.guestsMayVote,
    allowVoteDelegation: settings.allowVoteDelegation,
    delegationLeadMinutes: settings.delegationLeadMinutes,
    delegationAllowExternal: settings.delegationAllowExternal,
    delegationMaxPerDelegate: settings.delegationMaxPerDelegate,
    delegationInElections: settings.delegationInElections,
    quorumPercent: settings.quorumPercent,
    quorumMinPresent: settings.quorumMinPresent,
    repeatQuorumPercent: settings.repeatQuorumPercent,
    mailRecipients: recipients.join('\n'),
  };
}

/** The features of a form value. */
export function featuresOf(v: FormValue): readonly TeamFeature[] {
  const on = Array.isArray(v['features']) ? (v['features'] as readonly string[]) : [];
  return TEAM_FEATURES.filter((f) => on.includes(f));
}

/** The team has `meetings` on in the form value. */
export function meetingsOn(v: FormValue): boolean {
  return featuresOf(v).includes('meetings');
}

function idOrNull(value: unknown): Uuid | null {
  return typeof value === 'string' && value ? value : null;
}

/** The body of `POST /teams`. */
export function createBody(v: FormValue): TeamCreate {
  return {
    name: String(v['name'] ?? '').trim(),
    parentId: idOrNull(v['parentId']),
    features: featuresOf(v),
    defaultLang: String(v['defaultLang'] ?? 'de'),
    cdVariantId: idOrNull(v['cdVariantId']),
  };
}

/** The meeting settings of a form value (`PATCH /teams/{id}/meeting-settings`). */
export function settingsBody(v: FormValue): TeamMeetingSettings {
  const quorumPercent = percentOrNull(v['quorumPercent']);
  const allow = v['allowVoteDelegation'] === true;
  return {
    chairRoleId: idOrNull(v['chairRoleId']),
    termStartMonth: Number(v['termStartMonth']) || 10,
    protocolsPublic: v['protocolsPublic'] === true,
    guestsMayVote: quorumPercent === null && v['guestsMayVote'] === true,
    allowVoteDelegation: allow,
    delegationLeadMinutes: delegationLeadOf(v['delegationLeadMinutes']),
    delegationAllowExternal: allow && v['delegationAllowExternal'] === true,
    delegationMaxPerDelegate: delegationMaxOf(v['delegationMaxPerDelegate']),
    delegationInElections: allow && v['delegationInElections'] === true,
    quorumPercent,
    quorumMinPresent: countOrNull(v['quorumMinPresent']),
    repeatQuorumPercent: percentOrNull(v['repeatQuorumPercent']),
  };
}

/** The keys whose value differs between two objects. */
function changed<T extends object>(from: T, to: T): Partial<T> {
  return Object.fromEntries(
    Object.entries(to).filter(([key, value]) => JSON.stringify(from[key as keyof T]) !== JSON.stringify(value)),
  ) as Partial<T>;
}

/** What a save of a stored team sends: only the parts that changed. */
export interface TeamChange {
  readonly team: TeamPatch;
  /** `null`: the team has no meetings, or nothing changed. */
  readonly settings: Partial<TeamMeetingSettings> | null;
  /** `null`: the recipients did not change, or the team has no meetings. */
  readonly recipients: readonly string[] | null;
}

/** The change from the stored value `start` to the typed value `now`. */
export function teamChange(start: FormValue, now: FormValue): TeamChange {
  const team = changed(createBody(start), createBody(now));
  if (!meetingsOn(now)) return { team, settings: null, recipients: null };
  const settings = changed(settingsBody(start), settingsBody(now));
  const before = parseRecipients(start['mailRecipients']);
  const after = parseRecipients(now['mailRecipients']);
  return {
    team,
    settings: Object.keys(settings).length ? settings : null,
    recipients: JSON.stringify(before) === JSON.stringify(after) ? null : after,
  };
}

/** The change has something to send. */
export function hasChange(c: TeamChange): boolean {
  return Object.keys(c.team).length > 0 || c.settings !== null || c.recipients !== null;
}

/** The ids of a team and of each team below it. */
function withBelow(teams: readonly Team[], id: Uuid): ReadonlySet<Uuid> {
  const children = teams.filter((t) => t.parentId === id);
  return new Set([id, ...children.flatMap((c) => [...withBelow(teams, c.id)])]);
}

/**
 * The teams that can be the parent of a team: each team but the team itself and the teams
 * below it (spec 003530). For a new team (`id` null), each team.
 */
export function parentChoices(teams: readonly Team[], id: Uuid | null): readonly Team[] {
  if (!id) return teams;
  const below = withBelow(teams, id);
  return teams.filter((t) => !below.has(t.id));
}

/** One team of the list with its depth below the top. */
export interface TreeRow {
  readonly team: Team;
  readonly depth: number;
}

/** The teams with each child right below its parent; a team whose parent is not listed is a top. */
export function treeOrder(teams: readonly Team[]): readonly TreeRow[] {
  const ids = new Set(teams.map((t) => t.id));
  const parentOf = (t: Team): Uuid | null => (t.parentId && ids.has(t.parentId) ? t.parentId : null);
  const below = (parent: Uuid | null, depth: number): readonly TreeRow[] =>
    teams
      .filter((t) => parentOf(t) === parent)
      .flatMap((team) => [{ team, depth }, ...below(team.id, depth + 1)]);
  return below(null, 0);
}
