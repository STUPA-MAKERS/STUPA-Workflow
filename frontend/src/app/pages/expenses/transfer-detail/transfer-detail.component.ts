import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent, EditButtonComponent,
  IconComponent,
  NoteComponent,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  SheetBarComponent,
  SheetBarTitleDirective,
  SectionComponent,
  FactsComponent,
} from '@stupa-makers/ui-kit';
import type { BudgetTransfer } from '../../budget/budget-tree.api';
import {
  type CostCentreLabel,
  costCentreLabel,
} from '../../budget/expense-display.util';
import { transferActions } from '../booking-actions.util';
import { TransferLegComponent } from '../transfer-leg/transfer-leg.component';
import { formatMoney } from '@shared/format-money';

/**
 * The detail of a transfer: "Umschichtung · HHJ 2025", the
 * description, "von → nach · Betrag", the two bookings of the transfer (an expense on the
 * source and an income on the target), who booked it, the data, and the note that the
 * pair of cost centres is fixed.
 */
@Component({
  selector: 'app-transfer-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [EditButtonComponent, FactsComponent, SectionComponent, ButtonComponent, TransferLegComponent, NoteComponent, SheetBarComponent, SheetBarTitleDirective, IconComponent, LocalizedDatePipe, RowMenuComponent, TranslatePipe],
  templateUrl: './transfer-detail.component.html',
  styleUrl: './transfer-detail.component.scss',
})
export class TransferDetailComponent {
  private readonly i18n = inject(I18nService);

  readonly transfer = input.required<BudgetTransfer>();
  readonly costCentres = input<ReadonlyMap<string, CostCentreLabel>>(new Map());
  readonly fyLabel = input<string | null>(null);
  readonly canManage = input(false);
  readonly split = input(false);
  readonly phone = input(false);

  readonly edit = output<void>();
  readonly remove = output<void>();

  protected readonly from = computed(() => {
    const t = this.transfer();
    return costCentreLabel(this.costCentres(), t.fromBudgetId, t.fromPathKey);
  });
  protected readonly to = computed(() => {
    const t = this.transfer();
    return costCentreLabel(this.costCentres(), t.toBudgetId, t.toPathKey);
  });

  protected readonly amount = computed(() => formatMoney(this.transfer().amount, this.i18n.formatLocale()));

  /** The ⋮ menu of the head: the same actions as the row of the transfer (spec 003432). */
  protected readonly menu = computed<readonly RowMenuSection[]>(() =>
    transferActions(this.canManage(), (key) => this.i18n.translate(key)),
  );

  onMenu(item: RowMenuItem): void {
    if (item.id === 'delete') this.remove.emit();
  }
}
