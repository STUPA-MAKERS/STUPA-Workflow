/**
 * The wire shapes of the team API (`/api/teams`, `/api/roles`) and their mapping to the
 * rows of the admin pages. The admin pages keep their own row shape (`Team`,
 * `TeamRole`), so the pages need no change until the new team pages replace them.
 */
import type { I18nMap, Uuid } from '@core/api/models';
import type { Role, RoleTerms, Team, TeamRole } from './admin.models';

/** `TeamOut`, the fields that the admin rows read. */
export interface TeamWire {
  readonly id: Uuid;
  readonly name: string;
  readonly memberCount: number;
  readonly features: readonly string[];
  readonly defaultLang: string;
  readonly cdVariantId: Uuid | null;
  readonly isRoot?: boolean;
}

/** `RoleOut`. */
export interface RoleWire {
  readonly id: Uuid;
  readonly teamId: Uuid;
  readonly key: string;
  readonly name: I18nMap;
  /** Null: the caller may not read the permissions of a role of the root team (spec 003909). */
  readonly permissions: readonly string[] | null;
  readonly protected: boolean;
  readonly source: RoleTerms['source'];
  readonly holderLimit: number | null;
  readonly termEndDay: number | null;
  readonly termEndMonth: number | null;
}

/** The terms of a role of the wire (spec 003504, 003505, 003512). */
function termsOf(r: RoleWire): RoleTerms {
  return {
    source: r.source,
    holderLimit: r.holderLimit ?? null,
    termEndDay: r.termEndDay ?? null,
    termEndMonth: r.termEndMonth ?? null,
  };
}

/** `TeamMemberOut`. */
export interface TeamMemberWire {
  readonly principalId: Uuid;
  readonly displayName: string | null;
  readonly email: string | null;
  readonly roleId: Uuid;
}

/** A team as a row of the admin pages. */
export function teamRow(t: TeamWire): Team {
  return {
    id: t.id,
    name: t.name,
    cdVariantId: t.cdVariantId,
    defaultLang: t.defaultLang,
    memberCount: t.memberCount,
    allowVoteDelegation: false,
    isRoot: !!t.isRoot,
  };
}

/** A role of the root team as a row of the page "Rollen": its name is the label. */
export function globalRole(r: RoleWire): Role {
  return { id: r.id, key: r.key, label: r.name, permissions: r.permissions ?? [], terms: termsOf(r) };
}

/** A role of a team as a row of the role pages; a protected role is a forced one. */
export function roleRow(r: RoleWire): TeamRole {
  return {
    id: r.id,
    teamId: r.teamId,
    key: r.key,
    name: r.name,
    forced: r.protected,
    permissions: r.permissions ?? [],
    terms: termsOf(r),
  };
}

/** The fields of `RolePatch` for the source and the terms of a role. */
export function termsBody(
  terms: RoleTerms,
): Pick<RoleWire, 'source' | 'holderLimit' | 'termEndDay' | 'termEndMonth'> {
  return {
    source: terms.source,
    holderLimit: terms.holderLimit,
    termEndDay: terms.termEndDay,
    termEndMonth: terms.termEndMonth,
  };
}
