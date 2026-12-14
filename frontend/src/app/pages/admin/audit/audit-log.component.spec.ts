import { Subject, of, throwError } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import type { AuditActor, AuditEntry, AuditPage, AuditVerification } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { AUDIT_ACTIONS, AuditLogComponent, localDayBound } from './audit-log.component';
import { loadErrorToast, retryLoadError, toastWith } from '../../../../testing/load-error';

/**
 * Typed view on the protected surface of the component. The tests call the filter setters
 * and the paging helpers directly. All of them go through `load`.
 */
type Cmp = AuditLogComponent & {
  setSearch(text: string): void;
  runSearch(): void;
  hits(): number | null;
  setAction(v: string): void;
  setActor(v: string): void;
  setRange(v: { from: string; to: string }): void;
  resetFilters(): void;
  loadMore(): void;
  retry(): void;
  toggle(id: number): void;
  isOpen(id: number): boolean;
  actionLabel(action: string): string;
  targetTypeLabel(type: string): string;
  targetLink(e: AuditEntry): string[] | null;
  targetText(e: AuditEntry): string;
  actorLabel(e: AuditEntry): string;
  dataRows(e: AuditEntry): { key: string; label: string; value: string; known: boolean }[];
  activeFilterCount(): number;
  actionOptions(): { value: string; label: string }[];
  actionChip(): string;
  actorChip(): string;
  runVerify(): void;
  verifying(): boolean;
  verifyView(): { kind: string; title: string; sub: string } | null;
  loadError(): boolean;
  loading(): boolean;
  hasMore(): boolean;
  entries(): AuditEntry[];
};

/** The collapsed toggle of the first audit entry. The filter chip is a collapsed toggle
 *  too, so the query keeps only the entry rows. */
function entryToggle(): HTMLElement {
  const rows = screen
    .getAllByRole('button', { expanded: false })
    .filter((b) => b.closest('.al__item'));
  expect(rows.length).toBeGreaterThan(0);
  return rows[0];
}

function entry(id: number, over: Partial<AuditEntry> = {}): AuditEntry {
  return {
    id,
    at: '2026-06-07T09:00:00+00:00',
    actor: 'kc|root',
    actorName: 'Root Admin',
    action: 'role_change',
    targetType: 'principal',
    targetId: 'p-1',
    data: {},
    hash: 'h',
    prevHash: null,
    ...over,
  };
}

const CHECK: AuditVerification = {
  id: 'av-1',
  startedAt: '2026-06-07T02:30:00+00:00',
  finishedAt: '2026-06-07T02:30:04+00:00',
  valid: true,
  checked: 18412,
  brokenAt: null,
  reason: null,
  trigger: 'cron',
  triggeredBy: null,
};

interface SetupOpts {
  page?: AuditPage;
  actors?: AuditActor[];
  actorsError?: boolean;
  listAuditLog?: jest.Mock;
  latest?: jest.Mock;
  run?: jest.Mock;
  perms?: string[];
}

async function setup(opts: SetupOpts = {}) {
  const page = opts.page ?? { items: [entry(1)], nextCursor: null, hasMore: false };
  const listAuditLog = opts.listAuditLog ?? jest.fn(() => of(page));
  const listAuditActors = opts.actorsError
    ? jest.fn(() => throwError(() => new Error('boom')))
    : jest.fn(() => of(opts.actors ?? []));
  const latestAuditVerification = opts.latest ?? jest.fn(() => of(CHECK));
  const runAuditVerification =
    opts.run ?? jest.fn(() => of({ ...CHECK, id: 'av-2', trigger: 'manual' as const }));
  const api = { listAuditLog, listAuditActors, latestAuditVerification, runAuditVerification };
  const perms = new Set(opts.perms ?? ['audit.read', 'audit.verify']);
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(AuditLogComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: { can: (p: string) => perms.has(p) } },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  const cmp = view.fixture.componentInstance as unknown as Cmp;
  return { ...view, cmp, listAuditLog, listAuditActors, api, toast };
}

/**
 * Copy of the `AuditAction` values in `backend/app/modules/audit/actions.py`, in file order.
 * When the backend adds an action, add it here, to `AUDIT_ACTIONS` and to the de and en
 * labels `admin.audit.action.<key>`.
 */
