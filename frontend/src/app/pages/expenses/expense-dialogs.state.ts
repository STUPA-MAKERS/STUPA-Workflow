import { computed, inject, signal } from '@angular/core';
import { type Observable, map, of } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { type Order, OrdersApiService } from '@core/api/orders.service';
import { FeatureService } from '@core/features/feature.service';
import { I18nService } from '@core/i18n/i18n.service';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { type LookupOption, type LookupSearch, type SelectOption, ToastService } from '@stupa-makers/ui-kit';
import type { Uuid } from '@core/api/models';
import {
  BudgetTreeApi,
  type BudgetYear,
  FISCAL_YEAR_CLOSED,
  type Expense,
  type ExpenseKind,
  type FiscalYear,
  type Invoice,
  type PaymentMethod,
} from '../budget/budget-tree.api';
import { problemCode, problemDetail } from '@core/api/problem';
import { dateFitsBudgetYear } from '../budget/budget-year-select/budget-year-select.util';
import { findTopBudgetNode } from '../budget/expense-display.util';
import type { ExpensesListState } from './expenses-list.state';
import type { ExpenseSubBookingsState } from './expense-sub-bookings.state';
import type { ExpenseTransfersState } from './expense-transfers.state';
import { formatMoney } from '@shared/format-money';
import { EventLinkState } from '../../features/todos/event-link.state';
import { bookingPayee, bookingRest } from '../orders/orders.util';

/** How many Bestellungen without an Antrag the field "Bestellung" of a booking offers. */
const OFFERED_ORDERS = 200;

/** The fiscal year that holds today, else the only active one, else null. */
export function currentFiscalYear(
  fys: readonly FiscalYear[],
  today = new Date(),
): FiscalYear | null {
  const iso = today.toISOString().slice(0, 10);
  const now = fys.find((f) => f.startDate <= iso && iso <= f.endDate);
  if (now) return now;
  const active = fys.filter((f) => f.active);
  return active.length === 1 ? active[0] : null;
}

/**
 * Booking forms: create (standalone or application-bound), edit, delete, transfer
 * between cost centres, and the invoice cache behind the invoice field and the
 * "Verknüpft" card of the detail. One form shows at a time.
 */
