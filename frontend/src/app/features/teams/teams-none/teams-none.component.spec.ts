import { render, screen } from '@testing-library/angular';
import { TeamsStore } from '../teams.store';
import { team } from '../../../../testing/teams-fixtures';
import { signal } from '@angular/core';
import type { TeamOverview } from '@core/api/team-tabs.service';
import { TeamsNoneComponent } from './teams-none.component';

function storeWith(state: { loading?: boolean; error?: boolean; items?: TeamOverview[] }) {
  return {
    loading: signal(state.loading ?? false),
    error: signal(state.error ?? false),
    items: signal(state.items ?? []),
  };
}

describe('TeamsNoneComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => localStorage.clear());

  it('asks to choose a team when the list has one', async () => {
    await render(TeamsNoneComponent, {
      providers: [{ provide: TeamsStore, useValue: storeWith({ items: [team()] }) }],
    });
    expect(screen.getByText('Kein Team geöffnet')).toBeTruthy();
  });

  it('says that there is no team', async () => {
    await render(TeamsNoneComponent, { providers: [{ provide: TeamsStore, useValue: storeWith({}) }] });
    expect(screen.getByText('Keine Teams')).toBeTruthy();
  });

  it.each([
    ['while the list loads', { loading: true }],
    ['after an error', { error: true }],
  ])('shows the empty sheet only %s', async (_label, state) => {
    const view = await render(TeamsNoneComponent, {
      providers: [{ provide: TeamsStore, useValue: storeWith(state) }],
    });
    expect(view.container.textContent?.trim()).toBe('');
  });

  it('shows the empty sheet only without a store', async () => {
    const view = await render(TeamsNoneComponent);
    expect(view.container.textContent?.trim()).toBe('');
  });
});
