import type { RevokeTeam, RevokePreview } from '../../admin.models';
import {
  allEntries,
  teamEntry,
  keptSelection,
  roleEntry,
  selectionIds,
  sharedGroups,
  toggleEntry,
  type RevokeEntry,
} from './revoke-selection';

function team(id: string): RevokeTeam {
  return {
    teamId: id,
    name: id,
    membership: null,
    groups: [],
    poolEntries: [],
    plannedDelegations: [],
    liveDelegations: [],
    openTasks: 0,
  };
}

/** g-a and g-b share "both"; g-b and r-1 share "chain"; g-c stands alone. */
const PREVIEW: RevokePreview = {
  principal: { id: 'p', displayName: 'P', email: null, lastLogin: null, active: true },
  teams: [team('g-a'), team('g-b'), team('g-c')],
  globalRoles: [{ roleId: 'r-1', roleKey: 'k', roleLabel: {}, groups: ['chain'], assignments: [] }],
  groups: [
    { group: 'both', teamIds: ['g-a', 'g-b'], globalRoleIds: [] },
    { group: 'chain', teamIds: ['g-b'], globalRoleIds: ['r-1'] },
    { group: 'solo', teamIds: ['g-c'], globalRoleIds: [] },
  ],
  isSelf: false,
};

describe('revoke selection', () => {
  it('names the entries, Teams first', () => {
    expect(teamEntry('x')).toBe('g:x');
    expect(roleEntry('y')).toBe('r:y');
    expect(allEntries(PREVIEW)).toEqual(['g:g-a', 'g:g-b', 'g:g-c', 'r:r-1']);
  });

  /** A group of one entry is not shared. */
  it('lists the groups an entry shares with other entries', () => {
    expect(sharedGroups(PREVIEW, 'g:g-b')).toEqual([
      { group: 'both', others: ['g:g-a'] },
      { group: 'chain', others: ['r:r-1'] },
    ]);
    expect(sharedGroups(PREVIEW, 'g:g-c')).toEqual([]);
  });

  /** g-c stays alone, g-a now pulls g-b and r-1 in, and a gone entry drops out. */
  it('keeps the choice of the admin on a reload, closed over shared groups', () => {
    const kept = keptSelection(PREVIEW, new Set<RevokeEntry>(['g:g-a', 'g:gone']));
    expect([...kept].sort()).toEqual(['g:g-a', 'g:g-b', 'r:r-1']);
    expect([...keptSelection(PREVIEW, new Set<RevokeEntry>(['g:g-c']))]).toEqual(['g:g-c']);
    expect(keptSelection(PREVIEW, new Set()).size).toBe(0);
  });

  /** A lone entry changes alone. */
  it('checks and unchecks the whole connected set', () => {
    const on = toggleEntry(PREVIEW, new Set(), 'g:g-a', true);
    expect([...on].sort()).toEqual(['g:g-a', 'g:g-b', 'r:r-1']);
    const off = toggleEntry(PREVIEW, new Set(allEntries(PREVIEW)), 'r:r-1', false);
    expect([...off]).toEqual(['g:g-c']);
    expect([...toggleEntry(PREVIEW, new Set(), 'g:g-c', true)]).toEqual(['g:g-c']);
  });

  it('splits the selection into the ids of the request', () => {
    const sel = new Set<RevokeEntry>(['g:g-a', 'r:r-1', 'g:g-c']);
    expect(selectionIds(sel)).toEqual({ teamIds: ['g-a', 'g-c'], globalRoleIds: ['r-1'] });
  });
});
