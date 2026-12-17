import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { ApiClient } from '@core/api/api-client.service';
import { ORDER_BILLINGS, type Order, type OrderBilling, type OrderQuery, OrdersApiService } from '@core/api/orders.service';
import { StatusCatalog } from '@core/api/statuses.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { formatMoney } from '@shared/format-money';
import { STATUS_CHIP, openKeys, pickedKeys, statusChip, wantedKeys } from '@shared/status-chip';
import {
  type Action,
  type FilterDef,
  type FilterOption,
  type ListQuery,
  type ListRow,
  type LoadState,
  ConfirmDialogComponent,
  ToastService,
  downloadBlob,
} from '@stupa-makers/ui-kit';
import { ListDetailScreenComponent, type ScreenAction, type ScreenSelection } from '@stupa-makers/ui-kit/screens';
import { type BulkCalls, BulkActionsComponent, bulkActions } from '@shared/ui/bulk-actions/bulk-actions.component';
import { BudgetTreeApi, flattenBudgetOptions } from '../budget/budget-tree.api';
import { BUDGET_PERMISSIONS } from '../../layout/nav.service';
import { OrderInvoiceDialogComponent } from './order-invoice-dialog.component';
import { ORDER_KIND_LABEL, orderRowActions, shownPrice } from './orders.util';
import { OrdersRefresh } from './orders-refresh';

/** How many rows one read of the list brings. */
export const ORDERS_PAGE_SIZE = 50;

const BILLING_LABEL: Readonly<Record<OrderBilling, TranslationKey>> = {
  unbooked: 'orders.billing.unbooked',
  booked: 'orders.billing.booked',
};

const isBilling = (value: unknown): value is OrderBilling => ORDER_BILLINGS.includes(value as OrderBilling);

const text = (value: unknown): string | undefined =>
  typeof value === 'string' && value !== '' ? value : undefined;

/** The filter of the API from the query of the screen. */
export function orderQuery(query: ListQuery): OrderQuery {
  const f = query.filters;
  return {
    billing: isBilling(f['billing']) ? f['billing'] : undefined,
    fiscalYear: text(f['fiscalYear']),
    budget: text(f['budget']),
    teamId: text(f['team']),
    kind: text(f['kind']),
    buyer: text(f['buyer']),
    q: text(query.search.trim()),
  };
}

/**
 * The page "Bestellungen": the Bestellungen of every Antrag that the person reads, as a
 * list with the detail beside it.
 *
 * The chip Status offers the statuses of the list "Bestellzustände" and starts with those
 * of the kind `open` (spec 003440). The chip Abrechnung splits by the booking state (spec
 * 003441). No chip shows a count. The other chips filter by Haushaltsjahr, Kostenstelle,
 * Team, kind and the own purchases, and the search reads the number, the Bezeichnung,
 * the Händler and the Bestellnummer. The search and the chips live in the URL. A row opens
 * its Bestellung in the pane. A person with `org.finance.order.manage` selects several Bestellungen to
 * set one status or to delete them (spec 003284).
 */
@Component({
  selector: 'app-orders-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ListDetailScreenComponent,
    BulkActionsComponent,
    ConfirmDialogComponent,
    OrderInvoiceDialogComponent,
  ],
  templateUrl: './orders-page.component.html',
})
export class OrdersPageComponent {
  private readonly api = inject(OrdersApiService);
  private readonly client = inject(ApiClient);
  private readonly budget = inject(BudgetTreeApi);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly statuses = inject(StatusCatalog);
  private readonly router = inject(Router);
  private readonly refresh = inject(OrdersRefresh);

  protected readonly canManage = computed(() => this.auth.can('org.finance.order.manage'));
  /** `org.finance.export`: the XLSX file of the list (spec 002886). */
  protected readonly canExport = computed(() => this.auth.can('org.finance.export'));

  private readonly orders = signal<readonly Order[]>([]);
  private readonly total = signal(0);
  private readonly phase = signal<'loading' | 'ready' | 'error'>('loading');
  private readonly statusList = this.statuses.list('order');
  /** The statuses picked in the chip; none means those of the kind `open`. */
  private readonly picked = signal<readonly string[]>([]);
  private readonly openStatuses = computed(() => openKeys(this.statusList()));
  /** The first query arrived; before it, a loaded status list starts no read. */
  private queried = false;
  private readonly filter = signal<OrderQuery>({});
  /** Counts the reads, so an answer of an older filter is dropped. */
  private seq = 0;

