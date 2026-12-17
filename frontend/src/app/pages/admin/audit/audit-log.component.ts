import { ExpandRowComponent } from '@shared/ui/expand-row/expand-row.component';
import { LoadMoreComponent } from '@shared/ui/load-more/load-more.component';
import { ButtonGroupComponent, MetaLineComponent, FactsComponent } from '@stupa-makers/ui-kit';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ConfigDiffComponent,
  ConfirmDialogComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  filterChipText,
  IconComponent,
  type ListRow,
  type LoadState as ScreenLoadState,
  RangeChipComponent,
  type RangeValue,
  SearchPillComponent,
  SkeletonComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenIntroDirective,
  ScreenListFootDirective,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import { checkedAt, formatCount, triggerLabel } from '../admin-health/admin-health.util';
import type {
  AuditActor,
  AuditEntry,
  AuditVerification,
  ConfigRevisionDiff,
} from '../admin.models';
import { debounced } from '@shared/debounced';
import { expandSet } from '@shared/expand-set';
import type { Subscription } from 'rxjs';
import { searchWords, textsMatch } from '../list-search';
import type { LoadState } from '@shared/forms/settings-form';
import { LoadStateComponent } from '@shared/ui/load-state/load-state.component';

const PAGE_SIZE = 50;

/**
 * A UUID target id. Such an id says nothing to a reader, so the row leaves it out. A
 * readable id — `global`, `1`, an export file name — stays.
 */
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Audit action types. The list mirrors `AuditAction` in
 * `backend/app/modules/audit/actions.py`, and a spec compares the two. It fills the action
 * filter. Each action has a label `admin.audit.action.<key>`. Without a label, the view
 * shows the raw action key.
 *
 * - `attachment_upload` covers the application upload and the draft upload of the wizard.
 * - `vote_branch_blocked` marks an application that a person must move.
 * - A poll has its own create and update actions; open, close and cancel reuse the vote
 *   actions.
 * - The guest actions of a public meeting record only the ids of the guests, never their
 *   names.
 */
export const AUDIT_ACTIONS = [
  'login',
  'status_change',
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
  'pii_export',
  'anonymization',
  'erasure_requested',
  'erasure_executed',
  'erasure_rejected',
  'principal_erased',
  'principal_merge',
  'principal_access_revoke',
  'retention_anonymize',
  'webhook_config',
  'attachment_upload',
  'attachment_quarantine',
  'attachment_delete',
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
  'application_delete',
  'comment_update',
  'comment_delete',
  'protocol_delete',
  'protocol_finalize',
  'protocol_publication',
  'protocol_draft_mail',
  'protocol_send',
  'protocol_approval',
  'protocol_reopen',
  'vote_delete',
  'vote_open',
  'vote_close',
  'vote_cancel',
  'vote_branch_blocked',
  'vote_lot_drawn',
  'poll_created',
  'poll_updated',
  'meeting_create',
  'meeting_update',
  'meeting_delete',
  'agenda_item_add',
  'agenda_item_update',
  'agenda_item_remove',
  'agenda_reorder',
  'agenda_item_done',
  'agenda_item_reopened',
  'attendance_set',
  'attendance_reset',
  'protokollant_handover',
  'meeting_public_join_changed',
  'meeting_join_code_rotated',
  'guest_admitted',
  'guest_rejected',
  'guest_removed',
  'guest_renamed',
  'guest_admit_all',
  'budget_node_create',
  'budget_node_update',
  'budget_node_delete',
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
  'backup_create',
  'backup_delete',
  'backup_export',
  'backup_import',
  'backup_restore',
  'team_info_update',
  'team_notify',
  'team_info_update',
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
] as const;

