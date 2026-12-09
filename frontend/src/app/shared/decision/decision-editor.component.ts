import { ChangeDetectionStrategy, Component, computed, inject, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  CurrencyInputComponent,
  IconComponent,
  MoveButtonsComponent,
  moveItem,
  SwitchComponent,
  ErrorTextComponent,
} from '@stupa-makers/ui-kit';
import {
  MAX_CONDITIONS,
  MAX_CONDITION_LENGTH,
  type DecisionDraft,
  draftError,
  formatDiff,
} from './decision.util';
import { formatMoney } from '../format-money';

/**
 * The decision proposal (approval with deviations): a switch, and when it is on the
 * approved amount ("Förderbetrag") and the list of conditions ("Auflagen").
 *
 * The vote-open dialog, the decision dialog of a transition and the dialog
 * "Bewilligung bearbeiten" use it. The parent owns
 * the draft (`[(draft)]`) and sends it with `toProposal`.
 */
@Component({
  selector: 'app-decision-editor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ErrorTextComponent, MoveButtonsComponent, FormsModule, TranslatePipe, ButtonComponent, ButtonGroupComponent, CurrencyInputComponent, IconComponent, SwitchComponent],
  templateUrl: './decision-editor.component.html',
  styleUrl: './decision-editor.component.scss',
})
export class DecisionEditorComponent {
  private readonly i18n = inject(I18nService);

  readonly draft = model.required<DecisionDraft>();
  /** The requested amount of the application (decimal string), for the hint and the check. */
  readonly requested = input<string | null>(null);
  readonly currency = input<string | null>('EUR');
  /** A unique prefix for the ids of the controls. */
  readonly idPrefix = input('dec');
  /** The move must name the approved amount: no switch, the draft stays on (spec 001610). */
  readonly required = input(false);
  /** A later change of the approval (spec 001620): 0 € and an amount above the request are allowed. */
  readonly later = input(false);

  readonly maxLength = MAX_CONDITION_LENGTH;
  readonly canAdd = computed(() => this.draft().conditions.length < MAX_CONDITIONS);
  readonly error = computed(() =>
    draftError(this.draft(), this.requested(), this.required(), this.later()),
  );

  /** "Beantragt: 1.250,00 € · Abweichung −350,00 €". */
  readonly amountHint = computed(() => {
    const locale = this.i18n.formatLocale();
    const requested = formatMoney(this.requested(), locale, { currency: this.currency() });
    if (!requested) return '';
    const diff = formatDiff(this.requested(), this.draft().amount, locale, this.currency());
    return diff
      ? this.i18n.translate('decision.amountHintDiff', { requested, diff })
      : this.i18n.translate('decision.amountHint', { requested });
  });

  /** The error of the amount field, else the hint. */
  readonly amountError = computed(() => {
    const err = this.error();
    return err === 'decision.error.amountInvalid' ||
      err === 'decision.error.amountRequired' ||
      err === 'decision.error.amountExceeds'
      ? this.i18n.translate(err)
      : '';
  });

  readonly listError = computed(() => {
    const err = this.error();
    return err === 'decision.error.conditionLength' || err === 'decision.error.conditionCount'
      ? this.i18n.translate(err, { max: MAX_CONDITION_LENGTH, count: MAX_CONDITIONS })
      : '';
  });

  private patch(change: Partial<DecisionDraft>): void {
    this.draft.set({ ...this.draft(), ...change });
  }

  setEnabled(enabled: boolean): void {
    this.patch({ enabled });
  }

  setAmount(amount: string): void {
    this.patch({ amount: amount ?? '' });
  }

  setCondition(index: number, text: string): void {
    const old = this.draft().conditions;
    const conditions = [...old.slice(0, index), text, ...old.slice(index + 1)];
    this.patch({ conditions });
  }

  addCondition(): void {
    if (!this.canAdd()) return;
    this.patch({ conditions: [...this.draft().conditions, ''] });
  }

  removeCondition(index: number): void {
    this.patch({ conditions: this.draft().conditions.filter((_, i) => i !== index) });
  }

  /** Move a condition one place up (`-1`) or down (`+1`). */
  moveCondition(index: number, step: -1 | 1): void {
    const target = index + step;
    if (target < 0 || target >= this.draft().conditions.length) return;
    this.patch({ conditions: moveItem(this.draft().conditions, index, step) });
  }
}
