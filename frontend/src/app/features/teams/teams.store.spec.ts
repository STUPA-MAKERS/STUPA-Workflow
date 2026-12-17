import { TeamsApiService } from '@core/api/teams.service';
import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { team, teamsApiMock } from '../../../testing/teams-fixtures';
import { TEAMS_NOW, TeamsStore } from './teams.store';

describe('TeamsStore', () => {
  function setup(api = teamsApiMock([team(), team({ id: 't-2', name: 'Ersti', parentId: 'g-1' })])) {
    TestBed.configureTestingModule({
      providers: [TeamsStore, { provide: TeamsApiService, useValue: api }],
    });
    return { store: TestBed.inject(TeamsStore), api };
  }

  it('loads the teams and finds a team by id', () => {
    const { store } = setup();
    expect(store.loading()).toBe(true);
    expect(store.loaded()).toBe(false);
    store.load();
    expect(store.loading()).toBe(false);
    expect(store.loaded()).toBe(true);
    expect(store.team('g-1')).toEqual(team());
    expect(store.team('t-x')).toBeNull();
    expect(store.team(null)).toBeNull();
    expect(store.subTeams('g-1').map((t) => t.id)).toEqual(['t-2']);
    expect(store.subTeams(null)).toEqual([]);
  });

  it('reports a failed read and counts it as loaded', () => {
    const api = teamsApiMock();
    api.list.mockImplementation(() => throwError(() => new Error('x')));
    const { store } = setup(api);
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
    api.list.mockImplementation(() => throwError(() => new Error('x')));
    store.refresh();
    expect(store.items()).toBe(rows);
    expect(store.refreshing()).toBe(false);
    expect(store.loading()).toBe(false);
    api.list.mockImplementation(() => of([]));
    store.refresh();
    expect(store.items()).toEqual([]);
    expect(store.refreshing()).toBe(false);
  });

  it('reads the teams again after a write', () => {
    const { store, api } = setup();
    store.load();
    api.list.mockImplementation(() => of([team({ name: 'Neu' })]));
    store.reloadTeams();
    expect(store.team('g-1')?.name).toBe('Neu');
  });

  it('gives the current time by default', () => {
    TestBed.configureTestingModule({});
    const now = TestBed.inject(TEAMS_NOW)();
    expect(Math.abs(now.getTime() - Date.now())).toBeLessThan(5000);
  });
});
