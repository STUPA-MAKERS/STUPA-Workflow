import { type Team, TeamsApiService } from '@core/api/teams.service';
import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { teamActions } from '../team-actions.util';
import { of, throwError } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { AuthService } from '@core/auth/auth.service';
import { MEDIA, PageFrame } from '@stupa-makers/ui-kit';
import { runAxe } from '../../../../testing/a11y';
import { freeTeam, team, teamsApiMock } from '../../../../testing/teams-fixtures';
import { matchMediaQueries } from '../../../../testing/meeting-fixtures';
import type { CalendarSubscribeComponent } from '../../meetings/calendar-subscribe/calendar-subscribe.component';
import { TeamsNoneComponent } from '../teams-none/teams-none.component';
import { TEAM_VIEW_ALL, TeamsComponent } from './teams.component';
import { loadErrorToast, retryLoadError } from '../../../../testing/load-error';
import { IMAGE_PRELOADER, type ImagePreloader } from '@shared/util/preload-images';

@Component({
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: true, template: '<p>Detail</p>'
})
class DetailStub {}

const ITEMS: Team[] = [
  team(),
  team({
    id: 'g-2',
    name: 'Wahlausschuss',
    roleKey: 'vorstand',
    roleName: { de: 'Vorstand', en: 'Board' },
    memberCount: 1,
    live: true,
    logoUrl: '/api/teams/g-2/logo',
  }),
  team({
    id: 'g-3',
    name: 'Fachschaft Informatik',
    isMember: false,
    roleKey: null,
    roleName: null,
    memberCount: 12,
    nextMeeting: null,
  }),
];

async function start(
  url: string,
  opts: {
    items?: Team[];
    viewAll?: boolean;
    media?: string[];
    overview?: jest.Mock;
    preload?: ImagePreloader;
    /** Teams besides the inherent teams of the Teams. */
    teams?: readonly Team[];
    /** The own role in g-1 holds `team.member.notify`. */
    notify?: boolean;
  } = {},
) {
  localStorage.setItem('ap.locale', 'de');
  const restore = matchMediaQueries(...(opts.media ?? []));
  const auth = {
    can: jest.fn(
      (p: string) => (opts.viewAll === true && p === TEAM_VIEW_ALL),
    ),
    teamPermissions: jest.fn(() => (opts.notify === true ? { 'g-1': ['team.member.notify'] } : {})),
  };
  const teamsApi = teamsApiMock([...(opts.items ?? ITEMS), ...(opts.teams ?? [])]);
  if (opts.overview) teamsApi.list = opts.overview;
  const api = teamsApi;
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'teams',
          component: TeamsComponent,
          children: [
            { path: '', component: TeamsNoneComponent },
            { path: ':id', component: DetailStub },
          ],
        },
        { path: 'meetings', component: DetailStub },
        { path: 'voting', component: DetailStub },
        { path: 'todos/:id', component: DetailStub },
      ]),
      { provide: TeamsApiService, useValue: teamsApi },
      { provide: AuthService, useValue: auth },
      { provide: ApiClient, useValue: {} },
      { provide: IMAGE_PRELOADER, useValue: opts.preload ?? (() => Promise.resolve()) },
    ],
  });
  const harness = await RouterTestingHarness.create();
  const cmp = await harness.navigateByUrl(url, TeamsComponent);
  harness.detectChanges();
  const settle = async () => {
    await harness.fixture.whenStable();
    harness.detectChanges();
  };
  await settle();
  return { harness, cmp, api, teamsApi, restore, settle, router: TestBed.inject(Router), frame: TestBed.inject(PageFrame) };
}

