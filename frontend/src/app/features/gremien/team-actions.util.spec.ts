import { teamActionRoute, teamActions, type TeamActionFacts } from './team-actions.util';

const none: TeamActionFacts = {
  teamId: 't1',
  canNotify: false,
  boardId: null,
  meetingsOn: false,
  votingOn: false,
};
const ids = (f: TeamActionFacts): string[] => teamActions(f, (k) => k).map((i) => i.id);

describe('teamActions', () => {
  it('gives a team nothing when everything is off', () => {
    expect(ids(none)).toEqual([]);
  });

  it('gives a team the board alone', () => {
    expect(ids({ ...none, boardId: 'b1' })).toEqual(['board']);
  });

  it('gives a team all entries when everything is on', () => {
    expect(ids({ ...none, canNotify: true, boardId: 'b1', meetingsOn: true, votingOn: true })).toEqual([
      'notify',
      'board',
      'meetings',
      'votes',
    ]);
  });
});

describe('teamActionRoute', () => {
  const f = { teamId: 't1', boardId: 'b1', meetingsOn: true, votingOn: true };

  it('routes the link entries', () => {
    expect(teamActionRoute('board', f)).toEqual({ commands: ['/todos', 'b1'] });
    expect(teamActionRoute('meetings', f)).toEqual({ commands: ['/meetings'], query: { committee: 't1' } });
    expect(teamActionRoute('votes', f)).toEqual({ commands: ['/voting'], query: { committee: 't1' } });
  });

  it('gives null without the target or for a dialog entry', () => {
    const empty = { teamId: 't1', boardId: null, meetingsOn: false, votingOn: false };
    expect(teamActionRoute('board', empty)).toBeNull();
    expect(teamActionRoute('meetings', empty)).toBeNull();
    expect(teamActionRoute('votes', empty)).toBeNull();
    expect(teamActionRoute('notify', f)).toBeNull();
  });
});
