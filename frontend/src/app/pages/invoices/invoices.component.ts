import { FileOpenService } from '@shared/viewer/file-open.service';
import {
  ChangeDetectionStrategy,
  Component,
  type ElementRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
  type WritableSignal,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { type Observable, concatMap, from, switchMap } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, type ParamMap, Router } from '@angular/router';
import { problemDetail } from '@core/api/problem';
import { AuthService } from '@core/auth/auth.service';
import { OrdersApiService } from '@core/api/orders.service';
import { I18nService } from '@core/i18n/i18n.service';
import { searchPlaceholder } from '@shared/util/search-placeholder';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ButtonGroupComponent,
  CheckboxComponent,
  ConfirmDialogComponent,
  DropOverlayComponent,
  EmptyStateComponent,
  FileDropDirective,
  FileDropZoneComponent,
  IconComponent,
  InfiniteScrollDirective,
  ListDetailLayoutComponent,
  ListGroupComponent,
  ListItemComponent,
  LongPressDirective,
  MEDIA,
  mediaQuery,
  RangeChipComponent,
  type RangeValue,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  type RowSwipeAction,
  ScrollFadeDirective,
  SearchPillComponent,
  SelectionBarComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  type SelectOption,
  SideSheetComponent,
  SkeletonComponent,
  StatusTextComponent,
  StickyBarComponent,
  ToastService,
  DetailNoneComponent,
  FabComponent,
  PageHeaderComponent,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';
import { injectListDetailPage } from '@stupa-makers/ui-kit/shell';
import { invoiceStatus } from '@shared/ui';
import { swipeFrom } from '@shared/row-swipe';
import {
  BudgetTreeApi,
  type BudgetTreeNode,
  type Invoice,
  type InvoiceParseResult,
  type InvoiceQuery,
  type InvoiceStatus,
} from '../budget/budget-tree.api';
import { costCentreIndex } from '../budget/expense-display.util';
import { InvoiceDetailComponent } from './invoice-detail/invoice-detail.component';
import {
  type InvoiceFormHost,
  InvoiceFormComponent,
  invoiceFieldsValid,
} from './invoice-form/invoice-form.component';
import { debounced } from '@shared/debounced';
import { dayMonth } from '@shared/date-format';
import { groupByMonth } from '@shared/group-by-month';
import { formatMoney } from '@shared/format-money';
import { TodosApiService } from '@core/api/todos.service';
import { prefetchDetails } from '@core/cache/detail-prefetch';
import { PullRefreshDirective } from '@shared/ui/pull-refresh/pull-refresh.directive';
import { isRefreshItem, refreshMenuSection, reloadLikePull } from '@shared/ui/pull-refresh/refresh-menu';
import { RowChevronComponent } from '../../shared/ui/row-chevron/row-chevron.component';

/** What the import found, for the note at the top of the review form. */
export type ImportNotice = 'parsed' | 'manual' | null;

/**
 * The segments of the list: every invoice, "Eingang" (open, no booking), "Verbucht"
 * (open, with a booking), "Bezahlt".
 */
export type InvoiceSegment = 'all' | 'inbox' | 'booked' | 'paid';

const SEGMENTS: readonly InvoiceSegment[] = ['all', 'inbox', 'booked', 'paid'];

/** The query of a segment. */
const SEGMENT_QUERY: Record<InvoiceSegment, Pick<InvoiceQuery, 'status' | 'booked'>> = {
  all: {},
  inbox: { status: 'open', booked: false },
  booked: { status: 'open', booked: true },
  paid: { status: 'paid' },
};

/**
 * Invoices: a list of invoices
 * beside a detail sheet, like the applications page. An invoice is a document of its own;
 * a booking can reference one invoice, so one invoice can serve many bookings.
 *
 * The list: title with the import; the search and the chips (the status chip Alle /
 * Eingang / Verbucht / Bezahlt first, (spec github.com/STUPA-MAKERS/ui-kit:000667), then invoice date, due date, amount); the drop
 * zone; the rows by month. The detail: the open invoice (`?id=`, also the target of the
 * global search), or the form of a new, an imported or an edited invoice.
 *
 * Import: a ZUGFeRD or Factur-X PDF dropped on the page or picked with the file dialog.
 * The parsed fields fill the review form. A PDF without ZUGFeRD data (422
 * `invoice_not_zugferd`) opens the empty form for manual entry, with the PDF as receipt.
 *
 * Side by side it is a pane page (`styles.scss`): the panes fill the free height and scroll
 * by themselves.
 *
 * Multi-select works as in every list (spec github.com/STUPA-MAKERS/ui-kit:001811): "Mehrere auswählen" in the head (in
 * the menu of a phone), a long press or the swipe to the left on a row; the bar under the
 * search holds "Als bezahlt markieren" and "Löschen" as icons.
 */
