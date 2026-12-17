import { FileOpenService } from '@shared/viewer/file-open.service';
import { BehaviorSubject, of } from 'rxjs';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AuthService } from '@core/auth/auth.service';
import { OrdersApiService } from '@core/api/orders.service';
import { NO_ORDERS, order } from '../../../testing/order-fixtures';
import { throwError } from 'rxjs';
import { USE_MOCK_API } from '@core/api/api.config';
import { ToastService } from '@stupa-makers/ui-kit';

/**
 * The kit re-exports `downloadBlob` through getters, which a spy cannot replace. A plain copy of
 * the module lets each test spy on it.
 */
jest.mock('@stupa-makers/ui-kit', () => ({
  __esModule: true,
  ...jest.requireActual('@stupa-makers/ui-kit'),
}));
import { InvoicesComponent } from './invoices.component';
import type {
  Invoice,
  InvoiceBooking,
  InvoiceFileResult,
  InvoicePage,
  InvoiceParseResult,
} from '../budget/budget-tree.api';
import { NO_LINKED_TODOS } from '../../../testing/todo-fixtures';
import { kindSpies } from '../../../testing/toast';

function inv(over: Partial<Invoice> = {}): Invoice {
  return {
    id: 'i-1',
    number: 'R-001',
    issueDate: '2026-01-01',
    dueDate: '2026-01-31',
    supplier: 'ACME GmbH',
    netAmount: '100.00',
    taxAmount: '19.00',
    grossAmount: '119.00',
    currency: 'EUR',
    note: 'hello',
    status: 'open',
    fileName: 'beleg.pdf',
    hasFile: true,
    actor: null,
    createdAt: '2026-01-02T10:00:00Z',
    ...over,
  };
}

function page(items: Invoice[], total = items.length, offset = 0): InvoicePage {
  return { items, total, limit: 20, offset };
}

const PARSE: InvoiceParseResult = {
  number: 'R-777',
  issueDate: '2026-03-03',
  dueDate: '2026-04-03',
  supplier: 'Parsed Supplier',
  netAmount: '200.00',
  taxAmount: '38.00',
  grossAmount: '238.00',
  currency: 'EUR',
  fileToken: 'tok-parse',
  fileName: 'parsed.pdf',
  fileMime: 'application/pdf',
  duplicate: false,
};

const FILE_RES: InvoiceFileResult = {
  fileToken: 'tok-upload',
  fileName: 'manual.pdf',
  fileMime: 'application/pdf',
};

/**
 * Fake auth with a switch. The component maps `canManage()` to `org.finance.invoice.manage` or
 * `org.finance.booking.manage` and `canBook()` to `org.finance.booking.manage`. `only` names the permissions that a
 * person holds; without it the switch answers for every permission.
 */
class FakeAuth {
  allowed = true;
  only: readonly string[] | null = null;
  can(perm: string): boolean {
    return this.only ? this.only.includes(perm) : this.allowed;
  }
  canAny(...perms: string[]): boolean {
    return perms.some((perm) => this.can(perm));
  }
}

interface SetupOpts {
  /** Payload of the initial GET /invoices. It defaults to one invoice. */
  initial?: Invoice[];
  total?: number;
  /** Fail the initial GET instead of flushing it. */
  error?: boolean;
  canManage?: boolean;
  /** The permissions of the person, instead of the switch. */
  only?: readonly string[];
  /** Query params on the page URL, as a global-search hit or a bookmark carries them. */
  queryParams?: Record<string, string>;
}

/** The constructor calls reload, which fires GET /api/invoices. */
async function setup(opts: SetupOpts = {}) {
  localStorage.setItem('ap.locale', 'de');
  const auth = new FakeAuth();
  auth.allowed = opts.canManage ?? true;
  auth.only = opts.only ?? null;
  const orders = {
    ofInvoice: jest.fn(() => of({ items: [], total: '0' })),
    get: jest.fn(() => of(order({ id: 'o-1', supplier: 'Technikhaus', version: 4 }))),
    setInvoice: jest.fn(() => of(order({ id: 'o-1' }))),
  };

  const view = await render(InvoicesComponent, {
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      NO_LINKED_TODOS,
      { provide: AuthService, useValue: auth },
      { provide: OrdersApiService, useValue: orders },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: { queryParamMap: convertToParamMap(opts.queryParams ?? {}) },
          queryParamMap: of(convertToParamMap(opts.queryParams ?? {})),
        },
      },
    ],
  });
  const http = TestBed.inject(HttpTestingController);
  const toast = TestBed.inject(ToastService);

  const req = http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
  if (opts.error) {
    req.flush(null, { status: 500, statusText: 'Server Error' });
  } else {
    const items = opts.initial ?? [inv()];
    req.flush(page(items, opts.total ?? items.length));
  }
  view.fixture.detectChanges();

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const c = view.fixture.componentInstance as any;
  return { ...view, http, toast, c, auth, orders };
}

