import { appGuard, kitBinding, kitGuard } from './kit-guards';
import {
  OLD,
  VALUES,
  appGuardValueKind,
  appValue,
  asKit,
  fromKit,
  kitPublicMeeting,
  kitRecipientKind,
  kitTextKey,
  kitValue,
  kitView,
  toKit,
  withoutKitNames,
  withKitNames,
} from './kit-names';

describe('kit bridge (spec 003702)', () => {
  it('renames the guard operators both ways, the children too', () => {
    const g = { and: [{ isInTeam: 'x' }, { not: { applicantTeamIs: 'y' } }], or: null, eq: 1 };
    const kit = kitGuard(g) as Record<string, unknown>;
    expect(JSON.stringify(kit)).toContain(VALUES['isInTeam']!);
    expect(JSON.stringify(kit)).not.toContain('"isInTeam"');
    expect(appGuard(kit)).toEqual(g);
    expect(kitGuard('plain')).toBe('plain');
  });

  it('names the bindings and the text keys of the kit', () => {
    expect(kitBinding('teamOptions')).toBe(`${OLD}Options`);
    expect(kitBinding('other')).toBe('other');
    expect(kitTextKey('calendar.filter.team')).toBe(`calendar.filter.${OLD}`);
    expect(kitTextKey('calendar.filter.other')).toBe('calendar.filter.other');
  });

  it('copies objects to the kit names and back', () => {
    const app = {
      teamId: 't',
      items: [{ op: 'isInTeam', kind: 'team', label: 'isInTeam' }],
      when: new Date(0),
    };
    const kit = toKit<Record<string, unknown>>(app);
    expect(kit[`${OLD}Id`]).toBe('t');
    expect((kit['items'] as Record<string, unknown>[])[0]).toEqual({
      op: VALUES['isInTeam'],
      kind: 'team',
      label: 'isInTeam',
    });
    expect(kit['when']).toBe(app.when);
    expect(fromKit(kit)).toEqual(app);
    expect(toKit(null)).toBeNull();
  });

  it('maps the single values', () => {
    expect(kitValue('voteTeam')).toBe(VALUES['voteTeam']);
    expect(kitValue('x')).toBe('x');
    expect(appValue(VALUES['voteTeam']!)).toBe('voteTeam');
    expect(appValue('x')).toBe('x');
    expect(kitRecipientKind('team')).toBe(OLD);
    expect(kitRecipientKind('email')).toBe('email');
    /** The kind of the kit: the word after `isIn` of the kit operator. */
    const kitKind = VALUES['isInTeam']!.slice('isIn'.length).toLowerCase();
    expect(appGuardValueKind(kitKind)).toBe('team');
    expect(appGuardValueKind('role')).toBe('role');
  });

  it('gives views of the kit', () => {
    expect(kitView<Record<string, unknown>>({ teamName: 'A' })).toEqual({
      teamName: 'A',
      [`${OLD}Name`]: 'A',
    });
    const same = { a: 1 };
    expect(asKit(same)).toBe(same);
    expect(kitPublicMeeting<Record<string, unknown>>({ team: 'StuPa', id: 'm' } as never)).toEqual({
      id: 'm',
      [OLD]: 'StuPa',
    });
  });

  /** A page changes the field of the app; the twin of the answer must follow (spec 003702). */
  it('lets the name of the app win over an old twin', () => {
    expect(withKitNames({ teamId: 'B', [`${OLD}Id`]: 'A' })).toEqual({
      teamId: 'B',
      [`${OLD}Id`]: 'B',
    });
    expect(toKit({ teamId: 'B', [`${OLD}Id`]: 'A' })).toEqual({ [`${OLD}Id`]: 'B' });
  });

  it('drops a twin whose field the app removed', () => {
    expect(toKit({ [`${OLD}Id`]: 'A', teamSource: 'budget' })).toEqual({
      [`${OLD}Source`]: 'budget',
    });
  });

  it('takes the names of the kit out of a value at each depth', () => {
    const stored = { config: { teamId: 'B', [`${OLD}Id`]: 'A' }, list: [{ [`${OLD}Name`]: 'x', n: 1 }] };
    expect(withoutKitNames(stored)).toEqual({ config: { teamId: 'B' }, list: [{ n: 1 }] });
    const form = new FormData();
    expect(withoutKitNames(form)).toBe(form);
    expect(withoutKitNames(null)).toBeNull();
  });
});