  private readonly years = signal<readonly FilterOption[]>([]);
  private readonly centres = signal<readonly FilterOption[]>([]);
  private readonly teams = signal<readonly FilterOption[]>([]);

  protected readonly filters = computed<readonly FilterDef[]>(() => {
    const t = (key: TranslationKey): string => this.i18n.translate(key);
    const me = this.auth.userId();
    const single = (key: string, label: TranslationKey, options: readonly FilterOption[]): FilterDef => ({
      key,
      label: t(label),
      kind: 'single',
      options,
      value: null,
    });
    return [
      statusChip(t('orders.filter.status'), this.statusList(), (s) => this.statuses.name(s)),
      single(
        'billing',
        'orders.filter.billing',
        ORDER_BILLINGS.map((value) => ({ value, label: t(BILLING_LABEL[value]) })),
      ),
      ...(this.years().length ? [single('fiscalYear', 'orders.filter.fiscalYear', this.years())] : []),
      ...(this.centres().length ? [single('budget', 'orders.filter.budget', this.centres())] : []),
      ...(this.teams().length > 1 ? [single('team', 'orders.filter.team', this.teams())] : []),
      single('kind', 'orders.field.kind', [
        { value: 'order', label: t(ORDER_KIND_LABEL.order) },
        { value: 'outlay', label: t(ORDER_KIND_LABEL.outlay) },
      ]),
      ...(me ? [single('buyer', 'orders.filter.buyer', [{ value: me, label: t('orders.filter.mine') }])] : []),
    ];
  });

