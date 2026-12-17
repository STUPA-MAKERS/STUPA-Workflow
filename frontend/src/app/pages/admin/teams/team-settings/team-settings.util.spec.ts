import type { Team } from '@core/api/teams.service';
import {
  DEFAULT_DELEGATIONS_PER_DELEGATE,
  MAX_DELEGATION_LEAD_MINUTES,
  createBody,
  delegationLeadOf,
  delegationMaxOf,
  featuresOf,
  hasChange,
  meetingsOn,
  parentChoices,
  parseRecipients,
  percentOrNull,
  settingsBody,
  settingsOfDefaults,
  teamChange,
  teamValue,
  treeOrder,
} from './team-settings.util';

function team(id: string, parentId: string | null): Team {
  return {
    id,
    parentId,
    name: id,
    features: [],
    defaultLang: 'de',
    cdVariantId: null,
  } as unknown as Team;
}

describe('team settings util', () => {
  it('bounds the lead time and the delegations per person', () => {
    expect(delegationLeadOf('abc')).toBe(0);
    expect(delegationLeadOf(-5)).toBe(0);
    expect(delegationLeadOf(10.4)).toBe(10);
    expect(delegationLeadOf(10 ** 9)).toBe(MAX_DELEGATION_LEAD_MINUTES);
    expect(delegationMaxOf('')).toBe(DEFAULT_DELEGATIONS_PER_DELEGATE);
    expect(delegationMaxOf(null)).toBe(DEFAULT_DELEGATIONS_PER_DELEGATE);
    expect(delegationMaxOf('x')).toBe(DEFAULT_DELEGATIONS_PER_DELEGATE);
    expect(delegationMaxOf(0)).toBe(1);
    expect(delegationMaxOf(99)).toBe(20);
    expect(delegationMaxOf('3')).toBe(3);
  });

  it('reads a percent', () => {
    expect(percentOrNull(null)).toBeNull();
    expect(percentOrNull(undefined)).toBeNull();
    expect(percentOrNull(' ')).toBeNull();
    expect(percentOrNull('x')).toBeNull();
    expect(percentOrNull(150)).toBe(100);
    expect(percentOrNull(-1)).toBe(0);
    expect(percentOrNull('49.6')).toBe(50);
  });

  it('splits the recipients', () => {
    expect(parseRecipients(null)).toEqual([]);
    expect(parseRecipients('a@x.org, b@x.org;\n c@x.org\n\n')).toEqual([
      'a@x.org',
      'b@x.org',
      'c@x.org',
    ]);
  });

  it('takes the defaults of new teams, or the built-in ones', () => {
    const none = settingsOfDefaults(null);
    expect(none).toEqual(
      expect.objectContaining({
        guestsMayVote: false,
        allowVoteDelegation: false,
        delegationLeadMinutes: 0,
        delegationMaxPerDelegate: DEFAULT_DELEGATIONS_PER_DELEGATE,
        quorumPercent: null,
        repeatQuorumPercent: null,
      }),
    );
    const given = settingsOfDefaults({
      guestsMayVote: true,
      allowVoteDelegation: true,
      delegationLeadMinutes: 30,
      delegationMaxPerDelegate: 4,
      quorumPercent: 50,
      repeatQuorumPercent: 25,
    } as never);
    expect(given).toEqual(
      expect.objectContaining({
        guestsMayVote: true,
        allowVoteDelegation: true,
        delegationLeadMinutes: 30,
        delegationMaxPerDelegate: 4,
        quorumPercent: 50,
        repeatQuorumPercent: 25,
      }),
    );
  });

  it('builds the form value and the bodies back from it', () => {
    const settings = { ...settingsOfDefaults(null), chairRoleId: 'r-1', quorumPercent: 50 };
    const v = teamValue(
      {
        name: ' Kultur ',
        parentId: null,
        features: ['meetings', 'board'],
        defaultLang: 'en',
        cdVariantId: null,
      },
      settings,
      ['a@x.org', 'b@x.org'],
    );
    expect(v['parentId']).toBe('');
    expect(v['cdVariantId']).toBe('');
    expect(v['mailRecipients']).toBe('a@x.org\nb@x.org');
    expect(featuresOf(v)).toEqual(['meetings', 'board']);
    expect(meetingsOn(v)).toBe(true);
    expect(createBody(v)).toEqual({
      name: 'Kultur',
      parentId: null,
      features: ['meetings', 'board'],
      defaultLang: 'en',
      cdVariantId: null,
    });
    expect(settingsBody(v)).toEqual({ ...settings, guestsMayVote: false });
    const withIds = teamValue(
      { name: 'x', parentId: 'p-1', features: [], defaultLang: 'de', cdVariantId: 'cd-1' },
      { ...settings, chairRoleId: null },
      [],
    );
    expect(createBody(withIds)).toEqual(
      expect.objectContaining({ parentId: 'p-1', cdVariantId: 'cd-1' }),
    );
    expect(meetingsOn(withIds)).toBe(false);
  });

  it('fills an empty form value with safe values', () => {
    expect(featuresOf({ features: 'meetings' })).toEqual([]);
    expect(createBody({})).toEqual({
      name: '',
      parentId: null,
      features: [],
      defaultLang: 'de',
      cdVariantId: null,
    });
    const s = settingsBody({
      termStartMonth: 'x',
      guestsMayVote: true,
      allowVoteDelegation: false,
      delegationAllowExternal: true,
      delegationInElections: true,
      quorumMinPresent: '0',
    });
    expect(s.termStartMonth).toBe(10);
    expect(s.guestsMayVote).toBe(true);
    expect(s.delegationAllowExternal).toBe(false);
    expect(s.delegationInElections).toBe(false);
    expect(s.quorumMinPresent).toBeNull();
    const on = settingsBody({
      allowVoteDelegation: true,
      delegationAllowExternal: true,
      delegationInElections: true,
      quorumMinPresent: 5,
      quorumPercent: '',
    });
    expect(on).toEqual(
      expect.objectContaining({
        delegationAllowExternal: true,
        delegationInElections: true,
        quorumMinPresent: 5,
      }),
    );
    expect(settingsBody({ quorumMinPresent: null }).quorumMinPresent).toBeNull();
    expect(settingsBody({ quorumMinPresent: ' ' }).quorumMinPresent).toBeNull();
    expect(settingsBody({ quorumMinPresent: 'y' }).quorumMinPresent).toBeNull();
  });

  it('sends only what changed', () => {
    const start = teamValue(
      { name: 'A', parentId: null, features: ['meetings'], defaultLang: 'de', cdVariantId: null },
      settingsOfDefaults(null),
      ['a@x.org'],
    );
    const same = teamChange(start, { ...start });
    expect(same).toEqual({ team: {}, settings: null, recipients: null });
    expect(hasChange(same)).toBe(false);

    const renamed = teamChange(start, { ...start, name: 'B' });
    expect(renamed.team).toEqual({ name: 'B' });
    expect(hasChange(renamed)).toBe(true);

    const quorum = teamChange(start, { ...start, quorumPercent: 60 });
    expect(quorum.settings).toEqual({ quorumPercent: 60 });
    expect(hasChange(quorum)).toBe(true);

    const mail = teamChange(start, { ...start, mailRecipients: 'b@x.org' });
    expect(mail.recipients).toEqual(['b@x.org']);
    expect(hasChange(mail)).toBe(true);

    const off = teamChange(start, { ...start, features: [], quorumPercent: 60 });
    expect(off).toEqual({ team: { features: [] }, settings: null, recipients: null });
  });

  it('offers each parent but the team and the teams below it', () => {
    const teams = [team('a', null), team('b', 'a'), team('c', 'b'), team('d', null)];
    expect(parentChoices(teams, null)).toBe(teams);
    expect(parentChoices(teams, 'b').map((t) => t.id)).toEqual(['a', 'd']);
  });

  it('orders the teams as a tree', () => {
    const teams = [team('c', 'b'), team('d', 'gone'), team('a', null), team('b', 'a')];
    expect(treeOrder(teams).map((r) => [r.team.id, r.depth])).toEqual([
      ['d', 0],
      ['a', 0],
      ['b', 1],
      ['c', 2],
    ]);
  });
});
