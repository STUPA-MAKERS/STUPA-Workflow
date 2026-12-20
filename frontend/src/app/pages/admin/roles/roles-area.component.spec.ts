import { Component, input } from '@angular/core';
import { provideRouter } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenHeadToolsDirective,
  ScreenListFootDirective,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { Team } from '../admin.models';
import { RolesAreaComponent } from './roles-area.component';
import { RolesTabsComponent } from './roles-tabs.component';
import { RolesTeamFilterComponent } from './roles-team-filter.component';

@Component({ selector: 'app-admin-roles', standalone: true, template: 'root-roles' })
class RolesStub {
  readonly teams = input<readonly Team[]>([]);
}
@Component({ selector: 'app-office-roles', standalone: true, template: 'office-roles' })
class OfficeStub {}
@Component({ selector: 'app-group-mappings', standalone: true, template: 'mappings' })
class MappingsStub {}
@Component({ selector: 'app-team-role-matrix', standalone: true, template: 'matrix {{ teamId() }} {{ teamName() }}' })
class MatrixStub {
  readonly teamId = input('');
  readonly teamName = input('');
  readonly heading = input(true);
  readonly fab = input(false);
}

const team = (id: string, name: string, isRoot = false) => ({ id, name, isRoot }) as unknown as Team;
const TEAMS = [team('r', 'Musterschaft', true), team('t1', 'AStA')];

async function setup(url: string, can = true, teams = jest.fn(() => of(TEAMS))) {
  localStorage.setItem('ap.locale', 'de');
  return render(RolesAreaComponent, {
    providers: [
      provideRouter([{ path: '**', component: RolesAreaComponent }]),
      { provide: AdminApiService, useValue: { listRoleTeams: teams } },
      { provide: AuthService, useValue: { can: () => can } },
    ],
    configureTestBed: (bed) =>
      bed.overrideComponent(RolesAreaComponent, {
        set: {
          imports: [
            RolesStub,
            OfficeStub,
            MappingsStub,
            MatrixStub,
            RecordsScreenComponent,
            RolesTabsComponent,
            RolesTeamFilterComponent,
            ScreenFiltersDirective,
            ScreenHeadToolsDirective,
            ScreenListFootDirective,
            TranslatePipe,
          ],
        },
      }),
    initialRoute: url,
  });
}

describe('RolesAreaComponent (spec 003528)', () => {
  it('shows the roles of the root team without a choice', async () => {
    const { container } = await setup('/admin/roles');
    expect(container.textContent).toContain('root-roles');
  });

  it('shows only the roles of the team of the address', async () => {
    const { container } = await setup('/admin/roles?team=t1');
    expect(container.textContent).toContain('matrix t1 AStA');
    expect(container.textContent).not.toContain('root-roles');
  });

  it.each(['r', 'gone'])('shows the roles of the root team for the team %s', async (id) => {
    expect((await setup(`/admin/roles?team=${id}`)).container.textContent).toContain('root-roles');
  });

  it.each([
    [true, 'mappings'],
    [false, 'office-roles'],
  ])('opens the tab Zuordnungen for the address only with org.admin.role.manage (%s)', async (can, text) => {
    expect((await setup('/admin/roles?tab=mappings', can)).container.textContent).toContain(text);
  });

  it('lists each team for org.admin.role.manage (spec 003528)', async () => {
    const all = jest.fn(() => of(TEAMS));
    await setup('/admin/roles', true, all);
    expect(all).toHaveBeenCalledTimes(1);
  });

  it('shows only the roles with the source manual without org.admin.role.manage (spec 003549)', async () => {
    const all = jest.fn(() => of(TEAMS));
    const { container } = await setup('/admin/roles?team=t1', false, all);
    expect(container.textContent).toContain('office-roles');
    expect(container.textContent).not.toContain('matrix');
    expect(all).not.toHaveBeenCalled();
  });

  it('keeps the roles of the root team when the teams do not load', async () => {
    const { container } = await setup('/admin/roles?team=t1', true, jest.fn(() => throwError(() => ({ status: 500 }))));
    expect(container.textContent).toContain('root-roles');
  });
});
