import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import { TeamRolesComponent } from './team-roles.component';
import { toastMock } from '../../../../testing/toast';

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listTeamsOptions: jest.fn(() => of([{ id: 'g-1', name: 'Studierendenparlament' }])),
    listTeamRoles: jest.fn(() =>
      of([
        {
          id: 'gr-1',
          teamId: 'g-1',
          key: 'vorsitz',
          name: { de: 'Vorsitz' },
          permissions: ['team.vote.cast'],
        },
      ]),
    ),
    listTeamPermissions: jest.fn(() => of(['team.view', 'team.vote.cast'])),
    listRoleMappings: jest.fn(() => of([])),
    listMembershipMappings: jest.fn(() => of([])),
    ...over,
  };
}

async function setup(api = makeApi(), params: Record<string, string> = { id: 'g-1' }) {
  await render(TeamRolesComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useValue: toastMock() },
      { provide: AuthService, useValue: { can: () => true } },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: convertToParamMap(params) } },
      },
    ],
  });
  return api;
}

describe('TeamRolesComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /** The page title names the page; the matrix has no heading of its own here. */
  it('shows the matrix of the team from the route, with the team in the title', async () => {
    const api = await setup();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Team-Rollen: Studierendenparlament',
    );
    expect(api.listTeamRoles).toHaveBeenCalledWith('g-1', { quiet: true });
    expect(screen.getByRole('rowheader', { name: /^Vorsitz/ })).toBeInTheDocument();
    const matrixHeading = screen.getByRole('heading', { name: 'Teamrollen und Berechtigungen' });
    expect(matrixHeading.closest('.section__head')).toHaveClass('section__head--hidden');
  });

  it('keeps the plain title when the team is unknown or the read fails', async () => {
    await setup(makeApi({ listTeamsOptions: jest.fn(() => of([])) }));
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/^Team-Rollen$/);
  });

  it('keeps the plain title when the teams read fails', async () => {
    await setup(
      makeApi({ listTeamsOptions: jest.fn(() => throwError(() => ({ status: 500 }))) }),
    );
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/^Team-Rollen$/);
  });

  it('reads no id as an empty id', async () => {
    const api = await setup(makeApi(), {});
    expect(api.listTeamRoles).toHaveBeenCalledWith('', { quiet: true });
  });
});
