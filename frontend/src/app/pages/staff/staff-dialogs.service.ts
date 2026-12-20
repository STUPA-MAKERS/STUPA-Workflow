import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import {
  StaffApiService,
  type StaffAbsence,
  type StaffEntry,
  type StaffKind,
  type StaffMonthRow,
  type StaffPreview,
} from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { clock, dayMonthYear } from '@shared/date-format';
import type { LookupOption } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import { map } from 'rxjs';
import type { StaffDialogStep, StaffFact } from './staff-form-dialog.component';
import { absenceBody, absenceForm, entryBody, entryForm } from './staff-forms';
import { StaffUiService } from './staff-ui.service';
import {
  type YearMonth,
  absenceSpan,
  absenceStatus,
  daysText,
  kindName,
  marksOf,
  monthTitle,
  signedHours,
  waitCases,
} from './staff.util';

/** Whose data a dialog writes and what the reader is for it. */
export interface DialogScope {
  readonly employmentId: string;
  /** The reader is the employee. */
  readonly own: boolean;
  readonly manages: boolean;
  readonly kinds: readonly StaffKind[];
  readonly hints: Readonly<Record<string, string>>;
}

/**
 * The dialogs of the page Personal (spec 003645): the time entry, the absence with its
 * preview, the reasons of a reject and of a return, and the new employment (spec 003644).
 */
@Injectable()
export class StaffDialogs {
  private readonly api = inject(StaffApiService);
  private readonly ui = inject(StaffUiService);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  private readonly t = this.i18n.translate.bind(this.i18n);

  /** A new time entry on `day`, or the change of `entry`. `locked`: the month is not open. */
  entry(scope: DialogScope, entry: StaffEntry | null, day: string, locked: boolean): void {
    const locale = this.i18n.formatLocale();
    const remove: readonly StaffDialogStep[] = entry
      ? [
          {
            key: 'remove',
            label: this.t('action.delete'),
            danger: true,
            run: (value) => this.removeEntry(entry, locked, value),
          },
        ]
      : [];
    this.ui.open({
      heading: this.t(entry ? 'staff.entry.editTitle' : 'staff.entry.add'),
      // An entry that the clock started can stay open (spec 003606).
      form: entryForm(this.t, !entry || entry.endsAt !== null, locked),
      value: {
        day,
        begin: entry ? clock(entry.beginsAt, locale) : '',
        end: entry?.endsAt ? clock(entry.endsAt, locale) : '',
        break: entry?.breakMinutes ?? 0,
        remark: entry?.remark ?? '',
        reason: '',
      },
      errorField: locked ? 'reason' : 'begin',
      fields: { beginsAt: 'begin', endsAt: 'end', breakMinutes: 'break' },
      steps: remove,
      save: (value) => {
        const body = entryBody(value);
        this.ui.run(
          entry ? this.api.updateEntry(entry.id, body) : this.api.addEntry(scope.employmentId, body),
        );
      },
    });
  }

  private removeEntry(entry: StaffEntry, locked: boolean, value: FormValue): void {
    const reason = String(value['reason'] ?? '').trim();
    if (locked && !reason) {
      this.ui.errors.set({ reason: this.t('staff.error.reasonMissing') });
      return;
    }
    this.ui.run(this.api.removeEntry(entry.id, reason || null));
  }

  /** A new absence or request, or the dialog of `current` with the steps that the reader has. */
  absence(scope: DialogScope, current: StaffAbsence | null): void {
    if (current && !this.entered(scope, current)) {
      this.decided(scope, current);
      return;
    }
    this.ui.open({
      heading: this.t(current ? 'staff.absence.editTitle' : 'staff.action.absence'),
      form: (value) =>
        absenceForm({
          t: this.t,
          kinds: scope.kinds,
          kindId: value['kindId'],
          currentKindId: current?.kindId ?? null,
          manages: scope.manages,
        }),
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
      errorField: 'firstDay',
      changed: (value) => this.preview(scope, value),
      steps: current
        ? [
            {
              key: 'remove',
              label: this.t('action.delete'),
              danger: true,
              run: (value) =>
                this.ui.run(
                  this.api.removeAbsence(current.id, String(value['reason'] ?? '').trim() || null),
                ),
            },
          ]
        : [],
      save: (value) => {
        const body = absenceBody(value);
        if (!body) return;
        this.ui.run(
          current
            ? this.api.updateAbsence(current.id, body)
            : this.api.addAbsence(scope.employmentId, body),
        );
      },
    });
  }

