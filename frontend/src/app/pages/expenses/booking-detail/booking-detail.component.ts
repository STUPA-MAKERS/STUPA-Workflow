import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import type { Application } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { ButtonComponent, EditButtonComponent, ButtonGroupComponent, EmptyStateComponent, IconComponent, MetaLineComponent, RowMenuComponent, type RowMenuItem, type RowMenuSection, SectionComponent, SegBarComponent, SheetBarComponent, SheetBarTitleDirective, SkeletonComponent, StatusTextComponent, FactsComponent } from '@stupa-makers/ui-kit';
import { flowColorKind, invoiceStatus } from '@shared/ui';
import { simplifyPathKey } from '@shared/budget-path';
import type { BudgetTreeNode, Expense, Invoice } from '../../budget/budget-tree.api';
import {
  type CostCentreFigures,
  type CostCentreLabel,
  costCentreFigures,
  deviationKey,
  costCentreLabel,
  costCentreTrail,
  findBudgetNode,
  findTopBudgetNode,
  signedEur,
} from '../../budget/expense-display.util';
import { bookedOn } from '../../invoices/invoice-figures';
import { TodoLinkedListComponent } from '../../../features/todos/linked-list/todo-linked-list.component';
import { CostCentreLabelComponent } from '../../budget/cost-centre-label/cost-centre-label.component';
import { BookingRowComponent } from '../../budget/booking-row/booking-row.component';
import { SumRowComponent } from '../../budget/booking-row/sum-row.component';
import { dayMonth } from '@shared/date-format';
import { formatMoney } from '@shared/format-money';
import { RowChevronComponent } from '../../../shared/ui/row-chevron/row-chevron.component';

/** One value of the Kostenstelle card: its label, amount and tone. */
interface CardFigure {
  readonly label: TranslationKey;
  readonly value: number;
  readonly tone: 'pos' | 'neg' | null;
}

function figure(label: TranslationKey, value: number, tone: CardFigure['tone'] = null): CardFigure {
  return { label, value, tone };
}

/**
 * The detail of a booking:
 * "Buchung · HHJ 2026", the description, "Art · Kostenstelle · Betrag" and the sections
 * Zahlung, Details, Unterbuchungen, Verknüpft (application and invoice) and Kostenstelle.
 *
 * The page loads the linked records and hands them in; this component only shows them
 * and reports the actions.
 */
@Component({
  selector: 'app-booking-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    EditButtonComponent,
    FactsComponent,
    RowChevronComponent,
    MetaLineComponent,
    SectionComponent,
    SumRowComponent,
    BookingRowComponent,
    CostCentreLabelComponent,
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
    SkeletonComponent,
    StatusTextComponent,
    TodoLinkedListComponent,
    TranslatePipe,
  ],
  templateUrl: './booking-detail.component.html',
  styleUrl: './booking-detail.component.scss',
})
export class BookingDetailComponent {
  private readonly i18n = inject(I18nService);

  readonly expense = input.required<Expense>();
  readonly costCentres = input<ReadonlyMap<string, CostCentreLabel>>(new Map());
  readonly tree = input<readonly BudgetTreeNode[]>([]);
  /** The label of the fiscal year, null while unknown. */
  readonly fyLabel = input<string | null>(null);
  readonly invoice = input<Invoice | null>(null);
  readonly application = input<Application | null>(null);
  readonly subRows = input<readonly Expense[]>([]);
  readonly subLoading = input(false);
  /** `budget.book`: edit, delete and the sub-bookings. */
  readonly canManage = input(false);
  /** `budget.book`: "Duplizieren", also for a booking of a closed fiscal year. */
  readonly canDuplicate = input(false);
  /** Side by side: the sheet look. */
  readonly split = input(false);
  readonly phone = input(false);

  readonly edit = output<Expense>();
  readonly duplicate = output<Expense>();
  readonly remove = output<Expense>();
  readonly addSub = output<void>();
  readonly openFile = output<Invoice>();