@Component({
  selector: 'app-invoices',
  host: { '[class.pane-page]': 'split()' },
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SheetBodyDirective,
    RowChevronComponent,
    PullRefreshDirective,
    InfiniteScrollDirective,
    DetailNoneComponent,
    ConfirmDialogComponent,
    PageHeaderComponent,
    ButtonComponent,
    ButtonGroupComponent,
    CheckboxComponent,
    DropOverlayComponent,
    EmptyStateComponent,
    FabComponent,
    FileDropDirective,
    FileDropZoneComponent,
    IconComponent,
    InvoiceDetailComponent,
    InvoiceFormComponent,
    ListDetailLayoutComponent,
    ListGroupComponent,
    ListItemComponent,
    LongPressDirective,
    FormsModule,
    NgTemplateOutlet,
    RangeChipComponent,
    RowMenuComponent,
    ScrollFadeDirective,
    SearchPillComponent,
    SelectionBarComponent,
    FilterSelectComponent,
    SideSheetComponent,
    SkeletonComponent,
    StatusTextComponent,
    StickyBarComponent,
    TranslatePipe,
  ],
  templateUrl: './invoices.component.html',
  styleUrl: './invoices.component.scss',
})
export class InvoicesComponent implements InvoiceFormHost {
  private readonly api = inject(BudgetTreeApi);
  private readonly orders = inject(OrdersApiService);
  private readonly files = inject(FileOpenService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  /** `invoice.manage` or `budget.book`: create, edit, delete, mark paid (spec 003015). */
  readonly canManage = computed(() => this.auth.canAny('invoice.manage', 'budget.book'));
  /** `budget.book`: "Buchung anlegen" of an invoice. */
  readonly canBook = computed(() => this.auth.can('budget.book'));
  /** The Bestellung that gets the new invoice ("Rechnung anlegen" at a Bestellung). */
  readonly forOrder = signal<{ id: string; number: string; title: string } | null>(null);

  /** < 768px: one primary action in the title row, the rest in a menu; forms as a sheet. */
  readonly phone = mediaQuery(MEDIA.phone);
  /** The list-detail layout, for its split state. */
  private readonly layout = viewChild(ListDetailLayoutComponent);
  private readonly listDetail = injectListDetailPage(this.layout);
  readonly split = this.listDetail.split;

  /** The status as coloured text. */
  readonly invoiceStatus = invoiceStatus;

  /** The ⋮ menu of a wider screen: the import (spec github.com/STUPA-MAKERS/ui-kit:001812). */
  readonly moreMenu = computed<RowMenuSection[]>(() => [
    { items: [{ id: 'import', label: this.i18n.translate('invoices.import'), icon: 'upload' }] },
  ]);

  /** The page actions that do not fit the title row of a phone. */
  readonly phoneMenu = computed<RowMenuSection[]>(() => [
    ...this.moreMenu(),
    { items: [{ id: 'select', label: this.i18n.translate('invoices.bulk.start'), icon: 'check' }] },
    refreshMenuSection((key) => this.i18n.translate(key)),
  ]);

  /** The rows show check boxes (spec github.com/STUPA-MAKERS/ui-kit:001811). */
  readonly selecting = signal(false);
  readonly selected = signal<ReadonlySet<string>>(new Set());
  readonly bulkBusy = signal(false);
  readonly selectedCount = computed(() => this.selected().size);
  readonly allSelected = computed(() => {
    const list = this.items();
    return list.length > 0 && list.every((i) => this.selected().has(i.id));
  });
  /** The selected rows that are still open: "Als bezahlt markieren" takes these. */
  readonly selectedOpen = computed(() =>
    this.items().filter((i) => this.selected().has(i.id) && i.status === 'open'),
  );
  /** The bulk delete confirmation is open. */
  readonly bulkConfirm = signal(false);
  /** Most rows one bulk delete may take, as for the bookings. */
  readonly bulkDeleteMax = 5;
  readonly bulkDeleteOverMax = computed(() => this.selectedCount() > this.bulkDeleteMax);
  /** Select-all must not enable mass deletion: the user picks each row for the delete. */
  readonly bulkDeleteBlocked = computed(
    () => this.bulkDeleteOverMax() || (this.allSelected() && this.selectedCount() > 1),
  );
  /** "3 ausgewählt", plus the delete cap once the selection is past it. */
  readonly selectionLabel = computed(() => {
    const count = this.i18n.translate('invoices.bulk.selectedCount', {
      count: String(this.selectedCount()),
    });
    if (!this.bulkDeleteOverMax()) return count;
    const cap = this.i18n.translate('invoices.bulk.deleteMax', { max: String(this.bulkDeleteMax) });
    return `${count} · ${cap}`;
  });
  /** Why the bulk delete is off, or null while it is on. */
  readonly bulkDeleteReason = computed(() => {
    if (this.bulkDeleteOverMax()) {
      return this.i18n.translate('invoices.bulk.deleteMaxBlocked', { max: String(this.bulkDeleteMax) });
    }
    if (this.bulkDeleteBlocked()) return this.i18n.translate('invoices.bulk.deleteAllBlocked');
    return null;
  });

  /** The cost-centre tree, for the swatches of the bookings in the detail. It loads once
   *  the first open invoice with a booking shows up. */
  readonly tree = signal<readonly BudgetTreeNode[]>([]);
  private treeRequested = false;
  readonly costCentres = computed(() => costCentreIndex(this.tree()));

  private readonly PAGE = 20;
  readonly items = signal<readonly Invoice[]>([]);
  readonly total = signal(0);
  /** The size of each segment under the other filters; null from an older backend. */
  private nextOffset = 0;
  readonly loading = signal(true);
  /**
   * Page 0 loads again (a filter, the search or a save) while the old rows show. They stay,
   * dimmed and inert, until the new ones arrive. `loading` means "nothing to show yet".
   */
  readonly reloading = signal(false);
  readonly loadingMore = signal(false);
  /** The search placeholder with the number of invoices (spec github.com/STUPA-MAKERS/ui-kit:000661). */
  readonly searchPlaceholder = computed(() =>
    searchPlaceholder(
      this.i18n,
      { plain: 'invoices.searchLabel', one: 'invoices.searchCountOne', many: 'invoices.searchCount' },
      this.total(),
      this.loading(),
    ),
  );
  readonly hasMore = computed(() => this.items().length < this.total());
  readonly q = signal('');
  readonly saving = signal(false);
  readonly importing = signal(false);
  /** True while a manual receipt upload runs in the create form. */
  readonly attaching = signal(false);
  /** Monotone request generation: a late answer of an older filter state is dropped. */
  private fetchEpoch = 0;

  readonly segment = signal<InvoiceSegment>('all');
  readonly grossMin = signal('');
  readonly grossMax = signal('');
  readonly issueFrom = signal('');
  readonly issueTo = signal('');
  readonly dueFrom = signal('');
  readonly dueTo = signal('');

  /**
   * Every filter of the chips and the search, declared once.
   *
   * The count, the reset and the request each read this list. A filter added to one and
   * forgotten in another is invisible: the control moves and the list does not change.
   * `filterSignals` is what the spec walks. The segment is not a filter of this list: it
   * keeps its value when the filters reset.
   */
  readonly filterSignals: readonly {
    readonly signal: WritableSignal<string>;
    readonly key: keyof InvoiceQuery;
    readonly numeric?: boolean;
  }[] = [
    { signal: this.grossMin, key: 'grossMin', numeric: true },
    { signal: this.grossMax, key: 'grossMax', numeric: true },
    { signal: this.issueFrom, key: 'issueFrom' },
    { signal: this.issueTo, key: 'issueTo' },
    { signal: this.dueFrom, key: 'dueFrom' },
    { signal: this.dueTo, key: 'dueTo' },
    { signal: this.q, key: 'q' },
  ];

  /** Active filters as the query part of a list request, with the segment. */
  filterParams(): InvoiceQuery {
    const set = this.filterSignals.flatMap((f) => {
      const value = f.signal().trim();
      return value === '' ? [] : [[f.key, f.numeric ? Number(value) : value] as const];
    });
    return { ...SEGMENT_QUERY[this.segment()], ...Object.fromEntries(set) };
  }

  /** The number of set filters (chips and search). */
  readonly activeFilterCount = computed(
    () => this.filterSignals.filter((f) => f.signal().trim() !== '').length,
  );

  /** The segments, by their labels alone (spec github.com/STUPA-MAKERS/ui-kit:000560). */
  readonly segmentOptions = computed<FilterSelectOption[]>(() =>
    SEGMENTS.map((value) => ({ value, label: this.i18n.translate(`invoices.segment.${value}`) })),
  );

  /** The invoice open in the detail (`?id=`). */
  readonly selectedId = signal('');
  private readonly fetchedInvoice = signal<Invoice | null>(null);
  readonly selectedMissing = signal(false);

  readonly selectedInvoice = computed<Invoice | null>(() => {
    const id = this.selectedId();
    if (!id) return null;
    const row = this.items().find((i) => i.id === id);
    if (row) return row;
    const fetched = this.fetchedInvoice();
    return fetched?.id === id ? fetched : null;
  });

  /**
   * The rows that a swipe took out and that wait for the answer, or for the end of the
   * undo of a delete. The list leaves them out, so the gap closes at once.
   */
  readonly swipedAway = signal<ReadonlySet<string>>(new Set());

  /**
   * The rows by the month of their invoice date. The invoices without one come last from the
   * server and form the group "Ohne Rechnungsdatum", never the month of their entry (spec 003021).
   */
  readonly groups = computed(() =>
    groupByMonth(
      this.items().filter((i) => !this.swipedAway().has(i.id)),
      (i) => i.issueDate,
      this.i18n.formatLocale(),
      { utc: true, undatedLabel: this.i18n.translate('invoices.group.noIssueDate') },
    ),
  );

  /** Debounced search, about 250 ms. It drives the `q` param of the server query. */
  onSearch(value: string): void {
    this.q.set(value);
    this.debouncedReload();
  }

  setSegment(value: string): void {
    const next = (SEGMENTS as readonly string[]).includes(value) ? (value as InvoiceSegment) : 'all';
    if (next === this.segment()) return;
    this.segment.set(next);
    this.reload();
  }

  onGrossRange(v: RangeValue): void {
    this.grossMin.set(v.from);
    this.grossMax.set(v.to);
    this.reload();
  }

  onIssueRange(v: RangeValue): void {
    this.issueFrom.set(v.from);
    this.issueTo.set(v.to);
    this.reload();
  }

  onDueRange(v: RangeValue): void {
    this.dueFrom.set(v.from);
    this.dueTo.set(v.to);
    this.reload();
  }

  resetFilters(): void {
    for (const f of this.filterSignals) f.signal.set('');
    this.reload();
  }

  /** The search reloads after a pause; the component's end drops a waiting reload. */
  private readonly debouncedReload = debounced(() => this.reload());

  readonly fileInput = viewChild<ElementRef<HTMLInputElement>>('fileInput');

  /** What the import found: the note at the top of the review form. */
  readonly importNotice = signal<ImportNotice>(null);
  /** The number of an invoice that exists already (N31), or null. */
  readonly importDuplicate = signal<string | null>(null);

  readonly statusOptions = computed<SelectOption[]>(() =>
    (['open', 'paid'] as const).map((v) => ({
      value: v,
      label: this.i18n.translate(`invoices.status.${v}`),
    })),
  );

  readonly createOpen = signal(false);
  readonly newNumber = signal('');
  readonly newSupplier = signal('');
  readonly newIssueDate = signal('');
  readonly newDueDate = signal('');
  readonly newNet = signal('');
  readonly newTax = signal('');
  readonly newGross = signal('');
  readonly newStatus = signal<InvoiceStatus>('open');
  readonly newNote = signal('');
  /** Receipt handle from the import. An empty value means manual entry. */
  readonly importToken = signal('');
  readonly importFileName = signal('');
  /** The size of the dropped or picked file in bytes, 0 when unknown. */
  readonly importFileSize = signal(0);
  private importFileMime = '';

  /** Number, supplier and a positive gross are required. */
  readonly canSubmitCreate = computed(() =>
    invoiceFieldsValid(this.newNumber(), this.newSupplier(), this.newGross()),
  );

  readonly editing = signal<Invoice | null>(null);
  readonly editNumber = signal('');
  readonly editSupplier = signal('');
  readonly editIssueDate = signal('');
  readonly editDueDate = signal('');
  readonly editNet = signal('');
  readonly editTax = signal('');
  readonly editGross = signal('');
  readonly editStatus = signal<InvoiceStatus>('open');
  readonly editNote = signal('');
  /**
   * The edit keeps a stored number or supplier: the field cannot become empty. An
   * invoice without them (from the API, the MCP server or an older import) still saves,
   * for example a change of its status to paid.
   */
  readonly editNumberRequired = computed(() => !!this.editing()?.number);
  readonly editSupplierRequired = computed(() => !!this.editing()?.supplier);
  readonly canSubmitEdit = computed(
    () =>
      (!this.editNumberRequired() || this.editNumber().trim() !== '') &&
      (!this.editSupplierRequired() || this.editSupplier().trim() !== '') &&
      Number(this.editGross()) > 0,
  );
  readonly confirmDelete = signal<Invoice | null>(null);
  /** "Als bezahlt markieren" runs for this invoice. */
  readonly markingPaid = signal<string | null>(null);

  /** The open form, or null. */
  readonly formMode = computed<'create' | 'edit' | null>(() =>
    this.createOpen() ? 'create' : this.editing() ? 'edit' : null,
  );

  /** The heading of the form sheet of a phone. */
  readonly formTitle = computed(() => {
    const mode = this.formMode();
    if (mode === 'edit') return this.i18n.translate('invoices.edit');
    if (mode === 'create' && this.importNotice() === 'parsed') {
      return this.i18n.translate('invoices.importReview');
    }
    return this.i18n.translate('invoices.add');
  });

  /** What the detail pane shows. */
  readonly detailView = computed<'form' | 'invoice' | 'missing' | 'none'>(() => {
    if (this.formMode() && !this.phone()) return 'form';
    if (this.selectedInvoice()) return 'invoice';
    if (this.selectedId() && this.selectedMissing()) return 'missing';
    return 'none';
  });

  /** One pane at a time the detail shows while a row or a form is open. */
  readonly detailOpen = computed(() => (!!this.formMode() && !this.phone()) || !!this.selectedId());

  /**
   * The query param map is subscribed, because the palette can send a hit here while the component
   * is active, and the router keeps it alive. The filters go back into the URL with `replaceUrl`,
   * so filtering does not fill the back button. The rows are tracked too, because a reload can drop
   * the open invoice from the list; it then loads by its id.
   */
  constructor() {
    prefetchDetails({
      items: this.items,
      key: (i) => i.id,
      reads: (i) => [inject(TodosApiService).linked('invoice', i.id)],
    });
    this.adoptUrl(this.route.snapshot.queryParamMap);
    this.reload();

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((qp) => {
      if (this.adoptUrl(qp)) this.reload();
      this.adoptCreateLink(qp);
    });

    effect(() => {
      const queryParams: Readonly<Record<string, string | null>> = {
        seg: this.segment() === 'all' ? null : this.segment(),
        ...Object.fromEntries(this.filterSignals.map((f) => [f.key, f.signal().trim() || null])),
      };
      untracked(
        () =>
          void this.router.navigate([], {
            relativeTo: this.route,
            queryParams,
            queryParamsHandling: 'merge',
            replaceUrl: true,
          }),
      );
    });

    effect(() => {
      const id = this.selectedId();
      const loading = this.loading();
      const rows = this.items();
      untracked(() => this.ensureSelected(id, loading, rows));
    });
    effect(() => {
      const inv = this.selectedInvoice();
      untracked(() => this.loadTreeOnce(inv));
    });
  }

  /**
   * Adopt the filters, the segment and the open row of the URL. Returns whether a filter
   * of the list changed.
   *
   * A click on another row while a form is open replaces the form, so the highlighted row and the
   * detail always agree.
   */
  private adoptUrl(qp: ParamMap): boolean {
    const updates = this.filterSignals
      .map((f) => ({ f, next: this.sanitizeFilter(f, qp.get(f.key as string) ?? '') }))
      .filter(({ f, next }) => next !== f.signal());
    for (const { f, next } of updates) f.signal.set(next);
    const raw = qp.get('seg') ?? 'all';
    const seg = (SEGMENTS as readonly string[]).includes(raw) ? (raw as InvoiceSegment) : 'all';
    const changed = updates.length > 0 || seg !== this.segment();
    this.segment.set(seg);
    const id = qp.get('id') ?? '';
    if (id !== this.selectedId()) {
      if (id) this.closeForms();
      this.selectedId.set(id);
      this.selectedMissing.set(false);
    }
    return changed;
  }

  /**
   * A query string is typed by whoever holds the link, so it can name a value the chips
   * could never produce. A bad number would reach the request as `NaN`.
   */
  private sanitizeFilter(f: { readonly numeric?: boolean }, raw: string): string {
    const value = raw.trim();
    if (value === '') return '';
    if (f.numeric) return Number.isFinite(Number(value)) ? value : '';
    return value;
  }

  money(amount: string): string {
    return formatMoney(amount, this.i18n.formatLocale());
  }

  /** Only the date part counts, because a `createdAt` keeps the day the server wrote. */
  day(iso: string | null): string {
    return dayMonth(iso?.slice(0, 10), this.i18n.formatLocale());
  }

  /** The title of a row: the supplier, else the number. */
  titleOf(i: Invoice): string {
    return i.supplier || i.number || this.i18n.translate('invoices.untitled');
  }

  /** Reload page 0 after a filter change, without emptying the list first. */
  protected reload(): void {
    this.fetchEpoch++;
    this.nextOffset = 0;
    this.loading.set(this.items().length === 0);
    this.reloading.set(this.items().length > 0);
    this.loadingMore.set(false);
    this.fetch(true);
  }

  loadMore(): void {
    if (this.loadingMore() || this.loading() || this.reloading() || !this.hasMore()) return;
    this.loadingMore.set(true);
    this.fetch(false);
  }

  private fetch(initial: boolean): void {
    const epoch = this.fetchEpoch;
    this.api
      .listInvoicesPaged({
        ...this.filterParams(),
        limit: this.PAGE,
        offset: this.nextOffset,
      })
      .subscribe({
        next: (page) => {
          if (epoch !== this.fetchEpoch) return;
          this.total.set(page.total);
          this.items.update((cur) => (initial ? page.items : [...cur, ...page.items]));
          this.nextOffset = page.offset + page.items.length;
          this.loading.set(false);
          this.reloading.set(false);
          this.loadingMore.set(false);
        },
        error: () => {
          if (epoch !== this.fetchEpoch) return;
          if (initial) {
            this.items.set([]);
            this.total.set(0);
          }
          this.loading.set(false);
          this.reloading.set(false);
          this.loadingMore.set(false);
        },
      });
  }

  /** Load the open invoice when it is not among the loaded rows (a deep link, or a row
   *  that a reload dropped). */
  private ensureSelected(id: string, loading: boolean, rows: readonly Invoice[]): void {
    if (!id || loading || rows.some((i) => i.id === id)) return;
    if (this.fetchedInvoice()?.id === id) return;
    this.api.getInvoice(id).subscribe({
      next: (inv) => {
        if (this.selectedId() !== id) return;
        this.fetchedInvoice.set(inv);
      },
      error: () => {
        if (this.selectedId() === id) this.selectedMissing.set(true);
      },
    });
  }

  /** Load the tree for the swatches, once, and only when a booking needs a colour. */
  private loadTreeOnce(inv: Invoice | null): void {
    if (this.treeRequested || !(inv?.linkedBookings?.length ?? 0)) return;
    this.treeRequested = true;
    this.api.tree().subscribe({
      next: (nodes) => this.tree.set(nodes),
      error: () => this.tree.set([]),
    });
  }

  /** Open an invoice in the detail. The URL keeps it, so the back button closes it. */
  openInvoice(id: string): void {
    this.closeForms();
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { id },
      queryParamsHandling: 'merge',
    });
  }

  /** "Zur Liste": close the form, else the open row. */
  closeDetail(): void {
    if (this.formMode()) {
      this.closeForms();
      return;
    }
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { id: null },
      queryParamsHandling: 'merge',
    });
  }

  closeForms(): void {
    this.createOpen.set(false);
    this.editing.set(null);
  }

  /** Files dropped on the page (outside the drop zone). One import at a time. */
  onFilesDropped(files: File[]): void {
    if (this.canManage() && files[0]) this.importFile(files[0]);
  }

  onFilePicked(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (file) this.importFile(file);
    input.value = '';
  }

  /** Files from the drop zone. One import at a time, so the first PDF counts. */
  onZoneFiles(files: File[]): void {
    if (this.canManage() && files[0]) this.importFile(files[0]);
  }

  /** The zone takes PDFs only. */
  onZoneRejected(): void {
    this.toast.show(this.i18n.translate('invoices.toast.notPdf'), 'error');
  }

  onHeaderMenu(item: RowMenuItem): void {
    if (isRefreshItem(item)) return reloadLikePull(() => this.reload());
    if (item.id === 'import') this.fileInput()?.nativeElement.click();
    else if (item.id === 'select') this.startSelecting();
  }

  /**
   * `?new=invoice&order=<id>` ("Rechnung anlegen" at a Bestellung) opens the form of a new
   * invoice with the Händler of that Bestellung as the supplier. The page then takes the
   * parameters away, so a reload does not open the form again.
   */
  private adoptCreateLink(qp: ParamMap): void {
    if (qp.get('new') !== 'invoice') return;
    const orderId = qp.get('order');
    if (this.canManage()) {
      this.openCreate();
      if (orderId) this.takeOrder(orderId);
    }
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { new: null, order: null },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  /** Read the Bestellung of the new invoice and take its Händler as the supplier. */
  private takeOrder(id: string): void {
    this.orders.get(id).subscribe({
      next: (order) => {
        if (!this.createOpen()) return;
        this.forOrder.set({ id: order.id, number: order.number, title: order.title });
        if (!this.newSupplier().trim()) this.newSupplier.set(order.supplier ?? '');
      },
      error: () => this.toast.show(this.i18n.translate('orders.error.load'), 'error'),
    });
  }

  /** The new invoice becomes the invoice of the Bestellung that the form was opened for. */
  private linkOrder(orderId: string, invoiceId: string): void {
    this.orders
      .get(orderId)
      .pipe(switchMap((order) => this.orders.setInvoice(order.id, invoiceId, order.version ?? 1)))
      .subscribe({
        next: (order) =>
          this.toast.show(
            this.i18n.translate('orders.invoice.linked', { number: order.number }),
            'success',
          ),
        error: () => this.toast.show(this.i18n.translate('orders.invoice.linkFailed'), 'error'),
      });
  }

  /** Parse a PDF. On success, prefill the form. Without ZUGFeRD data, open it empty. */
  private importFile(file: File): void {
    if (this.importing()) return;
    this.importing.set(true);
    this.api.parseInvoice(file).subscribe({
      next: (parsed) => {
        this.importing.set(false);
        this.prefillFromParse(parsed, file.size);
      },
      error: (err) => {
        this.importing.set(false);
        const code = (err as { error?: { code?: string } } | null)?.error?.code;
        if (code === 'invoice_not_zugferd') {
          this.openCreate(this.createOpen());
          this.importNotice.set('manual');
          this.attachFile(file);
        } else {
          this.toast.show(this.failureText(err), 'error');
        }
      },
    });
  }

  private prefillFromParse(p: InvoiceParseResult, size: number): void {
    if (!this.createOpen()) this.forOrder.set(null);
    this.closeForms();
    this.newNumber.set(p.number ?? '');
    this.newSupplier.set(p.supplier ?? '');
    this.newIssueDate.set(p.issueDate ?? '');
    this.newDueDate.set(p.dueDate ?? '');
    this.newNet.set(p.netAmount ?? '');
    this.newTax.set(p.taxAmount ?? '');
    this.newGross.set(p.grossAmount ?? '');
    this.newStatus.set('open');
    this.newNote.set('');
    this.importToken.set(p.fileToken);
    this.importFileName.set(p.fileName);
    this.importFileSize.set(size);
    this.importFileMime = p.fileMime;
    this.importNotice.set('parsed');
    this.importDuplicate.set(p.duplicate ? (p.number ?? '') : null);
    this.createOpen.set(true);
  }

  /** Upload the receipt PDF and keep it as an attachment. It serves manual entry and a
   *  drop without ZUGFeRD data. */
  private attachFile(file: File): void {
    if (this.attaching()) return;
    this.attaching.set(true);
    this.api.uploadInvoiceFile(file).subscribe({
      next: (res) => {
        this.attaching.set(false);
        this.importToken.set(res.fileToken);
        this.importFileName.set(res.fileName);
        this.importFileSize.set(file.size);
        this.importFileMime = res.fileMime;
      },
      error: (err) => {
        this.attaching.set(false);
        this.toast.show(this.failureText(err), 'error');
      },
    });
  }

  onCreateFilePicked(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) this.attachFile(file);
  }

  clearAttachment(): void {
    this.importToken.set('');
    this.importFileName.set('');
    this.importFileSize.set(0);
    this.importFileMime = '';
  }

  /**
   * "Vorhandene öffnen" at a duplicate: search for the number in every segment. The
   * review closes; the list shows the invoice that exists.
   */
  openDuplicate(): void {
    const number = this.importDuplicate();
    if (!number) return;
    this.closeForms();
    this.q.set(number);
    this.segment.set('all');
    this.reload();
  }

  /** Open the empty form. `keepOrder` keeps the Bestellung of an import into the open form. */
  openCreate(keepOrder = false): void {
    if (!keepOrder) this.forOrder.set(null);
    this.closeForms();
    this.newNumber.set('');
    this.newSupplier.set('');
    this.newIssueDate.set('');
    this.newDueDate.set('');
    this.newNet.set('');
    this.newTax.set('');
    this.newGross.set('');
    this.newStatus.set('open');
    this.newNote.set('');
    this.importToken.set('');
    this.importFileName.set('');
    this.importFileSize.set(0);
    this.importFileMime = '';
    this.importNotice.set(null);
    this.importDuplicate.set(null);
    this.createOpen.set(true);
  }

  create(event: Event): void {
    event.preventDefault();
    if (!this.canSubmitCreate() || this.saving()) return;
    this.saving.set(true);
    this.api
      .createInvoice({
        number: this.newNumber().trim(),
        supplier: this.newSupplier().trim(),
        issueDate: this.newIssueDate() || null,
        dueDate: this.newDueDate() || null,
        netAmount: this.newNet().trim() || null,
        taxAmount: this.newTax().trim() || null,
        grossAmount: this.newGross(),
        status: this.newStatus(),
        note: this.newNote().trim() || null,
        fileToken: this.importToken() || null,
        fileName: this.importToken() ? this.importFileName() : null,
        fileMime: this.importToken() ? this.importFileMime || null : null,
      })
      .subscribe({
        next: (created) => {
          this.saving.set(false);
          this.createOpen.set(false);
          this.toast.show(this.i18n.translate('invoices.toast.created'), 'success');
          this.reload();
          const order = this.forOrder();
          this.forOrder.set(null);
          if (created?.id && order) this.linkOrder(order.id, created.id);
          if (created?.id) this.openInvoice(created.id);
        },
        error: (err) => {
          this.saving.set(false);
          this.toast.show(this.failureText(err), 'error');
        },
      });
  }

  openEdit(i: Invoice): void {
    this.closeForms();
    this.editing.set(i);
    this.editNumber.set(i.number ?? '');
    this.editSupplier.set(i.supplier ?? '');
    this.editIssueDate.set(i.issueDate ?? '');
    this.editDueDate.set(i.dueDate ?? '');
    this.editNet.set(i.netAmount ?? '');
    this.editTax.set(i.taxAmount ?? '');
    this.editGross.set(i.grossAmount);
    this.editStatus.set(i.status);
    this.editNote.set(i.note ?? '');
  }

  saveEdit(event: Event): void {
    event.preventDefault();
    const i = this.editing();
    if (!i || !this.canSubmitEdit() || this.saving()) return;
    this.saving.set(true);
    this.api
      .updateInvoice(i.id, {
        number: this.editNumber().trim() || null,
        supplier: this.editSupplier().trim() || null,
        issueDate: this.editIssueDate() || null,
        dueDate: this.editDueDate() || null,
        netAmount: this.editNet().trim() || null,
        taxAmount: this.editTax().trim() || null,
        grossAmount: this.editGross(),
        status: this.editStatus(),
        note: this.editNote().trim() || null,
      })
      .subscribe({
        next: (updated) => {
          this.saving.set(false);
          this.editing.set(null);
          this.replaceRow(updated);
          this.toast.show(this.i18n.translate('invoices.toast.saved'), 'success');
          if (updated.status !== i.status) this.reload();
        },
        error: (err) => {
          this.saving.set(false);
          this.toast.show(this.failureText(err), 'error');
        },
      });
  }

  /** "Als bezahlt markieren": the existing update with `status: paid`. */
  markPaid(i: Invoice): void {
    if (this.markingPaid() || i.status === 'paid') return;
    this.markingPaid.set(i.id);
    this.api.updateInvoice(i.id, { status: 'paid' }).subscribe({
      next: (updated) => {
        this.markingPaid.set(null);
        this.replaceRow(updated);
        this.toast.show(this.i18n.translate('invoices.toast.paid'), 'success');
        this.reload();
      },
      error: (err) => {
        this.markingPaid.set(null);
        this.toast.show(this.failureText(err), 'error');
      },
    });
  }

  /** "Buchung anlegen": the booking form of the bookings page with this invoice. */
  createBooking(i: Invoice): void {
    void this.router.navigate(['/expenses'], { queryParams: { new: 'booking', invoice: i.id } });
  }

  /**
   * Put a saved invoice into the list. The open invoice is also kept apart: a reload
   * after a status change can drop its row from the segment, and the detail must still
   * show it.
   */
  private replaceRow(updated: Invoice): void {
    this.items.update((list) => list.map((x) => (x.id === updated.id ? { ...x, ...updated } : x)));
    if (updated.id === this.selectedId() || this.fetchedInvoice()?.id === updated.id) {
      this.fetchedInvoice.set(updated);
    }
  }

  askDelete(i: Invoice): void {
    this.confirmDelete.set(i);
  }

  doDelete(): void {
    const i = this.confirmDelete();
    if (!i || this.saving()) return;
    this.saving.set(true);
    this.api.deleteInvoice(i.id).subscribe({
      next: () => {
        this.saving.set(false);
        this.confirmDelete.set(null);
        this.closeForms();
        this.items.update((list) => list.filter((x) => x.id !== i.id));
        this.total.update((t) => Math.max(0, t - 1));
        this.toast.show(this.i18n.translate('invoices.toast.deleted'), 'success');
        if (i.id === this.selectedId()) this.closeDetail();
        this.reload();
      },
      error: () => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('invoices.toast.failed'), 'error');
      },
    });
  }

  /**
   * The receipt opens in the file viewer (spec github.com/STUPA-MAKERS/ui-kit:001080). The API streams the PDF because
   * MinIO is internal; the viewer frames its sandboxed preview (spec 001083).
   */
  openFile(i: Invoice): void {
    this.files.open({ name: i.fileName || 'Beleg.pdf', url: this.api.invoiceFileUrl(i.id), kind: 'pdf' });
  }

  /** The row menu of an invoice. */
  rowMenu(i: Invoice): RowMenuSection[] {
    const manage = this.canManage();
    const t = (key: TranslationKey): string => this.i18n.translate(key);
    const edit: RowMenuItem = { id: 'edit', label: t('action.edit'), icon: 'edit' };
    const paid: RowMenuItem = { id: 'paid', label: t('invoices.markPaid'), icon: 'check' };
    const book: RowMenuItem = { id: 'book', label: t('invoices.createBooking'), icon: 'plus' };
    const file: RowMenuItem = { id: 'file', label: t('invoices.openFile'), icon: 'file' };
    const items: RowMenuItem[] = [
      ...(manage ? [edit] : []),
      ...(manage && i.status === 'open' ? [paid] : []),
      ...(this.canBook() ? [book] : []),
      ...(i.hasFile ? [file] : []),
    ];
    const remove: RowMenuSection = {
      items: [{ id: 'delete', label: t('action.delete'), icon: 'trash', danger: true }],
    };
    return [...(items.length ? [{ items }] : []), ...(manage ? [remove] : [])];
  }

  onRowMenu(item: RowMenuItem, i: Invoice): void {
    if (item.id === 'edit') this.openEdit(i);
    else if (item.id === 'paid') this.markPaid(i);
    else if (item.id === 'book') this.createBooking(i);
    else if (item.id === 'file') this.openFile(i);
    else if (item.id === 'delete') this.askDelete(i);
  }

  startSelecting(): void {
    if (!this.canManage()) return;
    this.selecting.set(true);
  }

  /** The head button "Mehrere auswählen" is a toggle: a second press ends the selection (spec github.com/STUPA-MAKERS/ui-kit:001811). */
  toggleSelecting(): void {
    if (this.selecting()) this.stopSelecting();
    else this.startSelecting();
  }

  stopSelecting(): void {
    this.selecting.set(false);
    this.selected.set(new Set());
    this.bulkConfirm.set(false);
  }

  isSelected(id: string): boolean {
    return this.selected().has(id);
  }

  toggleSelect(id: string, checked: boolean): void {
    this.selected.update((cur) =>
      checked ? new Set([...cur, id]) : new Set([...cur].filter((x) => x !== id)),
    );
  }

  toggleSelectAll(checked: boolean): void {
    this.selected.set(checked ? new Set(this.items().map((i) => i.id)) : new Set());
  }

  /**
   * A long press or the swipe to the left: start the selection with this invoice, or, in
   * the selection already, toggle it.
   */
  selectWith(i: Invoice): void {
    if (!this.canManage()) return;
    if (!this.selecting()) {
      this.startSelecting();
      this.toggleSelect(i.id, true);
      return;
    }
    this.toggleSelect(i.id, !this.isSelected(i.id));
  }

  /** A row in selection mode: a click toggles it. */
  onRowActivate(i: Invoice): void {
    if (this.selecting()) this.toggleSelect(i.id, !this.isSelected(i.id));
  }

  /** "Als bezahlt markieren" for every selected open invoice, one after the other. */
  runBulkPaid(): void {
    const ids = this.selectedOpen().map((i) => i.id);
    if (!ids.length || this.bulkBusy()) return;
    this.runBulk(ids, (id) => this.api.updateInvoice(id, { status: 'paid' }), 'invoices.bulk.paidDone');
  }

  askBulkDelete(): void {
    if (!this.selectedCount() || this.bulkDeleteBlocked()) return;
    this.bulkConfirm.set(true);
  }

  /** The disabled button is an affordance, not a control, so the cap is checked here too. */
  runBulkDelete(): void {
    const ids = [...this.selected()];
    if (!ids.length || this.bulkBusy() || this.bulkDeleteBlocked()) return;
    this.runBulk(ids, (id) => this.api.deleteInvoice(id), 'invoices.bulk.deleteDone');
  }

  /** Run one request per id in order; the first failure stops the rest. */
  private runBulk(
    ids: readonly string[],
    call: (id: string) => Observable<unknown>,
    doneKey: TranslationKey,
  ): void {
    this.bulkBusy.set(true);
    const finish = (failed: boolean): void => {
      this.bulkBusy.set(false);
      this.stopSelecting();
      this.reload();
      if (failed) this.toast.show(this.i18n.translate('invoices.bulk.failed'), 'error');
      else this.toast.show(this.i18n.translate(doneKey, { count: String(ids.length) }), 'success');
    };
    from(ids)
      .pipe(concatMap((id) => call(id)))
      .subscribe({
        error: () => finish(true),
        complete: () => finish(false),
      });
  }

  /** The swipe to the left: start the selection with this invoice. */
  swipeLeft(): RowSwipeAction | null {
    if (!this.canManage()) return null;
    return { id: 'select', label: this.i18n.translate('invoices.bulk.pick'), icon: 'check' };
  }

  /** The swipe to the right of a phone: "Als bezahlt markieren" of the row menu. */
  swipeRight(menu: readonly RowMenuSection[]): RowSwipeAction | null {
    return swipeFrom(menu, 'paid', this.filterParams().status === 'open');
  }

  /** A swipe of a phone carried out an item of the row menu. */
  onRowSwiped(action: RowSwipeAction, i: Invoice): void {
    if (action.id === 'paid') this.swipePaid(i, action.leaves === true);
    else if (action.id === 'select') this.selectWith(i);
  }

  /**
   * Mark as paid at once, with an undo in the toast. The undo is the same update with
   * `status: open`, the way the edit form sets it back.
   */
  private swipePaid(i: Invoice, leaves: boolean): void {
    if (leaves) this.setSwipedAway(i.id, true);
    const settle = (updated: Invoice | null): void => {
      if (updated) this.replaceRow(updated);
      this.setSwipedAway(i.id, false);
      this.reload();
    };
    this.api.updateInvoice(i.id, { status: 'paid' }).subscribe({
      next: (updated) => {
        this.replaceRow(updated);
        this.reload();
        this.toast.show({
          text: this.i18n.translate('invoices.toast.paid'),
          action: { key: 'action', label: this.i18n.translate('action.undo'), icon: 'undo' },
          kind: 'success',
          closed: (how) => {
            if (how !== 'action') {
              this.setSwipedAway(i.id, false);
              return;
            }
            this.api.updateInvoice(i.id, { status: 'open' }).subscribe({
              next: (back) => settle(back),
              error: (err) => {
                settle(null);
                this.toast.show(this.failureText(err), 'error');
              },
            });
          },
        });
      },
      error: (err) => {
        this.setSwipedAway(i.id, false);
        this.toast.show(this.failureText(err), 'error');
      },
    });
  }

  private setSwipedAway(id: string, away: boolean): void {
    this.swipedAway.update((cur) =>
      away ? new Set([...cur, id]) : new Set([...cur].filter((x) => x !== id)),
    );
  }

  rowMenuLabel(i: Invoice): string {
    return this.i18n.translate('invoices.rowMenu', { number: i.number || i.supplier || '' });
  }

  private failureText(err: unknown): string {
    return problemDetail(err) || this.i18n.translate('invoices.toast.failed');
  }
}