  /** An absence that a holder of the staff data entered has no decision (spec 003615). */
  private entered(scope: DialogScope, a: StaffAbsence): boolean {
    return a.state === 'approved' && a.decidedBy === null && scope.manages;
  }

  /** The dialog of a request or of a decided absence: its values, and withdraw or cancel. */
  private decided(scope: DialogScope, a: StaffAbsence): void {
    const locale = this.i18n.formatLocale();
    const writes = scope.own || scope.manages;
    const subtitle = absenceSpan(a, locale);
    const steps: readonly (StaffDialogStep | false)[] = [
      a.documentId !== null && {
        key: 'document',
        label: this.t('staff.document.open'),
        run: () => {
          this.ui.close();
          void this.router.navigate(['/documents', a.documentId]);
        },
      },
      a.state === 'requested' &&
        writes && {
          key: 'withdraw',
          label: this.t('staff.absence.withdraw'),
          run: () => this.ui.run(this.api.withdrawAbsence(a.id)),
        },
      a.state === 'approved' &&
        writes && {
          key: 'cancel',
          label: this.t('staff.absence.cancel'),
          danger: true,
          run: () =>
            this.ui.reason(
              this.t('staff.absence.cancel'),
              `${kindName(a, this.t)} · ${subtitle}`,
              (reason) => this.ui.run(this.api.cancelAbsence(a.id, reason || null)),
              false,
              true,
            ),
        },
    ];
    this.ui.open({
      heading: kindName(a, this.t),
      subtitle,
      form: { sections: [] },
      value: {},
      steps: steps.filter((s): s is StaffDialogStep => s !== false),
    });
    this.ui.facts.set(this.absenceFacts(a));
    this.ui.marks.set(marksOf(waitCases(a), scope.hints, this.t));
  }

  private absenceFacts(a: StaffAbsence): readonly StaffFact[] {
    const locale = this.i18n.formatLocale();
    const all: readonly (StaffFact | false)[] = [
      { label: this.t('staff.field.state'), value: absenceStatus(a.state, this.t).label },
      { label: this.t('staff.field.workDays'), value: daysText(a.workDays, locale) },
      (a.firstHalf || a.lastHalf) && {
        label: this.t('staff.document.halfDays'),
        value: [
          a.firstHalf ? this.t('staff.absence.firstHalf') : '',
          a.lastHalf ? this.t('staff.absence.lastHalf') : '',
        ]
          .filter(Boolean)
          .join(', '),
      },
      !!a.remark && { label: this.t('staff.field.remark'), value: a.remark },
      !!a.sender && { label: this.t('staff.field.sender'), value: a.sender },
      !!a.decidedBy && { label: this.t('staff.field.decidedBy'), value: a.decidedBy },
      !!a.decidedAt && {
        label: this.t('staff.field.decidedAt'),
        value: dayMonthYear(a.decidedAt, locale),
      },
      !!a.reason && { label: this.t('staff.field.reason'), value: a.reason },
    ];
    return all.filter((f): f is StaffFact => f !== false);
  }

  /** What the absence does, read from the server after each change of the form (spec 003612). */
  private preview(scope: DialogScope, value: FormValue): void {
    const body = absenceBody(value);
    if (!body) {
      this.ui.facts.set([]);
      this.ui.marks.set([]);
      return;
    }
    this.api.previewAbsence(scope.employmentId, body).subscribe({
      next: (p) => {
        this.ui.facts.set(this.previewFacts(p));
        this.ui.marks.set(marksOf(p.overBalance ? ['over_balance'] : [], scope.hints, this.t));
      },
      error: () => {
        this.ui.facts.set([]);
        this.ui.marks.set([]);
      },
    });
  }