  protected readonly invoiceStatus = invoiceStatus;

  protected readonly cc = computed(() => {
    const e = this.expense();
    return costCentreLabel(this.costCentres(), e.budgetId, e.pathKey);
  });

  /** "Fachschaften › Maschinenbau", or the name when the tree does not hold it. */
  protected readonly ccTrail = computed(
    () => costCentreTrail(this.tree(), this.expense().budgetId) ?? this.cc().name,
  );

  /** "Buchung · HHJ 2026" (or "Unterbuchung"). */
  protected readonly amount = computed(() => {
    const e = this.expense();
    return signedEur(e.kind, e.amount, this.i18n.formatLocale());
  });

  protected readonly paymentMethod = computed(() => {
    const m = this.expense().paymentMethod;
    return m ? this.i18n.translate(`expenses.paymentMethod.${m}`) : null;
  });

  /** A parent booking: its amount is the sum of its sub-bookings. */
  protected readonly isParent = computed(() => (this.expense().childCount ?? 0) > 0);
  /** The sub-booking section: a parent, or a booking that can get its first one. */
  protected readonly showSubs = computed(
    () => this.isParent() || (this.canManage() && !this.expense().parentExpenseId),
  );

  /** The application card: the loaded application, else the title the booking carries. */
  protected readonly app = computed(() => {
    const e = this.expense();
    if (!e.applicationId) return null;
    const a = this.application();
    const loaded = a?.id === e.applicationId ? a : null;
    return {
      id: e.applicationId,
      title: e.applicationTitle || this.i18n.translate('expenses.col.application'),
      amount: loaded?.amount ? formatMoney(loaded.amount, this.i18n.formatLocale()) : null,
      state: loaded?.state ?? null,
      stateKind: flowColorKind(loaded?.state?.color),
    };
  });

  /** The invoice card: number · supplier, gross, status, due date and the booked share. */
  protected readonly inv = computed(() => {
    const e = this.expense();
    const i = this.invoice();
    if (!e.invoiceId) return null;
    if (!i || i.id !== e.invoiceId) {
      return { loaded: null, title: e.invoiceNumber ?? '', booked: null };
    }
    return {
      loaded: i,
      title: [i.number, i.supplier].filter((p) => !!p).join(' · '),
      booked: bookedOn(i),
    };
  });

  /** The figures of the cost centre in the fiscal year of the booking; an income Titel
   *  shows Ansatz, Ist and the deviation (spec 003385). */
  protected readonly figures = computed(() => {
    const e = this.expense();
    const node = findBudgetNode(this.tree(), e.budgetId);
    const f = costCentreFigures(node, e.fiscalYearId);
    if (!f) return null;
    if (f.income) {
      const planned = f.planned ?? 0;
      const deviation = f.incomeActual - planned;
      return {
        ...f,
        total: planned > 0 ? planned : null,
        segments: [{ value: Math.max(0, Math.min(f.incomeActual, planned)), tone: 'filled' as const }],
        values: [
          figure('budget.dash.fig.planned', planned),
          figure('budget.dash.fig.actual', f.incomeActual),
          figure(deviationKey(deviation), deviation, deviation < 0 ? 'neg' : 'pos'),
        ],
      };
    }
    const total = f.available + f.expended + f.bound;
    return {
      ...f,
      total: total > 0 ? total : null,
      segments: [
        { value: f.expended, tone: f.available < 0 ? ('error' as const) : ('filled' as const) },
        { value: f.bound, tone: f.available < 0 ? ('error' as const) : ('second' as const) },
      ],
      values: [
        figure('expenses.detail.expended', f.expended),
        figure('expenses.detail.bound', f.bound),
        figure('expenses.detail.available', f.available, f.available < 0 ? 'neg' : 'pos'),
      ],
    };
  });

