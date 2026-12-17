import { DEFAULT_STATUS_LISTS, StatusCatalog, provideTestStatuses } from '@core/api/statuses.service';
import { signal } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { Subject, of, throwError } from 'rxjs';
import { type EventOption, type EventPage, EventsApiService } from '@core/api/events.service';
import { AuthService } from '@core/auth/auth.service';
import { type ListQuery, type ListRow, type LoadState, ToastService } from '@stupa-makers/ui-kit';
import { eventItem } from '../../../testing/event-fixtures';
import { EVENTS_PAGE_SIZE, EventsPageComponent } from './events-page.component';
import { EventsRefresh } from './events-refresh';
import { SalesSyncAction } from '@shared/sales-sync';

const PAGE: EventPage = {
  items: [
    eventItem(),
    eventItem({ id: 'e-2', title: 'Lesung', status: 'settled', startsOn: null, endsOn: null, startTime: null, endTime: null, place: null, teamName: null }),
  ],
  total: 3,
};

const TEAMS: readonly EventOption[] = [
  { id: 't-1', name: 'Kultur' },
  { id: 't-2', name: 'Sport' },
];

const query = (filters: Record<string, unknown> = {}, search = ''): ListQuery =>
  ({ search, filters, sort: null }) as unknown as ListQuery;

interface Options {
  readonly permissions?: readonly string[];
  readonly teams?: readonly EventOption[] | null;
  readonly series?: readonly EventOption[] | null;
  /** The action "Daten abrufen" is on (spec 003104). */
  readonly sync?: boolean;
}

