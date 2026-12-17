import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import {
  StaffApiService,
  type StaffAbsence,
  type StaffAbsenceIn,
  type StaffPreview,
} from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { FactsComponent, quietly, toLoadState, type Action, type FormDef, type ListRow } from '@stupa-makers/ui-kit';
import { FormComponent, RecordSectionComponent, type FormValue } from '@stupa-makers/ui-kit/screens';
import { kept } from './staff-resource';
import { StaffUiService } from './staff-ui.service';
import { staffNow } from './staff-month.component';
import {
  absenceRows,
  balanceFacts,
  daysText,
  marksOf,
  signedHours,
  type AbsenceRights,
  yearForm,
} from './staff.util';

/** The body of an absence from the value of its form; `null` while the form is not complete. */
export function absenceBody(value: FormValue): StaffAbsenceIn | null {
  const kindId = String(value['kindId'] ?? '');
  const firstDay = String(value['firstDay'] ?? '');
  const lastDay = String(value['lastDay'] ?? '') || firstDay;
  if (!kindId || !firstDay || lastDay < firstDay) return null;
  const text = (key: string): string | null => String(value[key] ?? '').trim() || null;
  return {
    kindId,
    firstDay,
    lastDay,
    firstHalf: value['firstHalf'] === true,
    lastHalf: value['lastHalf'] === true,
    remark: text('remark'),
    certificate: value['certificate'] === true,
    reason: text('reason'),
  };
}

/**
 * The absences and the requests of an employment in a year, with the balances
 * (spec 003610, 003612, 003616). `own`: the reader is the employee. `manages`: the reader
 * holds the staff data and enters an absence or sends a request for the person.
 */
@Component({
  selector: 'app-staff-absences',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormComponent, RecordSectionComponent, FactsComponent],
  templateUrl: './staff-absences.component.html',
})
export class StaffAbsencesComponent {
  readonly employmentId = input.required<string>();
  readonly own = input(false);
  readonly manages = input(false);

  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly year = signal(staffNow.now().getFullYear());

  private readonly absencesSource = rxResource({
    params: () => ({ id: this.employmentId(), year: this.year(), version: this.ui.version() }),
    stream: ({ params }) => this.api.absences(params.id, params.year),
  });
  private readonly absences = kept(this.absencesSource);
  private readonly detailSource = rxResource({
    params: () => ({ id: this.employmentId(), version: this.ui.version() }),
    stream: ({ params }) => this.api.employment(params.id),
  });
  private readonly detail = kept(this.detailSource);

  private readonly rights = computed<AbsenceRights>(() => ({
    own: this.own(),
    manages: this.manages(),
    approves: false,
    named: false,
  }));

  protected readonly heading = computed(() => this.t('staff.absences.heading', { year: this.year() }));

  protected readonly rows = toLoadState<readonly ListRow[]>(
    {
      value: computed(() => {
        const list = this.absences();
        return list
          ? absenceRows(list, this.rights(), this.ui.hints(), this.i18n.formatLocale(), this.t)
          : undefined;
      }),
      isLoading: this.absencesSource.isLoading,
      error: this.absencesSource.error,
      reload: () => this.absencesSource.reload(),
    },
    {
      empty: { heading: this.t('staff.absences.empty'), icon: 'cal' },
      error: this.t('staff.error.load'),
    },
  );

  protected readonly facts = computed(() => {
    const detail = this.detail();
    return detail ? balanceFacts(detail.balances, this.i18n.formatLocale(), this.t) : [];
  });

  /** The mark of an entitlement that is a proposal (spec 003617). */
  protected readonly proposal = computed(() => {
    const vacation = this.detail()?.balances.vacation;
    return vacation?.proposal ? marksOf(['proposal'], this.ui.hints(), this.t)[0] : null;
  });

  protected readonly actions = computed<readonly Action[]>(() => {
    const add: readonly Action[] =
      this.own() || this.manages()
        ? [{ key: 'add', label: this.t('staff.action.add'), icon: 'plus' }]
        : [];
    const confirm: readonly Action[] =
      this.manages() && this.proposal()
        ? [{ key: 'entitlement', label: this.t('staff.entitlement.confirm'), icon: 'check' }]
        : [];
    return [...add, ...confirm];
  });

  /** The field that picks the year. */
  protected readonly period = computed(() =>
    yearForm(staffNow.now().getFullYear(), this.year(), this.t('staff.field.year')),
  );
  protected readonly periodValue = computed<FormValue>(() => ({ year: String(this.year()) }));

  protected pick(value: FormValue): void {
    this.year.set(Number(value['year']));
  }

  protected act(key: string): void {
    switch (key) {
      case 'add':
        this.edit(null);
        break;
      case 'entitlement':
        this.entitlement();
        break;
    }
  }

