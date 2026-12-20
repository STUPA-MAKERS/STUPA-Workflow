import type { RoleMembership, RoleTerms } from '../admin.models';
import { defaultTermEnd, holderLists, roleError, sameTerms, termKey, termsComplete } from './role-terms';

const terms = (over: Partial<RoleTerms> = {}): RoleTerms => ({
  source: 'manual',
  holderLimit: null,
  termEndDay: 30,
  termEndMonth: 9,
  ...over,
});
const m = (id: string, validFrom: string, validUntil: string | null): RoleMembership => ({
  id,
  roleId: 'r',
  principalId: 'p',
  displayName: id,
  validFrom,
  validUntil,
  source: 'manual',
  represents: [],
});

describe('role terms', () => {
  /** (spec 003512): the first date with the day and the month after the start date. */
  it.each([
    ['2026-09-29', '2026-09-30'],
    ['2026-09-30', '2027-09-30'],
    ['2026-10-01', '2027-09-30'],
  ])('sets the end in advance for the start %s to %s', (from, until) => {
    expect(defaultTermEnd(from, terms())).toBe(until);
  });

  it('takes 28 February for 29 February in a year without it (spec 003512)', () => {
    const leap = terms({ termEndDay: 29, termEndMonth: 2 });
    expect(defaultTermEnd('2026-03-01', leap)).toBe('2027-02-28');
    expect(defaultTermEnd('2027-03-01', leap)).toBe('2028-02-29');
  });

  it('sets no end without a default end or without a start', () => {
    expect(defaultTermEnd('2026-01-01', terms({ termEndDay: null, termEndMonth: null }))).toBeNull();
    expect(defaultTermEnd('', terms())).toBeNull();
  });

  it('needs the day and the month together', () => {
    expect(termsComplete(terms())).toBe(true);
    expect(termsComplete(terms({ termEndDay: null, termEndMonth: null }))).toBe(true);
    expect(termsComplete(terms({ termEndDay: null }))).toBe(false);
    expect(termsComplete(terms({ termEndMonth: null }))).toBe(false);
  });

  it('compares each field', () => {
    expect(sameTerms(terms(), terms())).toBe(true);
    expect(sameTerms(terms(), terms({ source: 'oidc' }))).toBe(false);
    expect(sameTerms(terms(), terms({ holderLimit: 1 }))).toBe(false);
    expect(sameTerms(terms(), terms({ termEndDay: 1 }))).toBe(false);
    expect(sameTerms(terms(), terms({ termEndMonth: 1 }))).toBe(false);
  });

  it('lists the memberships that are valid today or later, then the ended ones (spec 003549)', () => {
    const lists = holderLists(
      [m('later', '2027-01-01', null), m('old', '2024-01-01', '2024-12-31'), m('now', '2026-01-01', '2026-06-15'), m('older', '2023-01-01', '2023-12-31')],
      '2026-06-15',
    );
    expect(lists.current.map((x) => x.id)).toEqual(['now', 'later']);
    expect(lists.former.map((x) => x.id)).toEqual(['old', 'older']);
  });

  it('names a term by its start and its end', () => {
    expect(termKey(m('a', '2026-01-01', '2026-02-01'), '2026-06-15')).toBe('admin.holders.term.range');
    expect(termKey(m('a', '2026-01-01', null), '2026-06-15')).toBe('admin.holders.term.since');
    expect(termKey(m('a', '2026-07-01', null), '2026-06-15')).toBe('admin.holders.term.from');
  });

  it.each([
    [{ status: 403 }, 'admin.holders.err.forbidden'],
    [{ status: 422 }, 'admin.holders.err.invalid'],
    [{ status: 409, error: { code: 'holder_limit_exceeded' } }, 'admin.holders.err.limit'],
    [{ status: 409, error: { code: 'membership_overlap' } }, 'admin.holders.err.overlap'],
    [{ status: 409, error: { code: 'membership_ended' } }, 'admin.holders.err.ended'],
    [{ status: 409, error: { code: 'role_source_in_use' } }, 'admin.roleTerms.err.sourceInUse'],
    [{ status: 500 }, 'admin.common.saveFailed'],
    [null, 'admin.common.saveFailed'],
  ])('names the refusal %j', (err, key) => {
    expect(roleError(err)).toBe(key);
  });
});