describe('TeamsComponent', () => {
  let restore: (() => void) | null = null;
  afterEach(() => {
    restore?.();
    restore = null;
    localStorage.clear();
  });

  describe('row menu (spec 003418)', () => {
    const entries = () => screen.getAllByRole('menuitem').map((i) => i.textContent?.trim());
    const menuOf = (name: string) => screen.queryByRole('button', { name: `Weitere Aktionen: ${name}` });
    const label = (k: string) => k;

    it('offers the actions of the detail of a Team, by the rights of the person', async () => {
      const s = await start('/teams', {
        notify: true,
        items: [team({ boardId: 'b-1' }), team({ id: 'g-2', name: 'Wahlausschuss' })],
      });
      restore = s.restore;
      expect(
        teamActions(
          { teamId: 'g-1', canNotify: true, boardId: 'b-1', meetingsOn: true, votingOn: true },
          label,
        ).map((i) => i.id),
      ).toEqual(['notify', 'board', 'meetings', 'votes']);
      fireEvent.click(menuOf('Studierendenparlament')!);
      s.harness.detectChanges();
      await s.settle();
      expect(entries()).toEqual([
        'Mitglieder benachrichtigen',
        'Board öffnen',
        'In „Sitzungen“ öffnen',
        'In „Abstimmungen“ öffnen',
      ]);
      await userEvent.click(screen.getByRole('menuitem', { name: 'Board öffnen' }));
      await s.settle();
      expect(s.router.url).toBe('/todos/b-1');
    });

    it('leaves out the notify and the board without the right and the board', async () => {
      const s = await start('/teams', { items: [team()] });
      restore = s.restore;
      fireEvent.click(menuOf('Studierendenparlament')!);
      s.harness.detectChanges();
      await s.settle();
      expect(entries()).toEqual(['In „Sitzungen“ öffnen', 'In „Abstimmungen“ öffnen']);
      await userEvent.click(screen.getByRole('menuitem', { name: 'In „Sitzungen“ öffnen' }));
      await s.settle();
      expect(s.router.url).toBe('/meetings?team=g-1');
    });

    it('does nothing for an entry without a route', async () => {
      const s = await start('/teams', { items: [], teams: [freeTeam()] });
      restore = s.restore;
      const row = s.cmp.mine()[0]!;
      s.cmp.onRowMenu(row, { id: 'other', label: 'Andere' });
      await s.settle();
      expect(s.router.url).toBe('/teams');
    });

    it('opens the notify dialog of a Team from its row', async () => {
      const s = await start('/teams', { notify: true, items: [team()] });
      restore = s.restore;
      fireEvent.click(menuOf('Studierendenparlament')!);
      s.harness.detectChanges();
      await s.settle();
      await userEvent.click(screen.getByRole('menuitem', { name: 'Mitglieder benachrichtigen' }));
      await s.settle();
      expect(s.cmp.notifyFor()?.id).toBe('g-1');
    });
  });

  it('opens no team by itself when the panes sit side by side (spec github.com/STUPA-MAKERS/ui-kit:000664)', async () => {
    const s = await start('/teams', { media: [MEDIA.wide] });
    restore = s.restore;
    expect(s.cmp.split()).toBe(true);
    expect(s.frame.fill()).toBe(true);
    expect(s.router.url).toBe('/teams');
    expect(s.cmp.selectedId()).toBeNull();
    expect(screen.queryByText('Detail')).toBeNull();
    s.harness.fixture.destroy();
    expect(s.frame.fill()).toBe(false);
  });

  it('(spec 001280): keeps the skeleton until the logos of the first answer have loaded', async () => {
    let done!: () => void;
    const preload = jest.fn(() => new Promise<void>((r) => (done = r)));
    const s = await start('/teams', { preload });
    restore = s.restore;
    expect(preload).toHaveBeenCalledWith(['/api/teams/g-2/logo']);
    expect(s.cmp.showSkeleton()).toBe(true);
    expect(screen.queryByText('Wahlausschuss')).toBeNull();
    done();
    await s.settle();
    expect(s.cmp.showSkeleton()).toBe(false);
    expect(screen.getByText('Wahlausschuss')).toBeTruthy();
  });

  it('(spec 001280): does not wait without a logo', async () => {
    const preload = jest.fn(() => Promise.resolve());
    const s = await start('/teams', { preload, items: [team()] });
    restore = s.restore;
    expect(preload).not.toHaveBeenCalled();
    expect(s.cmp.showSkeleton()).toBe(false);
  });

  /** Without team.view there is no other team and no chip. */
  it('shows the own teams with their members, and Läuft for a running meeting', async () => {
    const s = await start('/teams');
    restore = s.restore;
    expect(s.cmp.split()).toBe(false);
    expect(s.router.url).toBe('/teams');
    expect(s.api.list).toHaveBeenCalledTimes(1);
    const rows = s.cmp.mine();
    expect(rows.map((r) => r.sub)).toEqual(['31 Mitglieder', '1 Mitglied']);
    expect(rows.map((r) => r.live)).toEqual([false, true]);
    expect(screen.queryByText('Di, 20.10.')).toBeNull();
    expect(s.cmp.others()).toEqual([]);
    expect(s.cmp.viewAll()).toBe(false);
    expect(screen.queryByText('Weitere Teams')).toBeNull();
    // The head of the group names the group only, without a count of the rows.
    expect(screen.getByRole('heading', { level: 2, name: 'Meine Teams' }).textContent?.trim()).toBe('Meine Teams');
    expect(screen.getByText('Sitzung läuft')).toBeTruthy();
    const link = screen.getByRole('link', { name: /Studierendenparlament/ });
    expect(link.getAttribute('href')).toBe('/teams/g-1');
    expect(s.cmp.searchPlaceholder()).toBe('2 Teams durchsuchen');
    expect(await runAxe(s.harness.routeNativeElement as HTMLElement)).toHaveNoViolations();
  });

  it('shows every team with team.view, and only the own ones on request', async () => {
    const s = await start('/teams', { viewAll: true });
    restore = s.restore;
    expect(s.cmp.others().map((r) => r.team.id)).toEqual(['g-3']);
    expect(s.cmp.others()[0].sub).toBe('12 Mitglieder');
    expect(s.cmp.others()[0].live).toBe(false);
    expect(screen.getByText('Weitere Teams')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Teams' })).toBeInTheDocument();
    expect(s.cmp.searchPlaceholder()).toBe('3 Teams durchsuchen');
    s.cmp.setScope('mine');
    s.harness.detectChanges();
    expect(screen.getByRole('button', { name: 'Teams: Nur meine' })).toBeInTheDocument();
    expect(s.cmp.others()).toEqual([]);
    expect(s.cmp.searchPlaceholder()).toBe('2 Teams durchsuchen');
    s.cmp.setScope('anything');
    expect(s.cmp.scope()).toBe('all');
  });

  it('searches the name in the browser', async () => {
    const s = await start('/teams', { viewAll: true });
    restore = s.restore;
    s.cmp.query.set('WAHL');
    expect(s.cmp.mine().map((r) => r.team.id)).toEqual(['g-2']);
    expect(s.cmp.others()).toEqual([]);
    s.cmp.query.set('informatik');
    expect(s.cmp.others().map((r) => r.team.id)).toEqual(['g-3']);
    s.cmp.query.set('zzz');
    s.harness.detectChanges();
    expect(screen.getByText('Kein Team passt zur Suche.')).toBeTruthy();
  });

  it('says that the person is in no team', async () => {
    const s = await start('/teams', { items: [], media: [MEDIA.wide] });
    restore = s.restore;
    expect(s.router.url).toBe('/teams');
    expect(screen.getAllByText('Keine Teams').length).toBeGreaterThan(0);
  });

  it('reports a failed read and reads again', async () => {
    const overview = jest.fn((): ReturnType<TeamsApiService['list']> => throwError(() => new Error('x')));
    const s = await start('/teams', { overview });
    restore = s.restore;
    expect(loadErrorToast()).toContain('Die Teams konnten nicht geladen werden.');
    overview.mockReturnValue(of(ITEMS));
    retryLoadError();
    s.harness.detectChanges();
    expect(loadErrorToast()).toBeNull();
    expect(s.cmp.mine()).toHaveLength(2);
  });

  it('follows the open team and closes it, keeping the query', async () => {
    const s = await start('/teams/g-2?tab=members');
    restore = s.restore;
    expect(s.cmp.selectedId()).toBe('g-2');
    s.cmp.closeDetail();
    await s.settle();
    expect(s.router.url).toBe('/teams?tab=members');
    expect(s.cmp.selectedId()).toBeNull();
  });

  it('puts the calendar into the ⋮ menu on a phone', async () => {
    const s = await start('/teams', { media: [MEDIA.phone] });
    restore = s.restore;
    expect(screen.queryByRole('button', { name: 'Sitzungen abonnieren' })).toBeNull();
    // (spec github.com/STUPA-MAKERS/ui-kit:000675): a phone list row ends with its last text, not with an arrow.
    expect((s.harness.routeNativeElement as HTMLElement).querySelector('app-row-chevron')).toBeNull();
    expect(s.cmp.phoneMenu().map((sec) => sec.items.map((i) => i.id))).toEqual([['calendar'], ['refresh']]);
    const abo = { open: jest.fn() } as unknown as CalendarSubscribeComponent;
    s.cmp.onPhoneMenu({ id: 'other', label: 'x' }, abo);
    expect(abo.open).not.toHaveBeenCalled();
    s.cmp.onPhoneMenu({ id: 'calendar', label: 'x' }, abo);
    expect(abo.open).toHaveBeenCalled();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const refresh = jest.spyOn((s.cmp as any).store, 'refresh');
    s.cmp.onPhoneMenu({ id: 'refresh', label: 'Aktualisieren' }, abo);
    expect(refresh).toHaveBeenCalled();
  });

  it('shows the calendar button on a wider screen', async () => {
    const s = await start('/teams');
    restore = s.restore;
    expect(screen.getByRole('button', { name: 'Sitzungen abonnieren' })).toBeTruthy();
  });

  describe('teams (spec 003527)', () => {
    it('puts each sub-team right under its parent, with its members, no role and no parent text', async () => {
      const teams = [
        freeTeam({ id: 't-1', name: 'Ersti-Woche' }),
        freeTeam({ id: 't-2', name: 'Party', parentId: 't-1', parentName: 'Ersti-Woche' }),
        freeTeam({ id: 't-3', name: 'Presse', parentId: 'g-1', parentName: 'StuPa' }),
        freeTeam({ id: 't-4', name: 'Solo', memberCount: 1 }),
        freeTeam({ id: 't-5', name: 'Zombie', parentId: 'g-gone', parentName: 'Weg' }),
      ];
      const s = await start('/teams', { teams, items: [team()] });
      restore = s.restore;
      expect(s.cmp.mine().map((r) => [r.team.name, r.depth, r.sub])).toEqual([
        ['Studierendenparlament', 0, '31 Mitglieder'],
        ['Presse', 1, '3 Mitglieder'],
        ['Ersti-Woche', 0, '3 Mitglieder'],
        ['Party', 1, '3 Mitglieder'],
        ['Solo', 0, '1 Mitglied'],
        ['Zombie', 0, '3 Mitglieder'],
      ]);
      const party = screen.getByRole('link', { name: 'Party' }).closest('app-list-item') as HTMLElement;
      expect(party.getAttribute('aria-level')).toBe('2');
      expect(screen.getByRole('link', { name: 'Party' }).getAttribute('href')).toBe('/teams/t-2');
      expect(await runAxe(s.harness.fixture.nativeElement)).toHaveNoViolations();
    });

  });
});

