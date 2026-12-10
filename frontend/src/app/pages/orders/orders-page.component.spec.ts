import { provideTestStatuses } from '@core/api/statuses.service';
import { Router, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { Subject, of, throwError } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { type OrderPage, OrdersApiService, type PendingPage } from '@core/api/orders.service';
import { AuthService } from '@core/auth/auth.service';
import { type ListQuery, type ListRow, type LoadState, ToastService } from '@stupa-makers/ui-kit';
import { order } from '../../../testing/order-fixtures';
import { BudgetTreeApi } from '../budget/budget-tree.api';
import { ORDERS_PAGE_SIZE, OrdersPageComponent, orderQuery } from './orders-page.component';
import { OrdersRefresh } from './orders-refresh';

const PAGE: OrderPage = {
  items: [order(), order({ id: 'o-2', title: 'Kabel', status: 'delivered', actualAmount: '12.50', supplier: null, applicationTitle: null })],
  total: 3,
};

const PENDING: PendingPage = {
  items: [
    { id: 'a-1', title: 'Technik', gremiumId: 'g-1', gremiumName: 'StuPa', approvedAmount: '500.00' },
    { id: 'a-2', title: '', gremiumId: null, gremiumName: null, approvedAmount: null },
  ],
  total: 2,
};

const query = (filters: Record<string, unknown> = {}, search = ''): ListQuery =>
  ({ search, filters, sort: null }) as unknown as ListQuery;

interface Options {
  readonly permissions?: readonly string[];
  readonly userId?: string | null;
  readonly failOptions?: boolean;
  readonly gremien?: readonly { id: string; name: string }[];
}

async function setup(options: Options = {}) {
  localStorage.setItem('ap.locale', 'de');
  const permissions = options.permissions ?? ['order.manage', 'finance.export'];
  const fail = () => throwError(() => ({ status: 500 }));
  const api = {
    page: jest.fn(() => of(PAGE)),
    pending: jest.fn(() => of(PENDING)),
    exportXlsx: jest.fn(() => of(new Blob(['x']))),
    setStatus: jest.fn(() => of({})),
    remove: jest.fn(() => of(undefined)),
    setInvoice: jest.fn(() => of(order({ invoiceId: null }))),
  };
  const budget = {
    listBudgetYears: jest.fn(() =>
      options.failOptions ? fail() : of([{ fiscalYearId: 'fy-1', budgetName: 'Haushalt', display: '2026' }]),
    ),
    tree: jest.fn(() => (options.failOptions ? fail() : of([]))),
  };
  const client = {
    listMeetingFilterGremien: jest.fn(() =>
      options.failOptions ? fail() : of(options.gremien ?? [{ id: 'g-1', name: 'StuPa' }, { id: 'g-2', name: 'AStA' }]),
    ),
  };
  const view = await render(OrdersPageComponent, {
    providers: [
      provideTestStatuses(),
      provideRouter([]),
      { provide: OrdersApiService, useValue: api },
      { provide: BudgetTreeApi, useValue: budget },
      { provide: ApiClient, useValue: client },
      {
        provide: AuthService,
        useValue: {
          can: (p: string) => permissions.includes(p),
          canAny: (...ps: string[]) => ps.some((p) => permissions.includes(p)),
          userId: () => (options.userId === undefined ? 'me-1' : options.userId),
        },
      },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const refresh = view.fixture.debugElement.injector.get(OrdersRefresh);
  const rows = (): LoadState<readonly ListRow[]> => cmp.rows();
  return { ...view, cmp, api, budget, client, toast, refresh, rows };
}

describe('OrdersPageComponent', () => {
  afterEach(() => localStorage.clear());

  it('reads the filter of the API from the query of the screen', () => {
    expect(orderQuery(query({ fiscalYear: 'fy-1', budget: 'b-1', gremium: 'g-1', kind: 'outlay', buyer: 'me-1' }, ' Beamer '))).toEqual({
      fiscalYear: 'fy-1',
      budget: 'b-1',
      gremium: 'g-1',
      kind: 'outlay',
      buyer: 'me-1',
      q: 'Beamer',
    });
    expect(orderQuery(query({ fiscalYear: '', kind: null, buyer: 7 }))).toEqual({
      fiscalYear: undefined,
      budget: undefined,
      gremium: undefined,
      kind: undefined,
      buyer: undefined,
      q: undefined,
    });
  });

  /** (spec 002883), 002884: the list starts with "Offen" and shows no count. */
  it('lists the Bestellungen of the segment "Offen" with status, price and link', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query());
    expect(api.page).toHaveBeenLastCalledWith({ limit: ORDERS_PAGE_SIZE, offset: 0, segment: 'open' });
    const state = rows();
    expect(state).toMatchObject({ state: 'ready', more: true });
    const data = state.state === 'ready' ? state.data : [];
    expect(data[0]).toMatchObject({
      id: 'o-1',
      title: 'Beamer',
      meta: ['Technik für den Sitzungssaal', 'Technikhaus'],
      status: { label: 'Geplant', kind: 'neutral' },
      link: { commands: ['/orders', 'o-1'] },
    });
    expect(data[0].trailing).toMatch(/^100,00\s€$/);
    expect(data[1]).toMatchObject({ meta: [], status: { label: 'Geliefert', kind: 'accent' } });
    expect(screen.getByRole('heading', { name: 'Bestellungen' })).toBeInTheDocument();
    expect(cmp.filters()[0]).toMatchObject({ key: 'segment', value: 'open' });
    expect(cmp.filters()[0].options.map((o: { label: string }) => o.label)).toEqual(['Ohne Bestellung', 'Offen', 'Geliefert', 'Erledigt']);
  });

  /** (spec 002934): "Ohne Bestellung" lists the Anträge that wait for a purchase. */
  it('lists the Anträge without a Bestellung and gives the action "Bestellung anlegen" to a person with order.manage', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query({ segment: 'pending', gremium: 'g-1' }));
    expect(api.pending).toHaveBeenLastCalledWith({
      gremium: 'g-1',
      limit: ORDERS_PAGE_SIZE,
      offset: 0,
    });
    const state = rows();
    const data = state.state === 'ready' ? state.data : [];
    expect(state).toMatchObject({ state: 'ready', more: false });
    expect(data[0]).toMatchObject({
      id: 'a-1',
      title: 'Technik',
      meta: ['StuPa'],
      link: { commands: ['/applications', 'a-1'] },
      actions: [
        { key: 'order', label: 'Bestellung anlegen', route: { commands: ['/orders', 'new'], query: { application: 'a-1' } } },
      ],
    });
    expect(data[0].trailing).toMatch(/^500,00\s€$/);
    expect(data[1]).toMatchObject({ title: 'Ohne Titel', meta: [], trailing: undefined });
  });

  it('opens the Antrag from "Ohne Bestellung" for a person without order.manage', async () => {
    const { cmp, rows } = await setup({ permissions: ['budget.view'] });
    cmp.onQuery(query({ segment: 'pending' }));
    const state = rows();
    expect(state.state === 'ready' && state.data[0].link).toEqual({ commands: ['/applications', 'a-1'] });
    expect(state.state === 'ready' && state.data[0].actions).toBeUndefined();
    expect(cmp.actions()).toEqual([]);
  });

  it('reads the next rows and adds them to the list', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query({ segment: 'delivered' }));
    cmp.more();
    expect(api.page).toHaveBeenLastCalledWith({ limit: ORDERS_PAGE_SIZE, offset: 2, segment: 'delivered' });
    const state = rows();
    expect(state.state === 'ready' && state.data).toHaveLength(4);
    expect(state).toMatchObject({ more: false });
    cmp.onQuery(query({ segment: 'pending' }));
    cmp.more();
    expect(api.pending).toHaveBeenLastCalledWith({ limit: ORDERS_PAGE_SIZE, offset: 2 });
    const pending = rows();
    expect(pending.state === 'ready' && pending.data).toHaveLength(4);
  });

  it('shows the empty state of each kind of segment', async () => {
    const { cmp, api, rows } = await setup();
    api.page.mockReturnValue(of({ items: [], total: 0 }));
    api.pending.mockReturnValue(of({ items: [], total: 0 }));
    cmp.onQuery(query({ segment: 'done' }));
    expect(rows()).toEqual({ state: 'empty', heading: 'Keine Bestellungen', icon: 'package' });
    cmp.onQuery(query({ segment: 'pending' }));
    expect(rows()).toMatchObject({ state: 'empty', icon: 'package' });
    expect((rows() as { heading: string }).heading).not.toBe('Keine Bestellungen');
  });

  it('keeps the old rows while it reads, drops a late answer and offers a retry after a failure', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query());
    const late = new Subject<OrderPage>();
    api.page.mockReturnValueOnce(late);
    cmp.onQuery(query({ kind: 'order' }));
    expect(rows()).toMatchObject({ state: 'loading' });
    expect((rows() as { previous?: unknown[] }).previous).toHaveLength(2);
    api.page.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onQuery(query({ segment: 'unknown' }));
    late.next({ items: [], total: 0 });
    late.error({ status: 500 });
    const failed = rows();
    expect(failed).toMatchObject({ state: 'error', message: 'Die Bestellungen konnten nicht geladen werden.' });
    if (failed.state === 'error') failed.retry?.();
    expect(rows()).toMatchObject({ state: 'ready' });
    expect(api.page).toHaveBeenLastCalledWith({ limit: ORDERS_PAGE_SIZE, offset: 0, segment: 'open' });
  });

  it('drops a late answer and a late failure of "Ohne Bestellung"', async () => {
    const { cmp, api, rows } = await setup();
    const late = new Subject<PendingPage>();
    api.pending.mockReturnValueOnce(late);
    cmp.onQuery(query({ segment: 'pending' }));
    expect(rows()).toEqual({ state: 'loading' });
    api.pending.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onQuery(query({ segment: 'pending' }));
    late.next(PENDING);
    expect(rows()).toMatchObject({ state: 'error' });
  });

  /** (spec 002885): the chips of the filter. */
  it('offers the chips for year, Kostenstelle, Gremium, kind and the own purchases', async () => {
    const { cmp } = await setup();
    expect(cmp.filters().map((f: { key: string }) => f.key)).toEqual(['segment', 'fiscalYear', 'gremium', 'kind', 'buyer']);
    expect(cmp.filters()[1].options).toEqual([{ value: 'fy-1', label: 'Haushalt 2026' }]);
    expect(cmp.filters()[4].options).toEqual([{ value: 'me-1', label: 'Meine Käufe' }]);
  });

  it('leaves a chip out when its options failed, when one Gremium is all, and without an account id', async () => {
    const failed = await setup({ failOptions: true, userId: null });
    expect(failed.cmp.filters().map((f: { key: string }) => f.key)).toEqual(['segment', 'kind']);
  });

  it('shows no Gremium chip to a person with one Gremium', async () => {
    const { cmp } = await setup({ gremien: [{ id: 'g-1', name: 'StuPa' }] });
    expect(cmp.filters().map((f: { key: string }) => f.key)).not.toContain('gremium');
  });

  /** (spec 002886): the export takes the filter of the list. */
  it('exports the list with its filter and says when the export fails', async () => {
    const { cmp, api, toast } = await setup();
    const show = jest.spyOn(toast, 'show');
    const created = jest.fn(() => 'blob:x');
    Object.assign(URL, { createObjectURL: created, revokeObjectURL: jest.fn() });
    expect(cmp.actions().map((a: { key: string; priority: string }) => [a.key, a.priority])).toEqual([
      ['new', 'fab'],
      ['export', 'menu'],
    ]);
    cmp.onQuery(query({ segment: 'delivered', kind: 'outlay' }));
    cmp.onAction({ key: 'new' });
    expect(api.exportXlsx).not.toHaveBeenCalled();
    cmp.onAction({ key: 'export' });
    expect(api.exportXlsx).toHaveBeenLastCalledWith({ kind: 'outlay', segment: 'delivered' });
    expect(created).toHaveBeenCalled();
    cmp.onQuery(query({ segment: 'pending' }));
    api.exportXlsx.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction({ key: 'export' });
    expect(api.exportXlsx).toHaveBeenLastCalledWith({});
    expect(show).toHaveBeenCalledWith('Der Export ist fehlgeschlagen.', 'error');
  });

  /** (spec 002886): the export needs `finance.export`, not `order.manage`. */
  it.each([
    [['order.manage'], ['new']],
    [['budget.view', 'finance.export'], ['export']],
    [['budget.view'], []],
  ])('offers the actions of the permissions %j', async (permissions, keys) => {
    const { cmp } = await setup({ permissions });
    expect(cmp.actions().map((a: { key: string }) => a.key)).toEqual(keys);
  });

  it('reads the list again when the pane changed a Bestellung', async () => {
    const { cmp, api, refresh } = await setup();
    cmp.onQuery(query());
    const before = api.page.mock.calls.length;
    refresh.touch();
    expect(api.page).toHaveBeenCalledTimes(before + 1);
  });
  /** (spec 003284): the selection starts with a long press on a row. */
  it('starts the selection with a long press on a row', async () => {
    const { cmp, fixture } = await setup();
    cmp.onQuery(query());
    fixture.detectChanges();
    const row = screen.getByText('Beamer').closest('app-list-item')!;
    row.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
    await new Promise((r) => setTimeout(r, 0));
    fixture.detectChanges();
    expect(screen.getByRole('checkbox', { name: 'Beamer auswählen' })).toBeChecked();
    expect(screen.getByRole('button', { name: 'Status setzen' })).toBeInTheDocument();
  });

  /** (spec 003284): "Status setzen" sets one status of the list for every selected row. */
  it('sets one status for the selected rows and reads the list again', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onQuery(query());
    const show = jest.spyOn(toast, 'show');
    const reads = api.page.mock.calls.length;
    cmp.onAction({ key: 'bulkStatus', ids: ['o-1', 'o-2'] });
    const bulk = cmp.bulk();
    expect(bulk.mode()).toBe('bulkStatus');
    bulk.applyStatus();
    expect(api.setStatus).not.toHaveBeenCalled();
    bulk.status.set('delivered');
    bulk.applyStatus();
    expect(api.setStatus.mock.calls).toEqual([
      ['o-1', 'delivered', 1],
      ['o-2', 'delivered', 1],
    ]);
    expect(bulk.mode()).toBeNull();
    expect(api.page).toHaveBeenCalledTimes(reads + 1);
    expect(show).toHaveBeenCalledWith('Status von 2 Einträgen gesetzt.', 'success');
  });

  /** (spec 003284): the bulk delete takes at most five rows and not every loaded row. */
  it('deletes the selected rows within the limits of the bulk delete', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onQuery(query());
    const show = jest.spyOn(toast, 'show');
    cmp.onAction({ key: 'bulkDelete', ids: ['a', 'b', 'c', 'd', 'e', 'f'] });
    expect(show).toHaveBeenLastCalledWith(
      'Sammel-Löschen gilt für höchstens 5 Einträge — Auswahl verkleinern.',
      'error',
    );
    cmp.onAction({ key: 'bulkDelete', ids: ['o-1', 'o-2'] });
    expect(show).toHaveBeenLastCalledWith(
      'Sammel-Löschen ist bei „Alle wählen“ gesperrt — Zeilen gezielt auswählen.',
      'error',
    );
    expect(cmp.bulk().mode()).toBeNull();
    cmp.onAction({ key: 'bulkDelete', ids: ['o-2'] });
    expect(cmp.bulk().mode()).toBe('bulkDelete');
    api.remove.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.bulk().applyDelete();
    expect(show).toHaveBeenLastCalledWith('Sammelaktion fehlgeschlagen.', 'error');
    cmp.onAction({ key: 'bulkDelete', ids: ['o-2'] });
    cmp.bulk().applyDelete();
    expect(api.remove).toHaveBeenLastCalledWith('o-2');
    expect(show).toHaveBeenLastCalledWith('1 Einträge gelöscht.', 'success');
  });

  it('gives no selection without the right', async () => {
    const { cmp } = await setup({ permissions: ['finance.export'] });
    expect(cmp.selection()).toBeNull();
  });

  it('lets no row of "Ohne Bestellung" join the selection', async () => {
    const { cmp, rows } = await setup();
    cmp.onQuery(query({ segment: 'pending' }));
    const state = rows();
    const data = state.state === 'ready' ? state.data : [];
    expect(data.every((row) => row.selectable === false)).toBe(true);
  });

  /** (spec 003406): the ⋮ of a row holds the actions of the detail without Bearbeiten. */
  it('gives each row the actions of its detail without Bearbeiten', async () => {
    const { cmp, rows } = await setup({ permissions: ['order.manage', 'budget.book'] });
    cmp.orders.set([order({ id: 'o-1', invoiceId: 'i-1' }), order({ id: 'o-2', invoiceId: null })]);
    const data = (rows() as { data: readonly ListRow[] }).data;
    expect(data[0].actions?.map((a) => a.key)).toEqual(['invoiceLink', 'invoiceUnlink', 'invoiceNew', 'booking', 'delete']);
    expect(data[1].actions?.map((a) => a.key)).toEqual(['invoiceLink', 'invoiceNew', 'booking', 'delete']);
  });

  it('gives a row only Löschen without budget rights and nothing without order.manage', async () => {
    const view = await setup({ permissions: ['order.manage'] });
    view.cmp.orders.set([order({ id: 'o-1', invoiceId: null })]);
    expect((view.rows() as { data: readonly ListRow[] }).data[0].actions?.map((a) => a.key)).toEqual(['delete']);
    view.fixture.destroy();
  });

  it('gives a row no actions without order.manage', async () => {
    const { cmp, rows } = await setup({ permissions: ['finance.export'] });
    cmp.orders.set([order({ id: 'o-1' })]);
    expect((rows() as { data: readonly ListRow[] }).data[0].actions).toEqual([]);
  });

  /** (spec 003406): Rechnung verknüpfen opens the picker; the unlink tells the open detail. */
  it('links and unlinks the invoice of a row and tells its detail', async () => {
    const { cmp, api, refresh, toast } = await setup({ permissions: ['order.manage', 'budget.view'] });
    cmp.orders.set([order({ id: 'o-1', invoiceId: 'i-1', version: 3 })]);
    const start = jest.spyOn(cmp.invoiceDialog(), 'start').mockImplementation(() => undefined);
    cmp.onAction({ key: 'invoiceLink', ids: ['o-1'] });
    expect(start).toHaveBeenCalledWith(expect.objectContaining({ id: 'o-1' }));
    const item = jest.fn();
    refresh.itemChanged.subscribe(item);
    cmp.onAction({ key: 'invoiceUnlink', ids: ['o-1'] });
    expect(api.setInvoice).toHaveBeenCalledWith('o-1', null, 3);
    expect(item).toHaveBeenCalledWith('o-1');
    const show = jest.spyOn(toast, 'show');
    api.setInvoice.mockReturnValueOnce(throwError(() => ({ error: { code: 'order_version_conflict' } })));
    cmp.onAction({ key: 'invoiceUnlink', ids: ['o-1'] });
    expect(show).toHaveBeenCalledWith(expect.any(String), 'error');
    api.setInvoice.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction({ key: 'invoiceUnlink', ids: ['o-1'] });
    expect(show).toHaveBeenCalledTimes(2);
    cmp.orders.set([order({ id: 'o-1', version: undefined })]);
    cmp.onAction({ key: 'invoiceUnlink', ids: ['o-1'] });
    expect(api.setInvoice).toHaveBeenLastCalledWith('o-1', null, 1);
    api.setInvoice.mockClear();
    cmp.onAction({ key: 'invoiceUnlink', ids: ['o-9'] });
    cmp.onAction({ key: 'unknown', ids: ['o-1'] });
    expect(api.setInvoice).not.toHaveBeenCalled();
  });

  /** (spec 003406): Löschen of a row asks first, deletes, reads the list again and closes its detail. */
  it('deletes the Bestellung of a row after the confirm', async () => {
    const { cmp, api, toast, fixture } = await setup();
    const router = fixture.debugElement.injector.get(Router);
    const navigate = jest.spyOn(router, 'navigate').mockResolvedValue(true);
    cmp.orders.set([order({ id: 'o-1' })]);
    cmp.onAction({ key: 'delete', ids: ['o-1'] });
    fixture.detectChanges();
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    jest.spyOn(router, 'url', 'get').mockReturnValue('/orders/o-1?segment=open');
    api.page.mockClear();
    cmp.remove();
    expect(api.remove).toHaveBeenCalledWith('o-1');
    expect(cmp.removing()).toBeNull();
    expect(navigate).toHaveBeenCalledWith(['/orders'], { queryParamsHandling: 'preserve' });
    expect(api.page).toHaveBeenCalled();

    navigate.mockClear();
    jest.spyOn(router, 'url', 'get').mockReturnValue('/orders/o-7');
    cmp.orders.set([order({ id: 'o-1' })]);
    cmp.onAction({ key: 'delete', ids: ['o-1'] });
    cmp.remove();
    expect(navigate).not.toHaveBeenCalled();

    const show = jest.spyOn(toast, 'show');
    api.remove.mockReturnValueOnce(throwError(() => ({ error: { code: 'order_has_bookings' } })));
    cmp.orders.set([order({ id: 'o-1' })]);
    cmp.onAction({ key: 'delete', ids: ['o-1'] });
    cmp.remove();
    expect(show).toHaveBeenLastCalledWith('Die Bestellung hat Buchungen. Storniere sie, statt sie zu löschen.', 'error');
    api.remove.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.orders.set([order({ id: 'o-1' })]);
    cmp.onAction({ key: 'delete', ids: ['o-1'] });
    cmp.remove();
    expect(show).toHaveBeenCalledTimes(2);

    cmp.orders.set([order({ id: 'o-1' })]);
    cmp.onAction({ key: 'delete', ids: ['o-1'] });
    cmp.removeBusy.set(true);
    api.remove.mockClear();
    cmp.remove();
    expect(api.remove).not.toHaveBeenCalled();
    cmp.removeBusy.set(false);
    cmp.removing.set(null);
    cmp.remove();
    expect(api.remove).not.toHaveBeenCalled();
  });
});