  /** The Budget page drilled into this cost centre and year. */
  protected readonly budgetLink = computed(() => {
    const e = this.expense();
    const top = findTopBudgetNode(this.tree(), e.budgetId);
    return { budget: top?.id ?? null, costCentre: e.budgetId, fy: e.fiscalYearId };
  });

  protected readonly path = computed(() => {
    const p = this.expense().pathKey;
    return p ? simplifyPathKey(p) : this.cc().path;
  });

  protected readonly subSum = computed(() => {
    const e = this.expense();
    return signedEur(e.kind, e.amount, this.i18n.formatLocale());
  });

  protected readonly menu = computed<RowMenuSection[]>(() => {
    const e = this.expense();
    const inv = this.invoice();
    const t = (key: TranslationKey): string => this.i18n.translate(key);
    const duplicate: RowMenuItem = {
      id: 'duplicate',
      label: t('expenses.action.duplicate'),
      icon: 'copy',
    };
    const sub: RowMenuItem = { id: 'sub', label: t('expenses.sub.add'), icon: 'plus' };
    const file: RowMenuItem = { id: 'file', label: t('invoices.openFile'), icon: 'file' };
    const items: RowMenuItem[] = [
      ...(this.canDuplicate() && !e.parentExpenseId ? [duplicate] : []),
      ...(this.canManage() && !e.parentExpenseId ? [sub] : []),
      ...(inv && inv.id === e.invoiceId && inv.hasFile ? [file] : []),
    ];
    const remove: RowMenuSection = {
      items: [{ id: 'delete', label: t('action.delete'), icon: 'trash', danger: true }],
    };
    return [...(items.length ? [{ items }] : []), ...(this.canManage() ? [remove] : [])];
  });

  onMenu(item: RowMenuItem): void {
    const e = this.expense();
    if (item.id === 'sub') this.addSub.emit();
    else if (item.id === 'duplicate') this.duplicate.emit(e);
    else if (item.id === 'delete') this.remove.emit(e);
    else if (item.id === 'file') {
      const inv = this.invoice();
      if (inv) this.openFile.emit(inv);
    }
  }

  /** The menu of a sub-booking row. */
  protected readonly subMenu = computed<RowMenuSection[]>(() => [
    { items: [{ id: 'edit', label: this.i18n.translate('action.edit'), icon: 'edit' }] },
    {
      items: [{ id: 'delete', label: this.i18n.translate('action.delete'), icon: 'trash', danger: true }],
    },
  ]);

  onSubMenu(item: RowMenuItem, s: Expense): void {
    if (item.id === 'edit') this.edit.emit(s);
    else if (item.id === 'delete') this.remove.emit(s);
  }

  money(value: number | string): string {
    return formatMoney(value, this.i18n.formatLocale());
  }

  signed(e: Expense): string {
    return signedEur(e.kind, e.amount, this.i18n.formatLocale());
  }

  /** Only the date part counts, because a `createdAt` keeps the day the server wrote. */
  day(iso: string | null): string {
    return dayMonth(iso?.slice(0, 10), this.i18n.formatLocale());
  }

  /** "900,00 € von 2.890,00 € verbucht", the name of the bar. */
  bookedLabel(booked: number, gross: number): string {
    return this.i18n.translate('invoices.bookedLabel', {
      booked: this.money(booked),
      gross: this.money(gross),
    });
  }

  usageLabel(f: CostCentreFigures): string {
    if (f.income) {
      const planned = f.planned ?? 0;
      return this.i18n.translate('budget.dash.reachedLabel', {
        percent: planned > 0 ? Math.round((f.incomeActual / planned) * 100) : 0,
        actual: this.money(f.incomeActual),
        planned: this.money(planned),
      });
    }
    return this.i18n.translate('expenses.detail.usageLabel', {
      expended: this.money(f.expended),
      bound: this.money(f.bound),
      available: this.money(f.available),
    });
  }
}
