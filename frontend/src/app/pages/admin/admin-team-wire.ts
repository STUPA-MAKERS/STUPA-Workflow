/**
 * The wire shapes of the team API (`/api/teams`, `/api/roles`) and their mapping to the
 * rows of the admin pages. The admin pages keep their own row shape (`Gremium`,
 * `GremiumRole`), so the pages need no change until the new team pages replace them.
 */
import type { I18nMap, Uuid } from '@core/api/models';
import type { Gremium, GremiumRole, GremiumUpdateBody } from './admin.models';

/** `TeamOut`, the fields that the admin rows read. */
export interface TeamWire {
  readonly id: Uuid;
  readonly name: string;
  readonly memberCount: number;
  readonly features: readonly string[];
  readonly defaultLang: string;
  readonly cdVariantId: Uuid | null;
}

/** `TeamMeetingSettingsOut`. */
export interface TeamMeetingSettingsWire {
  readonly chairRoleId: Uuid | null;
  readonly termStartMonth: number;
  readonly protocolsPublic: boolean;
  readonly guestsMayVote: boolean;
  readonly allowVoteDelegation: boolean;
  readonly delegationLeadMinutes: number;
  readonly delegationAllowExternal: boolean;
  readonly delegationMaxPerDelegate: number;
  readonly delegationInElections: boolean;
  readonly quorumPercent: number | null;
  readonly quorumMinPresent: number | null;
  readonly repeatQuorumPercent: number | null;
}

/** `RoleOut`. */
export interface RoleWire {
  readonly id: Uuid;
  readonly teamId: Uuid;
  readonly key: string;
  readonly name: I18nMap;
  readonly permissions: readonly string[];
  readonly protected: boolean;
}

/** `TeamMemberOut`. */
export interface TeamMemberWire {
  readonly principalId: Uuid;
  readonly displayName: string | null;
  readonly email: string | null;
  readonly roleId: Uuid;
}

/** The features of a team that the admin page makes: a team with meetings (spec 003533). */
export const MEETING_TEAM_FEATURES: readonly string[] = ['meetings', 'substitutes', 'board', 'info', 'calendar'];

const SETTING_KEYS = [
  'chairRoleId',
  'termStartMonth',
  'protocolsPublic',
  'guestsMayVote',
  'allowVoteDelegation',
  'delegationLeadMinutes',
  'delegationAllowExternal',
  'delegationMaxPerDelegate',
  'delegationInElections',
  'quorumPercent',
  'quorumMinPresent',
  'repeatQuorumPercent',
] as const;

/** A team with its meeting settings as a row of the admin page. */
export function teamRow(t: TeamWire, m: TeamMeetingSettingsWire | null): Gremium {
  return {
    id: t.id,
    name: t.name,
    cdVariantId: t.cdVariantId,
    defaultLang: t.defaultLang,
    memberCount: t.memberCount,
    allowVoteDelegation: m?.allowVoteDelegation ?? false,
    ...(m ?? {}),
  };
}

/** The meeting settings in a body of the admin dialog. */
export function meetingSettingsOf(body: GremiumUpdateBody): Partial<TeamMeetingSettingsWire> {
  const out: Record<string, unknown> = {};
  for (const k of SETTING_KEYS) if (body[k] !== undefined) out[k] = body[k];
  return out as Partial<TeamMeetingSettingsWire>;
}

/** A role of a team as a row of the role pages; a protected role is a forced one. */
export function roleRow(r: RoleWire): GremiumRole {
  return {
    id: r.id,
    gremiumId: r.teamId,
    key: r.key,
    name: r.name,
    forced: r.protected,
    permissions: r.permissions,
  };
}
