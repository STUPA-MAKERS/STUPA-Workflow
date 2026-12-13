import { ChangeDetectionStrategy, Component } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
  type TestRequest,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ToastService } from '@stupa-makers/ui-kit';
import { USE_MOCK_API } from '@core/api/api.config';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { AuthService } from '@core/auth/auth.service';
import type {
  ApplicationListItemWire,
  ApplicationTypeListItemWire,
  Page,
  StateOutWire,
  TransitionOutWire,
} from '@core/api/models';
import type { BudgetTreeNode } from '../budget/budget-tree.api';
import { RailStatusService } from '../../layout/rail-status.service';
import { ApplicationsListComponent, actionErrorKey } from './applications-list.component';
import { ApplicationsPageService } from './applications-page.service';
import { loadErrorToast } from '../../../testing/load-error';
import { kindSpies } from '../../../testing/toast';

/** The dots of the meta lines: one between two parts (spec github.com/STUPA-MAKERS/ui-kit:001961). */
const dots = (root: ParentNode = document) =>
  [...root.querySelectorAll('.ml__parts')].reduce((n, l) => n + Math.max(0, l.children.length - 1), 0);

/** The detail of the outlet. The detail has its own spec; here only the route matters. */
@Component({
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: true, template: '<p>detail</p>'
})
class DetailStub {}

@Component({ changeDetection: ChangeDetectionStrategy.Eager, standalone: true, template: '' })
class NoneStub {}

@Component({ changeDetection: ChangeDetectionStrategy.Eager, standalone: true, template: '' })
class ApplyStub {}

const SUBMITTED: StateOutWire = {
  id: 's1',
  key: 'submitted',
  label: { de: 'Eingereicht', en: 'Submitted' },
  color: '#4a90d9',
  editAllowed: true,
};
const REVIEW: StateOutWire = {
  id: 's2',
  key: 'review',
  label: { de: 'In Prüfung', en: 'In review' },
  color: '#e8a33d',
  editAllowed: false,
};

const TYPES: Page<ApplicationTypeListItemWire> = {
  items: [{ id: 't1', name: 'Förderantrag', hasBudget: true, active: true, activeFormVersionId: 'v1' }],
  total: 1,
  limit: 20,
  offset: 0,
};

function row(over: Partial<ApplicationListItemWire> = {}): ApplicationListItemWire {
  return {
    id: 'app-1',
    typeId: 't1',
    title: 'Zuschuss Kennenlernwochenende',
    state: SUBMITTED,
    gremiumId: null,
    amount: '1250.00',
    currency: 'EUR',
    createdAt: '2026-09-26T12:00:00',
    updatedAt: '2026-09-26T12:00:00',
    archivedAt: null,
    ...over,
  };
}

const ROWS: ApplicationListItemWire[] = [
  row(),
  row({ id: 'app-2', title: 'Flyer für die Hochschulgruppen-Messe', state: REVIEW, amount: '480.00', createdAt: '2026-09-02T12:00:00' }),
  row({ id: 'app-3', title: 'Trikots', amount: null, createdAt: '2026-08-15T12:00:00', archivedAt: '2026-09-01T10:00:00Z' }),
];

function page(items: ApplicationListItemWire[], total = items.length, offset = 0): Page<ApplicationListItemWire> {
  return { items, total, limit: 20, offset };
}

const TREE: BudgetTreeNode[] = [
  {
    id: 'b1',
    parentId: null,
    name: 'Haushalt',
    active: true,
    children: [
      { id: 'b2', parentId: 'b1', name: 'Kultur', active: true, children: [] },
      { id: 'b3', parentId: 'b1', name: 'Versteckt', active: false, children: [] },
    ],
  } as unknown as BudgetTreeNode,
];

const ALL = [
  'application.read',
  'application.transition',
  'application.export',
  'application.archive',
  'application.force_status',
  'application.delete',
];

const LIST = (r: { url: string; method: string }) => r.method === 'GET' && r.url === '/api/applications';

interface Opts {
  perms?: string[];
  rows?: ApplicationListItemWire[];
  total?: number;
  tree?: BudgetTreeNode[] | 'error';
  types?: 'error';
  /** Leave the first list request open. */
  holdList?: boolean;
}

/** The row menu renders its items after a timer, so it needs change detection on its own. */
async function start(url = '/applications', opts: Opts = {}) {
  const perms = new Set(opts.perms ?? ALL);
  const rail = { refresh: jest.fn() };
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'applications',
          component: ApplicationsListComponent,
          children: [
            { path: '', component: NoneStub },
            { path: ':id', component: DetailStub },
          ],
        },
        { path: 'apply', component: ApplyStub },
      ]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      { provide: AuthService, useValue: { can: (p: string) => perms.has(p) } },
      { provide: RailStatusService, useValue: rail },
    ],
  });
  const http = TestBed.inject(HttpTestingController);
  const harness = await RouterTestingHarness.create();
  const cmp = await harness.navigateByUrl(url, ApplicationsListComponent);
  harness.fixture.autoDetectChanges(true);
  if (opts.types === 'error') {
    http.expectOne((r) => r.url === '/api/application-types').flush({}, { status: 500, statusText: 'x' });
  } else {
    http.expectOne((r) => r.url === '/api/application-types').flush(TYPES);
  }
  const tree = opts.tree ?? TREE;
  const treeReq = http.expectOne((r) => r.url === '/api/budgets');
  if (tree === 'error') treeReq.flush({}, { status: 403, statusText: 'x' });
  else treeReq.flush(tree);
  let first: TestRequest | null = null;
  if (opts.holdList) first = http.expectOne(LIST);
  else http.expectOne(LIST).flush(page(opts.rows ?? ROWS, opts.total));
  harness.detectChanges();
  const router = TestBed.inject(Router);
  const toast = TestBed.inject(ToastService);
  const pageService = harness.routeDebugElement!.injector.get(ApplicationsPageService);
  /** Navigate and answer the reload of the list. */
  const go = async (path: string, items = opts.rows ?? ROWS) => {
    await router.navigateByUrl(path);
    const req = http.expectOne(LIST);
    req.flush(page(items));
    harness.detectChanges();
    return req;
  };
  const settle = async () => {
    await harness.fixture.whenStable();
    harness.detectChanges();
  };
  return { harness, cmp, http, router, toast, rail, pageService, go, settle, first };
}

/** Open the row menu of a row and answer its transitions. */
async function openRowMenu(
  http: HttpTestingController,
  title: string,
  transitions: TransitionOutWire[] = [],
  detect: () => void = () => {},
) {
  const trigger = screen.getByRole('button', { name: `Aktionen für ${title}` });
  await userEvent.click(trigger);
  const req = http.expectOne((r) => r.url.endsWith('/transitions'));
  req.flush(transitions);
  await new Promise((r) => setTimeout(r));
  detect();
  return req;
}

/** Let a download run without a real file. Returns the undo. */
function stubDownload() {
  const u = URL as unknown as { createObjectURL?: unknown; revokeObjectURL?: unknown };
  u.createObjectURL = () => 'blob:mock';
  u.revokeObjectURL = () => undefined;
  const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
  return () => click.mockRestore();
}