  protected rowAct(id: string, key: string): void {
    const absence = this.absences()?.find((a) => a.id === id);
    if (!absence) return;
    if (key === 'edit') this.edit(absence);
    else this.ui.absenceAction(key, absence);
  }

  /** The kinds of the form: the active ones that the reader can use, and the kind of the row. */
  private kindOptions(current: StaffAbsence | null): readonly { value: string; label: string }[] {
    return this.ui
      .kinds()
      .filter((k) => (k.active && (!current || !k.needsDecision)) || k.id === current?.kindId)
      .map((k) => ({ value: k.id, label: k.name }));
  }

  private needsDecision(kindId: unknown): boolean {
    return this.ui.kinds().find((k) => k.id === kindId)?.needsDecision ?? true;
  }

  private form(current: StaffAbsence | null, value: FormValue): FormDef {
    const entered = !this.needsDecision(value['kindId']);
    return {
      sections: [
        {
          key: 'absence',
          fields: [
            {
              key: 'kindId',
              kind: 'select',
              label: this.t('staff.field.kind'),
              required: true,
              options: this.kindOptions(current),
            },
            { key: 'firstDay', kind: 'date', label: this.t('staff.field.firstDay'), required: true, width: 'half' },
            { key: 'lastDay', kind: 'date', label: this.t('staff.field.lastDay'), required: true, width: 'half' },
            { key: 'firstHalf', kind: 'switch', label: this.t('staff.field.firstHalf') },
            { key: 'lastHalf', kind: 'switch', label: this.t('staff.field.lastHalf') },
            { key: 'remark', kind: 'text', label: this.t('staff.field.remark'), maxLength: 500 },
            { key: 'certificate', kind: 'switch', label: this.t('staff.field.certificate'), visible: entered },
            {
              key: 'reason',
              kind: 'textarea',
              label: this.t('staff.field.reasonLocked'),
              visible: this.manages() && entered,
              maxLength: 500,
            },
          ],
        },
      ],
    };
  }

  private edit(current: StaffAbsence | null): void {
    this.ui.open({
      heading: this.t(current ? 'staff.absence.editTitle' : 'staff.absence.add'),
      form: (value) => this.form(current, value),
      value: {
        kindId: current?.kindId ?? '',
        firstDay: current?.firstDay ?? '',
        lastDay: current?.lastDay ?? '',
        firstHalf: current?.firstHalf ?? false,
        lastHalf: current?.lastHalf ?? false,
        remark: current?.remark ?? '',
        certificate: current?.certificate ?? false,
        reason: '',
      },
      changed: (value) => this.preview(value),
      save: (value) => {
        const body = absenceBody(value);
        if (!body) return;
        this.ui.run(
          current
            ? this.api.updateAbsence(current.id, body)
            : this.api.addAbsence(this.employmentId(), body),
        );
      },
    });
  }

  /** What the absence does, read from the server after each change of the form (spec 003612). */
  private preview(value: FormValue): void {
    const body = absenceBody(value);
    if (!body) {
      this.ui.notes.set([]);
      return;
    }
    quietly(() =>
      this.api.previewAbsence(this.employmentId(), body).subscribe({
        next: (p) => this.ui.notes.set(this.previewNotes(p)),
        error: () => this.ui.notes.set([]),
      }),
    );
  }

  private previewNotes(p: StaffPreview): readonly string[] {
    const locale = this.i18n.formatLocale();
    const mark = p.overBalance ? marksOf(['over_balance'], this.ui.hints(), this.t)[0] : null;
    return [
      this.t('staff.absence.workDays', { days: daysText(p.workDays, locale) }),
      p.vacationAfter === null
        ? ''
        : this.t('staff.preview.vacationAfter', { days: daysText(p.vacationAfter, locale) }),
      p.creditAfter === null ? '' : this.t('staff.preview.creditAfter', { time: signedHours(p.creditAfter) }),
      mark ? (mark.text ? `${mark.name}: ${mark.text}` : mark.name) : '',
    ].filter(Boolean);
  }

  private entitlement(): void {
    const vacation = this.detail()?.balances.vacation;
    if (!vacation) return;
    this.ui.open({
      heading: this.t('staff.entitlement.confirm'),
      subtitle: String(vacation.year),
      form: {
        sections: [
          {
            key: 'entitlement',
            fields: [
              {
                key: 'days',
                kind: 'number',
                label: this.t('staff.balance.entitlement'),
                required: true,
                min: 0,
                max: 366,
                step: 0.5,
              },
            ],
          },
        ],
      },
      value: { days: Number(vacation.entitlement) },
      save: (value) =>
        this.ui.run(
          this.api.putEntitlement(this.employmentId(), vacation.year, Number(value['days']).toFixed(1)),
        ),
    });
  }
}
