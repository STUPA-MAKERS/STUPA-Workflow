/**
 * The mock of "Rechte entziehen" for the admin API in mock mode.
 *
 * It mirrors `backend/app/modules/admin/principal_revoke.py`: the revoke clears the OIDC
 * groups of a person, and with them each membership that an OIDC mapping gives.
 */
import type { I18nMap } from '@core/api/models';
import type {
  AdminPrincipal,
  OidcMapping,
  PrincipalFilters,
  RevokePreview,
  RevokeRequest,
  RevokeResult,
} from './admin.models';

/** A person who has not logged in since February and still has groups. */
export const MOCK_REVOKE_PRINCIPAL: AdminPrincipal = {
  id: 'p-12',
  sub: 'kc|tobias.kern',
  email: 'tobias.kern@stupa.example',
  displayName: 'Tobias Kern',
  lastLogin: '2026-02-12T10:15:00+00:00',
  oidcGroups: ['stupa-mitglieder', 'stupa-sitzungsleitung', 'asta-referate', 'stupa-referate'],
  assignments: [],
};

/** An OIDC mapping with the name of its role. */
export interface NamedMapping extends OidcMapping {
  readonly roleLabel: I18nMap;
}

/** A principal row of the mock store: the revoke changes its groups and its state. */
export type WritablePrincipal = { -readonly [K in keyof AdminPrincipal]: AdminPrincipal[K] };

/** The SSO groups of a mock row. A row that the dev data leaves without groups has none. */
function groupsOf(p: AdminPrincipal): readonly string[] {
  return Array.isArray(p.oidcGroups) ? p.oidcGroups : [];
}

/** The mock answer of `GET /admin/principals/{id}/revoke-preview`. */
export function mockRevokePreview(p: AdminPrincipal, mappings: readonly NamedMapping[]): RevokePreview {
  const groups = groupsOf(p);
  const held = mappings.filter((m) => groups.includes(m.oidcGroup));
  return {
    principal: {
      id: p.id,
      displayName: p.displayName ?? null,
      email: p.email ?? null,
      lastLogin: p.lastLogin ?? null,
      active: p.active !== false,
    },
    groups,
    memberships: held
      .filter((m, i) => held.findIndex((x) => x.roleId === m.roleId) === i)
      .map(({ id, teamId, teamName, roleId, roleLabel }) => ({ id, teamId, teamName, roleId, roleLabel })),
    isSelf: false,
  };
}

/** The mock of `POST /admin/principals/{id}/revoke`: apply it to the row. */
export function mockApplyRevoke(
  p: WritablePrincipal,
  mappings: readonly NamedMapping[],
  body: RevokeRequest,
): RevokeResult {
  const { groups, memberships } = mockRevokePreview(p, mappings);
  const deactivated = body.deactivate && p.active !== false;
  p.oidcGroups = [];
  if (deactivated) p.active = false;
  return { removedGroups: groups, endedMemberships: memberships.length, deactivated };
}

/** The list filters of `GET /admin/principals` on the mock rows. */
export function mockMatchesFilters(p: AdminPrincipal, f: PrincipalFilters | undefined): boolean {
  if (!f) return true;
  if (f.hasGroups != null && groupsOf(p).length > 0 !== f.hasGroups) return false;
  const last = p.lastLogin ?? null;
  if (f.lastLoginBefore) {
    const older = last !== null && last < f.lastLoginBefore;
    return older || (!!f.includeNever && last === null);
  }
  return f.includeNever ? last === null : true;
}
