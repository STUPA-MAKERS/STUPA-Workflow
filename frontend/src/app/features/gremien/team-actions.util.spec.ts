import { HttpErrorResponse } from '@angular/common/http';
import { teamActionRoute, teamActions, teamDeleteErrorKey, type TeamActionFacts } from './team-actions.util';

const none: TeamActionFacts = {
  gremiumId: null,
  canNotify: false,
  boardId: null,
  meetingsOn: false,
  votingOn: false,
  canManage: false,
};
const ids = (f: TeamActionFacts): string[] => teamActions(f, (k) => k).map((i) => i.id);

describe('teamActions', () => {
  it('gives a free team nothing without board or management', () => {
    expect(ids(none)).toEqual([]);
  });

  it('gives a free team board, rename and delete', () => {
    expect(ids({ ...none, boardId: 'b1', canManage: true })).toEqual(['board', 'rename', 'delete']);
  });

  it('gives a Gremium team all entries when everything is on', () => {
    expect(
      ids({ ...none, gremiumId: 'g1', canNotify: true, boardId: 'b1', meetingsOn: true, votingOn: true }),
    ).toEqual(['notify', 'board', 'meetings', 'votes']);
  });

  it('gives a Gremium team nothing when everything is off', () => {
    expect(ids({ ...none, gremiumId: 'g1', canManage: true })).toEqual([]);
  });
});

describe('teamActionRoute', () => {
  const f = { gremiumId: 'g1', boardId: 'b1' };

  it('routes the link entries', () => {
    expect(teamActionRoute('board', f)).toEqual({ commands: ['/todos', 'b1'] });
    expect(teamActionRoute('meetings', f)).toEqual({ commands: ['/meetings'], query: { committee: 'g1' } });
    expect(teamActionRoute('votes', f)).toEqual({ commands: ['/voting'], query: { committee: 'g1' } });
  });

  it('gives null without the target or for a dialog entry', () => {
    const empty = { gremiumId: null, boardId: null };
    expect(teamActionRoute('board', empty)).toBeNull();
    expect(teamActionRoute('meetings', empty)).toBeNull();
    expect(teamActionRoute('votes', empty)).toBeNull();
    expect(teamActionRoute('rename', f)).toBeNull();
  });
});

describe('teamDeleteErrorKey', () => {
  const err = (code: string): HttpErrorResponse =>
    new HttpErrorResponse({ status: 409, error: { code } });

  it('maps the problem codes', () => {
    expect(teamDeleteErrorKey(err('team_has_sub_teams'))).toBe('teams.toast.hasSubTeams');
    expect(teamDeleteErrorKey(err('team_board_not_empty'))).toBe('teams.toast.boardNotEmpty');
    expect(teamDeleteErrorKey(err('other'))).toBe('teams.toast.failed');
  });
});
