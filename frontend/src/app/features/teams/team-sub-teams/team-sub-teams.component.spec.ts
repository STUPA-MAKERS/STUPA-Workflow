import { provideHttpClient } from '@angular/common/http';
import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import type { Team } from '@core/api/teams.service';
import { runAxe } from '../../../../testing/a11y';
import { freeTeam } from '../../../../testing/teams-fixtures';
import { TeamsStore } from '../teams.store';
import { TeamSubTeamsComponent } from './team-sub-teams.component';

async function setup(teams: readonly Team[]) {
  localStorage.setItem('ap.locale', 'de');
  const list = signal(teams);
  const store = {
    subTeams: (id: string) => list().filter((t) => t.parentId === id),
    reloadTeams: jest.fn(),
  };
  const view = await render(TeamSubTeamsComponent, {
    inputs: { teamId: 't-1' },
    providers: [provideHttpClient(), provideRouter([]), { provide: TeamsStore, useValue: store }],
  });
  return { view, store, cmp: view.fixture.componentInstance };
}

describe('TeamSubTeamsComponent (spec 003062)', () => {
  afterEach(() => localStorage.clear());

  /** A team is made only in the administration, so the tab has no button for it. */
  it('lists the sub-teams as links, and offers no "Sub-Team anlegen"', async () => {
    const s = await setup([
      freeTeam({ id: 't-2', name: 'Party', parentId: 't-1' }),
      freeTeam({ id: 't-3', name: 'Presse', parentId: 't-1', isMember: false }),
      freeTeam({ id: 't-4', name: 'Technik', parentId: 't-1' }),
      freeTeam({ id: 't-9', name: 'Andere', parentId: 't-8' }),
    ]);
    expect(screen.getByRole('link', { name: 'Party' }).getAttribute('href')).toBe('/teams/t-2');
    expect(screen.getByRole('link', { name: 'Presse' })).toBeTruthy();
    expect(screen.queryByText('Andere')).toBeNull();
    expect(s.cmp.rows()).toEqual(
      expect.objectContaining({
        data: [
          expect.objectContaining({ title: 'Party' }),
          expect.objectContaining({ title: 'Presse' }),
          expect.objectContaining({ title: 'Technik' }),
        ],
      }),
    );
    expect(screen.queryByRole('button', { name: /^Sub-Team anlegen/ })).toBeNull();
    expect(await runAxe(s.view.container)).toHaveNoViolations();
  });

  it('says when there is no sub-team', async () => {
    await setup([]);
    expect(screen.getByText('Keine Sub-Teams')).toBeTruthy();
  });
});
