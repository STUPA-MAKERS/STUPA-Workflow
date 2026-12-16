import { TeamsApiService } from '@core/api/teams.service';
import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { TeamTabsApiService } from '@core/api/team-tabs.service';
import { teamsApiMock, team, teamsApiMock } from '../../../testing/teams-fixtures';
import { TEAMS_NOW, TeamsStore } from './teams.store';

describe('TeamsStore', () => {
  function setup(api = teamsApiMock()) {
    TestBed.configureTestingModule({
      providers: [
        TeamsStore,
        { provide: TeamTabsApiService, useValue: api },
        { provide: TeamsApiService, useValue: teamsApiMock(api) },
      ],
    });
    return { store: TestBed.inject(TeamsStore), api };
  }

  it('loads the overview and finds a team by id', () => {
    const { store } = setup();
    expect(store.loading()).toBe(true);
    expect(store.loaded()).toBe(false);
    store.load();
    expect(store.loading()).toBe(false);
    expect(store.loaded()).toBe(true);
    expect(store.find('g-1')).toEqual(team());
    expect(store.find('g-x')).toBeNull();
    expect(store.find(null)).toBeNull();
    expect(store.team('g-1')?.teamId).toBe('g-1');
    expect(store.team('t-x')).toBeNull();
    expect(store.team(null)).toBeNull();
    expect(store.teamOfTeam('g-1')?.id).toBe('g-1');
    expect(store.teamOfTeam('g-x')).toBeNull();
    expect(store.teamOfTeam(null)).toBeNull();
    expect(store.subTeams(null)).toEqual([]);
  });

  it('reports a failed read and counts it as loaded', () => {
    const { store } = setup(teamsApiMock({ overview: jest.fn(() => throwError(() => new Error('x'))) }));
    store.load();
    expect(store.error()).toBe(true);
    expect(store.loading()).toBe(false);
    expect(store.loaded()).toBe(true);
    expect(store.items()).toEqual([]);
  });

  it('refreshes while the rows show, keeps them on an error, and loads before the first answer', () => {
    const { store, api } = setup();
    store.refresh();
    expect(store.loaded()).toBe(true);
    const rows = store.items();
    const fail = jest.fn(() => throwError(() => new Error('x')));
    (api.overview as jest.Mock).mockImplementation(fail);
    store.refresh();
    expect(store.items()).toBe(rows);
    expect(store.refreshing()).toBe(false);
    expect(store.loading()).toBe(false);
    (api.overview as jest.Mock).mockImplementation(() => of([]));
    store.refresh();
    expect(store.items()).toEqual([]);
    expect(store.refreshing()).toBe(false);
  });

  it('gives the current time by default', () => {
    TestBed.configureTestingModule({});
    const now = TestBed.inject(TEAMS_NOW)();
    expect(Math.abs(now.getTime() - Date.now())).toBeLessThan(5000);
  });
});
