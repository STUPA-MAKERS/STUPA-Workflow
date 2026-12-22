import { Injectable, inject, signal } from '@angular/core';
import { problemCode, problemErrors } from '@core/api/problem';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import { ToastService } from '@stupa-makers/ui-kit';
import type { Observable } from 'rxjs';
import type { StaffDialog, StaffFact } from './staff-form-dialog.component';
import type { StaffMark } from './staff.util';

/** The text of a refused call, by the code of the server; another code gets the general text. */
const ERRORS: Readonly<Record<string, TranslationKey>> = {
  own_staff_decision: 'staff.error.ownDecision',
  staff_absence_overlap: 'staff.error.absenceOverlap',
  staff_clocked_in: 'staff.error.clockedIn',
  staff_not_clocked_in: 'staff.error.notClockedIn',
  staff_employment_exists: 'staff.error.employmentExists',
  staff_employment_in_use: 'staff.error.employmentInUse',
  staff_free_day_exists: 'staff.error.freeDayExists',
  staff_kind_in_use: 'staff.error.kindInUse',
  staff_last_value_set: 'staff.error.lastValueSet',
  staff_month_locked: 'staff.error.monthLocked',
  staff_month_not_over: 'staff.error.monthNotOver',
  staff_month_open_request: 'staff.error.monthOpenRequest',
  staff_month_state: 'staff.error.monthState',
  staff_request_closed: 'staff.error.requestClosed',
};

/** The key of the text of a refused call. */
export function errorKey(err: unknown): TranslationKey {
  return ERRORS[problemCode(err)] ?? 'staff.error.save';
}

/** The last part of the path of a field of the API: `body.beginsAt` is `beginsAt`. */
const leaf = (field: string): string => field.slice(field.lastIndexOf('.') + 1);

/**
 * The one dialog of a page of the feature Personal (spec 003645) and the run of each write:
 * the dialog is busy while a write runs and closes after it, `version` goes up so the page
 * reads again, and a refusal keeps the dialog open with the error at its field.
 */
@Injectable()
export class StaffUiService {
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  readonly dialog = signal<StaffDialog | null>(null);
  readonly busy = signal(false);
  /** The errors by field key of the open dialog. */
  readonly errors = signal<Readonly<Record<string, string>>>({});
  /** The values below the form of the open dialog. */
  readonly facts = signal<readonly StaffFact[]>([]);
  /** The marks below the form of the open dialog. */
  readonly marks = signal<readonly StaffMark[]>([]);
  /** Goes up after each write; a page reads its data again when it changes. */
  readonly version = signal(0);

  open(dialog: StaffDialog): void {
    this.errors.set({});
    this.facts.set([]);
    this.marks.set([]);
    this.dialog.set(dialog);
  }

  close(): void {
    this.dialog.set(null);
  }

  /** A dialog without a field that asks before a step. */
  confirm(heading: string, subtitle: string, save: () => void, danger = false): void {
    this.open({ heading, subtitle, submitLabel: heading, danger, form: { sections: [] }, value: {}, save });
  }

  /** A dialog that asks for a reason (spec 003612, 003620); `required` false lets it stay empty. */
  reason(
    heading: string,
    subtitle: string,
    save: (reason: string) => void,
    required = true,
    danger = false,
  ): void {
    this.open({
      heading,
      subtitle,
      submitLabel: heading,
      danger,
      errorField: 'reason',
      form: {
        sections: [
          {
            key: 'reason',
            fields: [
              {
                key: 'reason',
                kind: 'textarea',
                label: this.i18n.translate('staff.field.reason'),
                required,
                maxLength: 500,
              },
            ],
          },
        ],
      },
      value: { reason: '' },
      save: (value) => save(String(value['reason'] ?? '').trim()),
    });
  }

  /**
   * Run a write. A refusal shows at the fields that the server names, else at the error
   * field of the dialog, and as a toast where no dialog is open.
   */
  run<T>(call: Observable<T>, done?: (value: T) => void): void {
    if (this.busy()) return;
    this.busy.set(true);
    call.subscribe({
      next: (value) => {
        this.busy.set(false);
        this.close();
        this.version.update((v) => v + 1);
        done?.(value);
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.fail(err);
      },
    });
  }

  private fail(err: unknown): void {
    const dialog = this.dialog();
    const text = this.i18n.translate(errorKey(err));
    const named = problemErrors(err).map((e) => leaf(e.field));
    const invalid = this.i18n.translate('staff.error.invalid');
    if (dialog && named.length) {
      this.errors.set(
        Object.fromEntries(named.map((field) => [dialog.fields?.[field] ?? field, invalid])),
      );
      return;
    }
    if (dialog?.errorField) {
      this.errors.set({ [dialog.errorField]: text });
      return;
    }
    this.toast.show(text, 'error');
  }
}