const BACKEND_AUDIT_ACTIONS = [
  'login',
  'status_change',
  'team_info_update',
  'vote_cast',
  'config_change',
  'config_activation',
  'config_revert',
  'role_change',
  'delegation_grant',
  'delegation_revoke',
  'delegation_use',
  'delegation_substitute_add',
  'delegation_substitute_remove',
  'export',
  'meeting_delete',
  'meeting_create',
  'meeting_update',
  'agenda_item_add',
  'agenda_item_update',
  'agenda_item_remove',
  'agenda_reorder',
  'agenda_item_done',
  'agenda_item_reopened',
  'attendance_set',
  'attendance_reset',
  'application_delete',
  'application_create',
  'application_create_on_behalf',
  'guest_application_discard',
  'application_update',
  'application_type_change',
  'application_archive',
  'application_unarchive',
  'application_decision',
  'application_link_set',
  'application_link_remove',
  'application_observer_add',
  'application_observer_remove',
  'webhook_config',
  'attachment_upload',
  'attachment_quarantine',
  'attachment_delete',
  'comment_update',
  'comment_delete',
  'protocol_delete',
  'protocol_finalize',
  'protocol_publication',
  'protocol_draft_mail',
  'protocol_send',
  'protocol_approval',
  'protocol_reopen',
  'protokollant_handover',
  'vote_delete',
  'vote_open',
  'vote_close',
  'vote_cancel',
  'vote_branch_blocked',
  'vote_lot_drawn',
  'poll_created',
  'poll_updated',
  'meeting_public_join_changed',
  'meeting_join_code_rotated',
  'guest_admitted',
  'guest_rejected',
  'guest_removed',
  'guest_renamed',
  'guest_admit_all',
  'gremium_info_update',
  'gremium_notify',
  'paperless_connection',
  'paperless_filed',
  'paperless_inserted',
  'paperless_imported',
  'pretix_connection',
  'pretix_link',
  'pretix_unlink',
  'mollie_connection',
  'order_create',
  'order_update',
  'order_status',
  'order_delete',
  'document_create',
  'document_upload',
  'document_replace',
  'document_restore',
  'document_update',
  'document_delete',
  'document_mapping',
  'link_add',
  'link_remove',
  'pii_export',
  'anonymization',
  'erasure_requested',
  'erasure_executed',
  'erasure_rejected',
  'principal_erased',
  'principal_merge',
  'principal_access_revoke',
  'retention_anonymize',
  'budget_node_create',
  'budget_node_update',
  'budget_node_delete',
  'budget_fiscal_year_create',
  'budget_fiscal_year_update',
  'budget_fiscal_year_delete',
  'budget_fiscal_year_close',
  'budget_fiscal_year_reopen',
  'budget_side_set',
  'budget_plan_switch',
  'budget_plan_version_create',
  'budget_plan_version_delete',
  'budget_plan_state',
  'budget_plan_state_set',
  'budget_plan_steps_set',
  'budget_plan_step',
  'budget_plan_step_request',
  'budget_plan_step_vote',
  'budget_plan_line_set',
  'budget_allocation_set',
  'budget_expense_create',
  'budget_expense_update',
  'budget_expense_delete',
  'budget_transfer_create',
  'budget_invoice_create',
  'budget_invoice_update',
  'budget_invoice_delete',
  'budget_assign',
  'budget_move_fiscal_year',
  'backup_create',
  'backup_delete',
  'backup_export',
  'backup_import',
  'backup_restore',
] as const;