function lastInvoicesReq(http: HttpTestingController) {
  const reqs = http.match((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
  return reqs[reqs.length - 1];
}

describe('InvoicesComponent', () => {
  afterEach(() => {
    if (jest.isMockFunction(setTimeout)) jest.useRealTimers();
    const http = TestBed.inject(HttpTestingController);
    http.verify();
  });

  it('loads the first page on init and clears loading flags', async () => {
    const { c } = await setup({ initial: [inv({ id: 'a' }), inv({ id: 'b' })], total: 5 });
    expect(c.items().length).toBe(2);
    expect(c.total()).toBe(5);
    expect(c.loading()).toBe(false);
    expect(c.loadingMore()).toBe(false);
    expect(c.hasMore()).toBe(true);
  });

  /** A global-search hit lands here: the list stays whole, and the invoice opens beside it. */
  it('opens the invoice the URL names and loads it when the list does not hold it', async () => {
    const { c, http, fixture } = await setup({ queryParams: { id: 'i-42' } });
    expect(c.selectedId()).toBe('i-42');
    expect(c.activeFilterCount()).toBe(0);
    fixture.detectChanges();
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-42')).flush(inv({ id: 'i-42' }));
    fixture.detectChanges();
    expect(c.selectedInvoice()?.id).toBe('i-42');
    expect(c.detailView()).toBe('invoice');
    expect(c.detailOpen()).toBe(true);
  });

  it('says that the invoice of the URL is not there', async () => {
    const { c, http, fixture } = await setup({ queryParams: { id: 'gone' } });
    fixture.detectChanges();
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/gone'))
      .flush(null, { status: 404, statusText: 'x' });
    expect(c.selectedMissing()).toBe(true);
    expect(c.detailView()).toBe('missing');
  });

  /** A filter of the URL reloads the list; one that goes away clears. */
  it('opens another invoice when the palette sends it here, without a new list', async () => {
    localStorage.setItem('ap.locale', 'de');
    const params = new BehaviorSubject(convertToParamMap({ id: 'i-1' }));
    const view = await render(InvoicesComponent, {
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: false },
        NO_LINKED_TODOS,
        NO_ORDERS,
        { provide: AuthService, useValue: new FakeAuth() },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: params.value }, queryParamMap: params },
        },
      ],
    });
    const http = TestBed.inject(HttpTestingController);
    http.expectOne((r) => r.url.endsWith('/api/invoices')).flush(page([inv({ id: 'i-1' }), inv({ id: 'i-9' })], 2));
    view.fixture.detectChanges();
    params.next(convertToParamMap({ id: 'i-9' }));
    view.fixture.detectChanges();
    http.expectNone((r) => r.url.endsWith('/api/invoices'));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((view.fixture.componentInstance as any).selectedInvoice()?.id).toBe('i-9');
    params.next(convertToParamMap({ id: 'i-9', seg: 'paid', q: 'acme' }));
    const again = http.expectOne((r) => r.url.endsWith('/api/invoices'));
    expect(again.request.params.get('status')).toBe('paid');
    expect(again.request.params.get('q')).toBe('acme');
    again.flush(page([inv({ id: 'i-9', status: 'paid' })], 1));
    params.next(convertToParamMap({}));
    const cleared = http.expectOne((r) => r.url.endsWith('/api/invoices'));
    expect(cleared.request.params.has('status')).toBe(false);
    cleared.flush(page([], 0));
    http.verify();
  });

  /** The same segment again sends nothing; an unknown one is "all". */
  it('writes the segment and the filters back into the URL', async () => {
    const { c, http, fixture } = await setup();
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate');
    c.setSegment('inbox');
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({
        queryParams: expect.objectContaining({ seg: 'inbox', q: null }),
        replaceUrl: true,
      }),
    );
    http.expectOne((r) => r.url.endsWith('/api/invoices')).flush(page([], 0));
    c.setSegment('inbox');
    c.setSegment('nonsense');
    expect(c.segment()).toBe('all');
    http.expectOne((r) => r.url.endsWith('/api/invoices')).flush(page([], 0));
  });

  it('adopts every filter and the segment the URL carries', async () => {
    const { c } = await setup({ queryParams: { grossMin: '10', seg: 'booked' } });
    expect(c.grossMin()).toBe('10');
    expect(c.segment()).toBe('booked');
  });

  it('refuses a value the chips could never produce', async () => {
    const { c } = await setup({ queryParams: { grossMin: 'abc', seg: 'nonsense' } });
    expect(c.grossMin()).toBe('');
    expect(c.segment()).toBe('all');
  });

  it('clears items/total on an initial load error', async () => {
    const { c } = await setup({ error: true });
    expect(c.items()).toEqual([]);
    expect(c.total()).toBe(0);
    expect(c.loading()).toBe(false);
  });

  it('hasMore is false once everything is loaded', async () => {
    const { c } = await setup({ initial: [inv()], total: 1 });
    expect(c.hasMore()).toBe(false);
  });

  /**
   * The header and the skeleton of the shared table stay through a filter, a search or a reload,
   * and the pinned actions column survives one. The no-op call keeps the auth reference alive.
   */
  it('money() formats in de-DE vs en-GB per locale', async () => {
    const { c } = await setup();
    const de = c.money('119.00');
    expect(de).toContain('119');
    expect(de).toContain('€');
    localStorage.setItem('ap.locale', 'en');
    TestBed.inject(AuthService);
    const i18n = c.i18n;
    i18n.setLocale('en');
    const en = c.money('119.00');
    expect(en).toContain('119.00');
    expect(en).toContain('€');
  });

  it('shows the status as coloured text', async () => {
    const { container } = await setup({ initial: [inv({ status: 'paid' })] });
    const status = container.querySelector('app-status-text');
    expect(status?.textContent?.trim()).toBe('Bezahlt');
  });

  /** There is no second page while page 0 reloads. */
  it('keeps the old rows dimmed and inert while a filter loads, with a bar under the chips', async () => {
    const { c, http, container, fixture } = await setup({ initial: [inv({ id: 'a' })] });
    c.setSegment('inbox');
    fixture.detectChanges();
    expect(c.reloading()).toBe(true);
    expect(c.loading()).toBe(false);
    expect(container.querySelector('.inv__groups')).toHaveClass('skel-stale');
    expect(container.querySelector('.inv__groups')).toHaveAttribute('inert');
    expect(container.querySelector('.skel-progress')).not.toBeNull();
    c.loadMore();
    lastInvoicesReq(http).flush(page([inv({ id: 'b' })]));
    fixture.detectChanges();
    expect(c.reloading()).toBe(false);
    expect(container.querySelector('.inv__groups')).not.toHaveClass('skel-stale');
    expect(container.querySelector('.skel-progress')).toBeNull();
  });

  it('onSearch debounces and reloads with the q param', async () => {
    const { c, http } = await setup();
    jest.useFakeTimers();
    c.onSearch('acme');
    expect(c.q()).toBe('acme');
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
    jest.advanceTimersByTime(400);
    jest.useRealTimers();
    const req = lastInvoicesReq(http);
    expect(req.request.params.get('q')).toBe('acme');
    req.flush(page([inv()]));
  });

  it('debounce clears a pending timer when called twice quickly', async () => {
    const { c, http } = await setup();
    jest.useFakeTimers();
    c.onSearch('a');
    c.onSearch('ab');
    jest.advanceTimersByTime(400);
    jest.useRealTimers();
    const reqs = http.match((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
    expect(reqs.length).toBe(1);
    reqs[0].flush(page([inv()]));
  });

  it('blank search omits the q param', async () => {
    const { c, http } = await setup();
    jest.useFakeTimers();
    c.onSearch('   ');
    jest.advanceTimersByTime(400);
    jest.useRealTimers();
    const req = lastInvoicesReq(http);
    expect(req.request.params.has('q')).toBe(false);
    req.flush(page([]));
  });

  it('asks each segment with its status and booked filter, and shows no counts (spec github.com/STUPA-MAKERS/ui-kit:000560)', async () => {
    const { c, http } = await setup();
    const cases: [string, Record<string, string | null>][] = [
      ['inbox', { status: 'open', booked: 'false' }],
      ['booked', { status: 'open', booked: 'true' }],
      ['paid', { status: 'paid', booked: null }],
      ['all', { status: null, booked: null }],
    ];
    for (const [seg, want] of cases) {
      c.setSegment(seg);
      const req = lastInvoicesReq(http);
      expect(req.request.params.get('status')).toBe(want['status']);
      expect(req.request.params.get('booked')).toBe(want['booked']);
      req.flush({ ...page([]), counts: { all: 9, inbox: 2, booked: 3, paid: 4 } });
    }
    expect(c.segmentOptions().map((o: { label: string }) => o.label)).toEqual([
      'Alle',
      'Eingang',
      'Verbucht',
      'Bezahlt',
    ]);
    expect(c.segmentOptions().every((o: object) => !('count' in o))).toBe(true);
  });

  it('applies the amount and the two date chips at once', async () => {
    const { c, http } = await setup();
    c.onGrossRange({ from: '10', to: '50' });
    let req = lastInvoicesReq(http);
    expect(req.request.params.get('grossMin')).toBe('10');
    expect(req.request.params.get('grossMax')).toBe('50');
    req.flush(page([]));
    c.onIssueRange({ from: '2026-01-01', to: '2026-02-01' });
    req = lastInvoicesReq(http);
    expect(req.request.params.get('issueFrom')).toBe('2026-01-01');
    expect(req.request.params.get('issueTo')).toBe('2026-02-01');
    req.flush(page([]));
    c.onDueRange({ from: '2026-03-01', to: '2026-04-01' });
    req = lastInvoicesReq(http);
    expect(req.request.params.get('dueFrom')).toBe('2026-03-01');
    expect(req.request.params.get('dueTo')).toBe('2026-04-01');
    req.flush(page([]));
  });

  /** Whitespace does not count as an active filter. */
  it('activeFilterCount counts non-empty filters and the search', async () => {
    const { c } = await setup();
    expect(c.activeFilterCount()).toBe(0);
    c.q.set('acme');
    c.grossMin.set(' 5 ');
    c.grossMax.set('   ');
    c.issueFrom.set('2026-01-01');
    expect(c.activeFilterCount()).toBe(3);
  });

  /** Only limit and offset remain. */
  it('resetFilters clears every filter and reloads', async () => {
    const { c, http } = await setup();
    c.q.set('acme');
    c.grossMin.set('1');
    c.grossMax.set('2');
    c.issueFrom.set('a');
    c.issueTo.set('b');
    c.dueFrom.set('x');
    c.dueTo.set('y');
    c.resetFilters();
    expect(c.activeFilterCount()).toBe(0);
    const req = lastInvoicesReq(http);
    expect(req.request.params.keys().length).toBe(2);
    req.flush(page([]));
  });

  it('loadMore appends the next page and advances the offset', async () => {
    const { c, http } = await setup({ initial: [inv({ id: 'a' })], total: 2 });
    c.loadMore();
    expect(c.loadingMore()).toBe(true);
    const req = lastInvoicesReq(http);
    expect(req.request.params.get('offset')).toBe('1');
    req.flush(page([inv({ id: 'b' })], 2, 1));
    expect(c.items().map((x: Invoice) => x.id)).toEqual(['a', 'b']);
    expect(c.loadingMore()).toBe(false);
  });

  it('loadMore is a no-op when already loadingMore', async () => {
    const { c, http } = await setup({ initial: [inv()], total: 5 });
    c.loadingMore.set(true);
    c.loadMore();
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
  });

  it('loadMore is a no-op while still loading', async () => {
    const { c, http } = await setup({ initial: [inv()], total: 5 });
    c.loading.set(true);
    c.loadMore();
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
    c.loading.set(false);
  });

  it('loadMore is a no-op when there is no more', async () => {
    const { c, http } = await setup({ initial: [inv()], total: 1 });
    c.loadMore();
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');
  });

  it('loadMore error keeps existing items (non-initial branch)', async () => {
    const { c, http } = await setup({ initial: [inv({ id: 'a' })], total: 2 });
    c.loadMore();
    lastInvoicesReq(http).flush(null, { status: 500, statusText: 'err' });
    expect(c.items().map((x: Invoice) => x.id)).toEqual(['a']);
    expect(c.loadingMore()).toBe(false);
  });

  const pdfFile = () => new File(['x'], 'a.pdf', { type: 'application/pdf' });
  const fileDrag = (file?: File) => ({ dataTransfer: { types: ['Files'], files: file ? [file] : [] } });
  const pageOf = (container: Element) => container.querySelector('.inv') as HTMLElement;
  const overlay = (container: Element) => container.querySelector('app-drop-overlay');

  /** A cancelled dragenter (false) takes the drag. */
  it('shows the overlay while a manager drags files over the page', async () => {
    const { fixture, container } = await setup();
    expect(fireEvent.dragEnter(pageOf(container), fileDrag())).toBe(false);
    fixture.detectChanges();
    expect(overlay(container)).not.toBeNull();
    expect(fireEvent.dragOver(pageOf(container), fileDrag())).toBe(false);
  });

  it('takes no drag for a reader, a text drag or a drag without data', async () => {
    const { fixture, container } = await setup({ canManage: false });
    expect(fireEvent.dragEnter(pageOf(container), fileDrag())).toBe(true);
    expect(fireEvent.dragOver(pageOf(container), fileDrag())).toBe(true);
    fixture.detectChanges();
    expect(overlay(container)).toBeNull();
    TestBed.resetTestingModule();
    const manager = await setup();
    const page = pageOf(manager.container);
    expect(fireEvent.dragEnter(page, { dataTransfer: { types: ['text/plain'] } })).toBe(true);
    expect(fireEvent.dragEnter(page)).toBe(true);
    expect(fireEvent.dragOver(page, { dataTransfer: { types: [] } })).toBe(true);
    manager.fixture.detectChanges();
    expect(overlay(manager.container)).toBeNull();
  });

  it('keeps the overlay until the last leave', async () => {
    const { fixture, container } = await setup();
    const page = pageOf(container);
    const inner = container.querySelector('.inv__scroll') as HTMLElement;
    fireEvent.dragEnter(page, fileDrag());
    fireEvent.dragEnter(inner, fileDrag());
    fireEvent.dragLeave(page, fileDrag());
    fixture.detectChanges();
    expect(overlay(container)).not.toBeNull();
    fireEvent.dragLeave(inner, fileDrag());
    fixture.detectChanges();
    expect(overlay(container)).toBeNull();
  });

  it('imports nothing that a reader drops', async () => {
    const { container, http } = await setup({ canManage: false });
    expect(fireEvent.drop(pageOf(container), fileDrag(pdfFile()))).toBe(true);
    http.expectNone((r) => r.url.includes('/invoices/parse'));
  });

  it('imports a PDF dropped on the page and hides the overlay', async () => {
    const { c, fixture, container, http } = await setup();
    fireEvent.dragEnter(pageOf(container), fileDrag());
    expect(fireEvent.drop(pageOf(container), fileDrag(pdfFile()))).toBe(false);
    fixture.detectChanges();
    expect(overlay(container)).toBeNull();
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices/parse'));
    expect(c.importing()).toBe(true);
    req.flush(PARSE);
    expect(c.importing()).toBe(false);
  });

  it('only resets the overlay for a drop without a file', async () => {
    const { c, fixture, container, http } = await setup();
    fireEvent.dragEnter(pageOf(container), fileDrag());
    fireEvent.drop(pageOf(container), fileDrag());
    fixture.detectChanges();
    expect(overlay(container)).toBeNull();
    http.expectNone((r) => r.url.includes('/invoices/parse'));
    c.onFilesDropped([]);
    http.expectNone((r) => r.url.includes('/invoices/parse'));
  });

  /**
   * Into the zone, the page counts the leave of the page, not the enter of the zone. There is one
   * import: the one of the zone.
   */
  it('leaves a drag and a drop on the drop zone to the zone', async () => {
    const { fixture, container, http } = await setup();
    const zone = container.querySelector('app-file-drop-zone') as HTMLElement;
    const inner = zone.querySelector('*') as HTMLElement;
    fireEvent.dragEnter(pageOf(container), fileDrag());
    fireEvent.dragEnter(inner, fileDrag());
    fireEvent.dragLeave(pageOf(container), fileDrag());
    fixture.detectChanges();
    expect(overlay(container)).toBeNull();
    fireEvent.drop(inner, fileDrag(pdfFile()));
    expect(http.match((r) => r.url.endsWith('/api/invoices/parse')).length).toBe(1);
  });

  it('onZoneFiles imports nothing for a reader', async () => {
    const { c, http } = await setup({ canManage: false });
    c.onZoneFiles([new File(['x'], 'a.pdf', { type: 'application/pdf' })]);
    http.expectNone((r) => r.url.includes('/invoices/parse'));
  });

  it('onZoneFiles imports the first file for a manager', async () => {
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    const { c, http } = await setup();
    c.onZoneFiles([]);
    http.expectNone((r) => r.url.includes('/invoices/parse'));
    c.onZoneFiles([file]);
    http.expectOne((r) => r.url.endsWith('/api/invoices/parse')).flush(PARSE);
  });

  it('successful parse prefills the review dialog and says so in it, not in a toast', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'success');
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http.expectOne((r) => r.url.endsWith('/api/invoices/parse')).flush(PARSE);
    expect(c.createOpen()).toBe(true);
    expect(c.newNumber()).toBe('R-777');
    expect(c.newSupplier()).toBe('Parsed Supplier');
    expect(c.newGross()).toBe('238.00');
    expect(c.importToken()).toBe('tok-parse');
    expect(c.importFileName()).toBe('parsed.pdf');
    expect(c.importNotice()).toBe('parsed');
    expect(c.importDuplicate()).toBeNull();
    expect(spy).not.toHaveBeenCalled();
  });

  it('parse with null fields prefills empty strings', async () => {
    const { c, http } = await setup();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({
        ...PARSE,
        number: null,
        issueDate: null,
        dueDate: null,
        supplier: null,
        netAmount: null,
        taxAmount: null,
      });
    expect(c.newNumber()).toBe('');
    expect(c.newSupplier()).toBe('');
    expect(c.newIssueDate()).toBe('');
    expect(c.newNet()).toBe('');
  });

  /**
   * The type of grossAmount is string, but the server can omit it. This covers the fallback `?? ''`
   * branch.
   */
  it('parse without a gross amount defaults it to empty', async () => {
    const { c, http } = await setup();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ ...PARSE, grossAmount: null });
    expect(c.newGross()).toBe('');
  });

  it('parse flagged as duplicate shows the warning in the review dialog', async () => {
    const { c, http, fixture } = await setup();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ ...PARSE, duplicate: true, number: 'DUP' });
    fixture.detectChanges();
    expect(c.importDuplicate()).toBe('DUP');
    const dialog = within(screen.getByRole('form', { name: 'Importierte Rechnung prüfen' }));
    expect(dialog.getByText('Rechnung gelesen — bitte prüfen.')).toBeInTheDocument();
    expect(dialog.getByText(/Mögliche Dublette: Rechnung „DUP“/)).toBeInTheDocument();
    expect(dialog.getByText('parsed.pdf')).toBeInTheDocument();
  });

  it('duplicate warning tolerates a null number', async () => {
    const { c, http } = await setup();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ ...PARSE, duplicate: true, number: null });
    expect(c.importDuplicate()).toBe('');
  });

  it('a manual add clears the notes of an earlier import', async () => {
    const { c, http } = await setup();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ ...PARSE, duplicate: true });
    c.createOpen.set(false);
    c.openCreate();
    expect(c.importNotice()).toBeNull();
    expect(c.importDuplicate()).toBeNull();
  });

  /**
   * The openCreate call clears the fields, the attachFile call starts the upload, and the dialog
   * says why the fields are empty.
   */
  it('not-zugferd parse error opens an empty dialog and attaches the file', async () => {
    const { c, http } = await setup();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ code: 'invoice_not_zugferd' }, { status: 422, statusText: 'Unprocessable' });
    expect(c.createOpen()).toBe(true);
    expect(c.newNumber()).toBe('');
    const up = http.expectOne((r) => r.url.endsWith('/api/invoices/file'));
    up.flush(FILE_RES);
    expect(c.importToken()).toBe('tok-upload');
    expect(c.importFileName()).toBe('manual.pdf');
    expect(c.importNotice()).toBe('manual');
  });

  it('other parse errors surface a problem-detail error toast', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'error');
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ detail: 'kaputt' }, { status: 500, statusText: 'err' });
    expect(spy).toHaveBeenCalledWith('kaputt');
    expect(c.importing()).toBe(false);
  });

  it('parse error without detail falls back to the generic message', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'error');
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush(null, { status: 500, statusText: 'err' });
    expect(spy).toHaveBeenCalledWith('Aktion fehlgeschlagen.');
  });

  it('importFile is a no-op while a previous import is still running', async () => {
    const { c, http } = await setup();
    c.importing.set(true);
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http.expectNone((r) => r.url.includes('/invoices/parse'));
  });

  it('onFilePicked with no file does nothing but clears the input', async () => {
    const { c, http } = await setup();
    const input = { files: [], value: 'keep' } as unknown as { files: never[]; value: string };
    c.onFilePicked({ target: input } as unknown as Event);
    expect(input.value).toBe('');
    http.expectNone((r) => r.url.includes('/invoices/parse'));
  });

  it('onCreateFilePicked uploads the chosen file', async () => {
    const { c, http } = await setup();
    const file = new File(['x'], 'm.pdf', { type: 'application/pdf' });
    const input = { files: [file], value: 'k' } as unknown as { files: File[]; value: string };
    c.onCreateFilePicked({ target: input } as unknown as Event);
    expect(input.value).toBe('');
    expect(c.attaching()).toBe(true);
    http.expectOne((r) => r.url.endsWith('/api/invoices/file')).flush(FILE_RES);
    expect(c.attaching()).toBe(false);
    expect(c.importToken()).toBe('tok-upload');
  });

  it('onCreateFilePicked without a file does nothing', async () => {
    const { c, http } = await setup();
    const input = { files: [], value: 'k' } as unknown as { files: never[]; value: string };
    c.onCreateFilePicked({ target: input } as unknown as Event);
    http.expectNone((r) => r.url.endsWith('/api/invoices/file'));
  });

  it('attachFile is a no-op while already attaching', async () => {
    const { c, http } = await setup();
    c.attaching.set(true);
    const file = new File(['x'], 'm.pdf', { type: 'application/pdf' });
    c.onCreateFilePicked({
      target: { files: [file], value: '' },
    } as unknown as Event);
    http.expectNone((r) => r.url.endsWith('/api/invoices/file'));
  });

  it('attachFile error toasts the problem detail', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'error');
    const file = new File(['x'], 'm.pdf', { type: 'application/pdf' });
    c.onCreateFilePicked({
      target: { files: [file], value: '' },
    } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/file'))
      .flush({ detail: 'upload failed' }, { status: 500, statusText: 'err' });
    expect(spy).toHaveBeenCalledWith('upload failed');
    expect(c.attaching()).toBe(false);
  });

  it('clearAttachment resets the file handle signals', async () => {
    const { c } = await setup();
    c.importToken.set('tok');
    c.importFileName.set('f.pdf');
    c.clearAttachment();
    expect(c.importToken()).toBe('');
    expect(c.importFileName()).toBe('');
  });

  it('openCreate resets every dialog field and opens it', async () => {
    const { c } = await setup();
    c.newNumber.set('x');
    c.importToken.set('y');
    c.openCreate();
    expect(c.createOpen()).toBe(true);
    expect(c.newNumber()).toBe('');
    expect(c.newStatus()).toBe('open');
    expect(c.importToken()).toBe('');
  });

  it('canSubmitCreate requires a number, a supplier and a positive gross amount', async () => {
    const { c } = await setup();
    expect(c.canSubmitCreate()).toBe(false);
    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('0');
    expect(c.canSubmitCreate()).toBe(false);
    c.newGross.set('12.50');
    expect(c.canSubmitCreate()).toBe(true);
    c.newNumber.set('   ');
    expect(c.canSubmitCreate()).toBe(false);
    c.newNumber.set('R-1');
    c.newSupplier.set('');
    expect(c.canSubmitCreate()).toBe(false);
  });

  it('create() is a no-op without a number or a supplier (manual entry)', async () => {
    const { c, http } = await setup();
    c.openCreate();
    c.newGross.set('5');
    c.newSupplier.set('Sup');
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    c.newNumber.set('R-1');
    c.newSupplier.set(' ');
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'POST');
  });

  /** The reload fires a fresh GET. */
  it('create() submits trimmed fields, includes the file handle, toasts and reloads', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'success');
    c.openCreate();
    c.newNumber.set('  R-9 ');
    c.newSupplier.set(' Sup ');
    c.newIssueDate.set('2026-05-01');
    c.newNet.set(' 10 ');
    c.newTax.set(' 2 ');
    c.newGross.set('12');
    c.newNote.set('  note ');
    c.importToken.set('tok-9');
    c.importFileName.set('f.pdf');

    const ev = { preventDefault: jest.fn() } as unknown as Event;
    c.create(ev);
    expect(ev.preventDefault).toHaveBeenCalled();
    expect(c.saving()).toBe(true);

    const req = http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST');
    expect(req.request.body).toMatchObject({
      number: 'R-9',
      supplier: 'Sup',
      issueDate: '2026-05-01',
      netAmount: '10',
      taxAmount: '2',
      grossAmount: '12',
      note: 'note',
      fileToken: 'tok-9',
      fileName: 'f.pdf',
      fileMime: null,
    });
    req.flush(inv({ id: 'new' }));
    expect(c.saving()).toBe(false);
    expect(c.createOpen()).toBe(false);
    expect(spy).toHaveBeenCalled();
    lastInvoicesReq(http).flush(page([inv({ id: 'new' })]));
  });

  /** Every optional field stays blank, and there is no importToken. */
  /** (spec 002876) */
  it('opens the form from a Bestellung and makes the new invoice its invoice', async () => {
    const { c, http, toast, orders } = await setup({ queryParams: { new: 'invoice', order: 'o-1' } });
    const success = jest.spyOn(kindSpies(toast), 'success');
    expect(c.createOpen()).toBe(true);
    expect(orders.get).toHaveBeenCalledWith('o-1');
    expect(c.forOrder()).toEqual({ id: 'o-1', number: 'B-7K3QX9MD', title: 'Beamer' });
    expect(c.newSupplier()).toBe('Technikhaus');
    expect(screen.getByText('Für die Bestellung B-7K3QX9MD · Beamer')).toBeInTheDocument();

    c.onFilesDropped([new File(['x'], 'r.pdf', { type: 'application/pdf' })]);
    http.expectOne((r) => r.url.endsWith('/api/invoices/parse')).flush(PARSE);
    expect(c.forOrder()?.id).toBe('o-1');
    expect(c.newSupplier()).toBe('Parsed Supplier');

    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST').flush(inv({ id: 'new' }));
    expect(orders.setInvoice).toHaveBeenCalledWith('o-1', 'new', 4);
    expect(success).toHaveBeenCalledWith('Die Rechnung ist mit der Bestellung B-7K3QX9MD verknüpft.');
    expect(c.forOrder()).toBeNull();
    lastInvoicesReq(http).flush(page([inv({ id: 'new' })]));
  });

  /** (spec 002876): an import without ZUGFeRD keeps the Bestellung too. */
  it('keeps the Bestellung over a manual import and says when the link fails', async () => {
    const { c, http, toast, orders } = await setup({ queryParams: { new: 'invoice', order: 'o-1' } });
    const error = jest.spyOn(kindSpies(toast), 'error');
    c.newSupplier.set('Typed');
    orders.get.mockReturnValueOnce(of({ ...order({ id: 'o-1', supplier: null }), version: undefined }));
    c.takeOrder('o-1');
    expect(c.newSupplier()).toBe('Typed');
    c.newSupplier.set('');
    c.takeOrder('o-1');
    c.takeOrder('o-1');
    c.onFilesDropped([new File(['x'], 'r.pdf', { type: 'application/pdf' })]);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/parse'))
      .flush({ code: 'invoice_not_zugferd' }, { status: 422, statusText: 'Unprocessable' });
    http.expectOne((r) => r.url.endsWith('/api/invoices/file')).flush(FILE_RES);
    expect(c.forOrder()?.id).toBe('o-1');

    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('5');
    orders.setInvoice.mockReturnValueOnce(throwError(() => ({ status: 409 })));
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST').flush(inv({ id: 'new' }));
    expect(error).toHaveBeenCalledWith('Die Rechnung ist gespeichert, aber nicht mit der Bestellung verknüpft.');
    lastInvoicesReq(http).flush(page([inv({ id: 'new' })]));
  });

  it('drops the Bestellung with a new form, a closed form and a failed read', async () => {
    const { c, http, toast, orders } = await setup({ queryParams: { new: 'invoice' } });
    const error = jest.spyOn(kindSpies(toast), 'error');
    expect(c.createOpen()).toBe(true);
    expect(orders.get).not.toHaveBeenCalled();
    orders.get.mockReturnValueOnce(throwError(() => ({ status: 404 })));
    c.takeOrder('o-1');
    expect(error).toHaveBeenCalledWith('Die Bestellung konnte nicht geladen werden.');
    c.takeOrder('o-1');
    expect(c.forOrder()?.id).toBe('o-1');
    c.createOpen.set(false);
    c.takeOrder('o-2');
    expect(c.forOrder()?.id).toBe('o-1');
    c.onFilesDropped([new File(['x'], 'r.pdf', { type: 'application/pdf' })]);
    http.expectOne((r) => r.url.endsWith('/api/invoices/parse')).flush(PARSE);
    expect(c.forOrder()).toBeNull();
    c.forOrder.set({ id: 'o-1', number: 'B-1', title: 'x' });
    c.openCreate();
    expect(c.forOrder()).toBeNull();
  });

  it('ignores the create link for a reader', async () => {
    const { c, orders } = await setup({ canManage: false, queryParams: { new: 'invoice', order: 'o-1' } });
    expect(c.createOpen()).toBe(false);
    expect(orders.get).not.toHaveBeenCalled();
  });

  it('create() sends nulls for blank optional fields and no file handle', async () => {
    const { c, http } = await setup();
    c.openCreate();
    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('5');
    const ev = { preventDefault: jest.fn() } as unknown as Event;
    c.create(ev);
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST');
    expect(req.request.body).toMatchObject({
      number: 'R-1',
      supplier: 'Sup',
      issueDate: null,
      dueDate: null,
      netAmount: null,
      taxAmount: null,
      grossAmount: '5',
      note: null,
      fileToken: null,
      fileName: null,
      fileMime: null,
    });
    req.flush(inv());
    lastInvoicesReq(http).flush(page([inv()]));
  });

  /** The importFileMime value stays empty, which covers the fileMime null branch. */
  it('create() with a file handle but no mime sends fileMime null', async () => {
    const { c, http } = await setup();
    c.openCreate();
    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('5');
    c.importToken.set('tok');
    c.importFileName.set('f.pdf');
    const ev = { preventDefault: jest.fn() } as unknown as Event;
    c.create(ev);
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST');
    expect(req.request.body.fileName).toBe('f.pdf');
    expect(req.request.body.fileMime).toBe(null);
    req.flush(inv());
    lastInvoicesReq(http).flush(page([inv()]));
  });

  it('create() is a no-op when gross is not positive', async () => {
    const { c, http } = await setup();
    c.openCreate();
    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('0');
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'POST');
  });

  it('create() is a no-op while already saving', async () => {
    const { c, http } = await setup();
    c.openCreate();
    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('5');
    c.saving.set(true);
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'POST');
  });

  it('create() error toasts the problem detail and keeps the dialog open', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'error');
    c.openCreate();
    c.newNumber.set('R-1');
    c.newSupplier.set('Sup');
    c.newGross.set('5');
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST')
      .flush({ detail: 'nope' }, { status: 400, statusText: 'Bad' });
    expect(spy).toHaveBeenCalledWith('nope');
    expect(c.saving()).toBe(false);
    expect(c.createOpen()).toBe(true);
  });

  /** A stored invoice without number and supplier saves without them. */
  it('openEdit loads the invoice into the edit signals (with nulls → empty)', async () => {
    const { c } = await setup();
    const target = inv({
      id: 'e1',
      number: null,
      supplier: null,
      issueDate: null,
      dueDate: null,
      netAmount: null,
      taxAmount: null,
      note: null,
      status: 'paid',
      grossAmount: '99',
    });
    c.openEdit(target);
    expect(c.editing()).toBe(target);
    expect(c.editNumber()).toBe('');
    expect(c.editSupplier()).toBe('');
    expect(c.editGross()).toBe('99');
    expect(c.editStatus()).toBe('paid');
    expect(c.editNumberRequired()).toBe(false);
    expect(c.editSupplierRequired()).toBe(false);
    expect(c.canSubmitEdit()).toBe(true);
  });

  it('canSubmitEdit keeps a stored number and supplier from becoming empty', async () => {
    const { c } = await setup();
    c.openEdit(inv({ id: 'e1' }));
    expect(c.editNumberRequired()).toBe(true);
    expect(c.editSupplierRequired()).toBe(true);
    c.editNumber.set('  ');
    expect(c.canSubmitEdit()).toBe(false);
    c.editNumber.set('R-9');
    c.editSupplier.set('');
    expect(c.canSubmitEdit()).toBe(false);
  });

  /** The status moves the invoice to another segment, so the list loads again. */
  it('saveEdit marks an invoice without number and supplier as paid', async () => {
    const { c, http } = await setup({
      initial: [inv({ id: 'e1', number: null, supplier: null, status: 'open', grossAmount: '40' })],
    });
    c.openEdit(c.items()[0]);
    c.editStatus.set('paid');
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices/e1') && r.method === 'PATCH');
    expect(req.request.body).toMatchObject({ number: null, supplier: null, status: 'paid' });
    req.flush(inv({ id: 'e1', number: null, supplier: null, status: 'paid' }));
    expect(c.editing()).toBe(null);
    expect(c.items()[0].status).toBe('paid');
    lastInvoicesReq(http).flush(page([]));
  });

  it('canSubmitEdit is false for a non-positive gross', async () => {
    const { c } = await setup();
    c.openEdit(inv({ grossAmount: '0' }));
    expect(c.canSubmitEdit()).toBe(false);
  });

  it('saveEdit patches the invoice and replaces it in the list', async () => {
    const { c, http, toast } = await setup({ initial: [inv({ id: 'e1', supplier: 'old' })] });
    const spy = jest.spyOn(kindSpies(toast), 'success');
    c.openEdit(c.items()[0]);
    c.editSupplier.set('  New Sup  ');
    c.editNote.set('   ');
    const ev = { preventDefault: jest.fn() } as unknown as Event;
    c.saveEdit(ev);
    expect(ev.preventDefault).toHaveBeenCalled();
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices/e1') && r.method === 'PATCH');
    expect(req.request.body.supplier).toBe('New Sup');
    expect(req.request.body.note).toBe(null);
    req.flush(inv({ id: 'e1', supplier: 'New Sup' }));
    expect(c.editing()).toBe(null);
    expect(c.items()[0].supplier).toBe('New Sup');
    expect(spy).toHaveBeenCalled();
  });

  it('saveEdit keeps the line breaks of a note', async () => {
    const { c, http } = await setup({ initial: [inv({ id: 'e1', note: 'Teil 1\nTeil 2' })] });
    c.openEdit(c.items()[0]);
    expect(c.editNote()).toBe('Teil 1\nTeil 2');
    c.editNote.set('Teil 1\nTeil 2\nTeil 3\n');
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices/e1') && r.method === 'PATCH');
    expect(req.request.body.note).toBe('Teil 1\nTeil 2\nTeil 3');
    req.flush(inv({ id: 'e1', note: 'Teil 1\nTeil 2\nTeil 3' }));
  });

  it('saveEdit leaves untouched list entries alone', async () => {
    const { c, http } = await setup({
      initial: [inv({ id: 'e1' }), inv({ id: 'e2', supplier: 'keep' })],
    });
    c.openEdit(c.items()[0]);
    c.editGross.set('50');
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/e1') && r.method === 'PATCH')
      .flush(inv({ id: 'e1', supplier: 'changed' }));
    expect(c.items().find((x: Invoice) => x.id === 'e2').supplier).toBe('keep');
  });

  it('saveEdit sends nulls for every blank optional field', async () => {
    const { c, http } = await setup({
      initial: [
        inv({
          id: 'e1',
          number: null,
          supplier: null,
          issueDate: null,
          dueDate: null,
          netAmount: null,
          taxAmount: null,
          note: null,
          grossAmount: '40',
        }),
      ],
    });
    c.openEdit(c.items()[0]);
    c.editNumber.set(' R-1 ');
    c.editSupplier.set('Sup');
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    const req = http.expectOne((r) => r.url.endsWith('/api/invoices/e1') && r.method === 'PATCH');
    expect(req.request.body).toMatchObject({
      number: 'R-1',
      supplier: 'Sup',
      issueDate: null,
      dueDate: null,
      netAmount: null,
      taxAmount: null,
      grossAmount: '40',
      note: null,
    });
    req.flush(inv({ id: 'e1' }));
  });

  it('saveEdit is a no-op without an editing target', async () => {
    const { c, http } = await setup();
    c.editing.set(null);
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.method === 'PATCH');
  });

  it('saveEdit is a no-op without a supplier', async () => {
    const { c, http } = await setup();
    c.openEdit(inv({ id: 'e1' }));
    c.editSupplier.set('  ');
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.method === 'PATCH');
  });

  it('saveEdit is a no-op when gross is invalid', async () => {
    const { c, http } = await setup();
    c.openEdit(inv({ id: 'e1' }));
    c.editGross.set('0');
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.method === 'PATCH');
  });

  it('saveEdit is a no-op while saving', async () => {
    const { c, http } = await setup();
    c.openEdit(inv({ id: 'e1' }));
    c.saving.set(true);
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    http.expectNone((r) => r.method === 'PATCH');
  });

  it('saveEdit error toasts the problem detail and keeps editing open', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'error');
    c.openEdit(inv({ id: 'e1' }));
    c.saveEdit({ preventDefault: jest.fn() } as unknown as Event);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/e1') && r.method === 'PATCH')
      .flush(null, { status: 500, statusText: 'err' });
    expect(spy).toHaveBeenCalledWith('Aktion fehlgeschlagen.');
    expect(c.editing()).not.toBe(null);
    expect(c.saving()).toBe(false);
  });

  it('askDelete sets the confirm target', async () => {
    const { c } = await setup();
    const target = inv({ id: 'd1' });
    c.askDelete(target);
    expect(c.confirmDelete()).toBe(target);
  });

  it('doDelete removes the row, decrements the total and toasts', async () => {
    const { c, http, toast } = await setup({
      initial: [inv({ id: 'd1' }), inv({ id: 'd2' })],
      total: 2,
    });
    const spy = jest.spyOn(kindSpies(toast), 'success');
    c.askDelete(c.items()[0]);
    c.doDelete();
    expect(c.saving()).toBe(true);
    http.expectOne((r) => r.url.endsWith('/api/invoices/d1') && r.method === 'DELETE').flush(null);
    expect(c.confirmDelete()).toBe(null);
    expect(c.items().map((x: Invoice) => x.id)).toEqual(['d2']);
    expect(c.total()).toBe(1);
    expect(spy).toHaveBeenCalled();
    lastInvoicesReq(http).flush(page([inv({ id: 'd2' })], 1));
  });

  it('doDelete clamps the total at zero', async () => {
    const { c, http } = await setup({ initial: [inv({ id: 'd1' })], total: 0 });
    c.askDelete(c.items()[0]);
    c.doDelete();
    http.expectOne((r) => r.url.endsWith('/api/invoices/d1') && r.method === 'DELETE').flush(null);
    expect(c.total()).toBe(0);
    lastInvoicesReq(http).flush(page([]));
  });

  it('doDelete is a no-op without a confirm target', async () => {
    const { c, http } = await setup();
    c.confirmDelete.set(null);
    c.doDelete();
    http.expectNone((r) => r.method === 'DELETE');
  });

  it('doDelete is a no-op while saving', async () => {
    const { c, http } = await setup();
    c.askDelete(inv({ id: 'd1' }));
    c.saving.set(true);
    c.doDelete();
    http.expectNone((r) => r.method === 'DELETE');
  });

  it('doDelete error toasts the generic failure', async () => {
    const { c, http, toast } = await setup();
    const spy = jest.spyOn(kindSpies(toast), 'error');
    c.askDelete(inv({ id: 'd1' }));
    c.doDelete();
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/d1') && r.method === 'DELETE')
      .flush(null, { status: 500, statusText: 'err' });
    expect(spy).toHaveBeenCalledWith('Aktion fehlgeschlagen.');
    expect(c.saving()).toBe(false);
  });

  it('openFile opens the receipt in the file viewer (spec github.com/STUPA-MAKERS/ui-kit:001080)', async () => {
    const { c } = await setup();
    const open = jest.spyOn(TestBed.inject(FileOpenService), 'open').mockImplementation(() => undefined);
    c.openFile(inv({ id: 'f1', fileName: 'rechnung.pdf' }));
    expect(open).toHaveBeenCalledWith({ name: 'rechnung.pdf', url: '/api/invoices/f1/file', kind: 'pdf' });
    c.openFile(inv({ id: 'f2', fileName: null }));
    expect(open).toHaveBeenLastCalledWith({ name: 'Beleg.pdf', url: '/api/invoices/f2/file', kind: 'pdf' });
  });

  it('statusOptions builds localized select options', async () => {
    const { c } = await setup();
    const opts = c.statusOptions();
    expect(opts).toEqual([
      { value: 'open', label: 'Offen' },
      { value: 'paid', label: 'Bezahlt' },
    ]);
  });
});

