import { Injectable, inject, signal } from '@angular/core';
import { problemCode, problemErrors } from '@core/api/problem';
import {
  StaffApiService,
  type StaffAbsence,
  type StaffKind,
} from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import { ToastService, quietly, type FormDef } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import type { Observable } from 'rxjs';
import type { StaffDialog } from './staff-form-dialog.component';
import { absenceSpan, monthTitle, type YearMonth } from './staff.util';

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

/**
 * The shared state of the views of the page Personal: the one dialog, the texts of the
 * marks (spec 003609), the absence kinds and a counter that tells each view to read again
 * after a change of a different view.
 */
@Injectable()
export class StaffUiService {
  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  readonly dialog = signal<StaffDialog | null>(null);
  readonly busy = signal(false);
  /** The errors of the server by field key of the open dialog. */
  readonly errors = signal<Readonly<Record<string, string>>>({});
  /** The lines below the form of the open dialog. */
  readonly notes = signal<readonly string[]>([]);
  /** Goes up after each change; a view reads its data again when it changes. */
  readonly version = signal(0);
  readonly hints = signal<Readonly<Record<string, string>>>({});
  readonly kinds = signal<readonly StaffKind[]>([]);

  /** Read the texts of the marks and the kinds, once for the page. */
  load(): void {
    quietly(() => {
      this.api.hints().subscribe({ next: (h) => this.hints.set(h.hints), error: () => undefined });
      this.api.kinds().subscribe({ next: (k) => this.kinds.set(k), error: () => undefined });
    });
  }

  open(dialog: StaffDialog): void {
    this.errors.set({});
    this.notes.set([]);
    this.dialog.set(dialog);
  }

  close(): void {
    this.dialog.set(null);
  }

  /** A dialog without a field that asks before a step. */
  confirm(heading: string, subtitle: string, submitLabel: string, save: () => void, danger = false): void {
    this.open({ heading, subtitle, submitLabel, danger, form: { sections: [] }, value: {}, save });
  }

  /** A dialog that asks for a reason; `required` is false where the server takes none. */
  reason(heading: string, subtitle: string, required: boolean, save: (reason: string | null) => void): void {
    const form: FormDef = {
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
    };
    this.open({
      heading,
      subtitle,
      form,
      value: { reason: '' },
      save: (value: FormValue) => save(String(value['reason'] ?? '').trim() || null),
    });
  }

  /**
   * Run a write: the dialog is busy while it runs and closes after it, every view reads
   * again, and a refusal shows as a toast and on the fields that the server names.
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
        const invalid = this.i18n.translate('staff.error.invalid');
        this.errors.set(Object.fromEntries(problemErrors(err).map((e) => [e.field, invalid])));
        this.toast.show(this.i18n.translate(errorKey(err)), 'error');
      },
    });
  }

  /** A step on an absence or a request from its row menu (spec 003612, 003613, 003615). */
  absenceAction(key: string, a: StaffAbsence): void {
    const t = this.i18n.translate.bind(this.i18n);
    const subtitle = `${a.name} · ${absenceSpan(a, this.i18n.formatLocale(), t)}`;
    switch (key) {
      case 'approve':
        this.confirm(t('staff.absence.approve'), subtitle, t('staff.absence.approve'), () =>
          this.run(this.api.approveAbsence(a.id)),
        );
        break;
      case 'reject':
        this.reason(t('staff.absence.reject'), subtitle, true, (reason) =>
          this.run(this.api.rejectAbsence(a.id, reason ?? '')),
        );
        break;
      case 'withdraw':
        this.confirm(t('staff.absence.withdraw'), subtitle, t('staff.absence.withdraw'), () =>
          this.run(this.api.withdrawAbsence(a.id)),
        );
        break;
      case 'cancel':
        this.reason(t('staff.absence.cancel'), subtitle, false, (reason) =>
          this.run(this.api.cancelAbsence(a.id, reason)),
        );
        break;
      case 'remove':
        this.reason(t('staff.absence.deleteTitle'), subtitle, false, (reason) =>
          this.run(this.api.removeAbsence(a.id, reason)),
        );
        break;
    }
  }

  /** The sign-off or the return of a closed month (spec 003620). */
  monthAction(key: string, employmentId: string, name: string, at: YearMonth): void {
    const t = this.i18n.translate.bind(this.i18n);
    const subtitle = `${name} · ${monthTitle(at, this.i18n.formatLocale())}`;
    if (key === 'signOff') {
      this.confirm(t('staff.month.signOff'), subtitle, t('staff.month.signOff'), () =>
        this.run(this.api.signOffMonth(employmentId, at.year, at.month)),
      );
    } else if (key === 'return') {
      this.reason(t('staff.month.return'), subtitle, true, (reason) =>
        this.run(this.api.returnMonth(employmentId, at.year, at.month, reason ?? '')),
      );
    } else if (key === 'close') {
      this.confirm(t('staff.month.close'), subtitle, t('staff.month.close'), () =>
        this.run(this.api.closeMonth(employmentId, at.year, at.month)),
      );
    }
  }
}
