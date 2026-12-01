import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { ButtonComponent, EditButtonComponent, ButtonGroupComponent, EmptyStateComponent, IconComponent, MetaLineComponent, NoteComponent, RowMenuComponent, type RowMenuItem, type RowMenuSection, SectionComponent, SegBarComponent, SheetBarComponent, SheetBarTitleDirective, StatusTextComponent, FactsComponent } from '@stupa-makers/ui-kit';
import {
  invoiceStatus,
} from '@shared/ui';
import type { Invoice, InvoiceBooking } from '../../budget/budget-tree.api';
import {
  type CostCentreLabel,
  costCentreLabel,
  signedEur,
  vatRate,
} from '../../budget/expense-display.util';
import { bookedOn } from '../invoice-figures';
import { InvoiceOrdersComponent } from '../invoice-orders/invoice-orders.component';
import { TodoLinkedListComponent } from '../../../features/todos/linked-list/todo-linked-list.component';
import { dayMonth, daysUntil } from '@shared/date-format';
import { formatMoney } from '@shared/format-money';
import { RowChevronComponent } from '../../../shared/ui/row-chevron/row-chevron.component';

/**
 * The detail of an invoice:
 * "Rechnung · <Nummer>", the supplier, "Status · fällig … · in n Tagen · Brutto", the
 * actions "Als bezahlt markieren" and "Buchung anlegen", then the receipt, the amounts
 * (net, VAT with its rate, gross) with the Bestellungen that name the invoice, the data
 * and the bookings with the booked share.
 *
 * The receipt shows as a file to open: a click opens it in the file viewer of the app
 * (spec github.com/STUPA-MAKERS/ui-kit:001080), and the page shows no PDF inline.
 */
@Component({
  selector: 'app-invoice-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    EditButtonComponent,
    FactsComponent,
    InvoiceOrdersComponent,
    RowChevronComponent,
    MetaLineComponent,
    SectionComponent,
    NoteComponent,
    EmptyStateComponent,
    SheetBarComponent,
    SheetBarTitleDirective,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    LocalizedDatePipe,
    RouterLink,
    RowMenuComponent,
    SegBarComponent,
    StatusTextComponent,
    TodoLinkedListComponent,
    TranslatePipe,
  ],
  templateUrl: './invoice-detail.component.html',
  styleUrl: './invoice-detail.component.scss',
})
export class InvoiceDetailComponent {
  private readonly i18n = inject(I18nService);

  readonly invoice = input.required<Invoice>();
  readonly costCentres = input<ReadonlyMap<string, CostCentreLabel>>(new Map());
  /** `invoice.manage` or `budget.book`: edit, delete, mark paid. */
  readonly canManage = input(false);
  /** `budget.book`: add a booking. */
  readonly canBook = input(false);
  readonly split = input(false);
  readonly phone = input(false);
  /** "Als bezahlt markieren" runs. */
  readonly markingPaid = input(false);

  readonly edit = output<void>();
  readonly remove = output<void>();
  readonly markPaid = output<void>();
  readonly createBooking = output<void>();
  readonly openFile = output<void>();

  protected readonly status = computed(() => invoiceStatus(this.invoice().status));

  protected readonly title = computed(() => {
    const i = this.invoice();
    return i.supplier || i.number || this.i18n.translate('invoices.untitled');
  });

  /** "in 9 Tagen", "heute fällig" or "seit 3 Tagen überfällig", for an open invoice. */
  protected readonly due = computed(() => {
    const i = this.invoice();
    if (i.status !== 'open' || !i.dueDate) return null;
    const days = daysUntil(i.dueDate);
    if (days === null) return null;
    if (days > 0) {
      return {
        text: this.i18n.translate(days === 1 ? 'invoices.due.tomorrow' : 'invoices.due.inDays', { days }),
        late: false,
      };
    }
    if (days === 0) return { text: this.i18n.translate('invoices.due.today'), late: true };
    return {
      text: this.i18n.translate(days === -1 ? 'invoices.due.overdueOne' : 'invoices.due.overdue', {
        days: -days,
      }),
      late: true,
    };
  });

  /** "USt. 19 %" when tax / net gives a common rate, else "USt.". */
  protected readonly taxLabel = computed(() => {
    const i = this.invoice();
    const rate = vatRate(i.netAmount, i.taxAmount);
    return rate === null
      ? this.i18n.translate('invoices.field.tax')
      : this.i18n.translate('invoices.taxRate', { rate });
  });

  protected readonly booked = computed(() => bookedOn(this.invoice()));

  protected readonly bookings = computed(() => this.invoice().linkedBookings ?? []);

  protected readonly menu = computed<RowMenuSection[]>(() => {
    const i = this.invoice();
    const file: RowMenuItem = {
      id: 'file',
      label: this.i18n.translate('invoices.openFile'),
      icon: 'file',
    };
    // "Buchung anlegen" also stands in the head menu (spec 001292), an exception of (spec github.com/STUPA-MAKERS/ui-kit:000671).
    const book: RowMenuItem = {
      id: 'book',
      label: this.i18n.translate('invoices.createBooking'),
      icon: 'plus',
    };
    const remove: RowMenuSection = {
      items: [
        { id: 'delete', label: this.i18n.translate('action.delete'), icon: 'trash', danger: true },
      ],
    };
    const items: RowMenuItem[] = [
      ...(this.canBook() ? [book] : []),
      ...(this.phone() && i.hasFile ? [file] : []),
    ];
    return [
      ...(items.length ? [{ items }] : []),
      ...(this.canManage() ? [remove] : []),
    ];
  });

  onMenu(item: RowMenuItem): void {
    if (item.id === 'book') this.createBooking.emit();
    else if (item.id === 'file') this.openFile.emit();
    else if (item.id === 'delete') this.remove.emit();
  }

  money(value: string | number): string {
    return formatMoney(value, this.i18n.formatLocale());
  }

  cc(b: InvoiceBooking): CostCentreLabel {
    const known = costCentreLabel(this.costCentres(), b.budgetId, b.pathKey || null);
    return this.costCentres().has(b.budgetId) ? known : { ...known, name: b.budgetName || known.name };
  }

  signed(b: InvoiceBooking): string {
    return signedEur(b.kind, b.amount, this.i18n.formatLocale());
  }

  /** Only the date part counts, because a `createdAt` keeps the day the server wrote. */
  day(iso: string | null): string {
    return dayMonth(iso?.slice(0, 10), this.i18n.formatLocale());
  }

  /** The booking a row opens: a sub-booking opens its parent, which the list shows. */
  bookingTarget(b: InvoiceBooking): string {
    return b.parentExpenseId ?? b.id;
  }

  bookedLabel(booked: number, gross: number): string {
    return this.i18n.translate('invoices.bookedLabel', {
      booked: this.money(booked),
      gross: this.money(gross),
    });
  }
}