/** The test captures the observer to drive its callback by hand. */
describe('InvoicesComponent infinite-scroll effect', () => {
  class FakeAuth2 {
    can(): boolean {
      return true;
    }
    canAny(): boolean {
      return true;
    }
  }

  let lastCb: ((entries: { isIntersecting: boolean }[]) => void) | null = null;
  let disconnected = false;

  beforeEach(() => {
    lastCb = null;
    disconnected = false;
    // @ts-expect-error test shim
    global.IntersectionObserver = class {
      constructor(cb: (e: { isIntersecting: boolean }[]) => void) {
        lastCb = cb;
      }
      observe(): void {}
      disconnect(): void {
        disconnected = true;
      }
    };
  });

  afterEach(() => {
    // @ts-expect-error remove shim
    delete global.IntersectionObserver;
    TestBed.inject(HttpTestingController).verify();
  });

  /**
   * The initial load returns 1 of 2, so more rows remain. Entries that do not intersect load
   * nothing; an intersecting entry makes loadMore fetch the next page.
   */
  it('observes the sentinel and calls loadMore when it intersects', async () => {
    const view = await render(InvoicesComponent, {
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: false },
        NO_LINKED_TODOS,
        { provide: AuthService, useValue: new FakeAuth2() },
      ],
    });
    const http = TestBed.inject(HttpTestingController);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'GET')
      .flush(page([inv({ id: 'a' })], 2));
    view.fixture.detectChanges();

    expect(lastCb).not.toBeNull();
    lastCb?.([{ isIntersecting: false }]);
    http.expectNone((r) => r.url.endsWith('/api/invoices') && r.method === 'GET');

    lastCb?.([{ isIntersecting: true }]);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'GET')
      .flush(page([inv({ id: 'b' })], 2, 1));

    view.fixture.destroy();
    expect(disconnected).toBe(true);
  });
});

