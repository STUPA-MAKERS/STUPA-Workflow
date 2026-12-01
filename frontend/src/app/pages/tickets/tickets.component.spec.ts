import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { Observable, Subject, map, of, throwError } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import type { PersonRef } from '@core/api/models';
import {
  TicketsApiService,
  type TicketArea,
  type TicketListItem,
  type TicketPage,
  type TicketQuery,
} from '@core/api/tickets.service';
import { MEDIA, PageFrame } from '@stupa-makers/ui-kit';
import { matchMediaQueries } from '../../../testing/meeting-fixtures';
import { RailStatusService } from '../../layout/rail-status.service';
import { TicketsPageService } from './tickets-page.service';
import { TICKET_PAGE, TicketsComponent } from './tickets.component';
import { loadErrorToast, retryLoadError } from '../../../testing/load-error';

@Component({
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: true, template: '<p>detail</p>'
})
class DetailStub {}

@Component({ changeDetection: ChangeDetectionStrategy.Eager, standalone: true, template: '' })
class NoneStub {}

const NOW = new Date(2026, 9, 15, 18, 0);
const MARA: PersonRef = { principalId: 'p1', displayName: 'Mara Keller' };

function ticket(over: Partial<TicketListItem> = {}): TicketListItem {
  return {
    id: 't42',
    number: 'T-0042',
    areaId: 'a-plat',
    kind: 'bug',
    categoryId: null,
    title: 'Upload bricht bei PDF über 10 MB ab',
    status: 'new',
    reporter: { principalId: 'r1', displayName: 'Lea Hoffmann', email: null, anonymized: false },
    assignee: null,
    createdAt: new Date(2026, 9, 15, 17, 48).toISOString(),
    updatedAt: new Date(2026, 9, 15, 17, 48).toISOString(),
    ...over,
  };
}

/** The anonymous report has only the e-mail, which the cut sub line never shows. */
const OPEN = [
  ticket(),
  ticket({
    id: 't40',
    number: 'T-0040',
    kind: 'idea',
    title: 'Protokoll-PDF zeigt im Kopf das falsche Datum',
    status: 'in_progress',
    assignee: MARA,
    reporter: { principalId: null, displayName: null, email: 'kassenwart.fachschaft-technik@student.example.org', anonymized: false },
    createdAt: new Date(2026, 9, 14, 21, 14).toISOString(),
  }),
];
const CLOSED = [
  ticket({ id: 't30', number: 'T-0030', title: 'Alter Fehler', status: 'done' }),
  ticket({ id: 't31', number: 'T-0031', title: 'Abgelehnt', status: 'rejected' }),
];

function pageOf(items: TicketListItem[], total = items.length): TicketPage {
  return { items, total, limit: TICKET_PAGE, offset: 0 };
}

const isClosedQuery = (q: TicketQuery) => q.status?.join() === 'done,rejected';

type Answer = (q: TicketQuery) => Observable<TicketPage>;

/** The default server: the open rows and two closed ones. */
const defaultAnswer: Answer = (q) => {
  if (isClosedQuery(q)) return of(pageOf(q.limit === 1 ? CLOSED.slice(0, 1) : CLOSED, CLOSED.length));
  return of(pageOf(OPEN));
};

function area(over: Partial<TicketArea> = {}): TicketArea {
  return {
    id: 'a-plat',
    name: 'Plattform',
    gremiumId: null,
    platform: true,
    notifyNew: true,
    inApp: true,
    categories: [],
    mine: true,
    ...over,
  };
}
const ASTA = area({
  id: 'a-asta',
  name: 'AStA-Büro',
  gremiumId: 'g1',
  platform: false,
  categories: [{ id: 'c1', name: 'Raumanfrage' }],
});

interface Opts {
  answer?: Answer;
  areas?: Observable<TicketArea[]>;
  /** The viewer holds only `ticket.work` in a Gremium, not `ticket.manage`. */
  workOnly?: boolean;
  assignees?: Observable<PersonRef[]>;
  /** The viewer holds `ticket.manage` (default); false: the own tickets of a reporter. */
  manager?: boolean;
}

