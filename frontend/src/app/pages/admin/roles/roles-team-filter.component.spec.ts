import { provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { UnsavedChanges } from '@stupa-makers/ui-kit';
import type { Team } from '../admin.models';
import { RolesTeamFilterComponent } from './roles-team-filter.component';

const team = (id: string, name: string, isRoot = false) => ({ id, name, isRoot }) as unknown as Team;
const TEAMS = [team('t2', 'StuPa'), team('t1', 'AStA'), team('r', 'Musterschaft', true)];

async function setup(teams: readonly Team[], teamId = '') {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(RolesTeamFilterComponent, {
    providers: [provideRouter([])],
    inputs: { teams, teamId },
  });
  const go = jest.spyOn(view.fixture.debugElement.injector.get(Router), 'navigate').mockResolvedValue(true);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return { ...view, go, cmp: view.fixture.componentInstance as any };
}

describe('RolesTeamFilterComponent (spec 003528)', () => {
  it('lists the root team first, then each team by its name', async () => {
    const { cmp } = await setup(TEAMS);
    expect(cmp.options()).toEqual([
      { value: '', label: 'Musterschaft' },
      { value: 't1', label: 'AStA' },
      { value: 't2', label: 'StuPa' },
    ]);
    expect(cmp.chosen().value).toBe('');
  });

  it('names the root team from the texts while the teams load', async () => {
    const { cmp } = await setup([], 'gone');
    expect(cmp.options()).toEqual([{ value: '', label: 'Organisation' }]);
    expect(cmp.chosen().value).toBe('');
  });

  it('sets the query parameter team, and none for the root team', async () => {
    const { cmp, go } = await setup(TEAMS, 't2');
    expect(cmp.chosen().label).toBe('StuPa');
    await cmp.open('t1');
    expect(go.mock.calls[0][1]).toMatchObject({ queryParams: { team: 't1' } });
    await cmp.open('');
    expect(go.mock.calls[1][1]).toMatchObject({ queryParams: {} });
  });

  it('asks before it leaves changes that are not saved', async () => {
    const { cmp, go, fixture } = await setup(TEAMS);
    const answers = [false, true];
    const free = fixture.debugElement.injector.get(UnsavedChanges).hold(() => Promise.resolve(answers.shift()!));
    await cmp.open('t1');
    expect(go).not.toHaveBeenCalled();
    expect(cmp.shownTeam()).toBe('t1');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(cmp.shownTeam()).toBe('');
    await cmp.open('t1');
    expect(go).toHaveBeenCalledTimes(1);
    free();
  });
});
