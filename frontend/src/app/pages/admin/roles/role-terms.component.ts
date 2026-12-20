import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { monthOptions } from '@shared/month-options';
import { ColumnsComponent, InputComponent, SelectFieldComponent, type SelectOption } from '@stupa-makers/ui-kit';
import type { RoleTerms } from '../admin.models';
import { termsComplete } from './role-terms';

const whole = (text: string | null): number | null => {
  const n = Number.parseInt(text ?? '', 10);
  return Number.isFinite(n) && n > 0 ? n : null;
};

/**
 * The fields of a role beside its name (spec 003528): the source, and for a role with the
 * source `manual` the holder limit (spec 003505) and the default end of the term (spec 003512).
 */
@Component({
  selector: 'app-role-terms',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ColumnsComponent, FormsModule, InputComponent, SelectFieldComponent, TranslatePipe],
  templateUrl: './role-terms.component.html',
})
export class RoleTermsComponent {
  private readonly i18n = inject(I18nService);

  readonly terms = input.required<RoleTerms>();
  /** The person cannot change the role: each field is read-only. */
  readonly locked = input(false);
  /** The source of the role never changes (a fixed role). */
  readonly sourceLocked = input(false);
  readonly termsChange = output<RoleTerms>();

  protected readonly alone = { standalone: true };
  protected readonly manual = computed(() => this.terms().source === 'manual');
  protected readonly complete = computed(() => termsComplete(this.terms()));
  protected readonly months = computed(() => monthOptions(this.i18n.formatLocale()));
  protected readonly sources = computed<readonly SelectOption[]>(() => [
    { value: 'manual', label: this.i18n.translate('admin.roleTerms.source.manual') },
    { value: 'oidc', label: this.i18n.translate('admin.roleTerms.source.oidc') },
  ]);

  protected text(n: number | null): string {
    return n === null ? '' : String(n);
  }

  /** A role with the source `oidc` has no limit and no default end. */
  protected setSource(source: RoleTerms['source'] | null): void {
    if (!source) return;
    this.termsChange.emit(
      source === 'manual'
        ? { ...this.terms(), source }
        : { source, holderLimit: null, termEndDay: null, termEndMonth: null },
    );
  }

  protected set(key: 'holderLimit' | 'termEndDay' | 'termEndMonth', text: string | null): void {
    this.termsChange.emit({ ...this.terms(), [key]: whole(text) });
  }
}
