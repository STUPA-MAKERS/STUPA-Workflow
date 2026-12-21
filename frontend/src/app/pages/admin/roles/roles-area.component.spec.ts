import { Component, input } from '@angular/core';
import { provideRouter } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import { AdminApiService } from '../admin-api.service';
import type { RoleTeam } from '../admin.models';
import { RolesAreaComponent } from './roles-area.component';

@Component({
  selector: 'app-roles-list',
  standalone: true,
  template: 'list [{{ teamId() }}] {{ office() ? "office" : "manage" }} {{ names() }}',
})
class ListStub {
  readonly teams = input<readonly RoleTeam[]>([]);
  readonly teamId = input('');
  readonly office = input(false);
  protected names(): string {
    return this.teams()
      .map((t) => t.name + (t.isRoot ? '*' : ''))
      .join(',');
  }
}
@Component({ selector: 'app-group-mappings', standalone: true, template: 'mappings' })
class MappingsStub {}

const TEAMS: RoleTeam[] = [
  { id: 'r', name: 'Musterschaft', isRoot: true },
  { id: 't1', name: 'AStA', isRoot: false },
];
const all = (teamId: string, teamName: string, source: 'oidc' | 'manual') => ({ id: teamId + source, teamId, teamName, source });

async function setup(url: string, can = true, over: Partial<Record<string, jest.Mock>> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const api = {
    listRoleTeams: jest.fn(() => of(TEAMS)),
    listAllRoles: jest.fn(() => of([all('r', 'Musterschaft', 'manual'), all('t1', 'AStA', 'manual'), all('t2', 'Kultur', 'oidc')])),
    rootTeamId: jest.fn(() => of('r')),
    ...over,
  };
  const view = await render(RolesAreaComponent, {
    providers: [
      provideRouter([{ path: '**', component: RolesAreaComponent }]),
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: { can: () => can } },
    ],
    configureTestBed: (bed) =>
      bed.overrideComponent(RolesAreaComponent, { set: { imports: [ListStub, MappingsStub] } }),
    initialRoute: url,
  });
  return { ...view, api };
}

describe('RolesAreaComponent (spec 003528)', () => {
  it('lists the roles of the root team without a choice', async () => {
    const { container } = await setup('/admin/roles');
    expect(container.textContent).toContain('list [] manage Musterschaft*,AStA');
  });

  it('lists the roles of the team of the address with the same list', async () => {
    expect((await setup('/admin/roles?team=t1')).container.textContent).toContain('list [t1] manage');
  });

  it.each(['r', 'gone'])('lists the roles of the root team for the team %s', async (id) => {
    expect((await setup(`/admin/roles?team=${id}`)).container.textContent).toContain('list [] manage');
  });

  it.each([
    [true, 'mappings'],
    [false, 'list [] office'],
  ])('opens the tab Zuordnungen for the address only with org.admin.role.manage (%s)', async (can, text) => {
    expect((await setup('/admin/roles?tab=mappings', can)).container.textContent).toContain(text);
  });

  it('gives a person who gives offices the teams with a role to give by hand (spec 003549)', async () => {
    const { container, api } = await setup('/admin/roles?team=t1', false);
    expect(container.textContent).toContain('list [t1] office Musterschaft*,AStA');
    expect(api.listRoleTeams).not.toHaveBeenCalled();
  });

  it('shows the roles of the root team when the teams cannot be read', async () => {
    const { container } = await setup('/admin/roles?team=t1', true, { listRoleTeams: jest.fn(() => throwError(() => ({ status: 500 }))) });
    expect(container.textContent).toContain('list [] manage');
  });
});