describe('ApplicationsListComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  describe('rows', () => {
    it('groups the rows by the month of submission', async () => {
      await start();
      const months = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent?.trim());
      expect(months).toEqual(['September 2026', 'August 2026']);
      const sept = screen.getByRole('region', { name: 'September 2026' });
      expect(within(sept).getAllByRole('listitem')).toHaveLength(2);
    });

    /** Without an amount there is no placeholder. */
    it('shows title, status text, type and amount; an archived row says so', async () => {
      await start();
      expect(screen.getByRole('link', { name: 'Zuschuss Kennenlernwochenende' })).toBeInTheDocument();
      expect(screen.getAllByText('Eingereicht').length).toBeGreaterThan(0);
      const items = screen.getAllByRole('listitem');
      expect(items.filter((li) => within(li).queryByText('Förderantrag')).length).toBe(3);
      expect(screen.getByText('1.250,00 €')).toBeInTheDocument();
      expect(screen.getByText('Archiviert')).toBeInTheDocument();
      const trikots = screen.getByRole('link', { name: 'Trikots' }).closest('app-list-item')!;
      expect(trikots.querySelector('.amt__value')).toBeNull();
    });

    /** An amount that the browser cannot read stays as the server sent it. */
    it('names an untitled row and leaves an unknown type and a missing state out', async () => {
      await start('/applications', {
        rows: [row({ title: '  ', typeId: 'unknown', state: null, amount: 'abc', currency: null })],
      });
      expect(screen.getByRole('link', { name: 'Ohne Titel' })).toBeInTheDocument();
      expect(screen.getByText('abc')).toBeInTheDocument();
      expect(dots()).toBe(0);
    });

    it('starts an archived row without state and type with the marker, not with a dot', async () => {
      await start('/applications?archived=all', {
        rows: [row({ typeId: 'unknown', state: null, archivedAt: '2026-09-01T10:00:00Z' })],
      });
      expect(screen.getByText('Archiviert')).toBeInTheDocument();
      expect(dots()).toBe(0);
    });

    it('says that a draft is not submitted yet (spec 001710)', async () => {
      await start('/applications', { rows: [row({ state: { ...SUBMITTED, isInitial: true } })] });
      expect(screen.getByText('Noch nicht eingereicht')).toBeInTheDocument();
      expect(screen.queryByText('Eingereicht')).toBeNull();
    });

    it('marks an observed row "Beobachtet", with a dot only after a part before it', async () => {
      await start('/applications', {
        rows: [row({ observed: true }), row({ id: 'r-bare', typeId: 'unknown', state: null, observed: true })],
      });
      expect(screen.getAllByText('Beobachtet')).toHaveLength(2);
      expect(dots()).toBe(2);
    });

    /** The chevron is decoration, and the row menu in the menu slot stays the control (spec github.com/STUPA-MAKERS/ui-kit:001920). */
    it('puts a chevron at the end of the trail and the row menu in the menu slot in the full-width list', async () => {
      const { cmp } = await start();
      expect(cmp.split()).toBe(false);
      const chevrons = document.querySelectorAll('.apps__trail .apps__chev');
      expect(chevrons).toHaveLength(ROWS.length);
      expect(chevrons[0].getAttribute('aria-hidden')).toBe('true');
      expect(document.querySelectorAll('.li__menu app-row-transitions-menu')).toHaveLength(ROWS.length);
    });

    it('formats an amount without a currency as euros', async () => {
      await start('/applications', { rows: [row({ currency: null, amount: '12.50' })] });
      expect(screen.getByText('12,50 €')).toBeInTheDocument();
    });

    it('opens the filter sheets from the bottom on a phone', async () => {
      const original = window.matchMedia;
      window.matchMedia = ((q: string) => ({ ...original(q), matches: q === '(max-width: 767.98px)' })) as typeof window.matchMedia;
      try {
        const { cmp } = await start();
        expect(cmp.sheetSide()).toBe('bottom');
        expect(screen.getByRole('button', { name: 'Liste sortieren oder exportieren' })).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Exportieren' })).not.toBeInTheDocument();
      } finally {
        window.matchMedia = original;
      }
    });

    it('shows one group without a heading while the list sorts by amount', async () => {
      const { go } = await start();
      await go('/applications?sort=amount&order=desc');
      expect(screen.queryAllByRole('heading', { level: 2 })).toHaveLength(0);
      expect(screen.getAllByRole('listitem')).toHaveLength(3);
    });

    it('shows the empty text and no group for no rows', async () => {
      const { cmp } = await start('/applications', { rows: [] });
      expect(screen.getByText('Keine Anträge gefunden.')).toBeInTheDocument();
      expect(cmp.groups()).toEqual([]);
      cmp.sortField.set('amount');
      expect(cmp.groups()).toEqual([]);
    });

    /**
     * The heading of the first group and the rows in the geometry of `app-list-item` show at once
     * (`skel-in`), so the page never opens blank. In one column the rows sit in a row group, as the
     * loaded rows do.
     */
    it('holds the place of the loaded list while it loads: a month heading and rows', async () => {
      const { first, harness, cmp } = await start('/applications', { holdList: true });
      const el = harness.fixture.nativeElement as HTMLElement;
      expect(el.querySelector('.apps__skel')).toHaveClass('skel-in');
      expect(el.querySelector('.apps__skel app-list-group h2 .skel-text')).not.toBeNull();
      expect(el.querySelectorAll('.apps__skel .sk__item')).toHaveLength(12);
      expect(el.querySelector('.sk__items')).toHaveClass('rowgroup');
      expect(cmp.reloading()).toBe(false);
      first!.flush(page(ROWS));
      harness.detectChanges();
      expect(el.querySelector('.apps__skel')).toBeNull();
    });

    it('keeps the rows on a filter change, dimmed and inert, until the new ones arrive', async () => {
      const { http, router, harness, cmp } = await start();
      const el = harness.fixture.nativeElement as HTMLElement;
      await router.navigateByUrl('/applications?q=Fly');
      const req = http.expectOne(LIST);
      harness.detectChanges();
      expect(cmp.loading()).toBe(false);
      expect(cmp.reloading()).toBe(true);
      const groups = el.querySelector('.apps__groups')!;
      expect(groups).toHaveClass('skel-stale');
      expect(groups).toHaveAttribute('inert');
      expect(el.querySelector('.apps__scroll')).toHaveAttribute('aria-busy', 'true');
      expect(el.querySelector('.apps__progress')).not.toBeNull();
      expect(el.querySelector('.apps__skel')).toBeNull();
      req.flush(page([ROWS[1]]));
      harness.detectChanges();
      expect(cmp.reloading()).toBe(false);
      expect(el.querySelector('.apps__groups')).not.toHaveClass('skel-stale');
      expect(el.querySelector('.apps__groups')).not.toHaveAttribute('inert');
      expect(el.querySelector('.apps__progress')).toBeNull();
    });

    it('ends the reload also when it fails', async () => {
      const { http, router, harness, cmp } = await start();
      await router.navigateByUrl('/applications?q=Fly');
      http.expectOne(LIST).flush({}, { status: 500, statusText: 'x' });
      harness.detectChanges();
      expect(cmp.reloading()).toBe(false);
    });

    /** Only the reload goes out, because it would drop a page appended to the old rows anyway. */
    it('loads no further page while a reload is out', async () => {
      const { http, router, cmp } = await start('/applications', { rows: [ROWS[0]], total: 2 });
      await router.navigateByUrl('/applications?q=Zu');
      const req = http.expectOne(LIST);
      cmp.loadMore();
      expect(http.match(LIST)).toHaveLength(0);
      req.flush(page([ROWS[0]], 2));
    });

    it('shows the error when the list fails, and a placeholder while it loads', async () => {
      const { first, harness } = await start('/applications', { holdList: true });
      expect(screen.getByText('Anträge werden geladen …')).toBeInTheDocument();
      first!.flush({}, { status: 500, statusText: 'x' });
      harness.detectChanges();
      expect(loadErrorToast()).toContain('Anträge konnten nicht geladen werden.');
    });

    it('puts the number of applications into the search field', async () => {
      const { cmp } = await start('/applications', { total: 132 });
      expect(screen.getByPlaceholderText('132 Anträge durchsuchen')).toBeInTheDocument();
      cmp.total.set(1);
      expect(cmp.searchPlaceholder()).toBe('1 Antrag durchsuchen');
      cmp.total.set(0);
      cmp.loading.set(true);
      expect(cmp.searchPlaceholder()).toBe('Anträge durchsuchen');
    });
  });

  describe('multiple selection (spec 001700, 001701, github.com/STUPA-MAKERS/ui-kit:001703)', () => {
    const MANAGE = [...ALL, 'application.manage'];

    it('toggles rows, guards the bulk limit and starts from the row menu', async () => {
      const { cmp } = await start('/applications', { perms: MANAGE });
      expect(cmp.selectSections()).toHaveLength(1);
      cmp.onHeaderMenu({ id: 'select' } as never);
      expect(cmp.selecting()).toBe(true);
      expect(cmp.selectSections()).toEqual([]);
      cmp.toggleSelect('app-1', true);
      cmp.toggleSelect('app-2', true);
      cmp.toggleSelect('app-2', false);
      expect(cmp.isSelected('app-1')).toBe(true);
      expect(cmp.isSelected('app-2')).toBe(false);
      expect(cmp.allSelected()).toBe(false);
      cmp.onRowActivate({ id: 'app-1' } as never);
      expect(cmp.selectedCount()).toBe(0);
      cmp.openBulk('message');
      expect(cmp.bulkMode()).toBeNull();
      cmp.toggleSelectAll(true);
      expect(cmp.allSelected()).toBe(true);
      cmp.toggleSelectAll(false);
      expect(cmp.selectedCount()).toBe(0);
      cmp.selected.set(new Set(Array.from({ length: 101 }, (_, i) => `x-${i}`)));
      expect(cmp.overMax()).toBe(true);
      expect(cmp.selectionLabel()).toContain('100');
      cmp.openBulk('transition');
      expect(cmp.bulkMode()).toBeNull();
      cmp.stopSelecting();
      expect(cmp.selecting()).toBe(false);
      expect(cmp.selectedCount()).toBe(0);
      cmp.onRowActivate({ id: 'app-1' } as never);
      expect(cmp.selectedCount()).toBe(0);
    });

    it('starts the selection with a long press and does not open the row (spec github.com/STUPA-MAKERS/ui-kit:000211, github.com/STUPA-MAKERS/ui-kit:001810)', async () => {
      const { cmp, router, settle } = await start('/applications', { perms: MANAGE });
      cmp.selectWith({ id: 'app-1' } as never);
      expect(cmp.selecting()).toBe(true);
      expect(cmp.isSelected('app-1')).toBe(true);
      cmp.selectWith({ id: 'app-1' } as never);
      expect(cmp.selecting()).toBe(true);
      expect(cmp.isSelected('app-1')).toBe(false);
      cmp.stopSelecting();
      await settle();
      // The context menu key and a held finger reach the same handler of the kit directive.
      const row = screen.getByText('Trikots').closest('app-list-item')!;
      fireEvent.contextMenu(row);
      await settle();
      expect(cmp.selecting()).toBe(true);
      expect(cmp.isSelected('app-3')).toBe(true);
      expect(router.url).toBe('/applications');
    });

    it('starts no selection with a long press without application.manage', async () => {
      const { cmp, settle } = await start();
      cmp.selectWith({ id: 'app-1' } as never);
      fireEvent.contextMenu(screen.getByText('Trikots').closest('app-list-item')!);
      await settle();
      expect(cmp.selecting()).toBe(false);
    });

    it('offers no selection without application.manage', async () => {
      await start();
      expect(screen.queryByTestId('apps-select')).toBeNull();
    });

    it('selects rows, lists the approved amounts and shows the result per Antrag', async () => {
      const { http, settle } = await start('/applications', { perms: MANAGE });
      await userEvent.click(screen.getByTestId('apps-select'));
      await settle();
      await userEvent.click(screen.getByRole('checkbox', { name: '„Zuschuss Kennenlernwochenende“ auswählen' }));
      await userEvent.click(screen.getByRole('checkbox', { name: '„Trikots“ auswählen' }));
      await settle();
      const bar = screen.getByTestId('apps-selection');
      expect(bar).toHaveTextContent('2 ausgewählt');
      expect(screen.getByTestId('apps-select').querySelector('button')).toHaveAttribute('aria-pressed', 'true');

      await userEvent.click(within(bar).getByRole('button', { name: 'Status setzen' }));
      const options = http.expectOne((r) => r.url === '/api/bulk/applications/transitions');
      expect(options.request.body).toEqual({ applicationIds: ['app-1', 'app-3'] });
      options.flush([
        {
          toStateId: 's-ok',
          label: { de: 'Bewilligt' },
          approves: true,
          amounts: [
            { applicationId: 'app-1', title: 'Zuschuss Kennenlernwochenende', amount: '1250.00' },
            { applicationId: 'app-3', title: 'Trikots', amount: null },
          ],
          applicationIds: ['app-1', 'app-3'],
        },
      ]);
      await settle();
      await userEvent.click(screen.getByRole('radio', { name: 'Bewilligt' }));
      await settle();
      expect(screen.getByTestId('bulk-amounts')).toHaveTextContent('1.250,00 €');

      await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Status setzen' }));
      const fire = http.expectOne((r) => r.url === '/api/bulk/applications/transition');
      expect(fire.request.body).toEqual({ applicationIds: ['app-1', 'app-3'], toStateId: 's-ok' });
      fire.flush({
        results: [
          { applicationId: 'app-1', ok: true },
          { applicationId: 'app-3', ok: false, code: 'transition_not_available', error: 'Übergang nicht verfügbar' },
        ],
      });
      http.expectOne(LIST).flush(page(ROWS));
      await settle();
      const results = screen.getByTestId('bulk-results');
      expect(within(results).getByText('Erledigt')).toBeInTheDocument();
      expect(within(results).getByText('Übersprungen: Status nicht erlaubt')).toBeInTheDocument();
    });

    it('sends one message to every selected Antrag', async () => {
      const { http, settle } = await start('/applications', { perms: MANAGE });
      await userEvent.click(screen.getByTestId('apps-select'));
      await settle();
      await userEvent.click(screen.getByRole('checkbox', { name: /^Alle wählen/ }));
      await settle();
      await userEvent.click(within(screen.getByTestId('apps-selection')).getByRole('button', { name: 'Mitteilung senden' }));
      await settle();
      await userEvent.type(screen.getByRole('textbox', { name: 'Mitteilung an die Antragsteller:innen' }), 'Hallo');
      await userEvent.click(screen.getByRole('button', { name: 'Senden' }));
      const send = http.expectOne((r) => r.url === '/api/bulk/applications/comments');
      expect(send.request.body).toEqual({ applicationIds: ['app-1', 'app-2', 'app-3'], body: 'Hallo' });
      send.flush({ results: ROWS.map((r) => ({ applicationId: r.id, ok: true })) });
      http.expectOne(LIST).flush(page(ROWS));
      await settle();
      expect(screen.getByText('3 von 3 erledigt')).toBeInTheDocument();
    });
  });

  describe('paging', () => {
    it('loads the next page on "Mehr laden" and shows no count', async () => {
      const { http, harness } = await start('/applications', { rows: [ROWS[0]], total: 2 });
      expect(screen.queryByText('1 von 2')).not.toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Mehr laden' }));
      const req = http.expectOne(LIST);
      expect(req.request.params.get('offset')).toBe('1');
      harness.detectChanges();
      expect(screen.getByRole('button', { name: 'Mehr laden' })).toHaveAttribute('aria-busy', 'true');
      req.flush(page([ROWS[1]], 2, 1));
      harness.detectChanges();
      expect(screen.getAllByRole('listitem')).toHaveLength(2);
      expect(screen.queryByRole('button', { name: 'Mehr laden' })).not.toBeInTheDocument();
    });

    it('keeps the loaded rows when a further page fails, and guards double loads', async () => {
      const { http, cmp, harness } = await start('/applications', { rows: [ROWS[0]], total: 3 });
      cmp.loadMore();
      cmp.loadMore();
      http.expectOne(LIST).flush({}, { status: 500, statusText: 'x' });
      harness.detectChanges();
      expect(cmp.error()).toBe(false);
      expect(cmp.items()).toHaveLength(1);
    });

    it('does nothing while the first page loads or when nothing is left', async () => {
      const { http, cmp, first } = await start('/applications', { holdList: true });
      cmp.loadMore();
      first!.flush(page([ROWS[0]]));
      cmp.loadMore();
      http.verify();
    });

    it('drops a late page of an earlier filter, also a late error', async () => {
      const { http, router, cmp } = await start();
      await router.navigateByUrl('/applications?q=a');
      const stale = http.expectOne(LIST);
      await router.navigateByUrl('/applications?q=ab');
      const fresh = http.expectOne(LIST);
      stale.flush(page([row({ id: 'stale', title: 'Alt' })]));
      expect(cmp.items().map((i) => i.id)).not.toContain('stale');
      fresh.flush(page([row({ id: 'new', title: 'Neu' })]));
      expect(cmp.items().map((i) => i.id)).toEqual(['new']);
      await router.navigateByUrl('/applications?q=abc');
      const stale2 = http.expectOne(LIST);
      await router.navigateByUrl('/applications?q=abcd');
      const fresh2 = http.expectOne(LIST);
      stale2.flush({}, { status: 500, statusText: 'x' });
      expect(cmp.error()).toBe(false);
      fresh2.flush(page([]));
    });

    it('loads the next page when the end of the list comes into view', async () => {
      let trigger: ((entries: { isIntersecting: boolean }[]) => void) | null = null;
      const disconnect = jest.fn();
      class FakeObserver {
        constructor(cb: (entries: { isIntersecting: boolean }[]) => void) {
          trigger = cb;
        }
        observe(): void {}
        disconnect = disconnect;
      }
      const g = globalThis as { IntersectionObserver?: unknown };
      const original = g.IntersectionObserver;
      g.IntersectionObserver = FakeObserver;
      try {
        const { http, harness } = await start('/applications', { rows: [ROWS[0]], total: 2 });
        trigger!([{ isIntersecting: false }]);
        http.verify();
        trigger!([{ isIntersecting: true }]);
        http.expectOne(LIST).flush(page([ROWS[1]], 2, 1));
        harness.detectChanges();
        expect(disconnect).toHaveBeenCalled();
      } finally {
        g.IntersectionObserver = original;
      }
    });
  });

  describe('filters', () => {
    it('sends nothing for the defaults: no archived rows, newest first', async () => {
      const { http, router } = await start();
      await router.navigateByUrl('/applications?x=1');
      const req = http.expectOne(LIST);
      const p = req.request.params;
      expect(p.keys().sort()).toEqual(['limit', 'offset', 'order', 'sort']);
      expect(p.get('sort')).toBe('createdAt');
      expect(p.get('order')).toBe('desc');
      req.flush(page([]));
    });

    it('builds every filter from the URL, the status repeated', async () => {
      const { http, router, cmp } = await start();
      await router.navigateByUrl(
        '/applications?state=s1&state=s2&type=t1&budget=b2&q=%20fest%20&amountMin=100&amountMax=500' +
          '&createdFrom=2026-01-01&createdTo=2026-12-31&archived=all&committee=g1&mine=true&sort=amount&order=asc',
      );
      const req = http.expectOne(LIST);
      const p = req.request.params;
      expect(p.getAll('state')).toEqual(['s1', 's2']);
      expect(p.get('type')).toBe('t1');
      expect(p.get('budget')).toBe('b2');
      expect(p.get('q')).toBe('fest');
      expect(p.get('amountMin')).toBe('100');
      expect(p.get('amountMax')).toBe('500');
      expect(p.get('createdFrom')).toBe('2026-01-01');
      expect(p.get('createdTo')).toBe('2026-12-31');
      expect(p.get('archived')).toBe('all');
      expect(p.get('gremium')).toBe('g1');
      expect(p.get('mine')).toBe('true');
      expect(p.get('sort')).toBe('amount');
      expect(p.get('order')).toBe('asc');
      req.flush(page(ROWS));
      expect(cmp.activeFilterCount()).toBe(10);
    });

    it('reads a hand-edited archive and mine value as the default', async () => {
      const { http, router, cmp } = await start();
      await router.navigateByUrl('/applications?archived=maybe&mine=yes&state=%20');
      const req = http.expectOne(LIST);
      expect(req.request.params.has('archived')).toBe(false);
      expect(req.request.params.has('mine')).toBe(false);
      expect(req.request.params.has('state')).toBe(false);
      req.flush(page([]));
      expect(cmp.archived()).toBe('false');
    });

    /**
     * With several choices the menu stays open. Unchecking the last state drops the param. The
     * reset in the menu clears all states.
     */
    it('checks and unchecks states in the status menu, each as a repeated param', async () => {
      const { cmp, harness } = await start();
      const http = TestBed.inject(HttpTestingController);
      const reloadAfter = async (label: string) => {
        await userEvent.click(screen.getByRole('option', { name: label }));
        await harness.fixture.whenStable();
        const req = http.expectOne(LIST);
        const state = req.request.params.getAll('state');
        req.flush(page(ROWS));
        harness.detectChanges();
        return state;
      };
      await userEvent.click(screen.getByRole('button', { name: 'Status' }));
      harness.detectChanges();
      const list = screen.getByRole('listbox', { name: 'Status' });
      expect(list).toHaveAttribute('aria-multiselectable', 'true');
      expect(await reloadAfter('Eingereicht')).toEqual(['s1']);
      expect(await reloadAfter('In Prüfung')).toEqual(['s1', 's2']);
      expect(screen.getByRole('option', { name: 'In Prüfung' })).toHaveAttribute('aria-selected', 'true');
      expect(cmp.stateChipLabel()).toBe('Eingereicht, In Prüfung');
      expect(screen.getByRole('button', { name: 'Status: Eingereicht, In Prüfung' })).toBeInTheDocument();
      expect(await reloadAfter('Eingereicht')).toEqual(['s2']);
      expect(await reloadAfter('In Prüfung')).toBeNull();
      expect(await reloadAfter('In Prüfung')).toEqual(['s2']);
      await userEvent.click(document.querySelector<HTMLElement>('.fs__reset')!);
      await harness.fixture.whenStable();
      const reload = http.expectOne(LIST);
      expect(reload.request.params.has('state')).toBe(false);
      reload.flush(page(ROWS));
    });

    it('counts states it has not seen yet instead of naming them', async () => {
      const { go, cmp } = await start('/applications', { rows: [] });
      await go('/applications?state=x1&state=x2', []);
      expect(cmp.stateChipLabel()).toBe('2 Status');
    });

    it('says when there is no state to pick yet', async () => {
      const { harness } = await start('/applications', { rows: [] });
      await userEvent.click(screen.getByRole('button', { name: 'Status' }));
      harness.detectChanges();
      expect(screen.getByText('Noch keine Status in der Liste.')).toBeInTheDocument();
      expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
    });

    it('collects the states of every page, also past a row without a state', async () => {
      const { cmp, go } = await start();
      await go('/applications?q=x', [row({ id: 'n', state: null }), row({ id: 'm', state: REVIEW })]);
      expect(cmp.stateOptions().map((o) => o.value)).toEqual(['s1', 's2']);
    });

    it('picks a cost centre in the list of the chip, without the hidden ones', async () => {
      const { cmp, harness, http } = await start();
      expect(cmp.budgetTree()[0].children.map((c) => c.id)).toEqual(['b2']);
      const chip = screen.getByRole('button', { name: 'Kostenstelle' });
      await userEvent.click(chip);
      harness.detectChanges();
      expect(chip.getAttribute('aria-expanded')).toBe('true');
      await userEvent.click(screen.getByRole('option', { name: /Kultur/ }));
      await harness.fixture.whenStable();
      const req = http.expectOne(LIST);
      expect(req.request.params.get('budget')).toBe('b2');
      req.flush(page(ROWS));
      harness.detectChanges();
      expect(chip.getAttribute('aria-expanded')).toBe('false');
      expect(chip.textContent).toContain('Kultur');
      cmp.selectBudgetNode('');
      await harness.fixture.whenStable();
      const back = http.expectOne(LIST);
      expect(back.request.params.has('budget')).toBe(false);
      back.flush(page(ROWS));
    });

    it('names an unknown cost centre with the filter name', async () => {
      const { go } = await start();
      await go('/applications?budget=gone');
      expect(screen.getByRole('button', { name: /^Kostenstelle/ }).textContent?.trim()).toBe('Kostenstelle');
    });

    it('hides the cost-centre chip without a tree, and the type chip without types', async () => {
      await start('/applications', { tree: 'error', types: 'error' });
      expect(screen.queryByRole('button', { name: 'Kostenstelle' })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Typ' })).not.toBeInTheDocument();
    });

    /**
     * There is no native select: every chip opens the menu of the app. A single choice closes the
     * menu, and the focus goes back to the chip. Back on the default the param goes away.
     */
    it('filters by type and by archive through the menus of the chips', async () => {
      const { cmp, http, harness } = await start();
      expect(document.querySelector('.apps__chips select')).toBeNull();
      const pick = async (chip: string, option: string) => {
        await userEvent.click(screen.getByRole('button', { name: chip }));
        harness.detectChanges();
        await userEvent.click(screen.getByRole('option', { name: option }));
        await harness.fixture.whenStable();
        const req = http.expectOne(LIST);
        req.flush(page(ROWS));
        harness.detectChanges();
        return req.request.params;
      };
      expect((await pick('Typ', 'Förderantrag')).get('type')).toBe('t1');
      expect(cmp.typeChipLabel()).toBe('Förderantrag');
      expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
      expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Typ: Förderantrag' }));

      expect((await pick('Archiv', 'Nur archivierte')).get('archived')).toBe('true');
      expect(cmp.archivedChipLabel()).toBe('Archiv: Nur archivierte');
      cmp.archived.set('all');
      expect(cmp.archivedChipLabel()).toBe('Archiv: Alle');
      harness.detectChanges();

      expect((await pick('Archiv: Alle', 'Ohne archivierte')).has('archived')).toBe(false);
      expect((await pick('Typ: Förderantrag', 'Alle Typen')).has('type')).toBe(false);
    });

    it('names an unknown type with the filter name', async () => {
      const { cmp, go } = await start();
      await go('/applications?type=gone');
      expect(cmp.typeChipLabel()).toBe('Typ');
    });

    /** The sheet opens again with the applied values as its draft. */
    it('applies the amount and the date range of "Weitere Filter" and clears them', async () => {
      const { cmp, http, harness } = await start();
      await userEvent.click(screen.getByRole('button', { name: 'Weitere Filter' }));
      harness.detectChanges();
      expect(cmp.moreSheetOpen()).toBe(true);
      cmp.draftAmountMin.set(' 100 ');
      cmp.draftAmountMax.set('');
      cmp.draftCreatedFrom.set('2026-01-01');
      cmp.draftCreatedTo.set('2026-06-30');
      cmp.applyMore();
      await harness.fixture.whenStable();
      let req = http.expectOne(LIST);
      expect(req.request.params.get('amountMin')).toBe('100');
      expect(req.request.params.has('amountMax')).toBe(false);
      expect(req.request.params.get('createdFrom')).toBe('2026-01-01');
      expect(req.request.params.get('createdTo')).toBe('2026-06-30');
      req.flush(page(ROWS));
      harness.detectChanges();
      expect(cmp.moreCount()).toBe(3);
      expect(screen.getByRole('button', { name: 'Weitere Filter, 3 aktiv' })).toBeInTheDocument();

      cmp.openMore();
      expect(cmp.draftAmountMin()).toBe('100');
      expect(cmp.draftCreatedTo()).toBe('2026-06-30');

      cmp.clearMore();
      await harness.fixture.whenStable();
      req = http.expectOne(LIST);
      expect(req.request.params.has('amountMin')).toBe(false);
      expect(req.request.params.has('createdFrom')).toBe(false);
      req.flush(page(ROWS));
    });

    /**
     * Escape, the scrim or a swipe closes the sheet, and nothing is applied. The next page and the
     * export send no unapplied value. A new open of the sheet starts from the applied values again.
     */
    it('drops the draft of "Weitere Filter" when the sheet closes without "Anwenden"', async () => {
      const restore = stubDownload();
      try {
        const { cmp, http, harness } = await start('/applications', { total: 40 });
        await userEvent.click(screen.getByRole('button', { name: 'Weitere Filter' }));
        harness.detectChanges();
        cmp.draftAmountMin.set('500');
        cmp.draftCreatedFrom.set('2026-01-01');
        cmp.sheet.set(null);
        harness.detectChanges();
        expect(cmp.moreCount()).toBe(0);
        expect(cmp.activeFilterCount()).toBe(0);
        expect(screen.getByRole('button', { name: 'Weitere Filter' })).toBeInTheDocument();

        cmp.loadMore();
        const more = http.expectOne(LIST);
        expect(more.request.params.has('amountMin')).toBe(false);
        expect(more.request.params.has('createdFrom')).toBe(false);
        expect(more.request.params.get('offset')).toBe('3');
        more.flush(page(ROWS));
        cmp.onExport();
        const xlsx = http.expectOne((r) => r.url === '/api/applications/export.xlsx');
        expect(xlsx.request.params.has('amountMin')).toBe(false);
        xlsx.flush(new Blob(['x']));

        cmp.openMore();
        expect(cmp.draftAmountMin()).toBe('');
        expect(cmp.draftCreatedFrom()).toBe('');
      } finally {
        restore();
      }
    });

    it('sends only the applied search while the debounce waits', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http } = await start('/applications', { total: 40 });
        cmp.onSearch('fest');
        expect(cmp.searchText()).toBe('fest');
        expect(cmp.q()).toBe('');
        cmp.loadMore();
        const more = http.expectOne(LIST);
        expect(more.request.params.has('q')).toBe(false);
        more.flush(page(ROWS));
      } finally {
        jest.useRealTimers();
      }
    });

    /** An emptied search drops the param. */
    it('debounces the search and writes q to the URL', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http, router } = await start();
        cmp.onSearch('fe');
        cmp.onSearch(' fest ');
        jest.advanceTimersByTime(400);
        await Promise.resolve();
        jest.useRealTimers();
        await new Promise((r) => setTimeout(r));
        expect(router.url).toBe('/applications?q=fest');
        http.expectOne(LIST).flush(page(ROWS));
        jest.useFakeTimers();
        cmp.onSearch('  ');
        jest.advanceTimersByTime(400);
        jest.useRealTimers();
        await new Promise((r) => setTimeout(r));
        expect(router.url).toBe('/applications');
        http.expectOne(LIST).flush(page(ROWS));
      } finally {
        jest.useRealTimers();
      }
    });

    it('cancels a pending search when the page goes away', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, harness, http } = await start();
        cmp.onSearch('x');
        harness.fixture.destroy();
        jest.advanceTimersByTime(500);
        http.verify();
      } finally {
        jest.useRealTimers();
      }
    });

    it('shows "Nur meine Anträge" as a chip that removes the filter', async () => {
      const { go, cmp, http, harness } = await start();
      await go('/applications?mine=true');
      expect(cmp.activeFilterCount()).toBe(1);
      await userEvent.click(screen.getByRole('button', { name: 'Filter „Nur meine Anträge“ entfernen' }));
      await harness.fixture.whenStable();
      const req = http.expectOne(LIST);
      expect(req.request.params.has('mine')).toBe(false);
      req.flush(page(ROWS));
    });

    /** A search that still waits for its debounce must not undo the reset. */
    it('resets every filter in the signals and in the URL', async () => {
      const { go, cmp, http, harness, router } = await start();
      await go('/applications?state=s1&type=t1&q=x&archived=all&amountMin=5&mine=true&sort=amount');
      expect(cmp.activeFilterCount()).toBe(6);
      cmp.onSearch('pending');
      await userEvent.click(screen.getByRole('button', { name: 'Zurücksetzen' }));
      await harness.fixture.whenStable();
      const req = http.expectOne(LIST);
      expect(req.request.params.keys().sort()).toEqual(['limit', 'offset', 'order', 'sort']);
      req.flush(page(ROWS));
      expect(router.url).toBe('/applications?sort=amount');
      expect(cmp.activeFilterCount()).toBe(0);
      await new Promise((r) => setTimeout(r, 450));
      http.verify();
    });
  });

  describe('sort and export', () => {
    it('sorts through the sort menu', async () => {
      const { http, harness } = await start();
      await userEvent.click(screen.getByRole('button', { name: 'Sortieren' }));
      await new Promise((r) => setTimeout(r));
      harness.detectChanges();
      expect(screen.getByRole('menuitemcheckbox', { name: 'Neueste zuerst' })).toHaveAttribute('aria-checked', 'true');
      await userEvent.click(screen.getByRole('menuitemcheckbox', { name: 'Höchster Betrag zuerst' }));
      await harness.fixture.whenStable();
      const req = http.expectOne(LIST);
      expect(req.request.params.get('sort')).toBe('amount');
      expect(req.request.params.get('order')).toBe('desc');
      req.flush(page(ROWS));
    });

    it('exports the list with its filters, without paging and without mine', async () => {
      const restore = stubDownload();
      try {
        const { go, http, cmp } = await start();
        await go('/applications?state=s1&state=s2&q=fest&sort=amount&order=asc');
        expect(cmp.moreSections()[0].items.map((i) => i.id)).toEqual(['export']);
        cmp.onExport();
        const req = http.expectOne((r) => r.url === '/api/applications/export.xlsx');
        const p = req.request.params;
        expect(p.getAll('state')).toEqual(['s1', 's2']);
        expect(p.get('q')).toBe('fest');
        expect(p.get('sort')).toBe('amount');
        expect(p.has('limit')).toBe(false);
        expect(p.has('offset')).toBe(false);
        req.flush(new Blob(['x']));
        expect(cmp.exporting()).toBe(false);
      } finally {
        restore();
      }
    });

    it('reports a failed export', async () => {
      const { http, cmp, toast } = await start();
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.onExport();
      http.expectOne((r) => r.url === '/api/applications/export.xlsx').flush(null, { status: 500, statusText: 'x' });
      expect(cmp.exporting()).toBe(false);
      expect(error).toHaveBeenCalledWith('Der Export ist fehlgeschlagen.');
    });

    it('hides the export without the right', async () => {
      const { cmp } = await start('/applications', { perms: ['application.read'] });
      expect(cmp.moreSections()).toEqual([]);
      expect(screen.queryByTestId('apps-more')).not.toBeInTheDocument();
    });

    it('exports the archived rows when the list shows them', async () => {
      const restore = stubDownload();
      try {
        const { go, http, cmp } = await start();
        await go('/applications?archived=all');
        expect(cmp.moreSections().length).toBe(1);
        cmp.onExport();
        const req = http.expectOne((r) => r.url === '/api/applications/export.xlsx');
        expect(req.request.params.get('archived')).toBe('all');
        req.flush(new Blob(['x']));
      } finally {
        restore();
      }
    });

    /** A call from elsewhere (the phone menu) sends nothing either. */
    it('hides the export while mine is set', async () => {
      const { go, cmp, http } = await start();
      expect(screen.getByTestId('apps-more')).toBeInTheDocument();
      await go('/applications?mine=true');
      expect(screen.queryByTestId('apps-more')).not.toBeInTheDocument();
      cmp.onExport();
      http.expectNone((r) => r.url === '/api/applications/export.xlsx');
    });

    it('puts the sort orders and the export into one menu on a phone', async () => {
      const { cmp, http, router } = await start();
      expect(cmp.phoneMenuSections().map((s) => s.items.map((i) => i.id))).toEqual([
        ['createdAt:desc', 'createdAt:asc', 'amount:desc', 'amount:asc'],
        ['export'],
        ['refresh'],
      ]);
      // "Aktualisieren" reloads the list like a pull (app spec 000514).
      cmp.onHeaderMenu({ id: 'refresh', label: 'Aktualisieren' });
      http.expectOne(LIST).flush(page(ROWS));
      cmp.onHeaderMenu({ id: 'export', label: 'Exportieren' });
      http.expectOne((r) => r.url === '/api/applications/export.xlsx').flush(null, { status: 500, statusText: 'x' });
      cmp.onHeaderMenu({ id: 'createdAt:asc', label: '' });
      await new Promise((r) => setTimeout(r));
      expect(router.url).toBe('/applications?sort=createdAt&order=asc');
      http.expectOne(LIST).flush(page(ROWS));
      cmp.mine.set('true');
      expect(cmp.phoneMenuSections()).toHaveLength(2);
    });
  });

  describe('Antrag stellen', () => {
    it('shows Antrag stellen alone with the accent surface without the capture permission', async () => {
      const { router } = await start();
      const fabs = Array.from(document.querySelectorAll('app-fab-group app-fab'));
      expect(fabs).toHaveLength(1);
      expect(fabs[0]).not.toHaveClass('fab--neutral');
      await userEvent.click(screen.getByRole('button', { name: 'Antrag stellen' }));
      await new Promise((r) => setTimeout(r));
      expect(router.url).toBe('/apply');
    });

    it('puts Antrag erfassen at the end and Antrag stellen beside it in neutral', async () => {
      const { cmp, harness } = await start('/applications', { perms: [...ALL, 'application.create_on_behalf'] });
      const fabs = Array.from(document.querySelectorAll('app-fab-group app-fab'));
      expect(fabs.map((f) => f.textContent?.trim())).toEqual(['Antrag stellen', 'Antrag erfassen']);
      expect(fabs[0]).toHaveClass('fab--neutral');
      expect(fabs[1]).not.toHaveClass('fab--neutral');
      cmp.openCapture();
      harness.detectChanges();
      expect(screen.queryByRole('button', { name: 'Antrag stellen' })).not.toBeInTheDocument();
    });
    it('shows only the icon of Antrag stellen beside Antrag erfassen on a phone', async () => {
      const original = window.matchMedia;
      window.matchMedia = ((q: string) => ({ ...original(q), matches: q === '(max-width: 767.98px)' })) as typeof window.matchMedia;
      try {
        await start('/applications', { perms: [...ALL, 'application.create_on_behalf'] });
        const apply = screen.getByRole('button', { name: 'Antrag stellen' });
        expect(apply).toHaveClass('btn--icon');
        expect(screen.getByRole('button', { name: 'Antrag erfassen' })).not.toHaveClass('btn--icon');
      } finally {
        window.matchMedia = original;
      }
    });
  });

  describe('Antrag erfassen', () => {
    const CAPTURE = [...ALL, 'application.create_on_behalf'];

    it('hides the action without the permission', async () => {
      const { cmp } = await start();
      expect(screen.queryByRole('button', { name: 'Antrag erfassen' })).not.toBeInTheDocument();
      expect(cmp.phoneMenuSections().flatMap((s) => s.items.map((i) => i.id))).not.toContain('capture');
    });

    /** "Zur Liste" closes the form first, and without the form it closes the detail. */
    it('opens the form in the detail pane and then the new application', async () => {
      const { cmp, http, router, harness, settle } = await start('/applications', { perms: CAPTURE });
      await userEvent.click(screen.getByRole('button', { name: 'Antrag erfassen' }));
      harness.detectChanges();
      expect(cmp.capturing()).toBe(true);
      expect(cmp.captureInPane()).toBe(true);
      expect(screen.getByRole('heading', { name: 'Antrag erfassen' })).toBeInTheDocument();
      cmp.onBack();
      expect(cmp.capturing()).toBe(false);
      cmp.openCapture();
      cmp.closeCapture();
      expect(cmp.capturing()).toBe(false);
      cmp.openCapture();
      cmp.onCaptured('app-9');
      http.expectOne(LIST).flush(page(ROWS));
      await settle();
      expect(cmp.capturing()).toBe(false);
      expect(router.url).toBe('/applications/app-9');
      cmp.onBack();
      await settle();
      expect(router.url).toBe('/applications');
    });

    it('opens a bottom sheet from the floating button on a phone', async () => {
      const original = window.matchMedia;
      window.matchMedia = ((q: string) => ({ ...original(q), matches: q === '(max-width: 767.98px)' })) as typeof window.matchMedia;
      try {
        const { cmp, harness } = await start('/applications', { perms: CAPTURE });
        expect(cmp.phoneMenuSections().flatMap((s) => s.items.map((i) => i.id))).not.toContain('capture');
        await userEvent.click(screen.getByRole('button', { name: 'Antrag erfassen' }));
        harness.detectChanges();
        expect(cmp.capturing()).toBe(true);
        expect(cmp.captureInPane()).toBe(false);
      } finally {
        window.matchMedia = original;
      }
    });
  });

  describe('list and detail', () => {
    /**
     * The title is a real link with the filters, so it also opens in a new tab. The list stays,
     * hidden in the one-pane layout: the filters did not change, so nothing reloads, and the open
     * row is marked.
     */
    it('opens a row in the detail and keeps the filters', async () => {
      const { go, router, cmp, harness } = await start();
      await go('/applications?q=fest');
      const link = screen.getByRole('link', { name: 'Flyer für die Hochschulgruppen-Messe' });
      expect(link).toHaveAttribute('href', '/applications/app-2?q=fest');
      await userEvent.click(link);
      await harness.fixture.whenStable();
      harness.detectChanges();
      expect(router.url).toBe('/applications/app-2?q=fest');
      expect(cmp.selectedId()).toBe('app-2');
      expect(
        screen.getByRole('link', { name: 'Flyer für die Hochschulgruppen-Messe', hidden: true }),
      ).toHaveAttribute('aria-current', 'true');
      expect(screen.getByText('detail')).toBeInTheDocument();
    });

    it('opens a deep link with the application in the detail', async () => {
      const { cmp } = await start('/applications/app-1');
      expect(cmp.selectedId()).toBe('app-1');
      expect(screen.getByText('detail')).toBeInTheDocument();
    });

    /** The server lists only the own applications, and the page asks the same way. */
    it('opens the deep link of an owner without application.read', async () => {
      const { cmp } = await start('/applications/app-1', { perms: [] });
      expect(cmp.selectedId()).toBe('app-1');
      expect(screen.getByText('detail')).toBeInTheDocument();
    });

    it('goes back to the list with "Zur Liste" and keeps the filters', async () => {
      const { cmp, router, go } = await start();
      await go('/applications?q=x');
      await router.navigateByUrl('/applications/app-1?q=x');
      cmp.closeDetail();
      await new Promise((r) => setTimeout(r));
      expect(router.url).toBe('/applications?q=x');
      expect(cmp.selectedId()).toBeNull();
    });

    it('keeps the detail open while a filter changes', async () => {
      const { router, cmp, http, harness } = await start();
      await router.navigateByUrl('/applications/app-1');
      cmp.setFilter('type', 't1');
      await harness.fixture.whenStable();
      http.expectOne(LIST).flush(page(ROWS));
      expect(router.url).toBe('/applications/app-1?type=t1');
    });

    /**
     * A deleted application leaves the list; the other rows stay, without a request. An unknown id
     * changes nothing.
     */
    it('keeps every loaded page when the detail changes an application', async () => {
      const first = Array.from({ length: 20 }, (_, i) => row({ id: `p0-${i}`, title: `Antrag ${i}` }));
      const second = Array.from({ length: 5 }, (_, i) => row({ id: `p1-${i}`, title: `Antrag ${20 + i}` }));
      const { http, cmp, pageService, harness } = await start('/applications', { rows: first, total: 25 });
      cmp.loadMore();
      http.expectOne(LIST).flush(page(second, 25, 20));
      expect(cmp.items()).toHaveLength(25);

      pageService.notify({ id: 'p1-3', kind: 'updated', source: 'detail' });
      const req = http.expectOne(LIST);
      expect(req.request.params.get('offset')).toBe('0');
      expect(req.request.params.get('limit')).toBe('25');
      req.flush({ items: [...first, ...second], total: 25, limit: 25, offset: 0 });
      harness.detectChanges();
      expect(cmp.items().map((i) => i.id)).toContain('p1-3');
      expect(cmp.hasMore()).toBe(false);

      pageService.notify({ id: 'p1-4', kind: 'deleted', source: 'detail' });
      http.verify();
      expect(cmp.items()).toHaveLength(24);
      expect(cmp.total()).toBe(24);
      pageService.notify({ id: 'gone', kind: 'deleted', source: 'detail' });
      expect(cmp.total()).toBe(24);
    });

    it('keeps the rows when the refresh after a change fails, and loads on from the old end', async () => {
      const first = Array.from({ length: 20 }, (_, i) => row({ id: `p0-${i}`, title: `Antrag ${i}` }));
      const { http, cmp, pageService } = await start('/applications', { rows: first, total: 30 });
      pageService.notify({ id: 'p0-1', kind: 'updated', source: 'detail' });
      http.expectOne(LIST).flush({}, { status: 500, statusText: 'x' });
      expect(cmp.error()).toBe(false);
      expect(cmp.items()).toHaveLength(20);
      cmp.loadMore();
      const more = http.expectOne(LIST);
      expect(more.request.params.get('offset')).toBe('20');
      more.flush(page([], 30, 20));
    });

    it('reloads the first page when a change arrives before any row', async () => {
      const { http, cmp, pageService, first } = await start('/applications', { holdList: true });
      pageService.notify({ id: 'x', kind: 'updated', source: 'detail' });
      const req = http.expectOne(LIST);
      expect(req.request.params.get('limit')).toBe('20');
      first!.flush(page(ROWS));
      expect(cmp.items()).toHaveLength(0);
      req.flush(page(ROWS));
      expect(cmp.items()).toHaveLength(3);
    });

    /** Its own notices do not reload it a second time. */
    it('tells the detail the layout and reloads when the detail changed an application', async () => {
      const { pageService, http, cmp } = await start();
      expect(pageService.split()).toBe(cmp.split());
      pageService.notify({ id: 'app-1', kind: 'updated', source: 'detail' });
      http.expectOne(LIST).flush(page(ROWS));
      pageService.notify({ id: 'app-1', kind: 'updated', source: 'list' });
      http.verify();
    });
  });

  describe('row menu', () => {
    const START: TransitionOutWire = { id: 'tr-1', fromStateId: 's1', toStateId: 's2', label: { de: 'Prüfung beginnen' } };
    const AGENDA: TransitionOutWire = {
      id: 'tr-2',
      fromStateId: 's1',
      toStateId: 's3',
      label: { de: 'Auf Tagesordnung setzen' },
      addsToAgenda: true,
    };

    /** A second action waits for the first. */
    it('loads the transitions only when the menu opens, and fires one', async () => {
      const { http, harness, toast, rail, pageService, cmp } = await start();
      const success = jest.spyOn(kindSpies(toast), 'success');
      const notices: unknown[] = [];
      pageService.changes$.subscribe((c) => notices.push(c));
      http.verify();
      await openRowMenu(http, 'Zuschuss Kennenlernwochenende', [START], () => harness.detectChanges());
      await userEvent.click(screen.getByRole('menuitem', { name: 'Prüfung beginnen' }));
      const post = http.expectOne((r) => r.method === 'POST' && r.url === '/api/applications/app-1/transition');
      expect(post.request.body).toEqual({ transitionId: 'tr-1' });
      expect(cmp.busyRow()).toBe('app-1');
      cmp.onRowAction(cmp.items()[0], { kind: 'archive' });
      post.flush({ newStateId: 's2', statusEventId: 'e', dispatchedActions: [] });
      expect(success).toHaveBeenCalledWith('Status geändert.');
      expect(rail.refresh).toHaveBeenCalled();
      http.expectOne(LIST).flush(page(ROWS));
      expect(notices).toEqual([{ id: 'app-1', kind: 'updated', source: 'list' }]);
    });

    it.each([
      [403, 'applications.transitions.forbidden'],
      [409, 'applications.actions.conflict'],
      [500, 'applications.actions.error'],
    ])('reports a failed transition (%s) and reloads', async (status, key) => {
      expect(actionErrorKey(status)).toBe(key);
      const { http, cmp, toast } = await start();
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.onRowAction(cmp.items()[0], {
        kind: 'transition',
        transition: {
          ...START,
          label: 'x',
          color: null,
          addsToAgenda: false,
          agendaGremiumId: null,
        },
      });
      http.expectOne((r) => r.method === 'POST').flush({}, { status, statusText: 'x' });
      expect(error).toHaveBeenCalled();
      http.expectOne(LIST).flush(page(ROWS));
    });

    it('opens the decision dialog for an accepted state and reloads after it', async () => {
      const { http, cmp } = await start();
      const transition = {
        ...START,
        label: 'Bewilligen',
        color: null,
        addsToAgenda: false,
        agendaGremiumId: null,
        allowsDecision: true,
      };
      cmp.onRowAction(cmp.items()[0], { kind: 'transition', transition });
      http.expectNone((r) => r.method === 'POST');
      expect(cmp.decisionOpen()).toBe(true);
      expect(cmp.decisionFor()?.item.id).toBe('app-1');
      cmp.onDecisionDone();
      http.expectOne(LIST).flush(page(ROWS));
      cmp.decisionFor.set(null);
      cmp.onDecisionDone();
    });

    /** Spec 001612: only a state with the flag `Bewilligt` shows the approved amount. */
    it('shows the approved amount over the struck requested one', async () => {
      const approved = { ...SUBMITTED, id: 's9', key: 'approved', isApproved: true };
      const { harness } = await start('/applications', {
        rows: [
          row({ amount: '1250.00', approvedAmount: '900.00', state: approved }),
          row({ id: 'app-2', amount: '480.00', approvedAmount: '480.00', state: approved }),
          row({ id: 'app-3', amount: null, approvedAmount: '1.00', state: approved }),
          row({ id: 'app-4', amount: '700.00', approvedAmount: '600.00' }),
        ],
      });
      harness.detectChanges();
      const host = harness.fixture.nativeElement as HTMLElement;
      const struck = host.querySelectorAll('app-amount .amt__struck');
      expect(struck).toHaveLength(1);
      expect(struck[0].textContent?.replace(/\u00a0/g, ' ')).toBe('1.250,00 €');
    });

    /**
     * The row stays where it is, because the dialog asks for the meeting and nothing fires yet.
     * After the dialog fires, the list loads its rows again.
     */
    it('opens the agenda dialog for a transition onto the agenda and reloads after it', async () => {
      const { http, harness, router, cmp } = await start();
      await openRowMenu(http, 'Zuschuss Kennenlernwochenende', [{ ...AGENDA, agendaGremiumId: 'g1' }], () =>
        harness.detectChanges(),
      );
      await userEvent.click(screen.getByRole('menuitem', { name: 'Auf Tagesordnung setzen' }));
      harness.detectChanges();
      expect(router.url).not.toBe('/applications/app-1');
      expect(cmp.agendaOpen()).toBe(true);
      expect(cmp.agendaFor()?.item.id).toBe('app-1');
      http.expectNone((r) => r.url === '/api/applications/app-1/transition');
      http.expectOne((r) => r.url === '/api/meetings' && r.params.get('gremiumId') === 'g1').flush([]);
      harness.detectChanges();
      expect(screen.getByRole('dialog', { name: /Auf Tagesordnung setzen/ })).toBeInTheDocument();

      cmp.onAgendaDone();
      http.expectOne(LIST).flush(page(ROWS));
      cmp.agendaFor.set(null);
      cmp.onAgendaDone();
      http.verify();
    });

    /** (spec github.com/STUPA-MAKERS/ui-kit:001981): no ⋮ without an action of the menu. */
    /** (spec 003433): every row opens its PDF, so a reader without rights still has the ⋮. */
    it('gives a reader without rights a row menu with the PDF', async () => {
      const { cmp } = await start('/applications', { perms: ['application.read'] });
      expect(screen.getAllByRole('button', { name: /^Aktionen für/ }).length).toBe(3);
      const open = jest.spyOn(TestBed.inject(FileOpenService), 'open').mockImplementation(() => undefined);
      cmp.onRowAction(cmp.items()[1], { kind: 'pdf' });
      expect(open).toHaveBeenCalledWith({
        name: 'Flyer für die Hochschulgruppen-Messe.pdf',
        url: '/api/applications/app-2/pdf',
        kind: 'pdf',
      });
    });

    /** (spec 003433): "Erneut beantragen" from a row makes the version and opens it, as the detail does. */
    it('makes a new version from a row and opens it, and says when it fails', async () => {
      const { http, cmp, router, toast } = await start();
      const nav = jest.spyOn(router, 'navigate').mockResolvedValue(true);
      cmp.onRowAction(cmp.items()[1], { kind: 'newVersion' });
      cmp.onRowAction(cmp.items()[0], { kind: 'newVersion' });
      http.expectOne((r) => r.method === 'POST' && r.url === '/api/applications/app-2/new-version').flush({ applicationId: 'app-9' });
      http.expectOne(LIST).flush(page(ROWS));
      expect(nav).toHaveBeenCalledWith(['/applications', 'app-9']);
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.onRowAction(cmp.items()[1], { kind: 'newVersion' });
      http.expectOne((r) => r.url === '/api/applications/app-2/new-version').flush({}, { status: 409, statusText: 'x' });
      expect(error).toHaveBeenCalledWith('Der neue Antrag konnte nicht angelegt werden.');
      http.verify();
    });

    /** (spec 003433): "Beschluss erfassen" reads the Antrag for its vote Gremium, then opens the dialog. */
    it('opens "Beschluss erfassen" for a row with the read Antrag and reloads after it', async () => {
      const { http, cmp, toast } = await start();
      cmp.onOutsideDone();
      cmp.onRowAction(cmp.items()[1], { kind: 'outside' });
      http.expectOne((r) => r.method === 'GET' && r.url === '/api/applications/app-2').flush({ ...ROWS[1], voteGremiumId: 'g-vote' });
      expect(cmp.outsideOpen()).toBe(true);
      expect(cmp.outsideFor()?.id).toBe('app-2');
      expect(cmp.outsideTitle()).toBe('Flyer für die Hochschulgruppen-Messe');
      cmp.outsideOpen.set(false);
      cmp.onOutsideDone();
      http.expectOne(LIST).flush(page(ROWS));
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.outsideFor.set(null);
      cmp.onRowAction(cmp.items()[0], { kind: 'outside' });
      http.expectOne((r) => r.method === 'GET' && r.url === '/api/applications/app-1').flush({}, { status: 403, statusText: 'x' });
      expect(error).toHaveBeenCalled();
      expect(cmp.outsideOpen()).toBe(false);
      http.verify();
    });

    it('opens "Status setzen" for the row and reloads after it', async () => {
      const { http, harness, cmp } = await start();
      await openRowMenu(http, 'Flyer für die Hochschulgruppen-Messe', [], () => harness.detectChanges());
      await userEvent.click(screen.getByRole('menuitem', { name: 'Status setzen' }));
      harness.detectChanges();
      http.expectOne((r) => r.url === '/api/applications/app-2/flow-states').flush([]);
      expect(cmp.forceOpen()).toBe(true);
      cmp.onForced();
      http.expectOne(LIST).flush(page(ROWS));
      cmp.forceFor.set(null);
      cmp.onForced();
      http.verify();
    });

    it('archives a row and brings an archived one back, without a question', async () => {
      const { http, harness, toast, cmp } = await start();
      const success = jest.spyOn(kindSpies(toast), 'success');
      await openRowMenu(http, 'Flyer für die Hochschulgruppen-Messe', [], () =>
        harness.detectChanges(),
      );
      await userEvent.click(screen.getByRole('menuitem', { name: 'Archivieren' }));
      http.expectOne((r) => r.method === 'POST' && r.url === '/api/applications/app-2/archive').flush(ROWS[1]);
      expect(success).toHaveBeenCalledWith('Antrag archiviert.');
      http.expectOne(LIST).flush(page(ROWS));

      cmp.onRowAction(cmp.items()[2], { kind: 'archive' });
      http.expectOne((r) => r.method === 'DELETE' && r.url === '/api/applications/app-3/archive').flush(ROWS[2]);
      http.expectOne(LIST).flush(page(ROWS));
    });

    /** The list runs one row action at a time. */
    it('reports a failed archive', async () => {
      const { http, cmp, toast } = await start();
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.onRowAction(cmp.items()[0], { kind: 'archive' });
      cmp.onRowAction(cmp.items()[1], { kind: 'archive' });
      cmp.onRowAction(cmp.items()[1], {
        kind: 'transition',
        transition: { id: 't', fromStateId: 'a', toStateId: 'b', label: 'x', color: null, addsToAgenda: false, agendaGremiumId: null },
      });
      http.expectOne((r) => r.url.endsWith('/archive')).flush({}, { status: 500, statusText: 'x' });
      expect(error).toHaveBeenCalled();
      expect(cmp.busyRow()).toBeNull();
    });

    /** The row leaves the list without a new request. */
    it('deletes only after the red confirmation', async () => {
      const { http, harness, toast, cmp } = await start();
      const success = jest.spyOn(kindSpies(toast), 'success');
      await openRowMenu(http, 'Flyer für die Hochschulgruppen-Messe', [], () =>
        harness.detectChanges(),
      );
      const del = screen.getByRole('menuitem', { name: 'Löschen' });
      expect(del).toHaveClass('rm__item--danger');
      await userEvent.click(del);
      harness.detectChanges();
      http.verify();
      const dialog = screen.getByRole('dialog', { name: 'Antrag löschen?' });
      expect(dialog).toHaveTextContent('Der Antrag wird gelöscht.');
      const confirm = within(dialog).getAllByRole('button', { name: 'Löschen' }).pop()!;
      await userEvent.click(confirm);
      cmp.confirmDelete();
      http.expectOne((r) => r.method === 'DELETE' && r.url === '/api/applications/app-2').flush(null);
      expect(success).toHaveBeenCalled();
      expect(cmp.deleteFor()).toBeNull();
      http.verify();
      expect(cmp.items().map((i) => i.id)).toEqual(['app-1', 'app-3']);
      expect(cmp.total()).toBe(2);
    });

    it('closes the detail when the open application was deleted', async () => {
      const { http, cmp, router } = await start();
      await router.navigateByUrl('/applications/app-1');
      cmp.deleteFor.set(cmp.items()[0]);
      cmp.confirmDelete();
      http.expectOne((r) => r.method === 'DELETE').flush(null);
      await new Promise((r) => setTimeout(r));
      expect(router.url).toBe('/applications');
    });

    it('keeps the confirmation open when the delete fails, and does nothing without a row', async () => {
      const { http, cmp, toast } = await start();
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.confirmDelete();
      cmp.deleteFor.set(cmp.items()[0]);
      cmp.confirmDelete();
      cmp.confirmDelete();
      http.expectOne((r) => r.method === 'DELETE').flush({}, { status: 500, statusText: 'x' });
      expect(error).toHaveBeenCalled();
      expect(cmp.deleteFor()).not.toBeNull();
      expect(cmp.deleting()).toBe(false);
    });
  });

  describe('row swipe', () => {
    /** The close callback of the last toast with an action. */
    const lastClosed = (spy: jest.SpyInstance) =>
      (spy.mock.calls.at(-1)![0] as { closed: (how: 'action' | 'timeout' | 'dismiss') => void }).closed;

    it('takes "Status setzen" and archive from the row menu, with its labels and permissions', async () => {
      const { cmp, harness } = await start();
      const [first, , third] = cmp.rows();
      expect(first.swipeRight).toEqual({ id: 'force', label: 'Status setzen', icon: 'flow' });
      expect(first.swipeLeft).toEqual({ id: 'archive', label: 'Archivieren', icon: 'archive', leaves: true });
      expect(third.swipeLeft?.label).toBe('Aus Archiv holen');
      const plates = harness.fixture.nativeElement.querySelectorAll('.li-sw__plate--right');
      expect(plates).toHaveLength(3);
      cmp.archived.set('all');
      expect(cmp.rows()[0].swipeLeft?.leaves).toBe(false);
    });

    it('has no side without its permission', async () => {
      const { cmp } = await start('/applications', { perms: ['application.read'] });
      expect(cmp.rows()[0].swipeRight).toBeNull();
      expect(cmp.rows()[0].swipeLeft).toBeNull();
    });

    it('opens "Status setzen" like the menu', async () => {
      const { cmp, http, harness } = await start();
      cmp.onRowSwiped(cmp.items()[1], cmp.rows()[1].swipeRight!);
      harness.detectChanges();
      expect(cmp.forceFor()?.id).toBe('app-2');
      expect(cmp.forceOpen()).toBe(true);
      http.expectOne((r) => r.url === '/api/applications/app-2/flow-states').flush([]);
    });

    it('archives at once, keeps the row out, and the undo brings it back', async () => {
      const { cmp, http, toast, rail } = await start();
      const action = jest.spyOn(toast, 'show');
      cmp.onRowSwiped(cmp.items()[1], cmp.rows()[1].swipeLeft!);
      expect(cmp.rows().map((r) => r.item.id)).toEqual(['app-1', 'app-3']);
      http.expectOne((r) => r.method === 'POST' && r.url === '/api/applications/app-2/archive').flush(ROWS[1]);
      expect(rail.refresh).toHaveBeenCalled();
      http.expectOne(LIST).flush(page([ROWS[0], ROWS[2]]));
      expect(action).toHaveBeenCalledWith(
        expect.objectContaining({
          text: 'Antrag archiviert.',
          action: expect.objectContaining({ label: 'Rückgängig' }),
          kind: 'success',
        }),
      );
      lastClosed(action)('action');
      http.expectOne((r) => r.method === 'DELETE' && r.url === '/api/applications/app-2/archive').flush(ROWS[1]);
      http.expectOne(LIST).flush(page(ROWS));
      expect(cmp.swipedAway().size).toBe(0);
      expect(cmp.rows().map((r) => r.item.id)).toEqual(['app-1', 'app-2', 'app-3']);
    });

    it('lets the archive stand when the toast goes without the undo', async () => {
      const { cmp, http, toast } = await start();
      const action = jest.spyOn(toast, 'show');
      cmp.onRowSwiped(cmp.items()[2], cmp.rows()[2].swipeLeft!);
      http.expectOne((r) => r.method === 'DELETE' && r.url === '/api/applications/app-3/archive').flush(ROWS[2]);
      http.expectOne(LIST).flush(page(ROWS.slice(0, 2)));
      expect(action).toHaveBeenCalledWith(
        expect.objectContaining({ text: 'Antrag ist wieder in der Liste.' }),
      );
      lastClosed(action)('timeout');
      expect(cmp.swipedAway().size).toBe(0);
      http.verify();
    });

    it('brings the row back when the archive or its undo fails', async () => {
      const { cmp, http, toast } = await start();
      const error = jest.spyOn(kindSpies(toast), 'error');
      const action = jest.spyOn(toast, 'show');
      cmp.onRowSwiped(cmp.items()[0], cmp.rows()[0].swipeLeft!);
      http.expectOne((r) => r.url.endsWith('/archive')).flush({}, { status: 500, statusText: 'x' });
      expect(error).toHaveBeenCalledTimes(1);
      expect(cmp.rows()).toHaveLength(3);
      cmp.onRowSwiped(cmp.items()[0], cmp.rows()[0].swipeLeft!);
      http.expectOne((r) => r.url.endsWith('/archive')).flush(ROWS[0]);
      http.expectOne(LIST).flush(page(ROWS));
      lastClosed(action)('action');
      http.expectOne((r) => r.url.endsWith('/archive')).flush({}, { status: 500, statusText: 'x' });
      expect(error).toHaveBeenCalledTimes(2);
      expect(cmp.swipedAway().size).toBe(0);
    });

    it('archives in place without a leave when the list shows both', async () => {
      const { cmp, http } = await start('/applications?archived=all');
      cmp.onRowSwiped(cmp.items()[0], cmp.rows()[0].swipeLeft!);
      expect(cmp.rows()).toHaveLength(3);
      http.expectOne((r) => r.url.endsWith('/archive')).flush(ROWS[0]);
      http.expectOne(LIST).flush(page(ROWS));
      cmp.onRowSwiped(cmp.items()[0], { id: 'other', label: 'x', icon: 'x' });
      http.verify();
    });
  });
});