describe('InvoicesComponent filter declaration', () => {
  /** The component, with the filter machinery this suite walks. */
  interface FilterHost {
    filterSignals: readonly {
      signal: { (): string; set(v: string): void };
      key: string;
    }[];
    filterParams(): Record<string, unknown>;
    resetFilters(): void;
    activeFilterCount(): number;
    segment(): string;
  }

  /**
   * A filter that is in one of the count, reset and request lists and missing in another is
   * invisible: the control moves, and the list does not change.
   */
  it('resets every filter it declares and keeps the segment', async () => {
    const { c, http } = await setup({ queryParams: { seg: 'paid' } });
    const host = c as unknown as FilterHost;
    for (const f of host.filterSignals) f.signal.set('x');

    host.resetFilters();
    http.expectOne((r) => r.url.endsWith('/api/invoices')).flush(page([], 0));

    for (const f of host.filterSignals) expect(f.signal()).toBe('');
    expect(host.segment()).toBe('paid');
  });

  it('sends every declared filter that has a value', async () => {
    const { c } = await setup();
    const host = c as unknown as FilterHost;
    for (const f of host.filterSignals) f.signal.set('7');

    const params = host.filterParams();
    expect(Object.keys(params).sort()).toEqual(host.filterSignals.map((f) => f.key).sort());
  });

  it('counts every declared filter', async () => {
    const { c } = await setup();
    const host = c as unknown as FilterHost;
    for (const f of host.filterSignals) f.signal.set('7');
    expect(host.activeFilterCount()).toBe(host.filterSignals.length);
  });
});