export class ExpenseDialogsState {
  private readonly api = inject(BudgetTreeApi);
  private readonly files = inject(FileOpenService);
  private readonly apps = inject(ApiClient);
  private readonly orders = inject(OrdersApiService);
  private readonly features = inject(FeatureService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  readonly createOpen = signal(false);
  /** The `Veranstaltung` picker of the form: it links the Event card after the save. */
  readonly event = new EventLinkState();
  readonly newKind = signal<ExpenseKind>('expense');
  readonly newAmount = signal('');
  readonly newDescription = signal('');
  readonly newBudgetId = signal('');
  readonly newFiscalYearId = signal('');
  /** The budget of the pair of a new booking (spec 000879). */
  readonly newTopId = signal('');
  readonly newApplicationId = signal('');
  /** The Bestellung that the new booking pays ("Buchung anlegen" at a Bestellung). */
  readonly newOrder = signal<{ id: string; label: string } | null>(null);
  /** The title of the linked Antrag. */
  readonly appTitle = signal('');
  /** The linked Antrag as the value of the lookup field "Antrag" (spec 003429). */
  readonly appChosen = computed<LookupOption | null>(() =>
    this.newApplicationId() ? { value: this.newApplicationId(), label: this.appTitle() } : null,
  );
  /** The search behind "Antrag verknüpfen"; the kit field waits and cancels (spec 003429). */
  readonly appLookup: LookupSearch = (q) =>
    q.trim()
      ? this.apps.listApplications({ q: q.trim(), limit: 8 }).pipe(
          map((page) =>
            page.items.map((a) => ({
              value: a.id,
              label: a.title || this.i18n.translate('applications.list.untitled'),
            })),
          ),
        )
      : (of([]) as Observable<readonly LookupOption[]>);

  readonly newInvoiceDate = signal('');
  readonly newPaymentDate = signal('');
  readonly newCorrespondent = signal('');
  readonly newReferenceNumber = signal('');
  readonly newPaymentMethod = signal('');
  readonly newCategory = signal('');
  readonly newNote = signal('');

  readonly paymentMethodOptions = computed<SelectOption[]>(() =>
    (['ueberweisung', 'bar', 'lastschrift', 'karte', 'paypal'] as const).map((v) => ({
      value: v,
      label: this.i18n.translate(`expenses.paymentMethod.${v}`),
    })),
  );

  readonly editing = signal<Expense | null>(null);
  readonly editAmount = signal('');
  readonly editDescription = signal('');
  readonly editBudgetId = signal('');
  readonly editInvoiceDate = signal('');
  readonly editPaymentDate = signal('');
  readonly editCorrespondent = signal('');
  readonly editReferenceNumber = signal('');
  readonly editPaymentMethod = signal('');
  readonly editCategory = signal('');
  readonly editNote = signal('');
  /** The Bestellung that the booking names, and the Bestellungen it can name. */
  readonly editOrderId = signal('');
  readonly editOrderOptions = signal<readonly SelectOption[]>([]);
  readonly confirmDelete = signal<Expense | null>(null);

  /** The invoices to link. One invoice can back many bookings. */
  readonly invoices = signal<readonly Invoice[]>([]);
  readonly newInvoiceId = signal('');
  readonly editInvoiceId = signal('');
  /** Open invoices, newest issue date first. A new booking pays its invoice (spec
   *  001290), so paid invoices drop out of the create dropdown. */
  private readonly openInvoices = computed<readonly Invoice[]>(() =>
    this.invoices()
      .filter((i) => i.status === 'open')
      .sort((a, b) => (b.issueDate ?? '').localeCompare(a.issueDate ?? '')),
  );
  /** Open invoices. A preselected paid one ("Buchung anlegen" on a paid invoice) stays
   *  selectable, like the linked invoice of an edit. */
  readonly invoiceOptions = computed<SelectOption[]>(() =>
    this.openInvoiceOptionsWith(this.newInvoiceId()),
  );
  /** Edit keeps the currently linked (possibly paid) invoice selectable. */
  readonly editInvoiceOptions = computed<SelectOption[]>(() =>
    this.openInvoiceOptionsWith(this.editInvoiceId()),
  );

  /** The open invoices as options, with the invoice `id` on top when they lack it. */
  private openInvoiceOptionsWith(id: string): SelectOption[] {
    const opts = this.openInvoices().map((i) => ({ value: i.id, label: this.invoiceLabel(i) }));
    const missing = id && !opts.some((o) => o.value === id);
    const inv = missing ? this.invoices().find((i) => i.id === id) : undefined;
    return inv ? [{ value: inv.id, label: this.invoiceLabel(inv) }, ...opts] : opts;
  }

  readonly transferOpen = signal(false);
  readonly tFromId = signal('');
  readonly tToId = signal('');
  readonly tFiscalYearId = signal('');
  /** The pair of the new transfer: a past year needs a payment date in the year. */
  readonly tPair = signal<BudgetYear | null>(null);
  readonly tPaymentDate = signal('');
  /** The pair of the new booking: a past year needs a date in the year. */
  readonly newPair = signal<BudgetYear | null>(null);
  /** The budget of the pair of a new transfer. */
  readonly tTopId = signal('');
  readonly tAmount = signal('');
  readonly tDescription = signal('');

  /**
   * The fiscal year per top-level budget that the cost-centre list counts the free amount
   * in, for the budgets the form has no year of: the year that holds today, else the only
   * active one. Filled by every load of the years of a top-level budget, and for the
   * others when the cost-centre list opens.
   */
  readonly topFiscalYears = signal<ReadonlyMap<string, string>>(new Map());
  private readonly topYearsAsked = new Set<string>();

  /** The invoice of the new booking, while one is picked. */
  readonly newInvoice = computed<Invoice | null>(() => {
    const id = this.newInvoiceId();
    return id ? (this.invoices().find((i) => i.id === id) ?? null) : null;
  });
  readonly canSubmitTransfer = computed(
    () =>
      !!this.tFromId() &&
      !!this.tToId() &&
      this.tFromId() !== this.tToId() &&
      !!this.tFiscalYearId() &&
      Number(this.tAmount()) > 0 &&
      !!this.tDescription().trim() &&
      this.transferDateFits(),
  );
  /** The payment date of the new transfer lies in its year, when the year is past. */
  readonly transferDateFits = computed(() =>
    dateFitsBudgetYear(this.tPair(), this.tPaymentDate()),
  );
  /** The payment date, else the invoice date, of the new booking lies in a past year. */
  readonly bookingDateFits = computed(
    () =>
      !!this.newApplicationId() ||
      dateFitsBudgetYear(this.newPair(), this.newPaymentDate() || this.newInvoiceDate()),
  );

  /**
   * A standalone booking needs a cost center and a fiscal year, because the server answers 422
   * without them.
   */
  readonly canSubmitCreate = computed(() => {
    if (!this.newDescription().trim() || !(Number(this.newAmount()) > 0)) return false;
    if (this.newApplicationId()) return true;
    return !!this.newBudgetId() && !!this.newFiscalYearId() && this.bookingDateFits();
  });

  /** Called with the new booking after a create, so the page can open it. */
  onCreated: ((created: Expense) => void) | null = null;
  /** Called with the saved booking after an edit, so the page can update its detail. */
  onSaved: ((saved: Expense) => void) | null = null;
  /** Called with the booking after a delete, so the page can close its detail. */
  onDeleted: ((gone: Expense) => void) | null = null;

  constructor(
    private readonly list: ExpensesListState,
    private readonly sub: ExpenseSubBookingsState,
    private readonly transfers: ExpenseTransfersState,
  ) {
    this.loadInvoices();
  }

  private invoiceLabel(i: Invoice): string {
    return [i.number, i.supplier, formatMoney(i.grossAmount, this.i18n.formatLocale())]
      .filter((p) => !!p)
      .join(' · ');
  }

  private failureText(err: unknown): string {
    if (problemCode(err) === FISCAL_YEAR_CLOSED) return this.i18n.translate('budget.fy.closedError');
    return problemDetail(err) || this.i18n.translate('expenses.toast.failed');
  }

  /** The generic failure text, or the closed-year text for 409 `fiscal_year_closed`. */
  private failedText(err: unknown): string {
    return this.i18n.translate(problemCode(err) === FISCAL_YEAR_CLOSED ? 'budget.fy.closedError' : 'expenses.toast.failed');
  }

  /**
   * Refresh the open-invoice dropdown, for example after another user marked an invoice paid.
   *
   * The list has a cap and can arrive after `preselectInvoice` loaded a single invoice.
   * A picked invoice that the new rows do not contain stays in the cache, so the select
   * keeps showing it.
   */
  private loadInvoices(): void {
    this.api.listInvoices().subscribe({
      next: (rows) => this.invoices.set(this.keepPicked(rows)),
      error: () => this.invoices.set(this.keepPicked([])),
    });
  }

  /** `rows` plus the cached invoices of the two invoice fields that `rows` does not hold. */
  private keepPicked(rows: readonly Invoice[]): readonly Invoice[] {
    const picked = new Set([this.newInvoiceId(), this.editInvoiceId()].filter((id) => !!id));
    const kept = this.invoices().filter((i) => picked.has(i.id) && !rows.some((r) => r.id === i.id));
    return kept.length ? [...rows, ...kept] : rows;
  }

  /** Close every booking and transfer form. Only one form shows at a time. */
  closeForms(): void {
    this.createOpen.set(false);
    this.editing.set(null);
    this.transferOpen.set(false);
    this.transfers.closeEdit();
  }

  /**
   * Open the form for a new booking. `invoiceId` preselects an invoice and takes its data
   * ("Buchung anlegen" on the invoices page). `orderId` takes the values of a Bestellung
   * ("Buchung anlegen" at a Bestellung).
   */
  openCreate(opts: { invoiceId?: string; orderId?: string } = {}): void {
    this.closeForms();
    this.newKind.set('expense');
    this.newAmount.set('');
    this.newDescription.set('');
    this.newBudgetId.set(this.list.budgetId() || '');
    this.newFiscalYearId.set('');
    this.newTopId.set('');
    this.newPair.set(null);
    this.newApplicationId.set('');
    this.newOrder.set(null);
    this.newInvoiceId.set('');
    this.newInvoiceDate.set('');
    this.newPaymentDate.set('');
    this.newCorrespondent.set('');
    this.newReferenceNumber.set('');
    this.newPaymentMethod.set('');
    this.newCategory.set('');
    this.newNote.set('');
    this.appTitle.set('');
    this.event.load(null);
    this.createOpen.set(true);
    if (opts.invoiceId) this.preselectInvoice(opts.invoiceId);
    if (opts.orderId) this.preselectOrder(opts.orderId);
  }

  /**
   * Fill the new booking from a Bestellung: the Bestellung, its Antrag (which gives the
   * cost centre and the fiscal year; without an Antrag the person picks both), its invoice, the Bezeichnung as the description, the
   * payee, and the price minus the amounts already booked. Each value stays editable.
   */
  private preselectOrder(id: string): void {
    this.orders.get(id).subscribe({
      next: (order) => {
        if (!this.createOpen()) return;
        if (order.applicationId) {
          this.newBudgetId.set('');
          this.pickApp({
            id: order.applicationId,
            title: order.applicationTitle || this.i18n.translate('expenses.col.application'),
          });
        }
        this.newOrder.set({ id: order.id, label: `${order.number} · ${order.title}` });
        this.newDescription.set(order.title);
        this.newAmount.set(bookingRest(order).toFixed(2));
        this.newCorrespondent.set(bookingPayee(order));
        if (order.invoiceId) this.keepInvoice(order.invoiceId);
      },
      error: () => this.toast.show(this.i18n.translate('orders.error.load'), 'error'),
    });
  }

  /**
   * Open the form for a new booking with the values of `e`. The payment date and the
   * invoice date stay empty, because a copy is paid on another day. A booking of an
   * application keeps the application, and the server takes the cost centre and the
   * fiscal year from it. Else the copy keeps the cost centre and the fiscal year, or
   * the year the field of the pair starts with when the year of `e` cannot be chosen. The amount of a parent is the
   * sum of its sub-bookings, and the copy takes it as a plain amount without children.
   */
  openDuplicate(e: Expense): void {
    this.openCreate();
    this.newKind.set(e.kind);
    this.newAmount.set(e.amount);
    this.newDescription.set(e.description);
    this.newCorrespondent.set(e.correspondent ?? '');
    this.newReferenceNumber.set(e.referenceNumber ?? '');
    this.newPaymentMethod.set(e.paymentMethod ?? '');
    this.newCategory.set(e.category ?? '');
    this.newNote.set(e.note ?? '');
    if (e.applicationId && e.kind === 'expense') {
      this.newBudgetId.set('');
      this.pickApp({
        id: e.applicationId,
        title: e.applicationTitle || this.i18n.translate('expenses.col.application'),
      });
    } else {
      this.newBudgetId.set(e.budgetId);
      this.newFiscalYearId.set(e.fiscalYearId);
    }
    if (e.invoiceId) this.keepInvoice(e.invoiceId);
  }

  /** Link an invoice to the new booking without its data; load it when the cache lacks it. */
  private keepInvoice(id: string): void {
    this.newInvoiceId.set(id);
    if (this.invoices().some((i) => i.id === id)) return;
    this.api.getInvoice(id).subscribe({
      next: (inv) => this.invoices.update((rows) => [...rows.filter((r) => r.id !== inv.id), inv]),
      error: () => undefined,
    });
  }

  /** Pick an invoice for the new booking; load it first when the cache does not hold it. */
  private preselectInvoice(id: string): void {
    if (this.invoices().some((i) => i.id === id)) {
      this.onPickInvoice(id);
      return;
    }
    this.api.getInvoice(id).subscribe({
      next: (inv) => {
        this.invoices.update((rows) => [...rows.filter((r) => r.id !== inv.id), inv]);
        this.onPickInvoice(inv.id);
      },
      error: (err) => this.toast.show(this.failureText(err), 'error'),
    });
  }

  setNewKindIncome(): void {
    this.newKind.set('income');
    this.clearApp();
  }

  /** A choice or the × of the lookup field "Antrag". */
  onAppChoice(option: LookupOption | null): void {
    if (option) this.pickApp({ id: option.value, title: option.label });
    else this.clearApp();
  }

  pickApp(a: { id: string; title: string }): void {
    if (a.id !== this.newApplicationId()) this.newOrder.set(null);
    this.newApplicationId.set(a.id);
    this.appTitle.set(a.title);
  }

  clearApp(): void {
    this.newOrder.set(null);
    this.newApplicationId.set('');
    this.appTitle.set('');
  }

  /** The cost centre of a new booking. The pair of budget and year stays (spec 000879). */
  onPickBudget(id: string): void {
    this.newBudgetId.set(id);
  }

  /**
   * The pair of a new booking: its budget and its fiscal year. A cost centre of another
   * budget goes, because the cost centre comes from the budget of the pair.
   */
  onPickPair(pair: BudgetYear): void {
    this.newPair.set(pair);
    this.newTopId.set(pair.budgetId);
    this.newFiscalYearId.set(pair.fiscalYearId);
    const top = findTopBudgetNode(this.list.budgetTree(), this.newBudgetId());
    if (this.newBudgetId() && top?.id !== pair.budgetId) this.newBudgetId.set('');
  }

  /** The pair of a new transfer. A leg in another budget goes. */
  onTransferPair(pair: BudgetYear): void {
    this.tPair.set(pair);
    this.tTopId.set(pair.budgetId);
    this.tFiscalYearId.set(pair.fiscalYearId);
    const tree = this.list.budgetTree();
    if (this.tFromId() && findTopBudgetNode(tree, this.tFromId())?.id !== pair.budgetId) {
      this.tFromId.set('');
    }
    if (this.tToId() && findTopBudgetNode(tree, this.tToId())?.id !== pair.budgetId) {
      this.tToId.set('');
    }
  }

  onPickInvoice(id: string): void {
    this.newInvoiceId.set(id);
    const inv = this.invoices().find((i) => i.id === id);
    if (!inv) return;
    this.newAmount.set(inv.grossAmount ?? '');
    if (inv.supplier) this.newCorrespondent.set(inv.supplier);
    if (inv.number) this.newReferenceNumber.set(inv.number);
    if (inv.issueDate) this.newInvoiceDate.set(inv.issueDate);
  }

  onPickEditInvoice(id: string): void {
    this.editInvoiceId.set(id);
    const inv = this.invoices().find((i) => i.id === id);
    if (!inv) return;
    this.editAmount.set(inv.grossAmount ?? '');
    if (inv.supplier) this.editCorrespondent.set(inv.supplier);
    if (inv.number) this.editReferenceNumber.set(inv.number);
    if (inv.issueDate) this.editInvoiceDate.set(inv.issueDate);
  }

  create(event: Event): void {
    event.preventDefault();
    if (!this.canSubmitCreate() || this.list.saving()) return;
    const linked = !!this.newApplicationId();
    this.list.saving.set(true);
    this.api
      .bookExpense({
        amount: this.newAmount(),
        description: this.newDescription().trim(),
        kind: this.newKind(),
        applicationId: linked ? this.newApplicationId() : null,
        orderId: this.newOrder()?.id ?? null,
        budgetId: linked ? null : this.newBudgetId() || null,
        fiscalYearId: linked ? null : this.newFiscalYearId() || null,
        invoiceId: this.newInvoiceId() || null,
        invoiceDate: this.newInvoiceDate() || null,
        paymentDate: this.newPaymentDate() || null,
        correspondent: this.newCorrespondent().trim() || null,
        referenceNumber: this.newReferenceNumber().trim() || null,
        paymentMethod: (this.newPaymentMethod() as PaymentMethod) || null,
        category: this.newCategory().trim() || null,
        note: this.newNote().trim() || null,
      })
      .subscribe({
        next: (created) => {
          this.list.saving.set(false);
          this.createOpen.set(false);
          this.toast.show(this.i18n.translate('expenses.toast.created'), 'success');
          this.loadInvoices();
          this.list.refresh();
          if (created) {
            this.linkEvent(created.id);
            this.onCreated?.(created);
          }
        },
        error: (err) => {
          this.list.saving.set(false);
          this.toast.show(this.failureText(err), 'error');
        },
      });
  }

  /** The receipt opens in the file viewer (spec github.com/STUPA-MAKERS/ui-kit:001080), streamed through the API. */
  openInvoiceFile(inv: Invoice): void {
    this.files.open({ name: inv.fileName || 'Beleg.pdf', url: this.api.invoiceFileUrl(inv.id), kind: 'pdf' });
  }

  /** The receipt of the invoice of a booking row, in the file viewer (spec 003432). */
  openBookingFile(e: Expense): void {
    if (!e.invoiceId) return;
    this.files.open({ name: e.invoiceFileName || 'Beleg.pdf', url: this.api.invoiceFileUrl(e.invoiceId), kind: 'pdf' });
  }

  openEdit(e: Expense): void {
    this.closeForms();
    this.editing.set(e);
    this.event.load(e.id);
    this.editAmount.set(e.amount);
    this.editDescription.set(e.description);
    this.editBudgetId.set(e.budgetId);
    this.editInvoiceId.set(e.invoiceId ?? '');
    this.editInvoiceDate.set(e.invoiceDate ?? '');
    this.editPaymentDate.set(e.paymentDate ?? '');
    this.editCorrespondent.set(e.correspondent ?? '');
    this.editReferenceNumber.set(e.referenceNumber ?? '');
    this.editPaymentMethod.set(e.paymentMethod ?? '');
    this.editCategory.set(e.category ?? '');
    this.editNote.set(e.note ?? '');
    this.editOrderId.set(e.orderId ?? '');
    this.loadEditOrders(e);
  }

  /**
   * The Bestellungen that the booking can name: those of its Antrag, else those without
   * an Antrag, because both name the same Antrag or none. An income and a sub-booking
   * name none. A failed read leaves the field out.
   */
  private loadEditOrders(e: Expense): void {
    this.editOrderOptions.set([]);
    if (e.kind === 'income' || e.parentExpenseId || !this.features.isOn('orders')) return;
    const rows = e.applicationId
      ? this.orders.list(e.applicationId).pipe(map((list) => list.items))
      : this.orders
          .page({ withoutApplication: true, limit: OFFERED_ORDERS })
          .pipe(map((page) => page.items));
    rows.subscribe({
      next: (items) => {
        if (this.editing()?.id !== e.id) return;
        const options = items.map((o: Order) => ({ value: o.id, label: `${o.number} · ${o.title}` }));
        const missing = !!e.orderId && !options.some((o) => o.value === e.orderId);
        this.editOrderOptions.set(
          missing
            ? [{ value: e.orderId ?? '', label: this.i18n.translate('orders.booking.order') }, ...options]
            : options,
        );
      },
      error: () => undefined,
    });
  }

  /**
   * The amount of a parent is the sum of its children and read-only on the server, so it goes out
   * only after a change. The single-item response does not carry childCount and parentExpenseId
   * reliably, so both stay from the known row.
   */
  saveEdit(event: Event): void {
    event.preventDefault();
    const e = this.editing();
    if (!e || this.list.saving()) return;
    this.list.saving.set(true);
    const budgetChanged =
      !e.applicationId && !!this.editBudgetId() && this.editBudgetId() !== e.budgetId;
    const amountChanged = this.editAmount() !== e.amount;
    this.api
      .updateExpense(e.id, {
        ...(amountChanged ? { amount: this.editAmount() } : {}),
        description: this.editDescription().trim(),
        ...(budgetChanged ? { budgetId: this.editBudgetId() } : {}),
        invoiceId: this.editInvoiceId() || null,
        ...(this.editOrderId() !== (e.orderId ?? '') ? { orderId: this.editOrderId() || null } : {}),
        invoiceDate: this.editInvoiceDate() || null,
        paymentDate: this.editPaymentDate() || null,
        correspondent: this.editCorrespondent().trim() || null,
        referenceNumber: this.editReferenceNumber().trim() || null,
        paymentMethod: (this.editPaymentMethod() as PaymentMethod) || null,
        category: this.editCategory().trim() || null,
        note: this.editNote().trim() || null,
      })
      .subscribe({
        next: (updated) => {
          this.list.saving.set(false);
          this.editing.set(null);
          if (e.parentExpenseId) {
            this.sub.loadSub(e.parentExpenseId);
            this.list.refresh();
          } else {
            const merged = {
              ...updated,
              childCount: e.childCount,
              parentExpenseId: e.parentExpenseId,
            };
            this.list.items.update((rows) => rows.map((x) => (x.id === merged.id ? merged : x)));
            this.onSaved?.(merged);
          }
          this.toast.show(this.i18n.translate('expenses.toast.saved'), 'success');
          this.linkEvent(e.id);
          this.loadInvoices();
        },
        error: (err) => {
          this.list.saving.set(false);
          this.toast.show(this.failedText(err), 'error');
        },
      });
  }

  /** Move the link of the booking to the picked Event; a refused link says why. */
  private linkEvent(expenseId: Uuid): void {
    this.event.apply(expenseId).subscribe({
      error: (err: unknown) =>
        this.toast.show(
          this.i18n.translate(
            problemCode(err) === 'event_link_taken'
              ? 'todos.error.eventLinkTaken'
              : 'todos.error.save',
          ),
          'error',
        ),
    });
  }

  askDelete(e: Expense): void {
    this.confirmDelete.set(e);
  }

  doDelete(): void {
    const e = this.confirmDelete();
    if (!e || this.list.saving()) return;
    this.remove(e, () => this.confirmDelete.set(null));
  }

  /** Delete a booking and update the list. The confirmation calls it. */
  private remove(e: Expense, done: () => void): void {
    this.list.saving.set(true);
    this.api.deleteExpense(e.id).subscribe({
      next: () => {
        this.list.saving.set(false);
        done();
        if (e.parentExpenseId) {
          this.sub.loadSub(e.parentExpenseId);
          this.list.refresh();
          this.refreshEditedParent(e.parentExpenseId);
        } else {
          this.list.items.update((rows) => rows.filter((x) => x.id !== e.id));
          this.list.total.update((t) => Math.max(0, t - 1));
        }
        this.toast.show(this.i18n.translate('expenses.toast.deleted'), 'success');
        this.onDeleted?.(e);
      },
      error: (err) => {
        this.list.saving.set(false);
        this.toast.show(this.failedText(err), 'error');
      },
    });
  }

  /**
   * The form of `parentId` is open and one of its sub-bookings is gone: show the new
   * parent amount and child count. The fields the user typed stay as they are.
   */
  private refreshEditedParent(parentId: string): void {
    if (this.editing()?.id !== parentId) return;
    this.api.listExpenses({ id: parentId as Uuid, limit: 1 }).subscribe({
      next: (page) => {
        const fresh = page.items[0];
        const cur = this.editing();
        if (!fresh || cur?.id !== parentId) return;
        if (this.editAmount() === cur.amount) this.editAmount.set(fresh.amount);
        this.editing.set({ ...cur, amount: fresh.amount, childCount: fresh.childCount });
      },
      error: () => undefined,
    });
  }

  openTransfer(): void {
    this.closeForms();
    this.tFromId.set(this.list.budgetId() || '');
    this.tToId.set('');
    this.tFiscalYearId.set('');
    this.tTopId.set('');
    this.tPair.set(null);
    this.tPaymentDate.set('');
    this.tAmount.set('');
    this.tDescription.set('');
    this.transferOpen.set(true);
  }

  /**
   * "Richtung tauschen": the source becomes the target and back. The fiscal year stays
   * when both cost centres are in the same top-level budget; else the years of the new
   * source load.
   */
  swapTransfer(): void {
    const from = this.tFromId();
    const to = this.tToId();
    if (!from && !to) return;
    this.tToId.set(from);
    this.tFromId.set(to);
  }

  /**
   * Load the fiscal years of every top-level budget whose year `topFiscalYears` does not
   * hold yet, once each (the cost-centre list calls it when it opens).
   */
  loadTopFiscalYears(): void {
    for (const top of this.list.budgetTree()) {
      if (this.topYearsAsked.has(top.id) || this.topFiscalYears().has(top.id)) continue;
      this.topYearsAsked.add(top.id);
      this.api.listFiscalYears(top.id).subscribe({
        next: (fys: FiscalYear[]) => this.rememberTopYear(top.id, fys),
        error: () => this.topYearsAsked.delete(top.id),
      });
    }
  }

  private rememberTopYear(topId: string, fys: readonly FiscalYear[]): void {
    const year = currentFiscalYear(fys);
    if (year && this.topFiscalYears().get(topId) !== year.id) {
      this.topFiscalYears.update((m) => new Map(m).set(topId, year.id));
    }
  }

  /** The source of a new transfer. The pair of budget and year stays (spec 000879). */
  onTransferFrom(id: string): void {
    this.tFromId.set(id);
  }

  /** The transfers tab refreshes if it already loaded, so the two views never disagree. */
  createTransfer(event: Event): void {
    event.preventDefault();
    if (!this.canSubmitTransfer() || this.list.saving()) return;
    this.list.saving.set(true);
    this.api
      .createTransfer({
        fromBudgetId: this.tFromId(),
        toBudgetId: this.tToId(),
        fiscalYearId: this.tFiscalYearId(),
        amount: this.tAmount(),
        description: this.tDescription().trim(),
        paymentDate: this.tPaymentDate() || null,
      })
      .subscribe({
        next: () => {
          this.list.saving.set(false);
          this.transferOpen.set(false);
          this.toast.show(this.i18n.translate('expenses.transferToast'), 'success');
          this.list.refresh();
          if (this.transfers.loaded()) this.transfers.reload();
        },
        error: (err) => {
          this.list.saving.set(false);
          this.toast.show(this.failureText(err), 'error');
        },
      });
  }
}
