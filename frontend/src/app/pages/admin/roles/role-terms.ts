import { isoDay, parseDay } from '@shared/date-format';
import { problemCode } from '@core/api/problem';
import type { TranslationKey } from '@core/i18n/translations';
import type { RoleMembership, RoleTerms } from '../admin.models';

/** The day and the month of the default end go together (spec 003512). */
export function termsComplete(terms: RoleTerms): boolean {
  return (terms.termEndDay === null) === (terms.termEndMonth === null);
}

export function sameTerms(a: RoleTerms, b: RoleTerms): boolean {
  return (
    a.source === b.source &&
    a.holderLimit === b.holderLimit &&
    a.termEndDay === b.termEndDay &&
    a.termEndMonth === b.termEndMonth
  );
}

/**
 * The end date that a new membership gets in advance: the first date with the day and the
 * month of the role after the start date; 29 February is 28 February in a year without it
 * (spec 003512). `null` for a role without a default end.
 */
export function defaultTermEnd(from: string, terms: RoleTerms): string | null {
  const start = parseDay(from);
  const { termEndDay: day, termEndMonth: month } = terms;
  if (!start || day === null || month === null) return null;
  const at = (year: number): Date =>
    new Date(year, month - 1, Math.min(day, new Date(year, month, 0).getDate()), 12);
  const first = at(start.getFullYear());
  return isoDay(first > start ? first : at(start.getFullYear() + 1));
}

/** The memberships of a role: valid today or later, and ended (spec 003549). */
export interface HolderLists {
  readonly current: readonly RoleMembership[];
  readonly former: readonly RoleMembership[];
}

export function holderLists(list: readonly RoleMembership[], today: string): HolderLists {
  const ended = (m: RoleMembership): boolean => m.validUntil !== null && m.validUntil < today;
  const byStart = [...list].sort((a, b) => a.validFrom.localeCompare(b.validFrom));
  return {
    current: byStart.filter((m) => !ended(m)),
    former: byStart.filter(ended).reverse(),
  };
}

/** The text of a term: "seit …", "ab …" or "… – …". */
export function termKey(m: RoleMembership, today: string): TranslationKey {
  if (m.validUntil !== null) return 'admin.holders.term.range';
  return m.validFrom > today ? 'admin.holders.term.from' : 'admin.holders.term.since';
}

const ERRORS: Readonly<Record<string, TranslationKey>> = {
  holder_limit_exceeded: 'admin.holders.err.limit',
  membership_overlap: 'admin.holders.err.overlap',
  membership_ended: 'admin.holders.err.ended',
  last_role_admin: 'admin.roles.lastAdmin',
  role_source_in_use: 'admin.roleTerms.err.sourceInUse',
};

/** The message for a refused change of a membership or of the fields of a role. */
export function roleError(err: unknown): TranslationKey {
  const status = (err as { status?: number } | null)?.status;
  if (status === 403) return 'admin.holders.err.forbidden';
  if (status === 422) return 'admin.holders.err.invalid';
  return ERRORS[problemCode(err)] ?? 'admin.common.saveFailed';
}

/** Tell if the permissions give a vote in the team, own or for a member (spec 003547). */
export function holdsVote(permissions: readonly string[]): boolean {
  return permissions.includes('team.vote.cast') || permissions.includes('team.vote.substitute');
}

const SENSITIVE = /^org\.(admin\.|privacy\.|backup\.manage$|audit\.revert$)/;

/** Tell if only `org.admin.role.manage` assigns a role with these permissions (spec 003547). */
export function hasSensitive(permissions: readonly string[]): boolean {
  return permissions.some((p) => SENSITIVE.test(p));
}