/** Let `matchMedia` match the queries that contain one of the given parts. */
function setViewport(...parts: string[]): void {
  window.matchMedia = ((query: string) => ({
    matches: parts.some((p) => query.includes(p)),
    media: query,
    onchange: null,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}
const realMatchMedia = window.matchMedia;

const BOOKING: InvoiceBooking = {
  id: 'b-1',
  budgetId: 'cc-1',
  pathKey: 'VS-220',
  budgetName: 'Maschinenbau',
  fiscalYearId: 'fy',
  kind: 'expense',
  amount: '50.00',
  description: 'Anzahlung',
  paymentDate: '2026-01-05',
  parentExpenseId: null,
  createdAt: '2026-01-05T00:00:00Z',
};

describe('InvoicesComponent (list/detail)', () => {
  afterEach(() => {
    window.matchMedia = realMatchMedia;
    TestBed.inject(HttpTestingController).verify();
  });

  /** A row without supplier is named by its number. */
  it('lists the invoices by month with status, number and due date', async () => {
    setViewport('min-width: 1200px');
    const { container } = await setup({
      initial: [inv(), inv({ id: 'i-2', status: 'paid', supplier: null, number: 'R-2', issueDate: '2025-12-20' })],
    });
    const months = [...container.querySelectorAll('app-list-group h2')].map((h) => h.textContent?.trim());
    expect(months).toEqual(['Januar 2026', 'Dezember 2025']);
    expect(screen.getByRole('link', { name: /ACME GmbH/ }).getAttribute('href')).toContain('id=i-1');
    expect(screen.getByRole('link', { name: /^R-2/ })).toBeInTheDocument();
    expect(screen.getByText('fällig 31.01.')).toBeInTheDocument();
    expect(screen.getByText('Keine Rechnung geöffnet')).toBeInTheDocument();
  });

  it('puts the invoices without an invoice date under "Ohne Rechnungsdatum", not their entry month (spec 003021)', async () => {
    setViewport('min-width: 1200px');
    const { container } = await setup({
      initial: [
        inv({ issueDate: '2026-03-16' }),
        inv({ id: 'i-2', issueDate: '2026-02-09' }),
        inv({ id: 'i-3', issueDate: null, createdAt: '2026-11-25T10:00:00Z' }),
      ],
    });
    const months = [...container.querySelectorAll('app-list-group h2')].map((h) => h.textContent?.trim());
    expect(months).toEqual(['März 2026', 'Februar 2026', 'Ohne Rechnungsdatum']);
  });

  it('names a row without supplier and number, and shows the empty sheet of an empty list', async () => {
    setViewport('min-width: 1200px');
    const { c, container, fixture, http } = await setup({ initial: [] });
    expect(container.querySelector('app-detail-none .dn__ghost')).not.toBeNull();
    expect(c.titleOf(inv({ supplier: null, number: null }))).toBe('Rechnung ohne Lieferant');
    c.q.set('x');
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Filter zurücksetzen' }));
    expect(c.q()).toBe('');
    lastInvoicesReq(http).flush(page([]));
  });

  /**
   * The tree loads once, for the swatches of the bookings. A second click while it runs sends
   * nothing. A paid invoice is not marked again.
   */
  it('shows the open invoice and its actions; marks it paid and creates a booking', async () => {
    setViewport('min-width: 1200px');
    const { c, http, fixture, toast } = await setup({ initial: [inv({ linkedBookings: [BOOKING] })] });
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    c.selectedId.set('i-1');
    fixture.detectChanges();
    http.expectOne((r) => r.url.endsWith('/api/budgets')).flush([]);
    fixture.detectChanges();
    expect(screen.getByRole('heading', { name: 'ACME GmbH' })).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole('button', { name: 'Buchung anlegen' })[0]);
    expect(navigate).toHaveBeenCalledWith(['/expenses'], { queryParams: { new: 'booking', invoice: 'i-1' } });

    const success = jest.spyOn(kindSpies(toast), 'success');
    await userEvent.click(screen.getByRole('button', { name: 'Als bezahlt markieren' }));
    expect(c.markingPaid()).toBe('i-1');
    c.markPaid(c.items()[0]);
    const patch = http.expectOne((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'PATCH');
    expect(patch.request.body).toEqual({ status: 'paid' });
    patch.flush(inv({ status: 'paid', linkedBookings: [BOOKING] }));
    expect(success).toHaveBeenCalledWith('Rechnung als bezahlt markiert.');
    lastInvoicesReq(http).flush(page([inv({ status: 'paid', linkedBookings: [BOOKING] })]));
    expect(c.items()[0].status).toBe('paid');
    c.markPaid(c.items()[0]);
    navigate.mockRestore();
  });

  it('reports a failed "mark paid"', async () => {
    const { c, http, toast } = await setup();
    const error = jest.spyOn(kindSpies(toast), 'error');
    c.markPaid(c.items()[0]);
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/i-1'))
      .flush({ detail: 'Nein' }, { status: 409, statusText: 'x' });
    expect(error).toHaveBeenCalledWith('Nein');
    expect(c.markingPaid()).toBeNull();
  });

  it('keeps a loaded invoice of a deep link up to date after "mark paid"', async () => {
    const { c, http, fixture } = await setup({ initial: [], queryParams: { id: 'i-7' } });
    fixture.detectChanges();
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-7')).flush(inv({ id: 'i-7' }));
    c.markPaid(c.selectedInvoice());
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-7')).flush(inv({ id: 'i-7', status: 'paid' }));
    lastInvoicesReq(http).flush(page([]));
    expect(c.selectedInvoice().status).toBe('paid');
  });

  /**
   * The reload of the segment no longer holds the paid invoice. The kept copy is current, so there
   * is no request by id.
   */
  it('keeps the open invoice in the detail when "mark paid" drops it from "Eingang"', async () => {
    const { c, http, fixture } = await setup({ queryParams: { id: 'i-1', seg: 'inbox' } });
    expect(c.segment()).toBe('inbox');
    expect(c.detailView()).toBe('invoice');
    c.markPaid(c.selectedInvoice());
    http
      .expectOne((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'PATCH')
      .flush(inv({ status: 'paid' }));
    lastInvoicesReq(http).flush(page([inv({ id: 'i-9' })]));
    fixture.detectChanges();
    expect(c.items().map((i: Invoice) => i.id)).toEqual(['i-9']);
    expect(c.detailView()).toBe('invoice');
    expect(c.selectedInvoice().status).toBe('paid');
    http.expectNone((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'GET');
  });

  it('loads the open invoice by its id when a filter change drops it from the list', async () => {
    const { c, http, fixture } = await setup({ queryParams: { id: 'i-1' } });
    c.setSegment('paid');
    lastInvoicesReq(http).flush(page([inv({ id: 'i-9', status: 'paid' })]));
    fixture.detectChanges();
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'GET').flush(inv());
    expect(c.detailView()).toBe('invoice');
    expect(c.selectedInvoice().id).toBe('i-1');
  });

  /** A form opened on the open row stays while the URL keeps that row. */
  it('closes an open form when the URL opens another row', async () => {
    const { c } = await setup({ initial: [inv(), inv({ id: 'i-2' })] });
    c.openEdit(c.items()[0]);
    expect(c.detailView()).toBe('form');
    c.adoptUrl(convertToParamMap({ id: 'i-2' }));
    expect(c.formMode()).toBeNull();
    expect(c.detailView()).toBe('invoice');
    expect(c.selectedInvoice().id).toBe('i-2');
    c.openEdit(c.items()[1]);
    c.adoptUrl(convertToParamMap({ id: 'i-2' }));
    expect(c.formMode()).toBe('edit');
  });

  /** The row takes the actions of the detail without "Bearbeiten" (spec 003432). */
  it('builds the row menu from the rights and runs every item', async () => {
    const { c, http } = await setup();
    const row = c.items()[0];
    expect(c.rowMenu(row).flatMap((s: { items: { id: string }[] }) => s.items.map((i) => i.id))).toEqual([
      'paid',
      'book',
      'file',
      'delete',
    ]);
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    c.onRowMenu({ id: 'book', label: '' }, row);
    expect(navigate).toHaveBeenCalledWith(['/expenses'], { queryParams: { new: 'booking', invoice: 'i-1' } });
    c.onRowMenu({ id: 'edit', label: '' }, row);
    expect(c.editing()).toBeNull();
    c.onRowMenu({ id: 'delete', label: '' }, row);
    expect(c.confirmDelete()).toBe(row);
    const open = jest.spyOn(TestBed.inject(FileOpenService), 'open').mockImplementation(() => undefined);
    c.onRowMenu({ id: 'file', label: '' }, row);
    expect(open).toHaveBeenCalledWith(expect.objectContaining({ url: expect.stringMatching(/\/invoices\/i-1\/file$/) }));
    c.onRowMenu({ id: 'paid', label: '' }, row);
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'PATCH').flush(inv({ status: 'paid' }));
    lastInvoicesReq(http).flush(page([inv({ status: 'paid' })]));
    c.onRowMenu({ id: 'other', label: '' }, row);
    expect(c.rowMenuLabel(row)).toBe('Aktionen für Rechnung R-001');
    expect(c.rowMenuLabel(inv({ number: null, supplier: null }))).toBe('Aktionen für Rechnung ');
    open.mockRestore();
    navigate.mockRestore();
  });

  /** (spec 003582): `org.finance.invoice.manage` keeps the invoices and books nothing. */
  it('gives a person with org.finance.invoice.manage the invoice actions without "Buchung anlegen"', async () => {
    const { c } = await setup({ only: ['org.finance.invoice.manage'] });
    expect(c.canManage()).toBe(true);
    expect(c.canBook()).toBe(false);
    expect(c.rowMenu(inv()).flatMap((s: { items: { id: string }[] }) => s.items.map((i) => i.id))).toEqual([
      'paid',
      'file',
      'delete',
    ]);
    expect(
      c.rowMenu(inv({ status: 'paid' })).flatMap((s: { items: { id: string }[] }) => s.items.map((i) => i.id)),
    ).toEqual(['file', 'delete']);
  });

  it('offers a reader only the receipt in the row menu', async () => {
    const { c } = await setup({ canManage: false });
    expect(c.rowMenu(inv({ hasFile: false }))).toEqual([]);
    expect(c.rowMenu(inv()).flatMap((s: { items: { id: string }[] }) => s.items.map((i) => i.id))).toEqual(['file']);
  });

  it('opens and closes a row and a form through the URL', async () => {
    const { c } = await setup();
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    c.openInvoice('i-3');
    expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { id: 'i-3' } }));
    c.closeDetail();
    expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { id: null } }));
    navigate.mockClear();
    c.openCreate();
    expect(c.formMode()).toBe('create');
    expect(c.detailView()).toBe('form');
    expect(c.formTitle()).toBe('Rechnung anlegen');
    c.closeDetail();
    expect(c.formMode()).toBeNull();
    expect(navigate).not.toHaveBeenCalled();
    c.openEdit(c.items()[0]);
    expect(c.formTitle()).toBe('Rechnung bearbeiten');
    navigate.mockRestore();
  });

  it('opens a new invoice after the create', async () => {
    const { c, http } = await setup();
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    c.openCreate();
    c.newNumber.set('R-9');
    c.newSupplier.set('X');
    c.newGross.set('10');
    c.create({ preventDefault: jest.fn() } as unknown as Event);
    http.expectOne((r) => r.url.endsWith('/api/invoices') && r.method === 'POST').flush(inv({ id: 'new' }));
    lastInvoicesReq(http).flush(page([inv({ id: 'new' })]));
    expect(navigate).toHaveBeenCalledWith([], expect.objectContaining({ queryParams: { id: 'new' } }));
    navigate.mockRestore();
  });

  it('closes the detail of a deleted invoice', async () => {
    const { c, http } = await setup();
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    c.selectedId.set('i-1');
    c.openEdit(c.items()[0]);
    c.askDelete(c.items()[0]);
    c.doDelete();
    http.expectOne((r) => r.method === 'DELETE').flush(null);
    lastInvoicesReq(http).flush(page([]));
    expect(c.editing()).toBeNull();
    expect(navigate).toHaveBeenCalledWith([], expect.objectContaining({ queryParams: { id: null } }));
    navigate.mockRestore();
  });

  /** Before the search there is nothing to open. */
  it('searches the number of a duplicate in every segment ("Vorhandene öffnen")', async () => {
    const { c, http } = await setup({ queryParams: { seg: 'paid' } });
    c.openDuplicate();
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    c.onFilePicked({ target: { files: [file], value: 'x' } } as unknown as Event);
    http.expectOne((r) => r.url.endsWith('/api/invoices/parse')).flush({ ...PARSE, duplicate: true, number: 'DUP' });
    expect(c.importFileSize()).toBe(1);
    expect(c.formTitle()).toBe('Importierte Rechnung prüfen');
    c.openDuplicate();
    expect(c.createOpen()).toBe(false);
    expect(c.q()).toBe('DUP');
    expect(c.segment()).toBe('all');
    const req = lastInvoicesReq(http);
    expect(req.request.params.get('q')).toBe('DUP');
    req.flush(page([]));
  });

  /**
   * The phone has the floating "Rechnung anlegen" and the form in a bottom sheet; the button hides
   * while the form is open.
   */
  it('opens the file picker from the header menu of a phone', async () => {
    setViewport('max-width: 767.98px');
    const { c, container } = await setup();
    const input = container.querySelector('input[type=file]') as HTMLInputElement;
    const click = jest.spyOn(input, 'click').mockImplementation(() => undefined);
    c.onHeaderMenu({ id: 'import', label: '' });
    expect(click).toHaveBeenCalled();
    c.onHeaderMenu({ id: 'other', label: '' });
    expect(click).toHaveBeenCalledTimes(1);
    const reload = jest.spyOn(c, 'reload').mockImplementation(() => undefined);
    c.onHeaderMenu({ id: 'refresh', label: 'Aktualisieren' });
    expect(reload).toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Rechnung anlegen' }));
    expect(screen.getByRole('dialog', { name: 'Rechnung anlegen' }).classList.contains('ss--bottom')).toBe(true);
    expect(c.detailView()).toBe('none');
    expect(screen.queryByRole('button', { name: 'Rechnung anlegen' })).toBeNull();
  });

  it('shows the whole page as the drop target while a PDF is dragged over it', async () => {
    const { fixture, container } = await setup();
    fireEvent.dragEnter(container.querySelector('.inv') as HTMLElement, { dataTransfer: { types: ['Files'] } });
    fixture.detectChanges();
    expect(container.querySelector('app-drop-overlay')?.textContent).toContain('PDF hier ablegen, um zu importieren');
  });

  it('formats days and loads the tree only once', async () => {
    const { c, http, fixture } = await setup({ initial: [inv({ linkedBookings: [BOOKING] }), inv({ id: 'i-2', linkedBookings: [BOOKING] })] });
    expect(c.day('2026-09-28')).toBe('28.09.');
    c.selectedId.set('i-1');
    fixture.detectChanges();
    http.expectOne((r) => r.url.endsWith('/api/budgets')).error(new ProgressEvent('x'));
    c.selectedId.set('i-2');
    fixture.detectChanges();
    http.expectNone((r) => r.url.endsWith('/api/budgets'));
    expect(c.tree()).toEqual([]);
  });

  it('marks the page as a pane page side by side', async () => {
    setViewport('min-width: 1200px');
    const { fixture } = await setup();
    expect(fixture.nativeElement.classList.contains('pane-page')).toBe(true);
    fixture.destroy();
  });
});