  private previewFacts(p: StaffPreview): readonly StaffFact[] {
    const locale = this.i18n.formatLocale();
    return [
      { label: this.t('staff.field.workDays'), value: daysText(p.workDays, locale) },
      ...(p.vacationAfter === null
        ? []
        : [{ label: this.t('staff.field.vacationAfter'), value: daysText(p.vacationAfter, locale) }]),
      ...(p.creditAfter === null
        ? []
        : [{ label: this.t('staff.field.creditAfter'), value: signedHours(p.creditAfter) }]),
    ];
  }

  /** Approve a request (spec 003612). */
  approve(a: StaffAbsence): void {
    this.ui.run(this.api.approveAbsence(a.id));
  }

  /** Reject a request with a reason (spec 003612). */
  reject(a: StaffAbsence): void {
    const subtitle = `${a.name} · ${kindName(a, this.t)} · ${absenceSpan(a, this.i18n.formatLocale())}`;
    this.ui.reason(this.t('staff.absence.reject'), subtitle, (reason) =>
      this.ui.run(this.api.rejectAbsence(a.id, reason)),
    );
  }

  /** Close a month (spec 003619). */
  close(employmentId: string, at: YearMonth): void {
    this.ui.confirm(this.t('staff.month.close'), monthTitle(at, this.i18n.formatLocale()), () =>
      this.ui.run(this.api.closeMonth(employmentId, at.year, at.month)),
    );
  }

  /** Sign off a closed month (spec 003620). */
  signOff(row: StaffMonthRow): void {
    this.ui.confirm(this.t('staff.month.signOff'), this.monthLine(row), () =>
      this.ui.run(this.api.signOffMonth(row.employmentId, row.year, row.month)),
    );
  }

  /** Return a closed month with a reason (spec 003620). */
  returnMonth(row: StaffMonthRow): void {
    this.ui.reason(this.t('staff.month.return'), this.monthLine(row), (reason) =>
      this.ui.run(this.api.returnMonth(row.employmentId, row.year, row.month, reason)),
    );
  }

  private monthLine(row: StaffMonthRow): string {
    const name = row.name || this.t('staff.employee.erased');
    return `${name} · ${monthTitle(row, this.i18n.formatLocale())}`;
  }

  /**
   * A new employment (spec 003644): the account and the start, then the sub page. The first
   * value set starts at the start with no SOLL and no vacation; the sub page sets the values.
   */
  employment(): void {
    this.ui.open({
      heading: this.t('staff.employee.add'),
      errorField: 'person',
      fields: { principalId: 'person' },
      form: {
        sections: [
          {
            key: 'employment',
            fields: [
              {
                key: 'person',
                kind: 'lookup',
                label: this.t('staff.field.person'),
                required: true,
                search: (q) =>
                  this.api
                    .people(q)
                    .pipe(map((list): LookupOption[] => list.map((p) => ({ value: p.id, label: p.name })))),
                emptyLabel: this.t('staff.field.personNone'),
                clearLabel: this.t('staff.field.personClear'),
                icon: 'user',
              },
              { key: 'startsOn', kind: 'date', label: this.t('staff.field.startsOn'), required: true },
            ],
          },
        ],
      },
      value: { person: null, startsOn: '' },
      save: (value) => {
        const person = value['person'] as LookupOption | null;
        const startsOn = String(value['startsOn'] ?? '');
        this.ui.run(
          this.api.createEmployment({
            principalId: person?.value ?? '',
            startsOn,
            endsOn: null,
            values: { validFrom: startsOn, sollMinutes: [0, 0, 0, 0, 0, 0, 0], vacationDays: '0.0' },
          }),
          (made) => void this.router.navigate(['/staff/employees', made.id]),
        );
      },
    });
  }
}
