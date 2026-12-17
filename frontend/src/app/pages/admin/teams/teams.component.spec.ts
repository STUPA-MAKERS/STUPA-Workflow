import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { Team } from '@core/api/teams.service';
import { TeamsApiService } from '@core/api/teams.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { routes } from '../../../app.routes';
import { ADMIN_PAGES } from '../admin-list/admin-pages';
import { AdminApiService } from '../admin-api.service';
import { AdminTeamsComponent } from './teams.component';

function team(id: string, name: string, more: Partial<Team> = {}): Team {
  return {
    id,
    name,
    parentId: null,
    parentName: null,
    boardId: null,
    memberCount: 0,
    isMember: false,
    roleKey: null,
    roleName: null,
    live: false,
    nextMeeting: null,
    logoUrl: null,
    features: [],
    isRoot: false,
    archived: false,
    defaultLang: 'de',
    cdVariantId: null,
    ...more,
  };
}

const ACTIVE = [
  team('root', 'Studierendenschaft', { isRoot: true }),
  team('kultur', 'Referat Kultur', { parentId: 'root' }),
  team('stupa', 'Studierendenparlament', { parentId: 'root' }),
  team('hha', 'Haushaltsausschuss', { parentId: 'stupa' }),
];
const ARCHIVED = [team('wa', 'Wahlausschuss 2024', { parentId: 'stupa', archived: true })];

const conflict = (code: string) => ({ status: 409, error: { code, detail: code } });

async function setup(opts: { open?: string; fail?: boolean } = {}) {
  localStorage.setItem('ap.locale', 'de');
  const navigate = jest.spyOn(Router.prototype, 'navigate').mockResolvedValue(true);
  let archived = [...ARCHIVED];
  let active = [...ACTIVE];
  const api = {
    list: jest.fn((onlyArchived = false) =>
      opts.fail ? throwError(() => ({ status: 500 })) : of(onlyArchived ? archived : active),
    ),
    archive: jest.fn((id: string) => {
      const t = active.find((x) => x.id === id)!;
      active = active.filter((x) => x.id !== id);
      archived = [...archived, { ...t, archived: true }];
      return of({ team: t, subTeams: [] });
    }),
    unarchive: jest.fn((id: string) => {
      const t = archived.find((x) => x.id === id)!;
      archived = archived.filter((x) => x.id !== id);
      active = [...active, { ...t, archived: false }];
      return of({ team: t, subTeams: [] });
    }),
    remove: jest.fn(() => throwError(() => conflict('team_has_content'))),
  };
  const admin = { getTeamDefaults: jest.fn(() => of(null)), putTeamDefaults: jest.fn() };
  const view = await render(AdminTeamsComponent, {
    providers: [
      provideRouter([]),
      { provide: TeamsApiService, useValue: api },
      { provide: AdminApiService, useValue: admin },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { queryParamMap: convertToParamMap(opts.open ? { open: opts.open } : {}) } },
      },
    ],
  });
  const toast = jest.spyOn(view.fixture.debugElement.injector.get(ToastService), 'show');
  await view.fixture.whenStable();
  view.detectChanges();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  return { ...view, api, cmp, navigate, toast };
}

/** The names of the rows, in their order. */
function rowNames(container: Element): string[] {
  return [...container.querySelectorAll('li[data-team] .li__titleText')].map((e) => e.textContent?.trim() ?? '');
}