async function setup(options: Options = {}) {
  localStorage.setItem('ap.locale', 'de');
  const permissions = options.permissions ?? ['org.finance.export'];
  const fail = () => throwError(() => ({ status: 500 }));
  const api = {
    page: jest.fn(() => of(PAGE)),
    teams: jest.fn(() => (options.teams === null ? fail() : of(options.teams ?? TEAMS))),
    series: jest.fn(() => (options.series === null ? fail() : of(options.series ?? [{ id: 's-1', name: 'Erstiparty' }]))),
    exportXlsx: jest.fn(() => of(new Blob(['x']))),
    setStatus: jest.fn(() => of({})),
    remove: jest.fn(() => of(undefined)),
  };
  const sync = { available: signal(!!options.sync), running: signal(false), load: jest.fn(), run: jest.fn() };
  const view = await render(EventsPageComponent, {
    providers: [
      provideTestStatuses(),
      provideRouter([]),
      { provide: EventsApiService, useValue: api },
      { provide: AuthService, useValue: { can: (p: string) => permissions.includes(p) } },
      { provide: SalesSyncAction, useValue: sync },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const refresh = view.fixture.debugElement.injector.get(EventsRefresh);
  const rows = (): LoadState<readonly ListRow[]> => cmp.rows();
  return { ...view, cmp, api, toast, refresh, rows, sync };
}

describe('EventsPageComponent', () => {
  afterEach(() => localStorage.clear());

  /** (spec 003027) and 003440: the rows of the open statuses. */
  it('lists the Events of the open statuses with status, dates, place and link', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query({ team: 't-1' }, ' party '));
    expect(api.page).toHaveBeenLastCalledWith({
      team: 't-1',
      series: undefined,
      q: 'party',
      status: ['planned'],
      limit: EVENTS_PAGE_SIZE,
      offset: 0,
    });
    const state = rows();
    expect(state.state).toBe('ready');
    if (state.state !== 'ready') return;
    expect(state.more).toBe(true);
    expect(state.data[0]).toMatchObject({
      id: 'e-1',
      title: 'Erstiparty',
      status: { label: 'Geplant', kind: 'neutral' },
      link: { commands: ['/events', 'e-1'] },
    });
    expect(state.data[0].meta).toEqual([expect.stringMatching(/21\.11\.2026, 19:00–02:00$/), 'Hof', 'Kultur']);
    expect(state.data[1]).toMatchObject({ meta: [], status: { label: 'Abgerechnet' } });
  });

  /** (spec 003440, 003442): the chips Status and Zeitraum, then Team and Reihe, no count. */
  it('offers the chips Status, Zeitraum, Team and Reihe', async () => {
    const { cmp, api } = await setup();
    const [status, period, ...chips] = cmp.filters();
    expect(status).toMatchObject({ key: 'status', kind: 'multi', value: ['planned'] });
    expect(status.options.map((o: { label: string }) => o.label)).toEqual(['Geplant', 'Abgerechnet', 'Abgesagt']);
    expect(period).toMatchObject({ key: 'period', kind: 'single', value: null });
    expect(period.options.map((o: { label: string }) => o.label)).toEqual(['Kommend', 'Vergangen']);
    expect(chips.map((f: { key: string }) => f.key)).toEqual(['team', 'series']);
    cmp.onQuery(query({ status: ['settled', 'cancelled'], period: 'past' }));
    expect(api.page).toHaveBeenLastCalledWith(
      expect.objectContaining({ status: ['settled', 'cancelled'], period: 'past', offset: 0 }),
    );
    cmp.onQuery(query({ period: 'nonsense' }));
    expect(api.page).toHaveBeenLastCalledWith(expect.objectContaining({ status: ['planned'], period: undefined }));
  });

  it('reads the list again when the status list arrives after the first query', async () => {
    const { cmp, api, fixture } = await setup();
    const catalog = fixture.debugElement.injector.get(StatusCatalog);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const lists = (catalog as any).lists;
    lists.event.set([]);
    fixture.detectChanges();
    cmp.onQuery(query());
    expect(api.page).toHaveBeenLastCalledWith(expect.objectContaining({ status: [] }));
    lists.event.set(DEFAULT_STATUS_LISTS.event);
    fixture.detectChanges();
    expect(api.page).toHaveBeenLastCalledWith(expect.objectContaining({ status: ['planned'] }));
  });

  it('leaves the chips out with one team and no series', async () => {
    const one = await setup({ teams: [TEAMS[0]], series: [] });
    expect(one.cmp.filters().map((f: { key: string }) => f.key)).toEqual(['status', 'period']);
  });

  it('leaves the chips out when their read failed', async () => {
    const failed = await setup({ teams: null, series: null });
    expect(failed.cmp.filters().map((f: { key: string }) => f.key)).toEqual(['status', 'period']);
    expect(failed.cmp.actions().map((a: { key: string }) => a.key)).toEqual(['export']);
  });

  /** (spec 003027): only a member of a team creates an Event. */
  it.each([
    [TEAMS, ['org.finance.export'], ['new', 'export']],
    [TEAMS, [], ['new']],
    [[], ['org.finance.export'], ['export']],
    [[], [], []],
  ])('offers the actions to a person with the teams %j and the permissions %j', async (teams, permissions, keys) => {
    const { cmp } = await setup({ teams, permissions });
    expect(cmp.actions().map((a: { key: string }) => a.key)).toEqual(keys);
  });

  it('reads the next rows and adds them to the list', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query());
    cmp.more();
    expect(api.page).toHaveBeenLastCalledWith(expect.objectContaining({ offset: 2 }));
    const state = rows();
    expect(state.state === 'ready' && state.data).toHaveLength(4);
  });

  it('shows the empty state, keeps the old rows while it reads and offers a retry', async () => {
    const { cmp, api, rows } = await setup();
    api.page.mockReturnValueOnce(of({ items: [], total: 0 }));
    cmp.onQuery(query());
    expect(rows()).toMatchObject({ state: 'empty', heading: 'Keine Veranstaltungen' });
    cmp.onQuery(query());
    const late = new Subject<EventPage>();
    api.page.mockReturnValueOnce(late);
    cmp.onQuery(query({ period: 'past' }));
    expect(rows()).toMatchObject({ state: 'loading' });
    expect((rows() as { previous?: unknown[] }).previous).toHaveLength(2);
    api.page.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onQuery(query({ status: ['settled'] }));
    late.next({ items: [], total: 0 });
    late.error({ status: 500 });
    const failed = rows();
    expect(failed).toMatchObject({ state: 'error', message: 'Die Veranstaltungen konnten nicht geladen werden.' });
    if (failed.state === 'error') failed.retry?.();
    expect(rows()).toMatchObject({ state: 'ready' });
    expect(api.page).toHaveBeenLastCalledWith(expect.objectContaining({ status: ['settled'], offset: 0 }));
  });

  it('shows the first read as loading without rows', async () => {
    const { cmp, api, rows } = await setup();
    cmp.events.set([]);
    api.page.mockReturnValueOnce(new Subject<EventPage>());
    cmp.onQuery(query());
    expect(rows()).toEqual({ state: 'loading' });
  });

  /** (spec 003034): the export takes the search and the chips. */
  it('exports the list with its filter and says when the export fails', async () => {
    const { cmp, api, toast } = await setup();
    const show = jest.spyOn(toast, 'show');
    const created = jest.fn(() => 'blob:x');
    Object.assign(URL, { createObjectURL: created, revokeObjectURL: jest.fn() });
    cmp.onQuery(query({ period: 'past', series: 's-1' }));
    cmp.onAction({ key: 'new' });
    expect(api.exportXlsx).not.toHaveBeenCalled();
    cmp.onAction({ key: 'export' });
    expect(api.exportXlsx).toHaveBeenLastCalledWith({ period: 'past', team: undefined, series: 's-1', q: undefined, status: ['planned'] });
    expect(created).toHaveBeenCalled();
    api.exportXlsx.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction({ key: 'export' });
    expect(show).toHaveBeenCalledWith('Der Export ist fehlgeschlagen.', 'error');
  });

  /** (spec 003104): "Daten abrufen" for a member of a team while an integration is on. */
  it('offers "Daten abrufen" and reads the list again after the run', async () => {
    const { cmp, sync, api } = await setup({ sync: true });
    expect(sync.load).toHaveBeenCalled();
    expect(cmp.actions().map((a: { key: string }) => a.key)).toContain('fetch');
    cmp.onQuery(query());
    const before = api.page.mock.calls.length;
    sync.run.mockImplementationOnce((_page: string, done: () => void) => done());
    cmp.onAction({ key: 'fetch' });
    expect(sync.run).toHaveBeenCalledWith('events', expect.any(Function));
    expect(api.page.mock.calls.length).toBeGreaterThan(before);
  });

  it('reads the list again when the pane changed an Event', async () => {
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
    const row = screen.getByText('Lesung').closest('app-list-item')!;
    row.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
    await new Promise((r) => setTimeout(r, 0));
    fixture.detectChanges();
    expect(screen.getByRole('checkbox', { name: 'Lesung auswählen' })).toBeChecked();
    expect(screen.getByRole('button', { name: 'Status setzen' })).toBeInTheDocument();
  });

  /** (spec 003284): "Status setzen" sets one status of the list for every selected row. */
  it('sets one status for the selected rows and reads the list again', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onQuery(query());
    const show = jest.spyOn(toast, 'show');
    const reads = api.page.mock.calls.length;
    cmp.onAction({ key: 'bulkStatus', ids: ['e-1', 'e-2'] });
    const bulk = cmp.bulk();
    expect(bulk.mode()).toBe('bulkStatus');
    bulk.applyStatus();
    expect(api.setStatus).not.toHaveBeenCalled();
    bulk.status.set('settled');
    bulk.applyStatus();
    expect(api.setStatus.mock.calls).toEqual([
      ['e-1', 'settled', 1],
      ['e-2', 'settled', 1],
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
    cmp.onAction({ key: 'bulkDelete', ids: ['e-1', 'e-2'] });
    expect(show).toHaveBeenLastCalledWith(
      'Sammel-Löschen ist bei „Alle wählen“ gesperrt — Zeilen gezielt auswählen.',
      'error',
    );
    expect(cmp.bulk().mode()).toBeNull();
    cmp.onAction({ key: 'bulkDelete', ids: ['e-2'] });
    expect(cmp.bulk().mode()).toBe('bulkDelete');
    api.remove.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.bulk().applyDelete();
    expect(show).toHaveBeenLastCalledWith('Sammelaktion fehlgeschlagen.', 'error');
    cmp.onAction({ key: 'bulkDelete', ids: ['e-2'] });
    cmp.bulk().applyDelete();
    expect(api.remove).toHaveBeenLastCalledWith('e-2');
    expect(show).toHaveBeenLastCalledWith('1 Einträge gelöscht.', 'success');
  });

  it('gives no selection without the right', async () => {
    const { cmp } = await setup({ teams: [] });
    expect(cmp.selection()).toBeNull();
  });

  /** (spec 003407): the ⋮ of a row holds Folgeveranstaltung anlegen and Löschen, as the detail. */
  it('gives each row the actions of its detail without Bearbeiten', async () => {
    const { cmp, rows } = await setup();
    cmp.onQuery(query());
    const data = (rows() as { data: readonly ListRow[] }).data;
    expect(data[0].actions?.map((a) => a.key)).toEqual(['followUp', 'delete']);
    expect(data[0].actions?.[0].route).toEqual({ commands: ['/events', 'new'], query: { from: data[0].id } });
  });

  /** (spec 003407): Löschen of a row asks first, deletes, reads the list again and closes its detail. */
  it('deletes the Event of a row after the confirm', async () => {
    const { cmp, api, toast, fixture } = await setup();
    const router = fixture.debugElement.injector.get(Router);
    const navigate = jest.spyOn(router, 'navigate').mockResolvedValue(true);
    cmp.onQuery(query());
    const id = PAGE.items[0].id;
    cmp.onAction({ key: 'delete', ids: [id] });
    fixture.detectChanges();
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    jest.spyOn(router, 'url', 'get').mockReturnValue(`/events/${id}?period=past`);
    api.page.mockClear();
    cmp.remove();
    expect(api.remove).toHaveBeenCalledWith(id);
    expect(cmp.removing()).toBeNull();
    expect(navigate).toHaveBeenCalledWith(['/events'], { queryParamsHandling: 'preserve' });
    expect(api.page).toHaveBeenCalled();

    navigate.mockClear();
    jest.spyOn(router, 'url', 'get').mockReturnValue('/events/e-9');
    cmp.onAction({ key: 'delete', ids: [id] });
    cmp.remove();
    expect(navigate).not.toHaveBeenCalled();

    const show = jest.spyOn(toast, 'show');
    api.remove.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction({ key: 'delete', ids: [id] });
    cmp.remove();
    expect(show).toHaveBeenCalledWith(expect.any(String), 'error');
    expect(cmp.removing()).toBeNull();

    cmp.onAction({ key: 'delete', ids: [id] });
    cmp.removeBusy.set(true);
    api.remove.mockClear();
    cmp.remove();
    expect(api.remove).not.toHaveBeenCalled();
    cmp.removeBusy.set(false);
    cmp.removing.set(null);
    cmp.remove();
    expect(api.remove).not.toHaveBeenCalled();
    cmp.onAction({ key: 'delete' });
    expect(cmp.removing()).toBeNull();
  });
});