  protected readonly actions = computed<readonly Action[]>(() => [
    ...(this.canManage()
      ? [
          {
            key: 'new',
            label: this.i18n.translate('orders.dialog.create'),
            icon: 'plus',
            priority: 'fab',
            route: { commands: ['/orders', 'new'] },
          } as const,
        ]
      : []),
    ...(this.canExport()
      ? [
          {
            key: 'export',
            label: this.i18n.translate('orders.page.export'),
            icon: 'download',
            priority: 'menu',
          } as const,
        ]
      : []),
  ]);

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const rows = this.orders().map((o) => this.row(o));
    switch (this.phase()) {
      case 'loading':
        return rows.length ? { state: 'loading', previous: rows } : { state: 'loading' };
      case 'error':
        return {
          state: 'error',
          message: this.i18n.translate('orders.page.error'),
          retry: () => this.load(),
        };
      case 'ready':
        return rows.length
          ? { state: 'ready', data: rows, more: rows.length < this.total() }
          : {
              state: 'empty',
              heading: this.i18n.translate('orders.page.empty'),
              icon: 'package',
            };
    }
  });

  constructor() {
    this.refresh.changed
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.load());
    this.loadOptions();
    effect(() => {
      const open = this.openStatuses();
      untracked(() => {
        if (this.queried && open.length && !this.picked().length) this.load();
      });
    });
  }

  protected onQuery(query: ListQuery): void {
    this.queried = true;
    this.picked.set(pickedKeys(query.filters[STATUS_CHIP]));
    this.filter.set(orderQuery(query));
    this.load();
  }

  /** The filter of the API with the statuses that the list reads (spec 003440). */
  private wanted(): OrderQuery {
    return { ...this.filter(), status: wantedKeys(this.picked(), this.statusList()) };
  }

  /** The multiple selection for a person with `org.finance.order.manage` (spec 003284). */
  protected readonly selection = computed<ScreenSelection | null>(() =>
    this.canManage() ? { actions: bulkActions((key) => this.i18n.translate(key)) } : null,
  );
  private readonly bulk = viewChild.required(BulkActionsComponent);
  protected readonly bulkCalls: BulkCalls = {
    setStatus: (id, status) =>
      this.api.setStatus(id, status, this.orders().find((o) => o.id === id)?.version ?? 1),
    remove: (id) => this.api.remove(id),
  };

  private readonly invoiceDialog = viewChild.required(OrderInvoiceDialogComponent);
  /** The Bestellung whose row asks for its delete (spec 003406). */
  protected readonly removing = signal<Order | null>(null);
  protected readonly removeBusy = signal(false);

  /** The rights that the actions of a Bestellung need (spec 002870). */
  private readonly rights = computed(() => ({
    manage: this.canManage(),
    budget: this.auth.canAny(...BUDGET_PERMISSIONS),
    book: this.auth.can('org.finance.booking.manage'),
  }));

  protected onAction({ key, ids }: ScreenAction): void {
    if (this.rowAction(key, ids?.[0])) return;
    if (this.bulk().open(key, ids, this.orders().length)) return;
    if (key !== 'export') return;
    this.api
      .exportXlsx(this.wanted())
      .subscribe({
        next: (blob) => downloadBlob(blob, 'bestellungen.xlsx'),
        error: () => this.toast.show(this.i18n.translate('orders.page.exportError'), 'error'),
      });
  }

  /** An action from the ⋮ of a Bestellung row (spec 003406); false for every other action. */
  private rowAction(key: string, id: string | undefined): boolean {
    const order = this.orders().find((o) => o.id === id);
    if (!order) return false;
    switch (key) {
      case 'invoiceLink':
        this.invoiceDialog().start(order);
        return true;
      case 'invoiceUnlink':
        this.api.setInvoice(order.id, null, order.version ?? 1).subscribe({
          next: (saved) => this.changed(saved),
          error: (err: { error?: { code?: string } | null }) => this.failed(err),
        });
        return true;
      case 'delete':
        this.removing.set(order);
        return true;
      default:
        return false;
    }
  }

  /** A row changed a Bestellung: the list and its open detail read it again. */
  protected changed(order: Order): void {
    this.refresh.touchItem(order.id);
    this.load();
  }

  protected failed(err: { error?: { code?: string } | null }): void {
    const stale = err.error?.code === 'order_version_conflict';
    this.toast.show(this.i18n.translate(stale ? 'orders.error.version' : 'orders.error.save'), 'error');
    this.load();
  }

  /** Delete the Bestellung of a row; an open detail of it closes (spec 003406). */
  protected remove(): void {
    const order = this.removing();
    if (!order || this.removeBusy()) return;
    this.removeBusy.set(true);
    this.api.remove(order.id).subscribe({
      next: () => {
        this.removeBusy.set(false);
        this.removing.set(null);
        if (this.router.url.split('?')[0].startsWith(`/orders/${order.id}`)) {
          void this.router.navigate(['/orders'], { queryParamsHandling: 'preserve' });
        }
        this.load();
      },
      error: (err: { error?: { code?: string } | null }) => {
        this.removeBusy.set(false);
        this.removing.set(null);
        const key = err.error?.code === 'order_has_bookings' ? 'orders.error.hasBookings' : 'orders.error.delete';
        this.toast.show(this.i18n.translate(key), 'error');
      },
    });
  }

  /** Read the next rows of the list. */
  protected more(): void {
    this.load(this.orders().length);
  }

  /** Read the list with the filter; `offset` above 0 adds the next rows. */
  protected load(offset = 0): void {
    this.seq += 1;
    const seq = this.seq;
    this.phase.set('loading');
    this.api.page({ ...this.wanted(), limit: ORDERS_PAGE_SIZE, offset }).subscribe({
      next: (page) => {
        if (seq !== this.seq) return;
        this.orders.update((old) => (offset ? [...old, ...page.items] : page.items));
        this.total.set(page.total);
        this.phase.set('ready');
      },
      error: () => {
        if (seq === this.seq) this.phase.set('error');
      },
    });
  }

  /** The options of the chips. A read that fails leaves its chip out. */
  private loadOptions(): void {
    this.budget.listBudgetYears().subscribe({
      next: (years) =>
        this.years.set(
          years.map((y) => ({ value: y.fiscalYearId, label: `${y.budgetName} ${y.display}` })),
        ),
      error: () => undefined,
    });
    this.budget.tree().subscribe({
      next: (tree) => this.centres.set(flattenBudgetOptions(tree)),
      error: () => undefined,
    });
    this.client.listMeetingFilterTeams().subscribe({
      next: (teams) => this.teams.set(teams.map((g) => ({ value: g.id, label: g.name }))),
      error: () => undefined,
    });
  }

  private money(value: unknown): string {
    return formatMoney(value, this.i18n.formatLocale());
  }

  private row(order: Order): ListRow {
    const price = shownPrice(order);
    return {
      id: order.id,
      title: order.title,
      meta: [order.applicationTitle, order.supplier].filter((part): part is string => !!part),
      status: {
        label: this.statuses.label('order', order.status),
        kind: this.statuses.tone('order', order.status),
      },
      trailing: this.money(price.amount) || undefined,
      link: { commands: ['/orders', order.id] },
      actions: orderRowActions(order, this.rights(), (key) => this.i18n.translate(key)),
    };
  }
}
