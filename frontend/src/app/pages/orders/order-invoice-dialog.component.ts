import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';
import { map } from 'rxjs';
import type { Uuid } from '@core/api/models';
import { type Order, OrdersApiService } from '@core/api/orders.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { formatMoney } from '@shared/format-money';
import { liveSearch } from '@stupa-makers/ui-kit';
import {
  type PickRow,
  TodoPickDialogComponent,
} from '../../features/todos/pick-dialog/todo-pick-dialog.component';
import { BudgetTreeApi, type Invoice } from '../budget/budget-tree.api';

/**
 * The picker "Rechnung verknüpfen" of a Bestellung, for its detail and for its row (spec 002870,
 * 003406): it searches the invoices and sets the picked one as the invoice of the Bestellung.
 */
@Component({
  selector: 'app-order-invoice-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, TodoPickDialogComponent],
  templateUrl: './order-invoice-dialog.component.html',
})
export class OrderInvoiceDialogComponent {
  private readonly api = inject(OrdersApiService);
  private readonly budget = inject(BudgetTreeApi);
  private readonly i18n = inject(I18nService);

  /** The currency of the amounts of the invoices. */
  readonly currency = input<string | null>(null);
  readonly saved = output<Order>();
  readonly failed = output<{ error?: { code?: string } | null }>();

  protected readonly order = signal<Order | null>(null);
  protected readonly busy = signal(false);
  protected readonly rows = signal<readonly PickRow[] | null>(null);
  protected readonly pick = signal<Uuid | null>(null);

  protected readonly search = liveSearch<readonly Invoice[]>({
    run: (q) => {
      this.rows.set(null);
      return this.budget.listInvoicesPaged({ ...(q ? { q } : {}), limit: 20 }).pipe(map((page) => page.items));
    },
    result: (rows) => this.show(rows),
    error: () => this.rows.set([]),
  });

  /** Open the picker for a Bestellung, with its invoice picked. */
  start(order: Order): void {
    this.order.set(order);
    this.pick.set(order.invoiceId ?? null);
    this.search.sync('');
    this.search.refresh();
  }

  protected close(open: boolean): void {
    if (!open) this.order.set(null);
  }

  /** Set the picked invoice of the Bestellung. The invoice stays as it is. */
  protected link(invoiceId: Uuid | null): void {
    const order = this.order();
    if (!order || this.busy()) return;
    this.busy.set(true);
    this.api.setInvoice(order.id, invoiceId, order.version ?? 1).subscribe({
      next: (saved) => {
        this.busy.set(false);
        this.order.set(null);
        this.saved.emit(saved);
      },
      error: (err: { error?: { code?: string } | null }) => {
        this.busy.set(false);
        this.order.set(null);
        this.failed.emit(err);
      },
    });
  }

  private show(rows: readonly Invoice[]): void {
    const t = (key: Parameters<I18nService['translate']>[0]): string => this.i18n.translate(key);
    this.rows.set(
      rows.map((invoice) => ({
        id: invoice.id,
        title: invoice.number || t('orders.invoice.unnumbered'),
        sub: [
          invoice.supplier ?? '',
          formatMoney(invoice.grossAmount, this.i18n.formatLocale(), { currency: this.currency() }),
          t(invoice.status === 'paid' ? 'orders.mark.invoicePaid' : 'orders.mark.invoiceOpen'),
        ]
          .filter(Boolean)
          .join(' · '),
      })),
    );
    if (!rows.some((invoice) => invoice.id === this.pick())) this.pick.set(rows[0]?.id ?? null);
  }
}
