import { ChangeDetectionStrategy, Component, computed, inject, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  ErrorTextComponent,
  IconComponent,
  MoveButtonsComponent,
  moveItem,
} from '@stupa-makers/ui-kit';
import { MAX_CONDITIONS, MAX_CONDITION_LENGTH, conditionsError } from './decision.util';

/**
 * The list of conditions (`Auflagen`) of a decision: one text field per condition, move
 * up and down, remove, and add.
 *
 * The decision editor and the dialog "Bewilligung bearbeiten" (spec 001620) use it. The
 * parent owns the list (`[(conditions)]`); empty rows stay while the user types.
 */
@Component({
  selector: 'app-conditions-editor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonComponent,
    ButtonGroupComponent,
    ErrorTextComponent,
    FormsModule,
    IconComponent,
    MoveButtonsComponent,
    TranslatePipe,
  ],
  templateUrl: './conditions-editor.component.html',
  styleUrl: './conditions-editor.component.scss',
})
export class ConditionsEditorComponent {
  private readonly i18n = inject(I18nService);

  readonly conditions = model.required<readonly string[]>();
  /** A unique prefix for the ids of the controls. */
  readonly idPrefix = input('cond');

  readonly maxLength = MAX_CONDITION_LENGTH;
  readonly canAdd = computed(() => this.conditions().length < MAX_CONDITIONS);

  readonly listError = computed(() => {
    const err = conditionsError(this.conditions());
    return err
      ? this.i18n.translate(err, { max: MAX_CONDITION_LENGTH, count: MAX_CONDITIONS })
      : '';
  });

  setCondition(index: number, text: string): void {
    const old = this.conditions();
    this.conditions.set([...old.slice(0, index), text, ...old.slice(index + 1)]);
  }

  addCondition(): void {
    if (!this.canAdd()) return;
    this.conditions.set([...this.conditions(), '']);
  }

  removeCondition(index: number): void {
    this.conditions.set(this.conditions().filter((_, i) => i !== index));
  }

  /** Move a condition one place up (`-1`) or down (`+1`). */
  moveCondition(index: number, step: -1 | 1): void {
    const target = index + step;
    if (target < 0 || target >= this.conditions().length) return;
    this.conditions.set(moveItem(this.conditions(), index, step));
  }
}