describe('InvoicesComponent (row swipe)', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  const PATCH = (r: { url: string; method: string }) => r.url.endsWith('/api/invoices/i-1') && r.method === 'PATCH';
  /** The close callback of the last toast with an action. */
  const lastClosed = (spy: jest.SpyInstance) =>
    (spy.mock.calls.at(-1)![0] as { closed: (how: 'action' | 'timeout' | 'dismiss') => void }).closed;

  it('takes "paid" from the row menu, never "delete"; a paid invoice and a reader get less', async () => {
    const { c, container } = await setup({ queryParams: { seg: 'inbox' } });
    const menu = c.rowMenu(inv());
    expect(c.swipeRight(menu)).toEqual({ id: 'paid', label: 'Als bezahlt markieren', icon: 'check', leaves: true });
    expect(container.querySelector('.li-sw__plate--left')?.textContent).toContain('Auswählen');
    expect(container.querySelector('.li-sw__plate--right')?.textContent).toContain('Als bezahlt markieren');
    expect(c.swipeRight(c.rowMenu(inv({ status: 'paid' })))).toBeNull();
    c.segment.set('all');
    expect(c.swipeRight(menu)?.leaves).toBe(false);
  });

  it('gives a reader without "org.finance.booking.manage" no swipe', async () => {
    const { c } = await setup({ canManage: false });
    const none = c.rowMenu(inv());
    expect(c.swipeRight(none)).toBeNull();
    expect(c.swipeLeft()).toBeNull();
  });

  it('marks paid at once, and the undo sets the invoice open again', async () => {
    const { c, http, toast } = await setup({ queryParams: { seg: 'inbox' } });
    const action = jest.spyOn(toast, 'show');
    c.onRowSwiped({ id: 'paid', label: 'x', icon: 'check', leaves: true }, c.items()[0]);
    expect(c.groups()).toEqual([]);
    const paid = http.expectOne(PATCH);
    expect(paid.request.body).toEqual({ status: 'paid' });
    paid.flush(inv({ status: 'paid' }));
    lastInvoicesReq(http).flush(page([]));
    expect(action).toHaveBeenCalledWith(
      expect.objectContaining({
        text: 'Rechnung als bezahlt markiert.',
        action: expect.objectContaining({ label: 'Rückgängig' }),
      }),
    );
    lastClosed(action)('action');
    const open = http.expectOne(PATCH);
    expect(open.request.body).toEqual({ status: 'open' });
    open.flush(inv());
    lastInvoicesReq(http).flush(page([inv()]));
    expect(c.swipedAway().size).toBe(0);
    expect(c.items()[0].status).toBe('open');
  });

  it('keeps the paid state when the toast goes, and reports a failed swipe or undo', async () => {
    const { c, http, toast } = await setup();
    const action = jest.spyOn(toast, 'show');
    const error = jest.spyOn(kindSpies(toast), 'error');
    c.onRowSwiped({ id: 'paid', label: 'x', icon: 'check' }, c.items()[0]);
    http.expectOne(PATCH).flush({ detail: 'Nein' }, { status: 409, statusText: 'x' });
    expect(error).toHaveBeenCalledWith('Nein');
    c.onRowSwiped({ id: 'paid', label: 'x', icon: 'check' }, c.items()[0]);
    http.expectOne(PATCH).flush(inv({ status: 'paid' }));
    lastInvoicesReq(http).flush(page([inv({ status: 'paid' })]));
    lastClosed(action)('timeout');
    c.onRowSwiped({ id: 'paid', label: 'x', icon: 'check' }, c.items()[0]);
    http.expectOne(PATCH).flush(inv({ status: 'paid' }));
    lastInvoicesReq(http).flush(page([inv({ status: 'paid' })]));
    lastClosed(action)('action');
    http.expectOne(PATCH).flush({}, { status: 500, statusText: 'x' });
    lastInvoicesReq(http).flush(page([inv({ status: 'paid' })]));
    expect(error).toHaveBeenCalledTimes(2);
    expect(c.swipedAway().size).toBe(0);
  });
});

