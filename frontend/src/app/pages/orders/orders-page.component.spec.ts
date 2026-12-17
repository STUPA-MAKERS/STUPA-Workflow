import { DEFAULT_STATUS_LISTS, StatusCatalog, provideTestStatuses } from '@core/api/statuses.service';
import { Router, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { Subject, of, throwError } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { type OrderPage, OrdersApiService } from '@core/api/orders.service';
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

const query = (filters: Record<string, unknown> = {}, search = ''): ListQuery =>
  ({ search, filters, sort: null }) as unknown as ListQuery;

interface Options {
  readonly permissions?: readonly string[];
  readonly userId?: string | null;
  readonly failOptions?: boolean;
  readonly teams?: readonly { id: string; name: string }[];
}

async function setup(options: Options = {}) {
  localStorage.setItem('ap.locale', 'de');
  const permissions = options.permissions ?? ['org.finance.order.manage', 'org.finance.export'];
  const fail = () => throwError(() => ({ status: 500 }));
  const api = {
    page: jest.fn(() => of(PAGE)),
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
    listMeetingFilterTeams: jest.fn(() =>
      options.failOptions ? fail() : of(options.teams ?? [{ id: 'g-1', name: 'StuPa' }, { id: 'g-2', name: 'AStA' }]),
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
    expect(orderQuery(query({ billing: 'booked', fiscalYear: 'fy-1', budget: 'b-1', team: 'g-1', kind: 'outlay', buyer: 'me-1' }, ' Beamer '))).toEqual({
      billing: 'booked',
      fiscalYear: 'fy-1',
      budget: 'b-1',
      teamId: 'g-1',
      kind: 'outlay',
      buyer: 'me-1',
      q: 'Beamer',
    });
    expect(orderQuery(query({ billing: 'other', fiscalYear: '', kind: null, buyer: 7 }))).toEqual({
      billing: undefined,
      fiscalYear: undefined,
      budget: undefined,
      teamId: undefined,
      kind: undefined,
      buyer: undefined,
      q: undefined,
    });
  });

  /** (spec 002883), 003440: the list starts with the statuses of the kind `open` and shows no count. */
  it('lists the Bestellungen of the open statuses with status, price and link', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query());
    expect(api.page).toHaveBeenLastCalledWith({ status: ['planned', 'ordered'], limit: ORDERS_PAGE_SIZE, offset: 0 });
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
    expect(cmp.filters()[0]).toMatchObject({ key: 'status', kind: 'multi', value: ['planned', 'ordered'] });
    expect(cmp.filters()[0].options.map((o: { label: string }) => o.label)).toEqual(['Geplant', 'Bestellt', 'Geliefert', 'Storniert']);
  });

  /** (spec 003440): the picked statuses replace the open ones. */
  it('reads the picked statuses of the chip', async () => {
    const { cmp, api } = await setup();
    cmp.onQuery(query({ status: ['delivered', 'cancelled'] }));
    expect(api.page).toHaveBeenLastCalledWith({ status: ['delivered', 'cancelled'], limit: ORDERS_PAGE_SIZE, offset: 0 });
    cmp.onQuery(query({ status: 'delivered' }));
    expect(api.page).toHaveBeenLastCalledWith({ status: ['delivered'], limit: ORDERS_PAGE_SIZE, offset: 0 });
  });

  it('reads the list again when the status list arrives after the first query', async () => {
    const { cmp, api, fixture } = await setup();
    const catalog = fixture.debugElement.injector.get(StatusCatalog);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const lists = (catalog as any).lists;
    lists.order.set([]);
    fixture.detectChanges();
    cmp.onQuery(query());
    expect(api.page).toHaveBeenLastCalledWith({ status: [], limit: ORDERS_PAGE_SIZE, offset: 0 });
    lists.order.set(DEFAULT_STATUS_LISTS.order);
    fixture.detectChanges();
    expect(api.page).toHaveBeenLastCalledWith({ status: ['planned', 'ordered'], limit: ORDERS_PAGE_SIZE, offset: 0 });
  });

  /** (spec 003441): the chip Abrechnung splits by the booking state. */
  it('offers the chip Abrechnung and sends its value', async () => {
    const { cmp, api } = await setup();
    expect(cmp.filters()[1]).toMatchObject({ key: 'billing', kind: 'single', value: null });
    expect(cmp.filters()[1].options).toEqual([
      { value: 'unbooked', label: 'Nicht verbucht' },
      { value: 'booked', label: 'Verbucht' },
    ]);
    cmp.onQuery(query({ billing: 'unbooked' }));
    expect(api.page).toHaveBeenLastCalledWith({ billing: 'unbooked', status: ['planned', 'ordered'], limit: ORDERS_PAGE_SIZE, offset: 0 });
  });

  it('reads the next rows and adds them to the list', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query({ status: ['delivered'] }));
    cmp.more();
    expect(api.page).toHaveBeenLastCalledWith({ status: ['delivered'], limit: ORDERS_PAGE_SIZE, offset: 2 });
    const state = rows();
    expect(state.state === 'ready' && state.data).toHaveLength(4);
    expect(state).toMatchObject({ more: false });
  });

  it('shows the empty state', async () => {
    const { cmp, api, rows } = await setup();
    api.page.mockReturnValue(of({ items: [], total: 0 }));
    cmp.onQuery(query({ status: ['cancelled'] }));
    expect(rows()).toEqual({ state: 'empty', heading: 'Keine Bestellungen', icon: 'package' });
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
    cmp.onQuery(query({ status: 7 }));
    late.next({ items: [], total: 0 });
    late.error({ status: 500 });
    const failed = rows();
    expect(failed).toMatchObject({ state: 'error', message: 'Die Bestellungen konnten nicht geladen werden.' });
    if (failed.state === 'error') failed.retry?.();
    expect(rows()).toMatchObject({ state: 'ready' });
    expect(api.page).toHaveBeenLastCalledWith({ status: ['planned', 'ordered'], limit: ORDERS_PAGE_SIZE, offset: 0 });
  });

  /** (spec 002885): the chips of the filter. */
  it('offers the chips for year, Kostenstelle, Team, kind and the own purchases', async () => {
    const { cmp } = await setup();
    expect(cmp.filters().map((f: { key: string }) => f.key)).toEqual(['status', 'billing', 'fiscalYear', 'team', 'kind', 'buyer']);
    expect(cmp.filters()[2].options).toEqual([{ value: 'fy-1', label: 'Haushalt 2026' }]);
    expect(cmp.filters()[5].options).toEqual([{ value: 'me-1', label: 'Meine Käufe' }]);
  });

  it('leaves a chip out when its options failed, when one Team is all, and without an account id', async () => {
    const failed = await setup({ failOptions: true, userId: null });
    expect(failed.cmp.filters().map((f: { key: string }) => f.key)).toEqual(['status', 'billing', 'kind']);
  });

  it('shows no Team chip to a person with one Team', async () => {
    const { cmp } = await setup({ teams: [{ id: 'g-1', name: 'StuPa' }] });
    expect(cmp.filters().map((f: { key: string }) => f.key)).not.toContain('team');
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
    cmp.onQuery(query({ status: ['delivered'], kind: 'outlay' }));
    cmp.onAction({ key: 'new' });
    expect(api.exportXlsx).not.toHaveBeenCalled();
    cmp.onAction({ key: 'export' });
    expect(api.exportXlsx).toHaveBeenLastCalledWith({ kind: 'outlay', status: ['delivered'] });
    expect(created).toHaveBeenCalled();
    cmp.onQuery(query());
    api.exportXlsx.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction({ key: 'export' });
    expect(api.exportXlsx).toHaveBeenLastCalledWith({ status: ['planned', 'ordered'] });
    expect(show).toHaveBeenCalledWith('Der Export ist fehlgeschlagen.', 'error');
  });

  /** (spec 002886): the export needs `org.finance.export`, not `org.finance.order.manage`. */
  it.each([
    [['org.finance.order.manage'], ['new']],
    [['org.finance.budget.view', 'org.finance.export'], ['export']],
    [['org.finance.budget.view'], []],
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
    const { cmp } = await setup({ permissions: ['org.finance.export'] });
    expect(cmp.selection()).toBeNull();
  });

  /** (spec 003406): the ⋮ of a row holds the actions of the detail without Bearbeiten. */
  it('gives each row the actions of its detail without Bearbeiten', async () => {
    const { cmp, rows } = await setup({ permissions: ['org.finance.order.manage', 'org.finance.booking.manage'] });
    cmp.orders.set([order({ id: 'o-1', invoiceId: 'i-1' }), order({ id: 'o-2', invoiceId: null })]);
    const data = (rows() as { data: readonly ListRow[] }).data;
    expect(data[0].actions?.map((a) => a.key)).toEqual(['invoiceLink', 'invoiceUnlink', 'invoiceNew', 'booking', 'delete']);
    expect(data[1].actions?.map((a) => a.key)).toEqual(['invoiceLink', 'invoiceNew', 'booking', 'delete']);
  });

  it('gives a row only Löschen without budget rights and nothing without org.finance.order.manage', async () => {
    const view = await setup({ permissions: ['org.finance.order.manage'] });
    view.cmp.orders.set([order({ id: 'o-1', invoiceId: null })]);
    expect((view.rows() as { data: readonly ListRow[] }).data[0].actions?.map((a) => a.key)).toEqual(['delete']);
    view.fixture.destroy();
  });

  it('gives a row no actions without org.finance.order.manage', async () => {
    const { cmp, rows } = await setup({ permissions: ['org.finance.export'] });
    cmp.orders.set([order({ id: 'o-1' })]);
    expect((rows() as { data: readonly ListRow[] }).data[0].actions).toEqual([]);
  });

  /** (spec 003406): Rechnung verknüpfen opens the picker; the unlink tells the open detail. */
  it('links and unlinks the invoice of a row and tells its detail', async () => {
    const { cmp, api, refresh, toast } = await setup({ permissions: ['org.finance.order.manage', 'org.finance.budget.view'] });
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
    jest.spyOn(router, 'url', 'get').mockReturnValue('/orders/o-1?status=planned');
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