/** Target type to router target: the detail page or the admin list that owns the target. */
const TARGET_ROUTES: Record<string, (id: string) => readonly string[]> = {
  application: (id) => ['/applications', id],
  vote: (id) => ['/voting', id],
  meeting: (id) => ['/meetings', id],
  team: () => ['/admin/teams'],
  application_type: () => ['/admin/forms'],
  role: () => ['/admin/roles'],
  role_assignment: () => ['/admin/users'],
  principal: () => ['/admin/users'],
  group_mapping: () => ['/admin/users'],
  webhook: () => ['/admin/webhooks'],
  site_config: () => ['/admin/branding'],
  guest_application_settings: () => ['/admin/deadlines'],
  meeting_settings: () => ['/admin/deadlines'],
  ui_translation: () => ['/admin/translations'],
  ui_language: () => ['/admin/translations'],
  budget: () => ['/budget'],
  budget_allocation: () => ['/budget'],
  budget_transfer: () => ['/budget'],
  budget_expense: () => ['/expenses'],
  invoice: () => ['/invoices'],
  fiscal_year: () => ['/budget'],
  flow: () => ['/admin/flow'],
  /** A form target carries the id of its type. */
  form: (id) => ['/admin/forms', id],
  cd_variant: () => ['/admin/cd-variants'],
  notification_settings: () => ['/admin/notifications'],
  backup: () => ['/admin/backups'],
  erasure_request: () => ['/admin/privacy'],
  oauth_token: () => ['/admin/oauth-grants'],
  meeting_delegation: () => ['/admin/delegations'],
  delegation_substitute: () => ['/admin/delegations'],
};


/**
 * Data keys with a label of their own. `version` is the revision of a config change or
 * the data version of an application.
 */
const DATA_LABELS: Readonly<Record<string, TranslationKey>> = {
  version: 'admin.audit.data.version',
};

/** Data keys that the details show in the target line, not as a data row. */
const TARGET_KEYS = new Set(['revisionId']);

/** One data row of the details. A known key has a label; any other key shows as code. */
export interface AuditDataRow {
  readonly key: string;
  readonly label: string;
  readonly value: string;
  readonly known: boolean;
}

/** The state of the chain check at the top of the page. */
type VerifyState =
  | { readonly status: 'loading' }
  | { readonly status: 'stored'; readonly check: AuditVerification }
  | { readonly status: 'never' }
  | { readonly status: 'error' };

/**
 * The audit log.
 *
 * - The chain check at the top: "Audit-Kette intakt" or "unterbrochen" as coloured text,
 *   when the newest stored check ran, its trigger and the number of entries
 *   (`GET /admin/audit/verify/latest`). "Jetzt prüfen" (`org.audit.view`) checks the chain
 *   now and stores the result (`POST /admin/audit/verify`; 409 while a check runs, 429
 *   inside the cooldown).
 * - Filters: Aktion, Akteur (app menus), Von and Bis (dates).
 * - One row per entry: time, action, actor, target. A row opens its details: action,
 *   target (with the revision of a config change), actor, the data, the config diff of
 *   a config change as one compact code block (`-` old, `+` new), "Ziel öffnen" and
 *   "Zurücknehmen" (`org.audit.revert`, only where the server marks the entry revertable).
 * - Keyset paging over the `before` cursor: a sentinel loads more on scroll, "Mehr
 *   laden" is the fallback.
 */
