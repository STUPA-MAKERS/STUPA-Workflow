import { Injectable, computed, inject } from '@angular/core';
import type { StaffAbsence, StaffMonthRow } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { StaffDialogs } from './staff-dialogs.service';
import { StaffStore } from './staff-store';
import { StaffUiService } from './staff-ui.service';
import {
  type StaffMark,
  absenceSpan,
  daysText,
  hoursText,
  kindName,
  marksOf,
  monthKey,
  monthTitle,
  signedHours,
  waitCases,
} from './staff.util';

/** One request of the queue with its texts. */
interface RequestCard {
  readonly item: StaffAbsence;
  readonly name: string;
  readonly line: string;
  readonly workDays: string;
  readonly vacationAfter: string | null;
  readonly creditAfter: string | null;
  readonly sender: string;
  readonly marks: readonly StaffMark[];
}

/** One closed month of the queue with its texts. */
interface MonthCard {
  readonly item: StaffMonthRow;
  readonly key: string;
  readonly name: string;
  readonly line: string;
  readonly ist: string;
  readonly soll: string;
  readonly difference: string;
}

/**
 * The queue of the view of all employees (spec 003644): the open requests and the closed
 * months of other persons, with the actions of a holder of `org.staff.approve`.
 */
@Injectable()
export class StaffQueue {
  readonly store = inject(StaffStore);
  readonly ui = inject(StaffUiService);
  private readonly dialogs = inject(StaffDialogs);
  private readonly i18n = inject(I18nService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  readonly approves = computed(() => this.store.rights().approves);
  /** The first read runs: the lists have no empty state yet. */
  readonly waiting = computed(() => !this.store.allData());

  readonly requests = computed<readonly RequestCard[]>(() => {
    const locale = this.i18n.formatLocale();
    return (this.store.allData()?.approvals.requests ?? []).map((a) => ({
      item: a,
      name: a.name || this.t('staff.employee.erased'),
      line: `${kindName(a, this.t)} · ${absenceSpan(a, locale)}`,
      workDays: daysText(a.workDays, locale),
      vacationAfter: a.vacationAfter === null ? null : daysText(a.vacationAfter, locale),
      creditAfter: a.creditAfter === null ? null : signedHours(a.creditAfter),
      sender: a.sender ?? '',
      marks: marksOf(waitCases(a), this.store.hints(), this.t),
    }));
  });

  readonly months = computed<readonly MonthCard[]>(() => {
    const locale = this.i18n.formatLocale();
    return (this.store.allData()?.approvals.months ?? []).map((m) => ({
      item: m,
      key: `${m.employmentId}:${monthKey(m)}`,
      name: m.name || this.t('staff.employee.erased'),
      line: monthTitle(m, locale),
      ist: hoursText(m.ist),
      soll: hoursText(m.soll),
      difference: signedHours(m.difference),
    }));
  });

  approve(a: StaffAbsence): void {
    this.dialogs.approve(a);
  }

  reject(a: StaffAbsence): void {
    this.dialogs.reject(a);
  }

  signOff(m: StaffMonthRow): void {
    this.dialogs.signOff(m);
  }

  giveBack(m: StaffMonthRow): void {
    this.dialogs.returnMonth(m);
  }
}
