import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import { Meta } from '@angular/platform-browser';
import { TestBed } from '@angular/core/testing';
import { of, Subject, throwError } from 'rxjs';
import type { PublicTeam } from './public-protocols.models';
import { PublicTeamsComponent } from './public-teams.component';
import { ToastService } from '@stupa-makers/ui-kit';
import { PublicProtocolsService } from './public-protocols.service';

const TEAMS = [
  { id: 'g-2', name: 'AStA', protocolCount: 7, latestDate: '2026-07-14' },
  { id: 'g-1', name: 'Studierendenparlament', protocolCount: 8, latestDate: '2026-09-29' },
];

function makeApi(over: Record<string, jest.Mock> = {}) {
  return { teams: jest.fn(() => of(TEAMS)), ...over };
}

/** A stand-in of the toasts: the kit public screen shows a failed first read as a toast. */
function makeToasts(): Record<string, jest.Mock> {
  const fns: Record<string, jest.Mock> = {};
  return new Proxy(fns, { get: (t, k: string) => (t[k] ??= jest.fn(() => 1)) });
}
let toasts = makeToasts();

async function setup(
  kind: 'protocols' | 'decisions' | undefined = 'protocols',
  api = makeApi(),
  team: readonly string[] = [],
) {
  const view = await render(PublicTeamsComponent, {
    providers: [
      provideRouter([]),
      { provide: PublicProtocolsService, useValue: api },
      { provide: ToastService, useValue: toasts },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: {
            data: kind ? { kind } : {},
            queryParamMap: convertToParamMap({ team: [...team] }),
          },
        },
      },
    ],
  });
  return { ...view, api };
}

describe('PublicTeamsComponent', () => {
  beforeEach(() => {
    localStorage.setItem('ap.locale', 'de');
    toasts = makeToasts();
  });
  afterEach(() => localStorage.clear());

  /** Spec 002400: one row per public Team, with the day of its newest protocol and no count. */
  it('lists the public teams of the protocols with the day of the newest protocol', async () => {
    await setup();
    expect(screen.getByRole('heading', { level: 1, name: 'Öffentliche Protokolle' })).toBeInTheDocument();
    const list = screen.getByRole('list', { name: 'Teams' });
    const rows = within(list).getAllByRole('listitem');
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByRole('link', { name: /AStA/ })).toHaveAttribute('href', '/protocols?team=g-2');
    expect(within(rows[1]).getByRole('link', { name: /Studierendenparlament/ })).toHaveAttribute(
      'href',
      '/protocols?team=g-1',
    );
    expect(within(rows[1]).getByText('Letztes Protokoll 29.09.2026')).toBeInTheDocument();
    expect(document.body.textContent).not.toContain('8');
    expect(TestBed.inject(Meta).getTag('name="robots"')?.content).toBe('noindex');
  });

  /** Spec 002401: the same Teams lead to the decisions. */
  it('leads to the decisions of each team', async () => {
    await setup('decisions');
    expect(screen.getByRole('heading', { level: 1, name: 'Beschlüsse' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /AStA/ })).toHaveAttribute('href', '/decisions?team=g-2');
    expect(screen.queryByText(/öffentliche Fassung/)).toBeNull();
  });

  it('takes the protocols when the route names no page', async () => {
    await setup(undefined);
    expect(screen.getByRole('link', { name: /AStA/ })).toHaveAttribute('href', '/protocols?team=g-2');
  });

  /** The Teams answer after the render, so the router spy is in place before the redirect. */
  async function oldLink(team: readonly string[]) {
    const answer = new Subject<PublicTeam[]>();
    await setup('decisions', makeApi({ teams: jest.fn(() => answer) }), team);
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    answer.next(TEAMS);
    answer.complete();
    return navigate;
  }

  /** Spec 002404: an old link with one public Team opens its page. */
  it('opens the page of the team of an old filter link', async () => {
    const navigate = await oldLink(['g-1']);
    expect(navigate).toHaveBeenCalledWith(['/', 'decisions'], { queryParams: { team: 'g-1' }, replaceUrl: true });
  });

  it('stays on the list for an old link with several teams', async () => {
    const navigate = await oldLink(['g-1', 'g-2']);
    expect(navigate).not.toHaveBeenCalled();
    expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  });

  it('stays on the list for an old link with an unknown team', async () => {
    const navigate = await oldLink(['g-x']);
    expect(navigate).not.toHaveBeenCalled();
  });

  it('says that no team publishes yet and links back to the start', async () => {
    await setup('protocols', makeApi({ teams: jest.fn(() => of([])) }));
    expect(screen.getByText('Noch keine öffentlichen Protokolle')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Zur Startseite/ })).toHaveAttribute('href', '/');
  });

  it('says that no decision is public yet', async () => {
    await setup('decisions', makeApi({ teams: jest.fn(() => of([])) }));
    expect(screen.getByText('Noch keine öffentlichen Beschlüsse')).toBeInTheDocument();
  });

  it('reports a failed read', async () => {
    const teams = jest
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('down')))
      .mockReturnValue(of(TEAMS));
    await setup('protocols', makeApi({ teams }));
    const toast = toasts['show'].mock.calls[0][0];
    expect(toast.text).toContain('Die Protokolle konnten nicht geladen werden.');
    toast.closed('action');
    expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  });

  it('localizes to English', async () => {
    localStorage.setItem('ap.locale', 'en');
    await setup();
    expect(screen.getAllByText(/^Latest protocol /)).toHaveLength(2);
  });
});