describe('AdminTeamsComponent (spec 003597, 003599)', () => {
  afterEach(() => jest.restoreAllMocks());

  it('lists each team by name, each child right below its parent, and opens its own page', async () => {
    const { container } = await setup();
    expect(rowNames(container)).toEqual([
      'Studierendenschaft',
      'Referat Kultur',
      'Studierendenparlament',
      'Haushaltsausschuss',
    ]);
    const link = container.querySelector('li[data-team="hha"] a');
    expect(link?.getAttribute('href')).toBe('/admin/teams/hha');
    expect(screen.getByRole('search')).toBeInTheDocument();
    expect(container.querySelector('app-records-screen app-search-pill')).not.toBeNull();
  });

  it('shows the archived teams only with the filter "Archiviert"', async () => {
    const { container, cmp, api, detectChanges, fixture } = await setup();
    expect(rowNames(container)).not.toContain('Wahlausschuss 2024');
    cmp.setArchived(true);
    await fixture.whenStable();
    detectChanges();
    expect(api.list).toHaveBeenLastCalledWith(true);
    expect(rowNames(container)).toEqual(['Wahlausschuss 2024']);
    expect(cmp.archivedText()).toBe('Archiviert: Archivierte');
    cmp.setArchived(true);
    expect(api.list).toHaveBeenCalledTimes(2);
  });

  it('archives a team after the confirmation, and undoes the archive', async () => {
    const { container, cmp, api, detectChanges, fixture, toast } = await setup();
    const kultur = ACTIVE[1];
    expect(cmp.menuFor(kultur)[0].items[0].id).toBe('archive');
    cmp.onRowMenu({ id: 'archive', label: '' }, kultur);
    detectChanges();
    expect(screen.getByText('Team archivieren?')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Archivieren' }));
    await fixture.whenStable();
    detectChanges();
    expect(api.archive).toHaveBeenCalledWith('kultur');
    expect(toast).toHaveBeenCalledWith('Team archiviert.', 'success');
    expect(rowNames(container)).not.toContain('Referat Kultur');

    cmp.setArchived(true);
    await fixture.whenStable();
    detectChanges();
    expect(rowNames(container)).toContain('Referat Kultur');
    const archived = cmp.teams().find((t: Team) => t.id === 'kultur');
    expect(cmp.menuFor(archived)[0].items[0].id).toBe('unarchive');
    cmp.onRowMenu({ id: 'unarchive', label: '' }, archived);
    await fixture.whenStable();
    detectChanges();
    expect(api.unarchive).toHaveBeenCalledWith('kultur');
    expect(rowNames(container)).not.toContain('Referat Kultur');
  });

  it('shows the cause of a refused delete and keeps the row', async () => {
    const { container, cmp, api, detectChanges, fixture, toast } = await setup();
    cmp.onRowMenu({ id: 'delete', label: '' }, ACTIVE[2]);
    detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Team löschen' }));
    await fixture.whenStable();
    detectChanges();
    expect(api.remove).toHaveBeenCalledWith('stupa');
    expect(toast).toHaveBeenCalledWith('Das Team hat noch Inhalte. Archiviere es stattdessen.', 'error');
    expect(rowNames(container)).toContain('Studierendenparlament');
  });

  it('offers neither Archivieren nor Team löschen for the root team', async () => {
    const { container, cmp } = await setup();
    expect(cmp.menuFor(ACTIVE[0])).toEqual([]);
    expect(container.querySelector('li[data-team="root"] app-row-menu')).toBeNull();
    expect(container.querySelector('li[data-team="stupa"] app-row-menu')).not.toBeNull();
  });

  it('opens the page of a new team with "Team anlegen"', async () => {
    const { cmp, navigate } = await setup();
    cmp.onAction('create');
    cmp.onAction('other');
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(navigate).toHaveBeenCalledWith(['/admin/teams', 'new']);
  });

  it('opens the own page of the team of an old link with ?open', async () => {
    const { api, navigate } = await setup({ open: 'stupa' });
    expect(api.list).not.toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith(['/admin/teams', 'stupa'], { replaceUrl: true });
  });

  it('reports a failed read', async () => {
    const { cmp } = await setup({ fail: true });
    expect(cmp.rows().state).toBe('error');
  });

  it('has the entry Teams first in the group Teams, behind org.admin.team.manage', () => {
    const group = ADMIN_PAGES.filter((p) => p.group === 'teams');
    expect(group[0]).toMatchObject({ link: 'teams', permissions: ['org.admin.team.manage'] });
    const admin = routes.flatMap((r) => r.children ?? []).flatMap((r) => r.children ?? [r]);
    for (const path of ['teams', 'teams/new', 'teams/:id']) {
      expect(admin.find((r) => r.path === path)?.data?.['permission']).toBe('org.admin.team.manage');
    }
  });
});