@Component({
  selector: 'app-audit-log',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FactsComponent,
    MetaLineComponent,
    LoadStateComponent,
    ExpandRowComponent,
    LoadMoreComponent,
    RouterLink,
    TranslatePipe,
    LocalizedDatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    ConfigDiffComponent,
    ConfirmDialogComponent,
    IconComponent,
    FilterSelectComponent,
    SkeletonComponent,
    RangeChipComponent,
    RecordsScreenComponent,
    ScreenFiltersDirective,
    ScreenIntroDirective,
    ScreenListFootDirective,
    ScreenRecordDirective,
    ScreenSearchDirective,
    SearchPillComponent,
  ],
  templateUrl: './audit-log.component.html',
  styleUrl: './audit-log.component.scss',
})
export class AuditLogComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);

  protected readonly entries = signal<readonly AuditEntry[]>([]);
  protected readonly actors = signal<readonly AuditActor[]>([]);
  protected readonly cursor = signal<number | null>(null);
  protected readonly hasMore = signal(false);
  protected readonly loading = signal(false);
  protected readonly loadError = signal(false);
  /**
   * The rows of the records screen (spec github.com/STUPA-MAKERS/ui-kit:002257). The first page loads as skeleton rows; a
   * later page loads inside the list, so the rows stay ready. A failed later page keeps the rows
   * (`keepOnError` while entries show); a failed first page shows the face (spec github.com/STUPA-MAKERS/ui-kit:002405).
   */
  protected readonly rows = computed<ScreenLoadState<readonly ListRow[]>>(() => {
    const entries = this.entries();
    if (this.loading() && !entries.length) return { state: 'loading' };
    if (this.loadError())
      return {
        state: 'error',
        message: this.i18n.translate('admin.audit.error'),
        retry: () => this.retry(),
      };
    return entries.length
      ? { state: 'ready', data: entries.map((e) => ({ id: String(e.id), title: e.action })) }
      : {
          state: 'empty',
          icon: this.activeFilterCount() || this.query() ? 'searchOff' : 'clipcheck',
          heading: this.i18n.translate(this.query() ? 'admin.list.noHits' : 'admin.audit.empty'),
        };
  });
  /** The entries by the id of their row. */
  private readonly byId = computed(
    () => new Map(this.entries().map((e) => [String(e.id), e] as const)),
  );
  /** A further page loads, for "Mehr laden". */
  protected readonly loadingMore = computed(() => this.loading() && this.entries().length > 0);
  /** Ids of the expanded entries. Their detail area is visible. */
  protected readonly open = expandSet<number>();

  /** The `org.audit.revert` permission as a front-end gate. The backend stays authoritative. The
   *  value is reactive because the principal loads asynchronously. */
  protected readonly canRevert = computed(() => this.auth.can('org.audit.revert'));
  /** "Jetzt prüfen" needs `org.audit.view`. */
  protected readonly canVerify = computed(() => this.auth.can('org.audit.view'));
  /** Loaded config diffs per `revisionId`. A `null` value means the diff still loads. */
  protected readonly diffs = signal<ReadonlyMap<string, ConfigRevisionDiff | null>>(
    new Map(),
  );
  /** The revisions whose diff failed to load. */
  private readonly diffFailed = signal<ReadonlySet<string>>(new Set());
  /** The entry whose revert the user confirms now. */
  protected readonly confirmRevert = signal<AuditEntry | null>(null);
  protected readonly reverting = signal(false);

  /** The newest stored chain check. */
  protected readonly verify = signal<VerifyState>({ status: 'loading' });
  protected readonly verifying = signal(false);

  protected readonly action = signal('');
  /** The text in the search pill (spec 002690). The server searches it as `q` (spec 002693). */
  protected readonly searchText = signal('');
  /** The search of the last load. */
  private readonly query = signal('');
  /**
   * The hits for the pill while a search is set: the loaded entries once no page follows. The
   * list pages by keyset and has no total, so a search with more pages shows no number.
   */
  protected readonly hits = computed(() =>
    this.query() && !this.loading() && !this.hasMore() ? this.entries().length : null,
  );
  /** A typed search loads page one after a short pause. */
  private readonly searchLater = debounced(() => this.runSearch());
  /** The request in flight; a new search or filter cancels it. */
  private pending?: Subscription;
  protected readonly actor = signal('');
  protected readonly since = signal('');
  protected readonly until = signal('');

  protected readonly actionOptions = computed<FilterSelectOption[]>(() => [
    { value: '', label: this.i18n.translate('admin.audit.filter.allActions') },
    ...AUDIT_ACTIONS.map((a) => ({ value: a, label: this.actionLabel(a) })),
  ]);
  protected readonly actorOptions = computed<FilterSelectOption[]>(() => [
    { value: '', label: this.i18n.translate('admin.audit.filter.allActors') },
    ...this.actors().map((a) => ({ value: a.sub, label: a.name || a.sub })),
  ]);
  /** "Aktion: Alle Aktionen" or "Aktion: <label>". */
  protected readonly actionChip = computed(() =>
    this.chipText('admin.audit.filter.action', this.actionOptions(), this.action()),
  );
  protected readonly actorChip = computed(() =>
    this.chipText('admin.audit.filter.actor', this.actorOptions(), this.actor()),
  );
  /** One per chip: the "Zeitraum" chip counts once, also when both days are set. */
  protected readonly activeFilterCount = computed(
    () =>
      (this.action() ? 1 : 0) +
      (this.actor() ? 1 : 0) +
      (this.since() || this.until() ? 1 : 0),
  );

  /** The title and the line of the chain check. */
  protected readonly verifyView = computed(() => {
    const state = this.verify();
    if (state.status === 'loading') return null;
    if (state.status === 'never') {
      return { kind: 'muted', title: this.i18n.translate('admin.health.audit.never'), sub: '' };
    }
    if (state.status === 'error') {
      return { kind: 'muted', title: this.i18n.translate('admin.health.audit.failed'), sub: '' };
    }
    const check = state.check;
    const at = new Intl.DateTimeFormat(this.i18n.formatLocale(), {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(new Date(checkedAt(check)));
    const parts = [
      ...(check.brokenAt != null
        ? [this.i18n.translate('admin.health.audit.brokenAt', { id: check.brokenAt })]
        : []),
      this.i18n.translate('admin.audit.verify.checkedOn', { when: at }),
      triggerLabel(check.trigger, this.i18n),
      this.i18n.translate('admin.health.entries', { count: formatCount(check.checked, this.i18n) }),
    ];
    return check.valid
      ? { kind: 'ok', title: this.i18n.translate('admin.health.audit.ok'), sub: parts.join(' · ') }
      : { kind: 'error', title: this.i18n.translate('admin.health.audit.broken'), sub: parts.join(' · ') };
  });


  constructor() {
    this.api.listAuditActors().subscribe({
      next: (a) => this.actors.set(a),
      error: () => this.actors.set([]),
    });
    this.api.latestAuditVerification().subscribe({
      next: (check) => this.verify.set(check ? { status: 'stored', check } : { status: 'never' }),
      error: () => this.verify.set({ status: 'error' }),
    });
    this.reload();

  }

  /** The entry of a row of the records screen. */
  protected entryOf(id: string): AuditEntry {
    return this.byId().get(id)!;
  }

  private chipText(label: TranslationKey, options: FilterSelectOption[], value: string): string {
    const hit = value ? options.find((o) => o.value === value) : undefined;
    return filterChipText(this.i18n.translate(label), hit?.label);
  }

  /** Check the chain now. The server stores the result, so the tiles see it too. */
  protected runVerify(): void {
    if (this.verifying()) return;
    this.verifying.set(true);
    this.api.runAuditVerification().subscribe({
      next: (check) => {
        this.verifying.set(false);
        this.verify.set({ status: 'stored', check });
        this.toast.show(
          this.i18n.translate(
            check.valid ? 'admin.audit.verify.done' : 'admin.audit.verify.broken',
          ),
          'success',
        );
      },
      error: (err: { status?: number }) => {
        this.verifying.set(false);
        const key: TranslationKey =
          err?.status === 409
            ? 'admin.audit.verify.running'
            : err?.status === 429
              ? 'admin.audit.verify.cooldown'
              : 'admin.audit.verify.failed';
        this.toast.show(this.i18n.translate(key), 'error');
      },
    });
  }

  /** The pill changed: load again after the pause. */
  protected setSearch(text: string): void {
    this.searchText.set(text);
    this.searchLater();
  }

  /** Enter in the pill: load now. */
  protected runSearch(): void {
    this.searchLater.cancel();
    const q = this.searchText().trim();
    if (q === this.query()) return;
    this.query.set(q);
    this.reload();
  }

  /**
   * The action keys whose label holds every word of the search: the labels live in the
   * frontend, so the page sends these keys with `q` (spec 002693).
   */
  private labelActions(q: string): string[] {
    const words = searchWords(q);
    return words.length
      ? AUDIT_ACTIONS.filter((a) => textsMatch(words, [this.actionLabel(a)]))
      : [];
  }

  protected setAction(v: string): void {
    this.action.set(v);
    this.reload();
  }
  protected setActor(v: string): void {
    this.actor.set(v);
    this.reload();
  }
  /** The period chip: both days at once, like the date ranges of the finance pages. */
  protected setRange(v: RangeValue): void {
    this.since.set(v.from);
    this.until.set(v.to);
    this.reload();
  }
  protected resetFilters(): void {
    this.action.set('');
    this.actor.set('');
    this.since.set('');
    this.until.set('');
    this.reload();
  }

  protected loadMore(): void {
    if (this.hasMore()) this.load(false);
  }

  protected isOpen(id: number): boolean {
    return this.open.has(id);
  }

  protected toggle(id: number): void {
    if (this.open.toggle(id)) {
      const entry = this.entries().find((e) => e.id === id);
      if (entry) this.loadDiff(entry);
    }
  }

  /** The `revisionId` from the `data` payload. Only config changes carry it. */
  protected revisionId(e: AuditEntry): string | null {
    const v = e.data?.['revisionId'];
    return typeof v === 'string' ? v : null;
  }

  /** Offer the revert when the permission is present and the backend marks the entry
   *  revertable. The backend marks a config with a predecessor, a status change and a
   *  reversible budget mutation. */
  protected isRevertable(e: AuditEntry): boolean {
    return this.canRevert() && e.revertable === true;
  }

  /** The loaded diff of the entry. `null` means it loads. `undefined` means no snapshot. */
  protected diffOf(e: AuditEntry): ConfigRevisionDiff | null | undefined {
    const id = this.revisionId(e);
    return id ? this.diffs().get(id) : undefined;
  }

  /** Load the config diff one time, when the user expands the entry. */
  private loadDiff(e: AuditEntry): void {
    const rid = this.revisionId(e);
    if (!rid || this.diffs().has(rid)) return;
    this.diffs.update((m) => new Map(m).set(rid, null));
    this.api.getConfigRevisionDiff(rid).subscribe({
      next: (d) => this.diffs.update((m) => new Map(m).set(rid, d)),
      error: () => {
        this.diffs.update((m) => new Map([...m].filter(([key]) => key !== rid)));
        this.diffFailed.update((failed) => new Set(failed).add(rid));
      },
    });
  }

  /** The load state of the diff of an open entry. */
  protected diffState(e: AuditEntry): LoadState {
    const rid = this.revisionId(e);
    if (this.diffOf(e)) return 'ok';
    return rid && this.diffFailed().has(rid) ? 'error' : 'loading';
  }

  /** The retry of a diff that failed to load. */
  protected retryDiff(e: AuditEntry): void {
    const rid = this.revisionId(e);
    this.diffFailed.update((failed) => new Set([...failed].filter((id) => id !== rid)));
    this.loadDiff(e);
  }

  protected askRevert(e: AuditEntry): void {
    this.confirmRevert.set(e);
  }

  protected doRevert(): void {
    const e = this.confirmRevert();
    if (!e) return;
    this.confirmRevert.set(null);
    this.reverting.set(true);
    this.api.revertAuditEntry(e.id).subscribe({
      next: () => {
        this.reverting.set(false);
        this.toast.show(this.i18n.translate('admin.audit.revert.success'), 'success');
        this.reload();
      },
      error: (err: { status?: number; error?: { code?: string } }) => {
        this.reverting.set(false);
        this.toast.show(this.i18n.translate(this.revertErrorKey(err)), 'error');
      },
    });
  }

  /** Map the 409 error code of the ProblemDetail to a message. Any other error gets the
   *  generic message. */
  private revertErrorKey(err: {
    status?: number;
    error?: { code?: string };
  }): TranslationKey {
    if (err?.status !== 409) return 'admin.audit.revert.error';
    switch (err.error?.code) {
      case 'nothing_to_revert':
        return 'admin.audit.revert.nothingToRevert';
      case 'already_reverted':
        return 'admin.audit.revert.alreadyReverted';
      case 'not_revertable':
        return 'admin.audit.revert.notRevertable';
      case 'stale_revert':
      default:
        return 'admin.audit.revert.conflict';
    }
  }

  /** Load again after a failed load: the next page when entries show, else the first. */
  protected retry(): void {
    if (this.entries().length) this.load(false);
    else this.reload();
  }

  /** After a filter change, drop the list and load again from the newest entry. */
  private reload(): void {
    this.pending?.unsubscribe();
    this.loading.set(false);
    this.entries.set([]);
    this.cursor.set(null);
    this.hasMore.set(false);
    this.open.clear();
    this.load(true);
  }

  /**
   * Day boundaries are local: since starts at 00:00 and until ends at 23:59:59, sent as an aware
   * UTC time.
   */
  private load(reset: boolean): void {
    if (this.loading()) return;
    this.loading.set(true);
    this.loadError.set(false);
    this.pending = this.api
      .listAuditLog({
        limit: PAGE_SIZE,
        before: reset ? undefined : (this.cursor() ?? undefined),
        action: this.action() || undefined,
        actor: this.actor() || undefined,
        since: this.since() ? localDayBound(this.since(), false) : undefined,
        until: this.until() ? localDayBound(this.until(), true) : undefined,
        q: this.query() || undefined,
        labelActions: this.labelActions(this.query()),
      })
      .subscribe({
        next: (page) => {
          this.entries.update((cur) => (reset ? page.items : [...cur, ...page.items]));
          this.cursor.set(page.nextCursor);
          this.hasMore.set(page.hasMore);
          this.loading.set(false);
        },
        error: () => {
          this.loadError.set(true);
          this.loading.set(false);
        },
      });
  }

  /** Localized action label for the rows, the details and the filter options. */
  protected actionLabel(action: string): string {
    const key = `admin.audit.action.${action}`;
    const label = this.i18n.translate(key as TranslationKey);
    return label === key ? action : label;
  }

  /** Localized target type. An unknown type gives the raw key back. */
  protected targetTypeLabel(type: string): string {
    const key = `admin.audit.targetType.${type}`;
    const label = this.i18n.translate(key as TranslationKey);
    return label === key ? type : label;
  }

  /**
   * The target in a row: "Antrag · Zuschuss Sommerfest". The label the backend resolved
   * wins; without it a readable id stands after the type. A UUID stays out of the row,
   * because it tells the reader nothing; the details still show it.
   */
  protected targetText(e: AuditEntry): string {
    const type = e.targetType ? this.targetTypeLabel(e.targetType) : null;
    const id = e.targetId && !UUID_RE.test(e.targetId) ? e.targetId : null;
    const name = e.targetLabel ?? id;
    return [type, name].filter((x): x is string => !!x).join(' · ') || '—';
  }

  /** Router target for the target of the entry, if a page exists for it. */
  protected targetLink(e: AuditEntry): readonly string[] | null {
    if (!e.targetType || !e.targetId) return null;
    return TARGET_ROUTES[e.targetType]?.(e.targetId) ?? null;
  }

  /** The actor of a row: the clear name, the raw sub, or "System". */
  protected actorLabel(e: AuditEntry): string {
    return e.actorName ?? e.actor ?? this.i18n.translate('admin.audit.system');
  }

  /** Actor in the details: "<clear name> · <sub>" when resolved, else the raw sub or system. */
  protected actorDisplay(e: AuditEntry): string {
    if (e.actorName && e.actor) return `${e.actorName} · ${e.actor}`;
    return e.actorName ?? e.actor ?? this.i18n.translate('admin.audit.system');
  }

  /**
   * The `data` content as rows for the details. A known key gets its label; the
   * `revisionId` shows in the target line instead. A UUID value with a known clear name
   * reads as "<name> · <uuid>", else as the raw UUID.
   */
  protected dataRows(e: AuditEntry): AuditDataRow[] {
    const resolved = e.resolvedIds ?? {};
    const fmt = (v: unknown): string => {
      if (typeof v === 'string' && resolved[v]) return `${resolved[v]} · ${v}`;
      return v !== null && typeof v === 'object' ? JSON.stringify(v) : String(v);
    };
    return Object.entries(e.data ?? {})
      .filter(([k]) => !TARGET_KEYS.has(k))
      .map(([key, v]) => {
        const labelKey = DATA_LABELS[key];
        return labelKey
          ? { key, label: this.i18n.translate(labelKey), value: fmt(v), known: true }
          : { key, label: key, value: fmt(v), known: false };
      });
  }
}

/**
 * The start (00:00:00) or the end (23:59:59.999) of a local day as a UTC time, for
 * example `2026-05-31T22:00:00.000Z` for the start of 1 June in Berlin summer time.
 *
 * The server takes only aware times. A UTC time with `Z` is aware and has no `+` sign:
 * Angular sends a `+` in a query parameter as it is, and the server reads it as a space.
 */
export function localDayBound(day: string, end: boolean): string {
  const [y, m, d] = day.split('-').map(Number);
  const date = end ? new Date(y, m - 1, d, 23, 59, 59, 999) : new Date(y, m - 1, d, 0, 0, 0, 0);
  return date.toISOString();
}