/** Spec 001811: the invoices select like every other list. */
describe('InvoicesComponent (multi-select)', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  const two = () => [inv(), inv({ id: 'i-2', number: 'R-002', supplier: 'Druckerei', status: 'paid' })];

  it('starts from the button of the head, shows check boxes and toggles a row by its click', async () => {
    const { c, fixture, container } = await setup({ initial: two() });
    await userEvent.click(screen.getByRole('button', { name: 'Mehrere auswählen' }));
    fixture.detectChanges();
    expect(c.selecting()).toBe(true);
    expect(container.querySelectorAll('app-list-item input[type=checkbox]').length).toBe(2);
    expect(screen.queryByRole('button', { name: 'Rechnung anlegen' })).toBeNull();
    await userEvent.click(screen.getByRole('checkbox', { name: '„Druckerei“ auswählen' }));
    expect(c.isSelected('i-2')).toBe(true);
    c.onRowActivate(c.items()[0]);
    expect(c.selectedCount()).toBe(2);
    c.onRowActivate(c.items()[0]);
    expect(c.isSelected('i-1')).toBe(false);
    fixture.detectChanges();
    const bar = screen.getByTestId('inv-selection');
    expect(within(bar).getByRole('button', { name: 'Als bezahlt markieren' })).toBeDisabled();
    expect(within(bar).getByRole('button', { name: 'Löschen' })).toBeEnabled();
    c.toggleSelectAll(true);
    expect(c.allSelected()).toBe(true);
    expect(c.bulkDeleteReason()).toContain('Alle auswählen');
    c.toggleSelectAll(false);
    expect(c.selectedCount()).toBe(0);
    c.stopSelecting();
    expect(c.selecting()).toBe(false);
    c.toggleSelecting();
    expect(c.selecting()).toBe(true);
    c.onRowActivate(c.items()[0]);
    c.toggleSelecting();
    expect(c.selecting()).toBe(false);
    expect(c.selectedCount()).toBe(0);
  });

  it('starts with a row on a long press or a swipe, and toggles it inside the selection', async () => {
    const { c } = await setup({ initial: two() });
    c.onRowSwiped({ id: 'select', label: 'Auswählen', icon: 'check' }, c.items()[0]);
    expect(c.selecting()).toBe(true);
    expect(c.isSelected('i-1')).toBe(true);
    c.selectWith(c.items()[0]);
    expect(c.isSelected('i-1')).toBe(false);
    c.onRowActivate(c.items()[1]);
    expect(c.isSelected('i-2')).toBe(true);
    c.stopSelecting();
    c.onRowActivate(c.items()[1]);
    expect(c.selectedCount()).toBe(0);
  });

  it('offers the selection in the menu of a phone and lets no reader select', async () => {
    const { c } = await setup();
    expect(c.phoneMenu().flatMap((s: { items: { id: string }[] }) => s.items.map((i) => i.id))).toEqual([
      'import',
      'select',
      'refresh',
    ]);
    expect(c.moreMenu()[0].items.map((i: { id: string }) => i.id)).toEqual(['import']);
    c.onHeaderMenu({ id: 'select', label: '' });
    expect(c.selecting()).toBe(true);
    TestBed.resetTestingModule();
    const reader = await setup({ canManage: false });
    reader.c.startSelecting();
    reader.c.selectWith(reader.c.items()[0]);
    expect(reader.c.selecting()).toBe(false);
  });

  it('marks the selected open invoices paid, one after the other', async () => {
    const { c, http, toast } = await setup({ initial: [...two(), inv({ id: 'i-3' })] });
    const ok = jest.spyOn(kindSpies(toast), 'success');
    c.startSelecting();
    c.toggleSelect('i-1', true);
    c.toggleSelect('i-2', true);
    c.toggleSelect('i-3', true);
    c.runBulkPaid();
    c.runBulkPaid();
    const first = http.expectOne((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'PATCH');
    expect(first.request.body).toEqual({ status: 'paid' });
    first.flush(inv({ status: 'paid' }));
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-3') && r.method === 'PATCH').flush(inv({ id: 'i-3', status: 'paid' }));
    lastInvoicesReq(http).flush(page([]));
    expect(ok).toHaveBeenCalledWith('2 Rechnung(en) als bezahlt markiert.');
    expect(c.selecting()).toBe(false);
    c.runBulkPaid();
    http.expectNone((r) => r.method === 'PATCH');
  });

  it('deletes after the confirmation, within the cap, and stops at the first failure', async () => {
    const { c, http, toast } = await setup({ initial: [...two(), inv({ id: 'i-3' })] });
    const err = jest.spyOn(kindSpies(toast), 'error');
    c.askBulkDelete();
    expect(c.bulkConfirm()).toBe(false);
    c.startSelecting();
    c.toggleSelect('i-1', true);
    c.toggleSelect('i-2', true);
    c.askBulkDelete();
    expect(c.bulkConfirm()).toBe(true);
    c.runBulkDelete();
    http.expectOne((r) => r.url.endsWith('/api/invoices/i-1') && r.method === 'DELETE').flush(null, {
      status: 500,
      statusText: 'x',
    });
    lastInvoicesReq(http).flush(page(two()));
    expect(err).toHaveBeenCalledWith('Sammelaktion fehlgeschlagen.');
    expect(c.bulkConfirm()).toBe(false);
    c.runBulkDelete();
    http.expectNone((r) => r.method === 'DELETE');
  });

  it('turns the delete off past five rows and says why', async () => {
    const rows = Array.from({ length: 7 }, (_, n) => inv({ id: `i-${n}` }));
    const { c } = await setup({ initial: rows });
    c.startSelecting();
    rows.slice(0, 6).forEach((r) => c.toggleSelect(r.id, true));
    expect(c.selectionLabel()).toBe('6 ausgewählt · Löschen: max. 5');
    expect(c.bulkDeleteReason()).toContain('höchstens 5 Rechnungen');
    c.askBulkDelete();
    expect(c.bulkConfirm()).toBe(false);
    c.toggleSelect('i-0', false);
    expect(c.selectionLabel()).toBe('5 ausgewählt');
    expect(c.bulkDeleteReason()).toBeNull();
  });
});