describe('AuditLogComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /** A real application-type id: a `form` audit target keeps the id of its type. */
  const TYPE_UUID = 'a257b8e0-0c78-43cb-938f-a4924f68443f';

  it('lists the entries as rows: time, action, actor and target', async () => {
    const { fixture, listAuditLog } = await setup({
      page: { items: [entry(1)], nextCursor: null, hasMore: false },
    });
    expect(listAuditLog).toHaveBeenCalledWith(
      expect.objectContaining({ limit: 50, before: undefined }),
    );
    const row = entryToggle();
    const text = row.closest('app-list-item')?.textContent;
    expect(text).toContain('07.06.2026');
    expect(text).toContain('Rollen/Rechte');
    expect(text).toContain('Root Admin');
    expect(text).toContain('Benutzer · p-1');
    row.click();
    fixture.detectChanges();
    expect(screen.getAllByText('Rollen/Rechte').length).toBe(2);
  });

  /** Without a name the actor is the sub. */
  it('shows the raw key of an unknown action', async () => {
    await setup({
      page: { items: [entry(1, { action: 'mystery_event', actorName: null })], nextCursor: null, hasMore: false },
    });
    expect(screen.getByText('mystery_event')).toBeInTheDocument();
    expect(screen.getByText(/ · kc\|root · /)).toBeInTheDocument();
  });

  it('shows the empty state when there are no entries', async () => {
    await setup({ page: { items: [], nextCursor: null, hasMore: false } });
    expect(screen.getByText('Keine Audit-Einträge.')).toBeInTheDocument();
  });

  it('offers "load more" while more entries remain', async () => {
    await setup({ page: { items: [entry(1)], nextCursor: 1, hasMore: true } });
    expect(screen.getByRole('button', { name: 'Mehr laden' })).toBeInTheDocument();
  });

  it('prefers the resolved target label in the row', async () => {
    await setup({
      page: {
        items: [
          entry(1, {
            action: 'status_change',
            targetType: 'application',
            targetId: 'a-1',
            targetLabel: 'Beamer kaufen',
          }),
        ],
        nextCursor: null,
        hasMore: false,
      },
    });
    expect(screen.getByText(/ · Antrag · Beamer kaufen$/)).toBeInTheDocument();
    expect(screen.queryByText(/a-1/)).not.toBeInTheDocument();
  });

  it('expands the details on click', async () => {
    const { fixture } = await setup({
      page: { items: [entry(1, { data: { rows: 7 } })], nextCursor: null, hasMore: false },
    });
    expect(screen.queryByText('rows')).not.toBeInTheDocument();
    entryToggle().click();
    fixture.detectChanges();
    expect(screen.getByText('rows')).toBeInTheDocument();
    expect(screen.getByText('7')).toBeInTheDocument();
  });

  it('renders embedded data UUIDs and the actor as "<name> · <uuid>"', async () => {
    const { fixture } = await setup({
      page: {
        items: [
          entry(1, {
            data: { gremiumId: 'g-1' },
            resolvedIds: { 'g-1': 'Finanzausschuss' },
          }),
        ],
        nextCursor: null,
        hasMore: false,
      },
    });
    entryToggle().click();
    fixture.detectChanges();
    expect(screen.getByText('Finanzausschuss · g-1')).toBeInTheDocument();
    expect(screen.getByText('Root Admin · kc|root')).toBeInTheDocument();
  });

  it('falls back to the raw UUID in data chips when unresolved', async () => {
    const { fixture } = await setup({
      page: { items: [entry(1, { data: { gremiumId: 'g-unknown' } })], nextCursor: null, hasMore: false },
    });
    entryToggle().click();
    fixture.detectChanges();
    expect(screen.getByText('g-unknown')).toBeInTheDocument();
  });

  it('loads the actor list on init', async () => {
    const { cmp } = await setup({ actors: [{ sub: 'kc|a', name: 'Alice' }] });
    expect((cmp as unknown as { actors(): AuditActor[] }).actors()).toEqual([
      { sub: 'kc|a', name: 'Alice' },
    ]);
  });

  it('falls back to an empty actor list when the actors request fails', async () => {
    const { cmp } = await setup({ actorsError: true });
    expect((cmp as unknown as { actors(): AuditActor[] }).actors()).toEqual([]);
  });

  /** (spec 002693): the search goes to the server with the action keys whose label holds it. */
  it('searches on the server with q and the matching action labels', async () => {
    const { cmp, listAuditLog } = await setup();
    listAuditLog.mockClear();
    cmp.setSearch('  anmeldung ');
    cmp.runSearch();
    expect(listAuditLog).toHaveBeenCalledTimes(1);
    const opts = listAuditLog.mock.calls[0][0] as { q?: string; labelActions?: string[]; before?: number };
    expect(opts.q).toBe('anmeldung');
    expect(opts.before).toBeUndefined();
    expect(opts.labelActions).toContain('login');
    expect(opts.labelActions).not.toContain('logout');
    expect(cmp.hits()).toBe(1);
    cmp.runSearch();
    expect(listAuditLog).toHaveBeenCalledTimes(1);
  });

  it('loads again after a pause in typing, and shows "Keine Treffer." for an empty search', async () => {
    jest.useFakeTimers();
    try {
      const { fixture, cmp, listAuditLog } = await setup();
      listAuditLog.mockClear();
      listAuditLog.mockReturnValue(of({ items: [], nextCursor: null, hasMore: false }));
      cmp.setSearch('nobody');
      expect(listAuditLog).not.toHaveBeenCalled();
      jest.advanceTimersByTime(1000);
      fixture.detectChanges();
      expect(listAuditLog).toHaveBeenCalledWith(expect.objectContaining({ q: 'nobody', labelActions: [] }));
      expect(screen.getByText('Keine Treffer.')).toBeInTheDocument();
      expect(cmp.hits()).toBe(0);
    } finally {
      jest.useRealTimers();
    }
  });

  it('shows no hit count while further pages follow, and sends no search without words', async () => {
    const { cmp, listAuditLog } = await setup({
      page: { items: [entry(1)], nextCursor: 1, hasMore: true },
    });
    cmp.setSearch('root');
    cmp.runSearch();
    expect(cmp.hits()).toBeNull();
    listAuditLog.mockClear();
    cmp.setSearch('   ');
    cmp.runSearch();
    expect(listAuditLog).toHaveBeenCalledWith(expect.objectContaining({ q: undefined, labelActions: [] }));
  });

  it('setAction reloads with the action filter', async () => {
    const { cmp, listAuditLog } = await setup();
    listAuditLog.mockClear();
    cmp.setAction('login');
    expect(listAuditLog).toHaveBeenCalledWith(
      expect.objectContaining({ action: 'login', before: undefined }),
    );
  });

  it('setActor reloads with the actor filter', async () => {
    const { cmp, listAuditLog } = await setup();
    listAuditLog.mockClear();
    cmp.setActor('kc|bob');
    expect(listAuditLog).toHaveBeenCalledWith(expect.objectContaining({ actor: 'kc|bob' }));
  });

  /** The server wants an aware time, so the local midnight goes out as UTC. */
  it('setRange expands the start day to a start-of-day bound', async () => {
    const { cmp, listAuditLog } = await setup();
    listAuditLog.mockClear();
    cmp.setRange({ from: '2026-06-01', to: '' });
    expect(listAuditLog).toHaveBeenCalledWith(
      expect.objectContaining({ since: localDayBound('2026-06-01', false) }),
    );
    expect(localDayBound('2026-06-01', false)).toBe(new Date(2026, 5, 1).toISOString());
    expect(localDayBound('2026-06-01', false)).not.toContain('+');
  });

  it('setRange expands the end day to an end-of-day bound', async () => {
    const { cmp, listAuditLog } = await setup();
    listAuditLog.mockClear();
    cmp.setRange({ from: '', to: '2026-06-30' });
    expect(listAuditLog).toHaveBeenCalledWith(
      expect.objectContaining({ until: localDayBound('2026-06-30', true) }),
    );
    expect(localDayBound('2026-06-30', true)).toBe(new Date(2026, 5, 30, 23, 59, 59, 999).toISOString());
  });

  it('omits empty date bounds (undefined, not the T-suffixed string)', async () => {
    const { listAuditLog } = await setup();
    expect(listAuditLog).toHaveBeenCalledWith(
      expect.objectContaining({ since: undefined, until: undefined, action: undefined, actor: undefined }),
    );
  });

  it('resetFilters clears every filter and reloads', async () => {
    const { cmp, listAuditLog } = await setup();
    cmp.setAction('login');
    cmp.setActor('kc|bob');
    cmp.setRange({ from: '2026-06-01', to: '2026-06-30' });
    expect(cmp.activeFilterCount()).toBe(3);
    listAuditLog.mockClear();
    cmp.resetFilters();
    expect(cmp.activeFilterCount()).toBe(0);
    expect(listAuditLog).toHaveBeenLastCalledWith(
      expect.objectContaining({
        action: undefined,
        actor: undefined,
        since: undefined,
        until: undefined,
      }),
    );
  });

  it('activeFilterCount counts the period chip once', async () => {
    const { cmp } = await setup();
    expect(cmp.activeFilterCount()).toBe(0);
    cmp.setRange({ from: '2026-06-01', to: '' });
    expect(cmp.activeFilterCount()).toBe(1);
    cmp.setRange({ from: '', to: '2026-06-30' });
    expect(cmp.activeFilterCount()).toBe(1);
    cmp.setRange({ from: '2026-06-01', to: '2026-06-30' });
    expect(cmp.activeFilterCount()).toBe(1);
  });

  it('exposes the full action catalog as filter options', async () => {
    const { cmp } = await setup();
    const opts = cmp.actionOptions();
    const values = opts.map((o) => o.value);
    expect(values).toContain('login');
    expect(values).toContain('budget_move_fiscal_year');
    expect(opts.length).toBeGreaterThan(20);
  });

  it('loadMore appends the next page using the before cursor', async () => {
    const second: AuditPage = { items: [entry(2)], nextCursor: null, hasMore: false };
    const listAuditLog = jest
      .fn()
      .mockReturnValueOnce(of<AuditPage>({ items: [entry(1)], nextCursor: 1, hasMore: true }))
      .mockReturnValueOnce(of(second));
    const { cmp } = await setup({ listAuditLog });
    expect(cmp.entries().map((e) => e.id)).toEqual([1]);
    expect(cmp.hasMore()).toBe(true);

    cmp.loadMore();
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ before: 1 }));
    expect(cmp.entries().map((e) => e.id)).toEqual([1, 2]);
    expect(cmp.hasMore()).toBe(false);
  });

  /** hasMore is true while nextCursor is null, so before falls back to undefined. */
  it('loadMore sends before: undefined when the cursor is null but more remain', async () => {
    const listAuditLog = jest
      .fn()
      .mockReturnValueOnce(of<AuditPage>({ items: [entry(1)], nextCursor: null, hasMore: true }))
      .mockReturnValueOnce(of<AuditPage>({ items: [entry(2)], nextCursor: null, hasMore: false }));
    const { cmp } = await setup({ listAuditLog });
    cmp.loadMore();
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ before: undefined }));
    expect(cmp.entries().map((e) => e.id)).toEqual([1, 2]);
  });

  it('loadMore is a no-op when there are no more entries', async () => {
    const { cmp, listAuditLog } = await setup({
      page: { items: [entry(1)], nextCursor: null, hasMore: false },
    });
    listAuditLog.mockClear();
    cmp.loadMore();
    expect(listAuditLog).not.toHaveBeenCalled();
  });

  /**
   * The first call from the constructor reload hangs, and a filter change must not fire a second. A
   * filter setter triggers reload and load(true), but the loading guard holds.
   */
  /** A filter or a search cancels the request in flight; "Mehr laden" waits for it. */
  it('cancels the load in flight for a new filter and skips a further page while loading', async () => {
    const first = new Subject<AuditPage>();
    const second = new Subject<AuditPage>();
    const listAuditLog = jest
      .fn()
      .mockReturnValueOnce(first.asObservable())
      .mockReturnValueOnce(second.asObservable());
    const { cmp } = await setup({ listAuditLog });
    expect(cmp.loading()).toBe(true);
    expect(listAuditLog).toHaveBeenCalledTimes(1);
    cmp.setAction('login');
    expect(listAuditLog).toHaveBeenCalledTimes(2);
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ action: 'login' }));
    expect(first.observed).toBe(false);
    cmp.loadMore();
    expect(listAuditLog).toHaveBeenCalledTimes(2);
    second.next({ items: [], nextCursor: null, hasMore: false });
    second.complete();
    expect(cmp.loading()).toBe(false);
  });

  it('asks for one further page while that page loads', async () => {
    const { cmp, listAuditLog } = await setup({
      page: { items: [entry(2)], nextCursor: 2, hasMore: true },
    });
    const pending = new Subject<AuditPage>();
    listAuditLog.mockClear();
    listAuditLog.mockReturnValue(pending.asObservable());
    cmp.loadMore();
    cmp.loadMore();
    expect(listAuditLog).toHaveBeenCalledTimes(1);
    expect(listAuditLog).toHaveBeenCalledWith(expect.objectContaining({ before: 2 }));
  });

  it('flags a load error and shows the alert', async () => {
    const { cmp, fixture } = await setup({
      listAuditLog: jest.fn(() => throwError(() => new Error('nope'))),
    });
    expect(cmp.loadError()).toBe(true);
    expect(cmp.loading()).toBe(false);
    fixture.detectChanges();
    expect(loadErrorToast()).not.toBeNull();
  });

  it('"Erneut versuchen" loads the first page again, or the next page after a failed one', async () => {
    const listAuditLog = jest
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('nope')))
      .mockReturnValueOnce(of<AuditPage>({ items: [entry(1)], nextCursor: 1, hasMore: true }))
      .mockReturnValueOnce(throwError(() => new Error('nope')))
      .mockReturnValueOnce(of<AuditPage>({ items: [entry(2)], nextCursor: null, hasMore: false }));
    const { cmp, fixture } = await setup({ listAuditLog });
    fixture.detectChanges();
    retryLoadError();
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ before: undefined }));
    expect(cmp.entries().map((e) => e.id)).toEqual([1]);
    cmp.loadMore();
    expect(cmp.loadError()).toBe(true);
    cmp.retry();
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ before: 1 }));
    expect(cmp.entries().map((e) => e.id)).toEqual([1, 2]);
    expect(cmp.loadError()).toBe(false);
  });

  it('toggle opens then closes a single entry', async () => {
    const { cmp } = await setup();
    expect(cmp.isOpen(1)).toBe(false);
    cmp.toggle(1);
    expect(cmp.isOpen(1)).toBe(true);
    cmp.toggle(1);
    expect(cmp.isOpen(1)).toBe(false);
  });

  it('actionLabel localizes known actions and echoes unknown ones', async () => {
    const { cmp } = await setup();
    expect(cmp.actionLabel('status_change')).toBe('Statuswechsel');
    expect(cmp.actionLabel('made_up_action')).toBe('made_up_action');
  });

  /** The label never falls back to the raw key. */
  it('mirrors the backend action catalog and labels every action in de and en', async () => {
    expect([...AUDIT_ACTIONS].sort()).toEqual([...BACKEND_AUDIT_ACTIONS].sort());
    for (const locale of ['de', 'en']) {
      localStorage.setItem('ap.locale', locale);
      TestBed.resetTestingModule();
      const { cmp } = await setup();
      for (const action of AUDIT_ACTIONS) {
        expect(cmp.actionLabel(action)).not.toBe(action);
      }
    }
  });

  it('labels and links the target types of the recorded actions', async () => {
    localStorage.setItem('ap.locale', 'de');
    const { cmp } = await setup();
    expect(cmp.targetTypeLabel('fiscal_year')).toBe('Haushaltsjahr');
    expect(cmp.targetTypeLabel('protocol')).toBe('Protokoll');
    expect(cmp.targetTypeLabel('comment')).toBe('Kommentar');
    expect(cmp.targetTypeLabel('meeting')).toBe('Sitzung');
    expect(cmp.targetLink(entry(2, { targetType: 'meeting', targetId: 'm-1' }))).toEqual([
      '/meetings',
      'm-1',
    ]);
  });

  it('targetTypeLabel localizes known types and echoes unknown ones', async () => {
    const { cmp } = await setup();
    expect(cmp.targetTypeLabel('gremium')).toBe('Gremium');
    expect(cmp.targetTypeLabel('export')).toBe('Export');
    expect(cmp.targetTypeLabel('backup')).toBe('Sicherung');
    expect(cmp.targetTypeLabel('made_up_type')).toBe('made_up_type');
  });

  /** The guest settings live on the deadlines admin page. */
  it('targetLink resolves a route per target type', async () => {
    const { cmp } = await setup();
    expect(cmp.targetLink(entry(1, { targetType: 'application', targetId: 'a-9' }))).toEqual([
      '/applications',
      'a-9',
    ]);
    expect(cmp.targetLink(entry(1, { targetType: 'vote', targetId: 'v-9' }))).toEqual([
      '/voting',
      'v-9',
    ]);
    expect(cmp.targetLink(entry(1, { targetType: 'gremium', targetId: 'g-9' }))).toEqual([
      '/admin/committees',
    ]);
    expect(cmp.targetLink(entry(1, { targetType: 'budget_expense', targetId: 'e-9' }))).toEqual([
      '/expenses',
    ]);
    expect(cmp.targetLink(entry(1, { targetType: 'invoice', targetId: 'i-9' }))).toEqual([
      '/invoices',
    ]);
    expect(
      cmp.targetLink(entry(1, { targetType: 'guest_application_settings', targetId: '1' })),
    ).toEqual(['/admin/deadlines']);
    expect(cmp.targetTypeLabel('guest_application_settings')).toBe('Anträge ohne Konto');
    expect(cmp.targetTypeLabel('meeting_settings')).toBe('Sitzung eröffnen');
  });

  it('targetLink resolves the admin-list routes for the remaining target types', async () => {
    const { cmp } = await setup();
    const cases: [string, string[]][] = [
      ['application_type', ['/admin/forms']],
      ['role', ['/admin/roles']],
      ['role_assignment', ['/admin/users']],
      ['principal', ['/admin/users']],
      ['group_mapping', ['/admin/users']],
      ['webhook', ['/admin/webhooks']],
      ['site_config', ['/admin/branding']],
      ['budget', ['/budget']],
      ['budget_allocation', ['/budget']],
      ['budget_transfer', ['/budget']],
      ['fiscal_year', ['/budget']],
      ['flow', ['/admin/flow']],
      ['form', ['/admin/forms', 'x-1']],
      ['cd_variant', ['/admin/cd-variants']],
      ['notification_settings', ['/admin/notifications']],
      ['backup', ['/admin/backups']],
      ['erasure_request', ['/admin/privacy']],
      ['oauth_token', ['/admin/oauth-grants']],
      ['meeting_delegation', ['/admin/delegations']],
      ['delegation_substitute', ['/admin/delegations']],
    ];
    for (const [type, route] of cases) {
      expect(cmp.targetLink(entry(1, { targetType: type, targetId: 'x-1' }))).toEqual(route);
    }
  });

  it('targetLink returns null when there is no target', async () => {
    const { cmp } = await setup();
    expect(cmp.targetLink(entry(1, { targetType: null, targetId: null }))).toBeNull();
    expect(cmp.targetLink(entry(1, { targetType: 'application', targetId: null }))).toBeNull();
  });

  it('targetLink returns null for a target type without a registered route', async () => {
    const { cmp } = await setup();
    expect(cmp.targetLink(entry(1, { targetType: 'mystery', targetId: 'm-1' }))).toBeNull();
  });

  it('renders an "open target" link in the details when a route exists', async () => {
    const { fixture } = await setup({
      page: {
        items: [entry(1, { targetType: 'application', targetId: 'a-1' })],
        nextCursor: null,
        hasMore: false,
      },
    });
    entryToggle().click();
    fixture.detectChanges();
    const link = screen.getByRole('link');
    expect(link.getAttribute('href')).toBe('/applications/a-1');
  });

  it('targetText falls back to the localized type and a readable id', async () => {
    const { cmp } = await setup();
    expect(cmp.targetText(entry(1, { targetLabel: null }))).toBe('Benutzer · p-1');
    expect(
      cmp.targetText(entry(1, { action: 'config_change', targetType: 'flow', targetId: 'global', targetLabel: null })),
    ).toBe('Ablauf · global');
    expect(
      cmp.targetText(entry(1, { action: 'export', targetType: 'export', targetId: 'antraege.csv', targetLabel: null })),
    ).toContain('antraege.csv');
  });

  it('shows the resolved form name and never the raw application-type UUID', async () => {
    await setup({
      page: {
        items: [
          entry(1, {
            action: 'config_change',
            targetType: 'form',
            targetId: TYPE_UUID,
            targetLabel: 'Finanzantrag',
          }),
        ],
        nextCursor: null,
        hasMore: false,
      },
    });
    expect(screen.getByText(/ · Formular · Finanzantrag$/)).toBeInTheDocument();
    expect(screen.queryByText(new RegExp(TYPE_UUID))).not.toBeInTheDocument();
  });

  it('drops a UUID target id from the row but keeps it in the details', async () => {
    const { fixture } = await setup({
      page: {
        items: [
          entry(1, {
            action: 'config_change',
            targetType: 'form',
            targetId: TYPE_UUID,
            targetLabel: null,
          }),
        ],
        nextCursor: null,
        hasMore: false,
      },
    });
    expect(screen.getByText(/ · Formular$/)).toBeInTheDocument();
    expect(screen.queryByText(new RegExp(TYPE_UUID))).not.toBeInTheDocument();
    entryToggle().click();
    fixture.detectChanges();
    expect(screen.getByText(new RegExp(TYPE_UUID))).toBeInTheDocument();
  });

  it('shows the target id in the details even without a target type', async () => {
    const { fixture } = await setup({
      page: {
        items: [entry(1, { targetType: null, targetId: TYPE_UUID })],
        nextCursor: null,
        hasMore: false,
      },
    });
    entryToggle().click();
    fixture.detectChanges();
    expect(screen.getByText(new RegExp(TYPE_UUID))).toBeInTheDocument();
  });

  it('targetText uses the type alone, the id alone, or a dash', async () => {
    const { cmp } = await setup();
    expect(cmp.targetText(entry(1, { targetType: 'principal', targetId: null }))).toBe('Benutzer');
    expect(cmp.targetText(entry(1, { targetType: null, targetId: 'only-id' }))).toBe('only-id');
    expect(cmp.targetText(entry(1, { targetType: null, targetId: null }))).toBe('—');
  });

  it('actorLabel resolves the actor name, then the sub, then "System"', async () => {
    const { cmp } = await setup();
    expect(cmp.actorLabel(entry(1))).toBe('Root Admin');
    expect(cmp.actorLabel(entry(1, { actorName: null }))).toBe('kc|root');
    expect(cmp.actorLabel(entry(1, { actorName: null, actor: null }))).toBe('System');
  });

  it('dataRows stringifies primitives and JSON-encodes objects', async () => {
    const { cmp } = await setup();
    const rows = cmp
      .dataRows(entry(1, { data: { count: 3, flag: true, nested: { a: 1 }, note: 'hi' } }))
      .map((r) => [r.label, r.value]);
    expect(rows).toContainEqual(['count', '3']);
    expect(rows).toContainEqual(['flag', 'true']);
    expect(rows).toContainEqual(['nested', '{"a":1}']);
    expect(rows).toContainEqual(['note', 'hi']);
  });

  it('dataRows labels known keys and leaves the revision id to the target line', async () => {
    localStorage.setItem('ap.locale', 'de');
    const { cmp } = await setup();
    const rows = cmp.dataRows(entry(1, { data: { revisionId: 'rev-12', version: 12, other: 'x' } }));
    expect(rows).toEqual([
      { key: 'version', label: 'Revision', value: '12', known: true },
      { key: 'other', label: 'other', value: 'x', known: false },
    ]);
  });

  it('dataRows yields an empty list when data is null/absent', async () => {
    const { cmp } = await setup();
    expect(cmp.dataRows(entry(1, { data: null as unknown as Record<string, unknown> }))).toEqual([]);
  });

  it('shows the newest stored check: intact, when, trigger and entries', async () => {
    const { cmp, container } = await setup();
    const v = cmp.verifyView();
    expect(v?.kind).toBe('ok');
    expect(v?.title).toBe('Audit-Kette intakt');
    expect(v?.sub).toContain('Zuletzt geprüft am 07.06.2026');
    expect(v?.sub).toContain('nächtliche Prüfung');
    expect(v?.sub).toContain('18.412 Einträge');
    expect(container.querySelector('.al__verify')).toHaveClass('al__verify--ok');
  });

  it('shows a broken chain as an error with the entry of the break', async () => {
    const { cmp } = await setup({
      latest: jest.fn(() => of({ ...CHECK, valid: false, brokenAt: 9, reason: 'hash_mismatch' })),
    });
    expect(cmp.verifyView()?.kind).toBe('error');
    expect(cmp.verifyView()?.title).toBe('Audit-Kette unterbrochen');
    expect(cmp.verifyView()?.sub).toMatch(/^Bruch bei Eintrag 9 · /);
  });

  it('says "not checked yet" before the first check', async () => {
    const never = await setup({ latest: jest.fn(() => of(null)) });
    expect(never.cmp.verifyView()).toEqual({ kind: 'muted', title: 'Audit-Kette noch nicht geprüft', sub: '' });
  });

  it('says "unknown" when the read of the check fails', async () => {
    const { cmp } = await setup({ latest: jest.fn(() => throwError(() => new Error('x'))) });
    expect(cmp.verifyView()?.title).toBe('Zustand der Audit-Kette unbekannt');
  });

  it('shows a placeholder while the check loads', async () => {
    const { cmp, container } = await setup({ latest: jest.fn(() => new Subject()) });
    expect(cmp.verifyView()).toBeNull();
    expect(container.querySelector('.al__verifySkel')).not.toBeNull();
  });

  it('"Jetzt prüfen" checks the chain and shows the new result', async () => {
    const { api, toast, cmp } = await setup();
    await userEvent.click(screen.getByRole('button', { name: /Jetzt prüfen/ }));
    expect(api.runAuditVerification).toHaveBeenCalled();
    expect(cmp.verifyView()?.sub).toContain('manuelle Prüfung');
    expect(toast.success).toHaveBeenCalledWith('Audit-Kette geprüft: intakt.');
    expect(cmp.verifying()).toBe(false);
  });

  it('toasts a broken result of "Jetzt prüfen"', async () => {
    const { toast, cmp } = await setup({
      run: jest.fn(() => of({ ...CHECK, valid: false, brokenAt: 3 })),
    });
    cmp.runVerify();
    expect(toast.success).toHaveBeenCalledWith('Audit-Kette geprüft: unterbrochen.');
  });

  it.each([
    [409, 'Es läuft schon eine Prüfung. Versuche es später noch einmal.'],
    [429, 'Die nächste Prüfung ist erst in einigen Minuten möglich.'],
    [500, 'Die Prüfung ist fehlgeschlagen.'],
  ])('names the reason when "Jetzt prüfen" answers %s', async (status, text) => {
    const { toast, cmp } = await setup({ run: jest.fn(() => throwError(() => ({ status }))) });
    cmp.runVerify();
    expect(toast.error).toHaveBeenCalledWith(text);
    expect(cmp.verifying()).toBe(false);
  });

  it('ignores a second "Jetzt prüfen" while one runs', async () => {
    const run = jest.fn(() => new Subject());
    const { cmp } = await setup({ run });
    cmp.runVerify();
    cmp.runVerify();
    expect(run).toHaveBeenCalledTimes(1);
  });

  it('hides "Jetzt prüfen" without audit.verify', async () => {
    await setup({ perms: ['audit.read'] });
    expect(screen.queryByRole('button', { name: /Jetzt prüfen/ })).toBeNull();
  });

  /**
   * An actor without a name shows its sub. "Zurücksetzen" shows while a filter is set and clears
   * them all.
   */
  it('filters through the action and actor chips', async () => {
    const { listAuditLog, cmp } = await setup({ actors: [{ sub: 'kc|a', name: 'Alice' }, { sub: 'kc|b', name: null }] });
    expect(cmp.actionChip()).toBe('Aktion');
    await userEvent.click(screen.getByRole('button', { name: 'Aktion' }));
    await userEvent.click(screen.getByRole('option', { name: 'Statuswechsel' }));
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ action: 'status_change' }));
    expect(cmp.actionChip()).toBe('Aktion: Statuswechsel');
    await userEvent.click(screen.getByRole('button', { name: 'Akteur' }));
    expect(screen.getByRole('option', { name: 'kc|b' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('option', { name: 'Alice' }));
    expect(listAuditLog).toHaveBeenLastCalledWith(expect.objectContaining({ actor: 'kc|a' }));
    expect(cmp.actorChip()).toBe('Akteur: Alice');
    await userEvent.click(screen.getByRole('button', { name: 'Zurücksetzen' }));
    expect(cmp.activeFilterCount()).toBe(0);
    expect(screen.queryByRole('button', { name: 'Zurücksetzen' })).toBeNull();
  });

  /** The page has one "Zeitraum" chip like the finance pages, and no native date inputs. */
  it('filters by a period through the shared range chip', async () => {
    const { listAuditLog, fixture } = await setup();
    expect(fixture.nativeElement.querySelector('input[type=date]')).toBeNull();
    expect(screen.getByRole('button', { name: /Zeitraum/ })).toBeInTheDocument();
    const cmp = fixture.componentInstance as Cmp;
    cmp.setRange({ from: '2026-06-01', to: '2026-06-30' });
    fixture.detectChanges();
    expect(listAuditLog).toHaveBeenLastCalledWith(
      expect.objectContaining({
        since: localDayBound('2026-06-01', false),
        until: localDayBound('2026-06-30', true),
      }),
    );
  });

  it('observes the sentinel and loads more when it intersects', async () => {
    let trigger = null as ((entries: { isIntersecting: boolean }[]) => void) | null;
    const disconnect = jest.fn();
    const observe = jest.fn();
    class IOStub {
      constructor(cb: (entries: { isIntersecting: boolean }[]) => void) {
        trigger = cb;
      }
      observe = observe;
      disconnect = disconnect;
    }
    const original = (globalThis as { IntersectionObserver?: unknown }).IntersectionObserver;
    (globalThis as { IntersectionObserver?: unknown }).IntersectionObserver =
      IOStub as unknown as typeof IntersectionObserver;

    const second: AuditPage = { items: [entry(2)], nextCursor: null, hasMore: false };
    const listAuditLog = jest
      .fn()
      .mockReturnValueOnce(of<AuditPage>({ items: [entry(1)], nextCursor: 1, hasMore: true }))
      .mockReturnValueOnce(of(second));
    const { cmp } = await setup({ listAuditLog });

    expect(observe).toHaveBeenCalled();
    trigger?.([{ isIntersecting: false }]);
    expect(listAuditLog).toHaveBeenCalledTimes(1);
    trigger?.([{ isIntersecting: true }]);
    expect(listAuditLog).toHaveBeenCalledTimes(2);
    expect(cmp.entries().map((e) => e.id)).toEqual([1, 2]);

    (globalThis as { IntersectionObserver?: unknown }).IntersectionObserver = original;
  });

  it('shows the search-off face when a filter finds no entry', async () => {
    const { cmp } = await setup({ page: { items: [], nextCursor: null, hasMore: false } });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rows = () => (cmp as any).rows();
    expect(rows()).toEqual(expect.objectContaining({ state: 'empty', icon: 'clipcheck' }));
    cmp.setAction('login');
    expect(rows()).toEqual(expect.objectContaining({ state: 'empty', icon: 'searchOff' }));
  });
});