/** The clock of the row ages, and the rows compute again with it. */
async function start(url = '/tickets', opts: Opts = {}) {
  localStorage.setItem('ap.locale', 'de');
  let answer = opts.answer ?? defaultAnswer;
  const api = {
    list: jest.fn((q: TicketQuery) => answer(q)),
    mine: jest.fn((q: TicketQuery) =>
      answer(q).pipe(
        map((page) => ({ ...page, items: page.items.map(({ reporter: _r, assignee: _a, ...rest }) => rest) })),
      ),
    ),
    assignees: jest.fn(() => opts.assignees ?? of([MARA, { principalId: null, displayName: 'Weg' }, { principalId: 'p3', displayName: null }])),
    areas: jest.fn(() => opts.areas ?? of([area()])),
  };
  const rail = { refresh: jest.fn() };
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'tickets',
          component: TicketsComponent,
          children: [
            { path: '', component: NoneStub },
            { path: ':id', component: DetailStub },
          ],
        },
      ]),
      { provide: TicketsApiService, useValue: api },
      { provide: RailStatusService, useValue: rail },
      {
        provide: AuthService,
        useValue: {
          displayName: () => 'Mia',
          can: (p: string) => (opts.manager ?? true) && !opts.workOnly && p === 'ticket.manage',
          worksOnTickets: () => opts.manager ?? true,
        },
      },
    ],
  });
  const harness = await RouterTestingHarness.create();
  const cmp = await harness.navigateByUrl(url, TicketsComponent);
  cmp.now = () => NOW;
  cmp.items.set([...cmp.items()]);
  harness.detectChanges();
  const router = TestBed.inject(Router);
  const page = harness.routeDebugElement!.injector.get(TicketsPageService);
  const go = async (path: string) => {
    await router.navigateByUrl(path);
    harness.detectChanges();
  };
  const setAnswer = (a: Answer) => (answer = a);
  return { harness, cmp, api, rail, router, page, go, setAnswer };
}

const groupTitles = () =>
  Array.from(document.querySelectorAll('app-list-group h2')).map((h) => h.textContent?.replace(/\s+/g, ' ').trim());

