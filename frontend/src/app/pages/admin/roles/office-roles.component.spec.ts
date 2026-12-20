import { Component, input } from '@angular/core';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { RoleTerms, TeamRoleOption } from '../admin.models';
import { OfficeRolesComponent } from './office-roles.component';
import { RoleHoldersComponent } from './role-holders.component';

@Component({
  selector: 'app-role-holders',
  standalone: true,
  template: '@if (roleId()) { holders {{ roleName() }} {{ terms().source }} {{ canAssign() }} }',
})
class HoldersStub {
  readonly roleId = input<string | null>(null);
  readonly roleName = input('');
  readonly terms = input<RoleTerms>({ source: 'oidc', holderLimit: null, termEndDay: null, termEndMonth: null });
  readonly canAssign = input(false);
}

const MANUAL: RoleTerms = { source: 'manual', holderLimit: null, termEndDay: null, termEndMonth: null };
const role = (id: string, de: string, teamName: string, source: 'oidc' | 'manual', permissions?: string[]): TeamRoleOption => ({
  id,
  teamId: 't',
  key: id,
  name: { de },
  teamName,
  source,
  permissions,
  terms: source === 'manual' ? MANUAL : undefined,
});
const ROLES = [
  role('kasse', 'kasse', 'Musterschaft', 'manual', ['org.finance.budget.view']),
  role('chef', 'chef', 'Musterschaft', 'manual', ['org.admin.user.manage']),
  role('sync', 'sync', 'Musterschaft', 'oidc'),
  role('schrift', 'schrift', 'AStA', 'manual'),
];

async function setup(list = jest.fn(() => of(ROLES))) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(OfficeRolesComponent, {
    providers: [provideRouter([]), { provide: AdminApiService, useValue: { listAllRoles: list } }],
    configureTestBed: (bed) =>
      bed.overrideComponent(OfficeRolesComponent, {
        remove: { imports: [RoleHoldersComponent] },
        add: { imports: [HoldersStub] },
      }),
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return { ...view, list, inst: view.fixture.componentInstance as any };
}

describe('OfficeRolesComponent (spec 003549)', () => {
  it('lists only the roles with the source manual, with the name and the team and no permission', async () => {
    const { container } = await setup();
    expect(screen.getByText('Schrift')).toBeInTheDocument();
    expect(screen.getByText('Kasse')).toBeInTheDocument();
    expect(screen.getByText('Chef')).toBeInTheDocument();
    expect(screen.queryByText('Sync')).toBeNull();
    expect(screen.getByText('AStA')).toBeInTheDocument();
    expect(container.textContent).not.toContain('org.finance.budget.view');
    expect(container.querySelector('input[type=checkbox]')).toBeNull();
  });

  it('opens the dialog of the holders from the row menu', async () => {
    const { container } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Kasse' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Inhaber' }));
    expect(container.textContent).toContain('holders Kasse manual true');
  });

  it('is read-only for a role with a permission of the admin area (spec 003547)', async () => {
    const { inst, fixture, container } = await setup();
    inst.holdersOf.set(ROLES[1]);
    fixture.detectChanges();
    expect(container.textContent).toContain('holders Chef manual false');
  });

  it('finds a role by its name or its team', async () => {
    const { inst, fixture } = await setup();
    inst.search.set('asta');
    fixture.detectChanges();
    expect(screen.getByText('Schrift')).toBeInTheDocument();
    expect(screen.queryByText('Kasse')).toBeNull();
  });

  it('says that there is no role', async () => {
    await setup(jest.fn(() => of([ROLES[2]])));
    expect(screen.getByText('Keine Rollen, die von Hand vergeben werden.')).toBeInTheDocument();
  });

  it('names a failed read and reads again on the retry', async () => {
    const list = jest.fn().mockReturnValueOnce(throwError(() => ({ status: 500 }))).mockReturnValue(of(ROLES));
    const { inst, fixture } = await setup(list);
    const rows = inst.rows();
    expect(rows.state).toBe('error');
    rows.retry();
    fixture.detectChanges();
    expect(inst.rows().state).toBe('ready');
  });
});
