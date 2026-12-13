import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  type WritableSignal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import {
  ActivatedRoute,
  Router,
  RouterOutlet,
  type ParamMap,
} from '@angular/router';
import { ApiClient } from '@core/api/api-client.service';
import { I18nService } from '@core/i18n/i18n.service';
import { searchPlaceholder } from '@shared/util/search-placeholder';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import type {
  Application,
  ApplicationListItem,
  ApplicationListQuery,
  ApplicationType,
  Transition,
  Uuid,
} from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { prefetchDetails } from '@core/cache/detail-prefetch';
import {
  ButtonComponent,
  ButtonGroupComponent,
  CheckboxComponent,
  ConfirmDialogComponent,
  CurrencyInputComponent,
  DatepickerComponent,
  EmptyStateComponent,
  FabComponent,
  FabGroupComponent,
  FilterSelectComponent,
  IconComponent,
  InfiniteScrollDirective,
  ListDetailLayoutComponent,
  ListGroupComponent,
  ListItemComponent,
  LongPressDirective,
  MEDIA,
  mediaQuery,
  MetaLineComponent,
  PageHeaderComponent,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  type RowSwipeAction,
  SearchPillComponent,
  SelectionBarComponent,
  SideSheetComponent,
  SkeletonComponent,
  type StatusKind,
  StatusTextComponent,
  StickyBarComponent,
  ToastService,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';
import { FabLinkDirective, injectListDetailPage } from '@stupa-makers/ui-kit/shell';
import { flowColorKind } from '@shared/ui';
import { exportDownload } from '@shared/download.util';
import { RailStatusService } from '../../layout/rail-status.service';
import { BudgetTreeApi, type BudgetTreeNode } from '../budget/budget-tree.api';
import { activeOnly } from '../budget/cost-centre/cost-centre.util';
import { CostCentreSelectComponent } from '../budget/cost-centre-select/cost-centre-select.component';
import { ApplicationsPageService } from './applications-page.service';
import { ForceStatusDialogComponent } from './force-status-dialog/force-status-dialog.component';
import { AgendaDialogComponent } from './agenda-dialog/agenda-dialog.component';
import { DecisionDialogComponent } from './decision-dialog/decision-dialog.component';
import {
  RowTransitionsMenuComponent,
  type RowAction,
  rowFacts,
} from './row-transitions-menu/row-transitions-menu.component';
import { applicationPdfFile, archiveItem, forceItem } from './application-actions.util';
import { OutsideDecisionDialogComponent } from './outside-decision-dialog/outside-decision-dialog.component';
import { API_BASE_URL } from '@core/api/api.config';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { ApplicationCaptureComponent } from './capture/application-capture.component';
import { BULK_MAX, BulkDialogComponent, type BulkMode } from './bulk-dialog/bulk-dialog.component';
import { debounced } from '@shared/debounced';
import { AmountComponent } from '@shared/ui/amount/amount.component';
import { groupByMonth, type MonthGroup } from '@shared/group-by-month';
import { formatMoney } from '@shared/format-money';
import { applicationReads } from './application-reads';
import { PullRefreshDirective } from '@shared/ui/pull-refresh/pull-refresh.directive';
import { withEntry, withoutKey } from '@shared/util/immutable';
import { isRefreshItem, refreshMenuSection, reloadLikePull } from '@shared/ui/pull-refresh/refresh-menu';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';
import { RowChevronComponent } from '../../shared/ui/row-chevron/row-chevron.component';

/**
 * One filter of the list.
 *
 * `empty` is the value that means "not filtering". It travels as no query parameter and
 * as no request field, so a shared URL and a request carry only what was actually chosen,
 * and a reset is simply every filter back to `empty`.
 */
interface FilterDef {
  /** Query-parameter name. Also the request field, unless `field` names another one. */
  readonly param: string;
  /** The request field, where it differs from the query parameter. */
  readonly field?: string;
  readonly signal: WritableSignal<string>;
  readonly empty: string;
  /** Narrow a raw parameter to an allowed value. A hand-edited URL reaches this. */
  readonly parse?: (raw: string) => string;
  readonly numeric?: boolean;
  readonly trim?: boolean;
}

/** The sort orders the sort menu offers. */
type SortKey = 'createdAt:desc' | 'createdAt:asc' | 'amount:desc' | 'amount:asc';

/** The largest page the list endpoint answers (`MAX_LIMIT` of the backend paging). */
const MAX_PAGE = 200;

const SORTS: readonly { readonly key: SortKey; readonly label: TranslationKey }[] = [
  { key: 'createdAt:desc', label: 'applications.list.sort.newest' },
  { key: 'createdAt:asc', label: 'applications.list.sort.oldest' },
  { key: 'amount:desc', label: 'applications.list.sort.amountDesc' },
  { key: 'amount:asc', label: 'applications.list.sort.amountAsc' },
];

/** One row as the template shows it. */
interface ListRow {
  readonly item: ApplicationListItem;
  readonly createdAt: string;
  readonly title: string;
  readonly typeLabel: string;
  readonly stateLabel: string | null;
  readonly stateKind: StatusKind;
  readonly amount: string | null;
  /** The approved amount when it deviates; the row then strikes `amount` through. */
  readonly approved: string | null;
  /** The swipe of a phone: "Status setzen" to the right, archive to the left. */
  readonly swipeRight: RowSwipeAction | null;
  readonly swipeLeft: RowSwipeAction | null;
}

/** Which filter sheet is open. */
type FilterSheet = 'more' | null;

/**
 * The applications page: the list pane with search and filters, and the detail of the
 * open application beside it.
 *
 * The routes `/applications` and `/applications/:id` share this page. The detail is the
 * child route in the outlet of the detail pane, so the list keeps its rows and its scroll
 * position while the reader opens one application after the other. On a narrow screen the
 * page shows one pane at a time (`app-list-detail`), with "Zur Liste" above the detail.
 *
 * Every filter and the sort live in the query params, so a filtered list is shareable as
 * a link and the back button works. Opening a row keeps them.
 *
 * The export hides while `mine` is set, because the export has no `mine` filter and would export
 * more rows than the list shows.
 *
 * It is a pane page (`styles.scss`): the panes fill the free height and scroll by
 * themselves.
 */
@Component({
  selector: 'app-applications-list',
  host: { '[class.pane-page]': 'split()' },
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    OutsideDecisionDialogComponent,
    SheetBodyDirective,
    RowChevronComponent,
    MetaLineComponent,
    PullRefreshDirective,
    InfiniteScrollDirective,
    AmountComponent,
    LoadErrorComponent,
    ConfirmDialogComponent,
    PageHeaderComponent,
    FormsModule,
    RouterOutlet,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    CurrencyInputComponent,
    DatepickerComponent,
    EmptyStateComponent,
    FabComponent,
    FabGroupComponent,
    FabLinkDirective,
    FilterSelectComponent,
    IconComponent,
    ListDetailLayoutComponent,
    ListGroupComponent,
    ListItemComponent,
    RowMenuComponent,
    SearchPillComponent,
    StickyBarComponent,
    SideSheetComponent,
    SkeletonComponent,
    StatusTextComponent,
    CostCentreSelectComponent,
    RowTransitionsMenuComponent,
    ForceStatusDialogComponent,
    AgendaDialogComponent,
    DecisionDialogComponent,
    ApplicationCaptureComponent,
    BulkDialogComponent,
    ButtonGroupComponent,
    CheckboxComponent,
    SelectionBarComponent,
    LongPressDirective,
  ],
  providers: [ApplicationsPageService],
  templateUrl: './applications-list.component.html',
  styleUrl: './applications-list.component.scss',
})
export class ApplicationsListComponent {
  private readonly api = inject(ApiClient);
  private readonly budgetApi = inject(BudgetTreeApi);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);
  private readonly railStatus = inject(RailStatusService);
  private readonly page = inject(ApplicationsPageService);
  private readonly apiBase = inject(API_BASE_URL);
  private readonly files = inject(FileOpenService);

  readonly canExport = computed(() => this.auth.can('application.export'));
  /** The multiple selection with its bulk actions (spec 001700). */
  readonly canBulk = computed(() => this.auth.can('application.manage'));
  /** The rows show check boxes. */
  readonly selecting = signal(false);
  readonly selected = signal<ReadonlySet<Uuid>>(new Set());
  readonly selectedCount = computed(() => this.selected().size);
  /** One action takes at most `BULK_MAX` Anträge (spec 001700). */
  readonly overMax = computed(() => this.selectedCount() > BULK_MAX);
  readonly allSelected = computed(() => {
    const list = this.rows();
    return list.length > 0 && list.every((r) => this.selected().has(r.item.id));
  });
  readonly selectionLabel = computed(() => {
    const count = this.i18n.translate('applications.bulk.selectedCount', {
      count: String(this.selectedCount()),
    });
    if (!this.overMax()) return count;
    return `${count} · ${this.i18n.translate('applications.bulk.max', { max: String(BULK_MAX) })}`;
  });
  /** The open bulk dialog, or null. */
  readonly bulkMode = signal<BulkMode | null>(null);
  /** The selected rows as the bulk dialog names them. */
  readonly bulkTargets = computed(() =>
    this.items()
      .filter((item) => this.selected().has(item.id))
      .map((item) => ({ id: item.id, title: this.titleOf(item) })),
  );
  /** #11: "Antrag erfassen" for another person. */
  readonly canCapture = computed(() => this.auth.can('application.create_on_behalf'));
  /** "Antrag erfassen" is open. */
  readonly capturing = signal(false);
  /** The capture form fills the detail pane (every layout but the phone). */
  readonly captureInPane = computed(() => this.capturing() && !this.phone());
  readonly exporting = signal(false);

  readonly limit = 20;

  /** Phone width: one "more" menu in the header, filter sheets from the bottom. */
  readonly phone = mediaQuery(MEDIA.phone);

  /** The list-detail layout, for its split state. */
  private readonly layout = viewChild(ListDetailLayoutComponent);
  private readonly listDetail = injectListDetailPage(this.layout);
  /** The list and the detail sit side by side. */
  readonly split = this.listDetail.split;

  /** The id of the application in the detail pane, from the child route. */
  readonly selectedId = this.listDetail.selectedId;

  /** Initial load after a filter or sort change. It hides the whole list. */
  readonly loading = signal(true);
  /** Load of more pages while scrolling. It is incremental and the list stays visible. */
  readonly loadingMore = signal(false);
  /**
   * Page 0 is loading again (a filter, the search or the sort changed) while the old rows
   * are still shown. They stay, dimmed and inert after 300ms, until the new ones arrive.
   */
  readonly reloading = signal(false);
  readonly error = signal(false);
  /** Accumulated applications across all loaded pages so far (infinite scroll). */
  readonly items = signal<readonly ApplicationListItem[]>([]);
  readonly total = signal(0);
  private nextOffset = 0;
  /** Fetch sequence number. The fetch handler drops late responses from old filters. */
  private fetchSeq = 0;

  readonly types = signal<ApplicationType[]>([]);

  /** The committee filter (`?committee=`) has no visible control. It still mirrors the URL. */
  readonly gremium = signal('');
  /**
   * `mine=true`: only the own applications ("Alle ansehen" under "Meine Anträge" on the
   * start page). A removable chip shows it, and the reset clears it with the others.
   */
  readonly mine = signal('');
  /** The applied search: what the URL holds and what the request sends. */
  readonly q = signal('');
  /**
   * The text in the search pill. It runs ahead of `q` while the debounce waits, so a
   * load of the next page in that time still sends the applied search only.
   */
  readonly searchText = signal('');
  /** The search writes the URL after a pause (about 250 ms, like /expenses). */
  private readonly applySearch = debounced(() => this.navigate({ q: this.searchText().trim() || null }));
  readonly typeId = signal('');
  /** The chosen flow states. `state` repeats in the URL and in the request. */
  readonly states = signal<readonly string[]>([]);
  /**
   * Which rows to show. Archived applications leave the working list by default.
   * Tri-state, because "only the archived ones" and "both" are different questions.
   */
  readonly archived = signal<'false' | 'true' | 'all'>('false');
  readonly amountMin = signal('');
  readonly amountMax = signal('');
  readonly createdFrom = signal('');
  readonly createdTo = signal('');
  readonly budgetId = signal('');
  readonly sortField = signal<'createdAt' | 'amount'>('createdAt');
  readonly sortOrder = signal<'asc' | 'desc'>('desc');

  /**
   * The values in the "Weitere Filter" sheet. They are a draft: only "Anwenden" puts them
   * into the URL, and from there into the applied filters. A sheet closed in another way
   * (scrim, Escape, swipe) thus changes no request and no badge.
   */
  readonly draftAmountMin = signal('');
  readonly draftAmountMax = signal('');
  readonly draftCreatedFrom = signal('');
  readonly draftCreatedTo = signal('');

  /** Cost-centre tree of the filter, without the cost centres hidden in the budget tab. */
  readonly budgetTree = signal<BudgetTreeNode[]>([]);

  /** The open filter sheet. */
  readonly sheet = signal<FilterSheet>(null);
  readonly moreSheetOpen = computed(() => this.sheet() === 'more');
  /** Phone: filters and pickers open from the bottom; wider: from the start edge. */
  readonly sheetSide = computed(() => (this.phone() ? 'bottom' : 'start'));

  /**
   * Status options: the real states of the loaded applications. No endpoint lists the
   * states of the flow for every reader, so the map keeps every state seen once; the
   * filter therefore does not collapse to the states of the current result.
   */
  private readonly seenStates = signal<ReadonlyMap<string, string>>(new Map());
  readonly stateOptions = computed(() =>
    [...this.seenStates()].map(([value, label]) => ({ value, label })),
  );

  readonly activeFilterCount = computed(
    () =>
      [
        this.q(),
        this.typeId(),
        this.states().length ? 'x' : '',
        this.budgetId(),
        this.amountMin(),
        this.amountMax(),
        this.createdFrom(),
        this.createdTo(),
        this.mine(),
        this.archived() === 'false' ? '' : this.archived(),
      ].filter((v) => String(v ?? '').trim() !== '').length,
  );

  /** Amount and date: the filters behind "Weitere Filter". */
  readonly moreCount = computed(
    () =>
      [this.amountMin(), this.amountMax(), this.createdFrom(), this.createdTo()].filter(
        (v) => v.trim() !== '',
      ).length,
  );

  /** The label of the status chip: the chosen states, else "Status". */
  readonly stateChipLabel = computed(() => {
    const chosen = this.states();
    if (!chosen.length) return this.i18n.translate('applications.list.filter.state');
    const names = this.seenStates();
    const known = chosen.map((id) => names.get(id)).filter((n): n is string => !!n);
    return known.length === chosen.length
      ? known.join(', ')
      : this.i18n.translate('applications.list.filter.stateCount', { count: chosen.length });
  });

  readonly typeChipLabel = computed(() => {
    const id = this.typeId();
    if (!id) return this.i18n.translate('applications.list.filter.type');
    return this.typesById().get(id) ?? this.i18n.translate('applications.list.filter.type');
  });

  readonly archivedChipLabel = computed(() => {
    const v = this.archived();
    if (v === 'false') return this.i18n.translate('applications.list.filter.archived');
    return this.i18n.translate('applications.list.filter.archivedChip', {
      value: this.i18n.translate(
        v === 'true' ? 'applications.list.filter.archivedOnly' : 'applications.list.filter.archivedAll',
      ),
    });
  });

  /** The choices of the type chip: "Alle Typen" first. */
  readonly typeOptions = computed(() => [
    { value: '', label: this.i18n.translate('applications.list.filter.allTypes') },
    ...this.types().map((t) => ({ value: t.id, label: t.name })),
  ]);

  readonly archivedOptions = computed(() => [
    { value: 'false', label: this.i18n.translate('applications.list.filter.archivedHide') },
    { value: 'true', label: this.i18n.translate('applications.list.filter.archivedOnly') },
    { value: 'all', label: this.i18n.translate('applications.list.filter.archivedAll') },
  ]);

  /** The search placeholder with the number of applications. */
  readonly searchPlaceholder = computed(() =>
    searchPlaceholder(
      this.i18n,
      {
        plain: 'applications.list.searchPlain',
        one: 'applications.list.searchCountOne',
        many: 'applications.list.searchCount',
      },
      this.total(),
      this.loading(),
    ),
  );

  /** True while unloaded applications are left. It controls the sentinel and "load more". */
  readonly hasMore = computed(() => this.items().length < this.total());

  /**
   * The export can carry every filter of the list except `mine`: the endpoint has no
   * such parameter. So the export goes away while `mine` is set. Otherwise the download
   * holds more rows than the list shows.
   */
  readonly exportShown = computed(() => this.canExport() && !this.mine());

  private readonly typesById = computed(
    () => new Map(this.types().map((t) => [t.id, t.name])),
  );

  /**
   * The rows that a swipe took out and that wait for the answer or the undo. The list
   * leaves them out, so the gap closes at once.
   */
  readonly swipedAway = signal<ReadonlySet<Uuid>>(new Set());

  readonly rows = computed<ListRow[]>(() =>
    this.items().filter((item) => !this.swipedAway().has(item.id)).map((item) => ({
      item,
      createdAt: item.createdAt,
      title: this.titleOf(item),
      typeLabel: this.typesById().get(item.typeId) ?? '',
      ...this.stateOf(item),
      amount: this.money(item),
      approved: this.approvedMoney(item),
      ...this.swipeOf(item),
    })),
  );

  /** A draft says that it is not submitted yet (spec 001710). */
  private stateOf(item: ApplicationListItem): Pick<ListRow, 'stateLabel' | 'stateKind'> {
    if (item.state?.isInitial) {
      return { stateLabel: this.i18n.translate('status.draft.note'), stateKind: 'warn' };
    }
    return { stateLabel: item.state?.label ?? null, stateKind: flowColorKind(item.state?.color) };
  }

  /**
   * The swipe actions of a row: the same items, ids and permissions as its row menu.
   * Archive leaves the list unless the filter shows both archived and active rows.
   */
  private swipeOf(item: ApplicationListItem): Pick<ListRow, 'swipeRight' | 'swipeLeft'> {
    const t = (key: TranslationKey) => this.i18n.translate(key);
    const facts = rowFacts(this.auth, item);
    const force = forceItem(facts, t);
    const archive = archiveItem(facts, t);
    return {
      swipeRight: force ? { id: force.id, label: force.label, icon: 'flow' } : null,
      swipeLeft: archive
        ? { id: archive.id, label: archive.label, icon: 'archive', leaves: this.archived() !== 'all' }
        : null,
    };
  }

  /**
   * The rows by month of submission, while the list sorts by date. Sorted by amount, the
   * months would interleave, so the list is then one group without a heading.
   */
  readonly groups = computed<MonthGroup<ListRow>[]>(() => {
    const rows = this.rows();
    if (this.sortField() !== 'createdAt') return rows.length ? [{ key: 'all', label: '', items: rows }] : [];
    return groupByMonth(rows, (r) => r.createdAt, this.i18n.formatLocale());
  });

  /** The sort menu: one checked item per order. */
  readonly sortSections = computed<RowMenuSection[]>(() => {
    const current = `${this.sortField()}:${this.sortOrder()}`;
    const sorts: RowMenuItem[] = SORTS.map((s) => ({
      id: s.key,
      label: this.i18n.translate(s.label),
      checked: s.key === current,
    }));
    return [{ label: this.i18n.translate('applications.list.sort.title'), items: sorts }];
  });

  /** The ⋮ menu of a wider screen: the export (spec github.com/STUPA-MAKERS/ui-kit:001812). */
  readonly moreSections = computed<RowMenuSection[]>(() =>
    this.exportShown()
      ? [
          {
            items: [
              { id: 'export', label: this.i18n.translate('applications.list.export'), icon: 'download' },
            ],
          },
        ]
      : [],
  );

  /** Phone: the sort orders, the export and "Aktualisieren" in one "more" menu of the header. */
  readonly phoneMenuSections = computed<RowMenuSection[]>(() => [
    ...this.sortSections(),
    ...this.moreSections(),
    ...this.selectSections(),
    refreshMenuSection((key) => this.i18n.translate(key)),
  ]);

  /** "Mehrere auswählen" for a person with `application.manage` (spec 001700). */
  readonly selectSections = computed<RowMenuSection[]>(() =>
    this.canBulk() && !this.selecting()
      ? [{ items: [{ id: 'select', label: this.i18n.translate('applications.bulk.start'), icon: 'check' }] }]
      : [],
  );

  /** The row the force-status dialog acts on. */
  readonly forceFor = signal<ApplicationListItem | null>(null);
  readonly forceOpen = signal(false);
  /** The row and the transition of the agenda dialog ("Auf Tagesordnung setzen"). */
  readonly agendaFor = signal<{ item: ApplicationListItem; transition: Transition } | null>(null);
  /** The row and the transition of the decision dialog. */
  readonly decisionFor = signal<{ item: ApplicationListItem; transition: Transition } | null>(null);
  readonly decisionOpen = signal(false);
  readonly agendaOpen = signal(false);
  /** The row that waits for the delete confirmation. */
  readonly deleteFor = signal<ApplicationListItem | null>(null);
  readonly deleting = signal(false);
  /** A row action in flight (archive, transition). */
  readonly busyRow = signal<Uuid | null>(null);

  /**
   * The filter and sort values live in the query params; the offset is not in the URL (infinite
   * scroll).
   */
  constructor() {
    prefetchDetails({ items: this.items, key: (a) => a.id, reads: (a) => applicationReads(a.id) });
    this.api.applicationTypes({ quiet: true }).subscribe({
      next: (types) => this.types.set(types),
      error: () => this.types.set([]),
    });
    this.budgetApi.tree().subscribe({
      next: (tree) => this.budgetTree.set([...activeOnly(tree)]),
      error: () => this.budgetTree.set([]),
    });

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((pm) => {
      this.readFilters(pm);
      this.sortField.set(pm.get('sort') === 'amount' ? 'amount' : 'createdAt');
      this.sortOrder.set(pm.get('order') === 'asc' ? 'asc' : 'desc');
      this.reload();
    });

    this.page.changes$.pipe(takeUntilDestroyed()).subscribe((change) => {
      if (change.source !== 'list') this.apply(change.id, change.kind);
    });

    effect(() => this.page.split.set(this.split()));
  }

  /** Application title from the system title field, with the fallback "untitled". */
  titleOf(item: ApplicationListItem): string {
    return item.title?.trim() || this.i18n.translate('applications.list.untitled');
  }

  /**
   * The approved amount as money when it deviates from the requested one, else null. A
   * state without the flag `Bewilligt` shows no approved amount (spec 001612).
   */
  private approvedMoney(item: ApplicationListItem): string | null {
    const approved = item.approvedAmount;
    if (!item.state?.isApproved) return null;
    if (approved === null || approved === undefined || item.amount === null) return null;
    if (Number(approved) === Number(item.amount)) return null;
    return this.money({ ...item, amount: approved });
  }

  /** The amount in the currency of the row, or null without an amount. */
  private money(item: ApplicationListItem): string | null {
    if (item.amount === null) return null;
    return formatMoney(item.amount, this.i18n.formatLocale(), { currency: item.currency }) || item.amount;
  }

  /** Open a row in the detail pane. The filters stay in the URL. */
  open(id: Uuid): void {
    void this.router.navigate(['/applications', id], { queryParamsHandling: 'preserve' });
  }

  openCapture(): void {
    this.capturing.set(true);
  }

  closeCapture(): void {
    this.capturing.set(false);
  }

  /** The capture is done: the list loads again and the new application opens. */
  onCaptured(id: Uuid): void {
    this.capturing.set(false);
    this.reload();
    this.open(id);
  }

  /** "Zur Liste" of the narrow layout: it closes the capture form first. */
  onBack(): void {
    if (this.capturing()) this.closeCapture();
    else this.closeDetail();
  }

  /** "Zur Liste" (narrow layout): close the detail, keep the filters. */
  closeDetail(): void {
    void this.router.navigate(['/applications'], { queryParamsHandling: 'preserve' });
  }

  /**
   * The search. After about 250 ms of debounce it writes the `q` query param and
   * reloads. The value stays in the URL, so the filtered list is shareable as a link.
   */
  onSearch(value: string): void {
    this.searchText.set(value);
    this.applySearch();
  }

  /**
   * Apply one filter immediately, through the URL like every other filter. The URL is
   * what the list reloads from, so a reset always has a parameter to clear.
   */
  setFilter(param: string, value: string): void {
    const def = this.filters.find((f) => f.param === param);
    this.navigate({ [param]: value === def?.empty ? null : value });
  }

  /** The chosen states of the status chip. */
  setStates(ids: readonly string[]): void {
    this.navigate({ state: ids.length ? [...ids] : null });
  }

  /** Pick a cost centre in the tree sheet. `''` means all. */
  selectBudgetNode(id: string): void {
    this.navigate({ budget: id || null });
  }

  /** Open "Weitere Filter" with the applied values as the draft. */
  openMore(): void {
    this.draftAmountMin.set(this.amountMin());
    this.draftAmountMax.set(this.amountMax());
    this.draftCreatedFrom.set(this.createdFrom());
    this.draftCreatedTo.set(this.createdTo());
    this.sheet.set('more');
  }

  /** "Weitere Filter": apply the drafted amount and date range through the URL. */
  applyMore(): void {
    this.sheet.set(null);
    const amount = (raw: string) => (raw.trim() === '' ? null : Number(raw.trim()));
    const date = (raw: string) => raw.trim() || null;
    this.navigate({
      amountMin: amount(this.draftAmountMin()),
      amountMax: amount(this.draftAmountMax()),
      createdFrom: date(this.draftCreatedFrom()),
      createdTo: date(this.draftCreatedTo()),
    });
  }

  /** "Weitere Filter": clear the amount and the date range. */
  clearMore(): void {
    this.sheet.set(null);
    this.navigate({ amountMin: null, amountMax: null, createdFrom: null, createdTo: null });
  }

  /** Remove the `mine` filter (its chip). */
  clearMine(): void {
    this.setFilter('mine', '');
  }

  /**
   * Clear every filter. The signals go back to their defaults AND the query params are
   * cleared, because the URL is what the list reloads from.
   */
  reset(): void {
    for (const f of this.filters) f.signal.set(f.empty);
    this.states.set([]);
    this.searchText.set('');
    this.applySearch.cancel();
    this.navigate({ ...this.filterParams(true), state: null });
  }

  /** A sort order or the export was chosen in a header menu. */
  onHeaderMenu(item: RowMenuItem): void {
    if (isRefreshItem(item)) return reloadLikePull(() => this.reload());
    if (item.id === 'export') {
      this.onExport();
      return;
    }
    if (item.id === 'select') {
      this.selecting.set(this.canBulk());
      return;
    }
    const [sort, order] = item.id.split(':');
    this.navigate({ sort, order });
  }

  /**
   * Export the current list as Excel, with the filters of the URL (also `archived`).
   * Without `mine`, see `exportShown`.
   */
  onExport(): void {
    if (!this.exportShown()) return;
    exportDownload(
      this.exporting,
      () => {
        const query = this.buildQuery(0);
        const unpaged = withoutKey(withoutKey(withoutKey(query, 'limit'), 'offset'), 'mine');
        return this.api.exportApplicationsXlsx(unpaged);
      },
      'applications.xlsx',
      () => this.toast.show(this.i18n.translate('applications.list.exportError'), 'error'),
    );
  }

  /** Append the next page. The visible sentinel or the "load more" button calls this. */
  loadMore(): void {
    if (this.loadingMore() || this.loading() || this.reloading() || !this.hasMore()) return;
    this.loadingMore.set(true);
    this.fetch('more');
  }

  onRowAction(item: ApplicationListItem, action: RowAction): void {
    switch (action.kind) {
      case 'newVersion':
        this.createNewVersion(item);
        return;
      case 'outside':
        this.openOutside(item);
        return;
      case 'pdf':
        this.files.open(applicationPdfFile(this.apiBase, item.id, this.titleOf(item)));
        return;
      case 'force':
        this.forceFor.set(item);
        this.forceOpen.set(true);
        return;
      case 'delete':
        this.deleteFor.set(item);
        return;
      case 'archive':
        this.toggleArchived(item);
        return;
      case 'transition':
        if (action.transition.addsToAgenda) {
          this.agendaFor.set({ item, transition: action.transition });
          this.agendaOpen.set(true);
          return;
        }
        if (action.transition.allowsDecision) {
          this.decisionFor.set({ item, transition: action.transition });
          this.decisionOpen.set(true);
          return;
        }
        this.fire(item, action.transition.id);
    }
  }

  /** The Antrag of the dialog "Beschluss erfassen", read in full for its vote Gremium. */
  readonly outsideFor = signal<Application | null>(null);
  readonly outsideTitle = signal('');
  readonly outsideOpen = signal(false);

  /** "Beschluss erfassen" from a row: read the Antrag, then open the dialog of the detail. */
  private openOutside(item: ApplicationListItem): void {
    this.api.getApplication(item.id, { quiet: true }).subscribe({
      next: (app) => {
        this.outsideFor.set(app);
        this.outsideTitle.set(this.titleOf(item));
        this.outsideOpen.set(true);
      },
      error: (err: { status?: number }) => this.toast.show(this.i18n.translate(actionErrorKey(err.status)), 'error'),
    });
  }

  onOutsideDone(): void {
    const app = this.outsideFor();
    if (app) this.changed(app.id, 'updated');
  }

  /** "Erneut beantragen" from a row (spec 001720): make it and open it, as the detail does. */
  private createNewVersion(item: ApplicationListItem): void {
    if (this.busyRow()) return;
    this.busyRow.set(item.id);
    this.api.newVersion(item.id).subscribe({
      next: (res) => {
        this.busyRow.set(null);
        this.changed(item.id, 'updated');
        void this.router.navigate(['/applications', res.applicationId]);
      },
      error: () => {
        this.busyRow.set(null);
        this.toast.show(this.i18n.translate('status.newVersion.failed'), 'error');
      },
    });
  }

  private fire(item: ApplicationListItem, transitionId: Uuid): void {
    if (this.busyRow()) return;
    this.busyRow.set(item.id);
    this.api.fireTransition(item.id, { transitionId }).subscribe({
      next: () => {
        this.busyRow.set(null);
        this.toast.show(this.i18n.translate('applications.actions.success'), 'success');
        this.changed(item.id, 'updated');
      },
      error: (err: { status?: number }) => {
        this.busyRow.set(null);
        this.toast.show(this.i18n.translate(actionErrorKey(err.status)), 'error');
        this.changed(item.id, 'updated');
      },
    });
  }

  /** The head button "Mehrere auswählen" is a toggle: a second press ends the selection (spec github.com/STUPA-MAKERS/ui-kit:001811). */
  toggleSelecting(): void {
    if (this.selecting()) this.stopSelecting();
    else this.selecting.set(true);
  }

  /** A swipe of a phone carried out an item of the row menu. */
  stopSelecting(): void {
    this.selecting.set(false);
    this.selected.set(new Set());
  }

  isSelected(id: Uuid): boolean {
    return this.selected().has(id);
  }

  toggleSelect(id: Uuid, checked: boolean): void {
    this.selected.update((cur) =>
      checked ? new Set([...cur, id]) : new Set([...cur].filter((x) => x !== id)),
    );
  }

  toggleSelectAll(checked: boolean): void {
    this.selected.set(checked ? new Set(this.rows().map((r) => r.item.id)) : new Set());
  }

  /**
   * A long press on a row (or its context menu key): start the selection with this Antrag,
   * or, in the selection already, toggle it (spec github.com/STUPA-MAKERS/ui-kit:000211, github.com/STUPA-MAKERS/ui-kit:001810).
   */
  selectWith(item: ApplicationListItem): void {
    if (!this.canBulk()) return;
    if (!this.selecting()) {
      this.selecting.set(true);
      this.toggleSelect(item.id, true);
      return;
    }
    this.toggleSelect(item.id, !this.isSelected(item.id));
  }

  /** A row in selection mode: a click toggles it instead of opening the Antrag. */
  onRowActivate(item: ApplicationListItem): void {
    if (this.selecting()) this.toggleSelect(item.id, !this.isSelected(item.id));
  }

  /** Open a bulk action for the selection; more than `BULK_MAX` rows open nothing. */
  openBulk(mode: BulkMode): void {
    if (!this.selectedCount() || this.overMax()) return;
    this.bulkMode.set(mode);
  }

  /** The bulk action ran: the rows show the new states, the selection stays for the result. */
  onBulkDone(): void {
    this.reload();
  }

  onRowSwiped(item: ApplicationListItem, action: RowSwipeAction): void {
    if (action.id === 'force') this.onRowAction(item, { kind: 'force' });
    else if (action.id === 'archive') this.swipeArchive(item, action.leaves === true);
  }

  /**
   * Archive (or bring back) at once and offer the undo in the toast. The undo sends the
   * inverse request. A row that left the list stays out until the answer, so it does not
   * flash back before the refresh.
   */
  private swipeArchive(item: ApplicationListItem, leaves: boolean): void {
    const next = item.archivedAt === null;
    if (leaves) this.setSwipedAway(item.id, true);
    this.api.setApplicationArchived(item.id, next).subscribe({
      next: () => {
        this.changed(item.id, 'updated');
        this.toast.show({
          text: this.i18n.translate(next ? 'applications.archived' : 'applications.unarchived'),
          action: { key: 'action', label: this.i18n.translate('action.undo'), icon: 'undo' },
          kind: 'success',
          closed: (how) => {
            if (how !== 'action') {
              this.setSwipedAway(item.id, false);
              return;
            }
            this.api.setApplicationArchived(item.id, !next).subscribe({
              next: () => {
                this.setSwipedAway(item.id, false);
                this.changed(item.id, 'updated');
              },
              error: () => {
                this.setSwipedAway(item.id, false);
                this.toast.show(this.i18n.translate('applications.actions.error'), 'error');
              },
            });
          },
        });
      },
      error: () => {
        this.setSwipedAway(item.id, false);
        this.toast.show(this.i18n.translate('applications.actions.error'), 'error');
      },
    });
  }

  private setSwipedAway(id: Uuid, away: boolean): void {
    this.swipedAway.update((cur) =>
      away ? new Set([...cur, id]) : new Set([...cur].filter((x) => x !== id)),
    );
  }

  private toggleArchived(item: ApplicationListItem): void {
    if (this.busyRow()) return;
    const next = item.archivedAt === null;
    this.busyRow.set(item.id);
    this.api.setApplicationArchived(item.id, next).subscribe({
      next: () => {
        this.busyRow.set(null);
        this.toast.show(
          this.i18n.translate(next ? 'applications.archived' : 'applications.unarchived'),
          'success',
        );
        this.changed(item.id, 'updated');
      },
      error: () => {
        this.busyRow.set(null);
        this.toast.show(this.i18n.translate('applications.actions.error'), 'error');
      },
    });
  }

  /** The delete confirmation of a row. */
  confirmDelete(): void {
    const item = this.deleteFor();
    if (!item || this.deleting()) return;
    this.deleting.set(true);
    this.api.deleteApplication(item.id).subscribe({
      next: () => {
        this.deleting.set(false);
        this.deleteFor.set(null);
        this.toast.show(this.i18n.translate('applications.detail.deleted'), 'success');
        if (this.selectedId() === item.id) this.closeDetail();
        this.changed(item.id, 'deleted');
      },
      error: () => {
        this.deleting.set(false);
        this.toast.show(this.i18n.translate('applications.detail.deleteFailed'), 'error');
      },
    });
  }

  /** The agenda dialog fired its transition. */
  onAgendaDone(): void {
    const target = this.agendaFor();
    if (target) this.changed(target.item.id, 'updated');
  }

  /** The decision dialog fired its transition. */
  onDecisionDone(): void {
    const target = this.decisionFor();
    if (target) this.changed(target.item.id, 'updated');
  }

  /** The force-status dialog set a state. */
  onForced(): void {
    const item = this.forceFor();
    if (item) this.changed(item.id, 'updated');
  }

  /** A row changed here: update the list, the task count and the open detail. */
  private changed(id: Uuid, kind: 'updated' | 'deleted'): void {
    this.railStatus.refresh();
    this.apply(id, kind);
    this.page.notify({ id, kind, source: 'list' });
  }

  /**
   * Show a change of one application in the list, and keep the loaded rows.
   *
   * A deleted application leaves the list here, without a request. For an update, the
   * list loads again as many rows as it has loaded so far (see `refresh`): a new state can
   * move the row out of the filters, or an archive can hide it.
   */
  private apply(id: Uuid, kind: 'updated' | 'deleted'): void {
    if (kind === 'updated') {
      this.refresh();
      return;
    }
    const before = this.items().length;
    this.items.update((cur) => cur.filter((i) => i.id !== id));
    if (this.items().length < before) {
      this.total.update((t) => Math.max(0, t - 1));
      this.nextOffset = Math.max(0, this.nextOffset - 1);
    }
  }

  private navigate(queryParams: Record<string, string | number | readonly string[] | null>): void {
    void this.router.navigate([], {
      relativeTo: this.route.firstChild ?? this.route,
      queryParams,
      queryParamsHandling: 'merge',
    });
  }

  /**
   * Every single-value filter, declared once. The query-param reader, the reset and the
   * request builder all derive from this list, so a filter reaches every one of them or
   * none. The status filter repeats and has its own signal.
   */
  private readonly filters: readonly FilterDef[] = [
    { param: 'q', signal: this.q, empty: '', trim: true },
    { param: 'type', signal: this.typeId, empty: '' },
    { param: 'committee', field: 'gremium', signal: this.gremium, empty: '' },
    { param: 'mine', signal: this.mine, empty: '', parse: (raw) => (raw === 'true' ? raw : '') },
    { param: 'budget', signal: this.budgetId, empty: '' },
    { param: 'amountMin', signal: this.amountMin, empty: '', numeric: true, trim: true },
    { param: 'amountMax', signal: this.amountMax, empty: '', numeric: true, trim: true },
    { param: 'createdFrom', signal: this.createdFrom, empty: '', trim: true },
    { param: 'createdTo', signal: this.createdTo, empty: '', trim: true },
    {
      param: 'archived',
      signal: this.archived as WritableSignal<string>,
      empty: 'false',
      /**
       * Anything that is not one of the two non-default values is the default, so a
       * hand-edited URL cannot leave the filter in a state no control shows.
       */
      parse: (raw) => (raw === 'true' || raw === 'all' ? raw : 'false'),
    },
  ];

  /** Read every filter out of the URL. The URL is the single source of truth. */
  private readFilters(pm: ParamMap): void {
    for (const f of this.filters) {
      const raw = pm.get(f.param) ?? f.empty;
      f.signal.set(f.parse ? f.parse(raw) : raw);
    }
    this.searchText.set(this.q());
    this.states.set(pm.getAll('state').filter((s) => s.trim() !== ''));
  }

  /** Every filter as query params; `toDefaults` clears them all. */
  private filterParams(toDefaults = false): Record<string, string | number | null> {
    return Object.fromEntries(
      this.filters.map((f) => {
        const raw = toDefaults ? f.empty : f.signal();
        const value = f.trim ? raw.trim() : raw;
        return [f.param, value === f.empty ? null : f.numeric ? Number(value) : value];
      }),
    );
  }

  /**
   * Reload page 0 after a filter or sort change, WITHOUT emptying the list first. The
   * rows stay until the new ones arrive, so a refresh never flashes to placeholders.
   * `loading` keeps its narrow meaning of "nothing to show yet".
   */
  protected reload(): void {
    this.nextOffset = 0;
    this.loadingMore.set(false);
    this.loading.set(this.items().length === 0);
    this.reloading.set(this.items().length > 0);
    this.error.set(false);
    this.fetch('initial');
  }

  /**
   * Load the rows again after a change of one application, with the filters unchanged.
   *
   * One request from offset 0 gets as many rows as the list has loaded (at least one
   * page, at most `MAX_PAGE`). The loaded pages thus stay, with the open row
   * (`aria-current`) and the scroll position. A failure keeps the current rows.
   */
  protected refresh(): void {
    if (this.loading() || this.items().length === 0) {
      this.reload();
      return;
    }
    const size = Math.min(MAX_PAGE, Math.max(this.limit, this.items().length));
    this.loadingMore.set(false);
    this.fetch('refresh', size);
  }

  /**
   * The request, built from the applied filters. They change only through the URL
   * (`readFilters`), so every page and the export send what the URL and the chips show.
   */
  private buildQuery(offset: number, limit = this.limit): ApplicationListQuery {
    const filters = this.filters.flatMap((f) => {
      const raw = f.signal();
      const value = f.trim ? raw.trim() : raw;
      return value === f.empty ? [] : [[f.field ?? f.param, f.numeric ? Number(value) : value] as const];
    });
    const states = this.states().length ? { state: [...this.states()] } : {};
    return {
      limit,
      offset,
      ...Object.fromEntries(filters),
      ...states,
      sort: this.sortField(),
      order: this.sortOrder(),
    } as ApplicationListQuery;
  }

  /**
   * Fetch a page.
   *
   * - `initial`: the page replaces the list, and a failure shows the full error.
   * - `refresh`: as `initial`, but a failure keeps the rows and shows no error.
   * - `more`: the page appends, and a failure stays silent.
   *
   * A refresh starts at 0 but leaves `nextOffset` alone until its answer arrives, so a failed
   * refresh does not load the first page a second time on the next scroll.
   */
  private fetch(mode: 'initial' | 'refresh' | 'more', limit = this.limit): void {
    this.fetchSeq = this.fetchSeq + 1;
    const seq = this.fetchSeq;
    const offset = mode === 'refresh' ? 0 : this.nextOffset;
    this.api.listApplications(this.buildQuery(offset, limit)).subscribe({
      next: (page) => {
        if (seq !== this.fetchSeq) return;
        this.total.set(page.total);
        this.items.update((cur) => (mode === 'more' ? [...cur, ...page.items] : page.items));
        this.nextOffset = page.offset + page.items.length;
        this.collectStates(page.items);
        this.loading.set(false);
        this.reloading.set(false);
        this.loadingMore.set(false);
      },
      error: () => {
        if (seq !== this.fetchSeq) return;
        if (mode === 'initial') this.error.set(true);
        this.loading.set(false);
        this.reloading.set(false);
        this.loadingMore.set(false);
      },
    });
  }

  /** Merge the real states of the loaded applications into the status options. */
  private collectStates(items: readonly ApplicationListItem[]): void {
    const seen = this.seenStates();
    const next = items.reduce(
      (acc, { state }) =>
        state && !acc.has(state.id) ? withEntry(acc, state.id, state.label) : acc,
      seen,
    );
    if (next !== seen) this.seenStates.set(next);
  }
}

/** The toast key of a failed transition: 403 and 409 have their own text. */
export function actionErrorKey(status: number | undefined): TranslationKey {
  if (status === 403) return 'applications.transitions.forbidden';
  if (status === 409) return 'applications.actions.conflict';
  return 'applications.actions.error';
}