describe('TicketsComponent', () => {
  afterEach(() => localStorage.clear());

  /** The one-tap way to the pull to refresh (app spec 000514). */
  it('reloads the list from "Aktualisieren" in the phone menu', async () => {
    const { cmp } = await start();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = cmp as any;
    expect(c.phoneMenu().map((sec: { items: { id: string }[] }) => sec.items[0].id)).toEqual(['new', 'refresh']);
    c.onPhoneMenu({ id: 'new', label: '' });
    expect(c.newOpen()).toBe(true);
    const refresh = jest.spyOn(c, 'refreshList');
    c.onPhoneMenu({ id: 'other', label: '' });
    expect(refresh).not.toHaveBeenCalled();
    c.onPhoneMenu({ id: 'refresh', label: 'Aktualisieren' });
    expect(refresh).toHaveBeenCalled();
  });

  /** "Ticket anlegen" (spec 002712): the new ticket opens and the list loads again. */
  it('opens a ticket that the team wrote by hand and loads the list again', async () => {
    const { cmp, api, router, harness } = await start();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = cmp as any;
    await userEvent.click(screen.getByRole('button', { name: 'Ticket anlegen' }));
    expect(c.newOpen()).toBe(true);
    const calls = api.list.mock.calls.length;
    c.onCreated({ id: 't99' });
    await harness.fixture.whenStable();
    expect(c.newOpen()).toBe(false);
    expect(api.list.mock.calls.length).toBeGreaterThan(calls);
    expect(router.url).toBe('/tickets/t99');
  });

  it('offers no "Ticket anlegen" to a reporter', async () => {
    const { cmp } = await start('/tickets', { manager: false });
    expect(screen.queryByRole('button', { name: 'Ticket anlegen' })).toBeNull();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((cmp as any).phoneMenu()).toHaveLength(1);
  });

  it('groups the open tickets and folds the closed ones with their number', async () => {
    const { api, rail } = await start();
    expect(api.list).toHaveBeenCalledWith({
      kind: [],
      area: [],
      assignee: null,
      q: null,
      status: ['new', 'in_progress', 'waiting'],
      limit: TICKET_PAGE,
      offset: 0,
    });
    expect(api.list).toHaveBeenCalledWith(expect.objectContaining({ status: ['done', 'rejected'], limit: 1 }));
    expect(groupTitles()).toEqual(['Neu', 'In Bearbeitung', 'Erledigt oder abgelehnt']);
    expect(screen.getByRole('searchbox')).toHaveAttribute('placeholder', '4 Tickets durchsuchen');

    const link = screen.getByRole('link', { name: /Upload bricht/ });
    expect(link).toHaveAttribute('href', '/tickets/t42');
    const row = link.closest('app-list-item')!;
    expect(row).toHaveTextContent('T-0042 · Lea Hoffmann · vor 12 Min.');
    expect(row).toHaveTextContent('Fehler');
    expect(row.querySelector('.tk__nobody')).not.toBeNull();
    const other = screen.getByRole('link', { name: /Protokoll-PDF/ }).closest('app-list-item')!;
    expect(other.querySelector('.li__sub')).toHaveTextContent(/^T-0040 · gestern$/);
    expect(other.querySelector('.li__sub .mono')).toHaveTextContent('T-0040');
    expect(other.querySelector('.tk__kind')).toHaveAttribute('data-kind', 'idea');
    expect(other).not.toHaveTextContent('kassenwart');
    expect(other.querySelector('app-avatar')).not.toBeNull();
    expect(rail.refresh).not.toHaveBeenCalled();
  });

  it('shows the closed tickets on request', async () => {
    const { harness, api } = await start();
    await userEvent.click(screen.getByRole('button', { name: /2 abgeschlossene Tickets zeigen/ }));
    harness.detectChanges();
    expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ status: ['done', 'rejected'], limit: TICKET_PAGE }));
    expect(screen.getByRole('link', { name: /Alter Fehler/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /abgeschlossene Tickets zeigen/ })).not.toBeInTheDocument();
  });

  it('draws the groups and rows of the list while it loads, and names no count yet', async () => {
    await start('/tickets', { answer: () => new Subject<TicketPage>() });
    expect(screen.getByRole('searchbox')).toHaveAttribute('placeholder', 'Tickets durchsuchen');
    expect(document.querySelectorAll('.tk__skel app-list-group')).toHaveLength(2);
    expect(document.querySelectorAll('.tk__skel .sk__item')).toHaveLength(6);
    expect(document.querySelectorAll('.tk__skel .sk__itemLead')).toHaveLength(6);
    expect(document.querySelectorAll('.tk__skel .sk__itemAvatar')).toHaveLength(6);
    expect(screen.getByRole('status')).toHaveTextContent('Tickets werden geladen');
  });

  it('loads page 0 again on a pull to refresh', async () => {
    const { cmp, api } = await start();
    const before = api.list.mock.calls.length;
    (cmp as unknown as { refreshList(): void }).refreshList();
    expect(api.list.mock.calls.length).toBeGreaterThan(before);
    expect(api.list.mock.calls[before][0]).toMatchObject({ offset: 0 });
  });

  it('asks for the closed tickets only once at a time, and stays on a failure', async () => {
    const pending = new Subject<TicketPage>();
    const { harness, cmp, api, setAnswer } = await start();
    setAnswer(() => pending);
    cmp.showClosed();
    cmp.showClosed();
    expect(api.list).toHaveBeenCalledTimes(3);
    pending.error(new Error('down'));
    harness.detectChanges();
    expect(cmp.closedLoading()).toBe(false);
    expect(cmp.closedItems()).toBeNull();
  });

  it('drops a closed list that a filter change overtook', async () => {
    const pending = new Subject<TicketPage>();
    const { cmp, go, setAnswer } = await start();
    setAnswer((q) => (isClosedQuery(q) && q.limit === TICKET_PAGE ? pending : defaultAnswer(q)));
    cmp.showClosed();
    await go('/tickets?kind=bug');
    pending.next(pageOf(CLOSED));
    expect(cmp.closedItems()).toBeNull();
  });

  /** There is no closed group outside the default view. */
  it('filters by state, kind and assignee through the query params', async () => {
    const { harness, cmp, api, router } = await start();
    cmp.setStatus('done');
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(router.url).toBe('/tickets?status=done');
    expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ status: ['done'] }));
    expect(cmp.closedTotal()).toBe(0);

    cmp.setKind('bug');
    await harness.fixture.whenStable();
    cmp.setAssignee('me');
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(router.url).toBe('/tickets?status=done&kind=bug&assignee=me');
    expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ kind: ['bug'], assignee: 'me' }));
    expect(cmp.kindChipLabel()).toBe('Kategorie: Fehler');
    expect(cmp.assigneeChipLabel()).toBe('Zugewiesen: Mir');
    expect(cmp.statusChipLabel()).toBe('Status: Erledigt');

    cmp.setStatus('open');
    await harness.fixture.whenStable();
    cmp.setKind('');
    await harness.fixture.whenStable();
    cmp.setAssignee('');
    await harness.fixture.whenStable();
    cmp.setStatus('');
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(router.url).toBe('/tickets');
    expect(cmp.kindChipLabel()).toBe('Kategorie');
    expect(cmp.assigneeChipLabel()).toBe('Zugewiesen');
    expect(cmp.statusChipLabel()).toBe('Status: Offen');
  });

  it('lists the people with tickets, and names an unknown one by the chip', async () => {
    const { cmp, go } = await start('/tickets?assignee=p1');
    expect(cmp.assigneeOptions().map((o) => o.label)).toEqual(['Alle', 'Mir', 'Niemandem', 'Mara Keller', 'p3']);
    expect(cmp.assigneeChipLabel()).toBe('Zugewiesen: Mara Keller');
    await go('/tickets?assignee=gone');
    expect(cmp.assigneeChipLabel()).toBe('Zugewiesen');
  });

  it('works without the list of people', async () => {
    const { cmp } = await start('/tickets', { assignees: throwError(() => new Error('x')) });
    expect(cmp.assigneeOptions()).toHaveLength(3);
  });

  it('reads every state, and falls back to the default for bad params', async () => {
    const { cmp, go } = await start('/tickets?status=all&q=%20pdf%20');
    expect(cmp.statusFilter()).toBe('all');
    expect(cmp.q()).toBe('pdf');
    expect(cmp.statusOptions().map((o) => o.label)).toEqual([
      'Offen',
      'Neu',
      'In Bearbeitung',
      'Wartet auf Antwort',
      'Erledigt',
      'Abgelehnt',
      'Alle',
    ]);
    await go('/tickets?status=bogus&kind=bogus');
    expect(cmp.statusFilter()).toBe('open');
    expect(cmp.kindFilter()).toBe('');
  });

  it('groups all four states in the view "Alle"', async () => {
    await start('/tickets?status=all', { answer: () => of(pageOf([...OPEN, ...CLOSED])) });
    expect(groupTitles()).toEqual(['Neu', 'In Bearbeitung', 'Erledigt', 'Abgelehnt']);
  });

  it('resets every filter and the search', async () => {
    const { harness, cmp, router } = await start('/tickets?q=pdf&status=done');
    expect(cmp.activeFilterCount()).toBe(2);
    await userEvent.click(screen.getByRole('button', { name: 'Filter zurücksetzen' }));
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(router.url).toBe('/tickets');
    expect(cmp.search.text()).toBe('');
    expect(screen.queryByRole('button', { name: 'Filter zurücksetzen' })).not.toBeInTheDocument();
  });

  it('searches while the user types', async () => {
    const { harness, router } = await start();
    await userEvent.type(screen.getByRole('searchbox'), 'pdf{Enter}');
    await harness.fixture.whenStable();
    expect(router.url).toBe('/tickets?q=pdf');
    await userEvent.clear(screen.getByRole('searchbox'));
    await userEvent.type(screen.getByRole('searchbox'), '{Enter}');
    await harness.fixture.whenStable();
    expect(router.url).toBe('/tickets');
  });

  it('says that there are no tickets, or that none matches', async () => {
    const { go, setAnswer } = await start('/tickets', { answer: () => of(pageOf([])) });
    expect(screen.getByText('Keine Tickets')).toBeInTheDocument();
    setAnswer(() => of(pageOf([])));
    await go('/tickets?kind=idea');
    expect(screen.getByText('Kein Ticket passt zu den Filtern.')).toBeInTheDocument();
  });

  it('names a failed read, and counts no closed tickets after their failure', async () => {
    const { cmp, harness, setAnswer } = await start('/tickets', { answer: () => throwError(() => new Error('down')) });
    expect(loadErrorToast()).toContain('Die Tickets konnten nicht geladen werden.');
    expect(cmp.closedTotal()).toBe(0);
    expect(cmp.hasRows()).toBe(false);
    setAnswer(defaultAnswer);
    retryLoadError();
    harness.detectChanges();
    expect(cmp.error()).toBe(false);
    expect(cmp.hasRows()).toBe(true);
  });

  it('loads the next page, once at a time', async () => {
    const pending = new Subject<TicketPage>();
    const { harness, cmp, api, setAnswer } = await start('/tickets', {
      answer: (q) => (isClosedQuery(q) ? of(pageOf([])) : of(pageOf(OPEN.slice(0, 1), 2))),
    });
    expect(cmp.hasMore()).toBe(true);
    setAnswer(() => pending);
    await userEvent.click(screen.getByRole('button', { name: 'Weitere laden' }));
    cmp.loadMore();
    expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ offset: 1 }));
    pending.next(pageOf(OPEN.slice(1), 2));
    pending.complete();
    harness.detectChanges();
    expect(cmp.items()).toHaveLength(2);
    expect(screen.queryByRole('button', { name: 'Weitere laden' })).not.toBeInTheDocument();
  });

  it('keeps the rows when the next page fails or a filter overtook it', async () => {
    const { cmp, go, setAnswer } = await start('/tickets', {
      answer: (q) => (isClosedQuery(q) ? of(pageOf([])) : of(pageOf(OPEN.slice(0, 1), 2))),
    });
    setAnswer(() => throwError(() => new Error('x')));
    cmp.loadMore();
    expect(cmp.loadingMore()).toBe(false);
    expect(cmp.items()).toHaveLength(1);

    const pending = new Subject<TicketPage>();
    setAnswer(() => pending);
    cmp.loadMore();
    setAnswer((q) => (isClosedQuery(q) ? of(pageOf([])) : of(pageOf(OPEN.slice(0, 1), 2))));
    await go('/tickets?kind=bug');
    pending.next(pageOf(OPEN.slice(1), 2));
    expect(cmp.items()).toHaveLength(1);
  });

  it('drops answers that a newer filter overtook', async () => {
    const slow = new Subject<TicketPage>();
    const slowClosed = new Subject<TicketPage>();
    const { cmp, go, setAnswer } = await start();
    setAnswer((q) => (isClosedQuery(q) ? slowClosed : slow));
    await go('/tickets?kind=bug');
    setAnswer(defaultAnswer);
    await go('/tickets?kind=idea');
    slow.next(pageOf([]));
    slow.error(new Error('late'));
    slowClosed.next(pageOf([], 99));
    expect(cmp.items()).toHaveLength(2);
    expect(cmp.error()).toBe(false);
    expect(cmp.closedTotal()).toBe(2);
  });

  it('drops a late failure of the closed count', async () => {
    const slowClosed = new Subject<TicketPage>();
    const { cmp, go, setAnswer } = await start();
    setAnswer((q) => (isClosedQuery(q) ? slowClosed : defaultAnswer(q)));
    await go('/tickets?kind=bug');
    setAnswer(defaultAnswer);
    await go('/tickets?kind=idea');
    slowClosed.error(new Error('late'));
    expect(cmp.closedTotal()).toBe(2);
  });

  /** A failed reload keeps the rows. */
  it('loads again when the detail changed a ticket, and keeps the shown closed tickets', async () => {
    const { harness, cmp, api, rail, page, setAnswer } = await start();
    cmp.showClosed();
    harness.detectChanges();
    api.list.mockClear();
    page.notify('t42');
    harness.detectChanges();
    expect(rail.refresh).toHaveBeenCalled();
    expect(api.list).toHaveBeenCalledWith(expect.objectContaining({ status: ['done', 'rejected'], limit: TICKET_PAGE }));
    expect(cmp.closedItems()).toHaveLength(2);

    setAnswer(() => throwError(() => new Error('x')));
    page.notify('t42');
    harness.detectChanges();
    expect(cmp.items()).toHaveLength(2);
    expect(cmp.error()).toBe(false);
  });

  it('marks the open ticket and goes back to the list with the filters', async () => {
    const { harness, cmp, router, go } = await start('/tickets/t40?kind=idea');
    expect(cmp.selectedId()).toBe('t40');
    cmp.closeDetail();
    await harness.fixture.whenStable();
    expect(router.url).toBe('/tickets?kind=idea');
    expect(cmp.selectedId()).toBeNull();
    await go('/tickets/t42');
    expect(cmp.selectedId()).toBe('t42');
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000675): a phone list row ends with its last text, not with an arrow. */
  it('ends a phone row without an arrow, and keeps the arrow on a one-pane tablet', async () => {
    const tablet = await start('/tickets');
    expect((tablet.harness.routeNativeElement as HTMLElement).querySelector('app-row-chevron')).not.toBeNull();
    TestBed.resetTestingModule();
    const restore = matchMediaQueries(MEDIA.phone);
    try {
      const phone = await start('/tickets');
      expect((phone.harness.routeNativeElement as HTMLElement).querySelector('app-list-item')).not.toBeNull();
      expect((phone.harness.routeNativeElement as HTMLElement).querySelector('app-row-chevron')).toBeNull();
    } finally {
      restore();
    }
  });

  /** Leaving the page frees the frame. */
  it('shows the list beside the detail on a wide screen', async () => {
    const restore = matchMediaQueries(MEDIA.wide);
    try {
      const { harness, page } = await start('/tickets/t40');
      await harness.fixture.whenStable();
      harness.detectChanges();
      expect(page.split()).toBe(true);
      expect(TestBed.inject(PageFrame).fill()).toBe(true);
      const row = screen.getByRole('link', { name: /Protokoll-PDF/ }).closest('app-list-item')!;
      expect(row.querySelector('app-row-chevron')).toBeNull();
      harness.fixture.destroy();
      expect(TestBed.inject(PageFrame).fill()).toBe(false);
    } finally {
      restore();
    }
  });

  it('lists the own tickets of a reporter without people', async () => {
    const { cmp, api } = await start('/tickets', { manager: false });
    expect(api.mine).toHaveBeenCalled();
    expect(api.list).not.toHaveBeenCalled();
    expect(api.assignees).not.toHaveBeenCalled();
    expect(screen.getByRole('link', { name: /Upload bricht/ })).toBeInTheDocument();
    expect(screen.queryByText(/Lea Hoffmann/)).not.toBeInTheDocument();
    expect(document.querySelector('.tk__nobody')).toBeNull();
    expect(document.querySelector('app-avatar')).toBeNull();
    expect(screen.queryByRole('button', { name: /Zugewiesen/ })).not.toBeInTheDocument();
    const row = cmp.groups()[0].rows[0];
    expect(row.sub).not.toContain('Lea');
    expect(row.assignee).toBeNull();
  });

  describe('Bereiche', () => {
    it('shows no Bereich chip with one own Bereich, and reads the Bereiche once', async () => {
      const { api, page } = await start();
      expect(api.areas).toHaveBeenCalledTimes(1);
      expect(page.areas()).toHaveLength(1);
      expect(screen.queryByRole('button', { name: /Bereich/ })).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Kategorie/ })).toBeInTheDocument();
    });

    it('filters by the Bereich with more than one own Bereich, and names it in the row', async () => {
      const rows = [ticket(), ticket({ id: 't50', areaId: 'a-asta', kind: null, categoryId: 'c1', title: 'Raum 9-012' })];
      const { cmp, api, go } = await start('/tickets', {
        areas: of([area(), ASTA, area({ id: 'a-x', name: 'Fremd', platform: false, mine: false })]),
        answer: (q) => of(pageOf(isClosedQuery(q) ? [] : rows)),
      });
      expect(cmp.areaOptions().map((o) => o.label)).toEqual(['Alle', 'Plattform', 'AStA-Büro']);
      expect(screen.getByRole('button', { name: /Bereich/ })).toBeInTheDocument();
      const row = cmp.groups()[0].rows[1];
      expect(row.icon).toBe('ticket');
      expect(row.kindLabel).toBe('Raumanfrage');
      expect(row.sub).toContain('AStA-Büro');
      expect(cmp.chips().map((c) => c.key)).toEqual(['area', 'kind', 'assignee']);
      cmp.setFilter('area', 'a-asta');
      cmp.setFilter('area', '');
      cmp.setArea('');
      cmp.setArea('a-asta');
      await go('/tickets?area=a-asta');
      expect(cmp.areaFilter()).toBe('a-asta');
      expect(cmp.activeFilterCount()).toBe(1);
      expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ area: ['a-asta'] }));
      expect(cmp.areaChipLabel()).toContain('AStA-Büro');
    });

    it('shows no kind chip to a person who does not work in Plattform', async () => {
      const row = ticket({ areaId: 'a-asta', kind: null, categoryId: null });
      const { cmp } = await start('/tickets', {
        workOnly: true,
        areas: of([area({ mine: false }), ASTA]),
        answer: (q) => of(pageOf(isClosedQuery(q) ? [] : [row])),
      });
      expect(screen.queryByRole('button', { name: /Kategorie/ })).not.toBeInTheDocument();
      expect(cmp.groups()[0].rows[0].kindLabel).toBe('Keine');
    });

    it('works without the list of the Bereiche', async () => {
      const { page } = await start('/tickets', { areas: throwError(() => new Error('x')) });
      expect(page.areas()).toEqual([]);
    });
  });
});
