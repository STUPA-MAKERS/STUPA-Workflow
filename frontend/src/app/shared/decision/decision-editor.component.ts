import { ChangeDetectionStrategy, Component, computed, inject, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { CurrencyInputComponent, SwitchComponent } from '@stupa-makers/ui-kit';
import { ConditionsEditorComponent } from './conditions-editor.component';
import { type DecisionDraft, draftError, formatDiff } from './decision.util';
import { formatMoney } from '../format-money';

/**
 * The decision proposal (approval with deviations): a switch, and when it is on the
 * approved amount ("Förderbetrag") and the list of conditions ("Auflagen").
 *
 * The vote-open dialog and the decision dialog of a transition use it. The parent owns
 * the draft (`[(draft)]`) and sends it with `toProposal`.
 */
@Component({
  selector: 'app-decision-editor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ConditionsEditorComponent, FormsModule, TranslatePipe, CurrencyInputComponent, SwitchComponent],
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

  readonly error = computed(() => draftError(this.draft(), this.requested(), this.required()));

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

  private patch(change: Partial<DecisionDraft>): void {
    this.draft.set({ ...this.draft(), ...change });
  }

  setEnabled(enabled: boolean): void {
    this.patch({ enabled });
  }

  setAmount(amount: string): void {
    this.patch({ amount: amount ?? '' });
  }

  setConditions(conditions: readonly string[]): void {
    this.patch({ conditions });
  }
}
