import { Injectable, computed, inject } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import { dayMonthYear } from '@shared/date-format';
import type { ListRow, LoadState } from '@stupa-makers/ui-kit';
import { StaffDialogs } from './staff-dialogs.service';
import { StaffStore } from './staff-store';
import {
  absenceSpan,
  absenceStatus,
  daysText,
  kindName,
  marksOf,
  monthOfDay,
  requestedDays,
  signedHours,
  waitCases,
} from './staff.util';

/**
 * The panel of the level `Jahr` (spec 003641): the vacation of the shown year in its parts and
 * the time credit, the absences of the year, the latest first, and the corrections of the year.
 */
@Injectable()
export class StaffYearPanel {
  readonly store = inject(StaffStore);
  private readonly dialogs = inject(StaffDialogs);
  private readonly i18n = inject(I18nService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  readonly year = computed(() => monthOfDay(this.store.day()).year);

  private readonly absences = computed(() => {
    const year = String(this.year());
    return (this.store.personData()?.absences ?? [])
      .filter((a) => a.firstDay.slice(0, 4) <= year && a.lastDay.slice(0, 4) >= year)
      .sort((a, b) => b.firstDay.localeCompare(a.firstDay));
  });

  /**
   * The balances of the shown year: of the month of today in the year of today, else of the
   * last month of the year that the reader has.
   */
  readonly balance = computed(() => {
    const months = (this.store.personData()?.months ?? []).filter((m) => m.year === this.year());
    const today = this.store.today();
    const month =
      months.find((m) => m.month === Number(today.slice(5, 7)) && m.year === Number(today.slice(0, 4))) ??
      months[months.length - 1];
    if (!month) return null;
    const locale = this.i18n.formatLocale();
    const v = month.balances.vacation;
    return {
      remaining: daysText(v.remaining, locale),
      carryOver: daysText(v.carryOver, locale),
      entitlement: daysText(v.entitlement, locale),
      used: daysText(v.used, locale),
      requested: daysText(requestedDays(this.absences(), this.store.kinds()), locale),
      credit: signedHours(month.balances.creditMinutes),
      marks: marksOf(v.proposal ? ['proposal'] : [], this.store.hints(), this.t),
    };
  });

  readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const locale = this.i18n.formatLocale();
    const rows = this.absences().map(
      (a): ListRow => ({
        id: a.id,
        title: kindName(a, this.t),
        meta: [
          absenceSpan(a, locale),
          this.t('staff.absence.workDays', { days: daysText(a.workDays, locale) }),
          a.state === 'rejected' ? (a.reason ?? '') : '',
          ...marksOf(waitCases(a), this.store.hints(), this.t).map((m) => m.text || m.label),
        ].filter(Boolean),
        status: absenceStatus(a.state, this.t),
      }),
    );
    if (rows.length) return { state: 'ready', data: rows };
    return this.store.loading() && !this.store.personData()
      ? { state: 'loading' }
      : { state: 'empty', heading: this.t('staff.absences.empty'), icon: 'cal' };
  });

  /** The corrections of the year (spec 003616), for a reader who gets them. */
  readonly corrections = computed<LoadState<readonly ListRow[]> | null>(() => {
    const detail = this.store.personData()?.detail;
    if (!detail) return null;
    const locale = this.i18n.formatLocale();
    const rows = detail.corrections
      .filter((c) => Number(c.onDate.slice(0, 4)) === this.year())
      .sort((a, b) => b.onDate.localeCompare(a.onDate))
      .map(
        (c): ListRow => ({
          id: c.id,
          title: dayMonthYear(c.onDate, locale),
          meta: [
            this.t('staff.values.meta', {
              credit: signedHours(c.creditMinutes),
              days: daysText(c.vacationDays, locale),
            }),
            c.reason,
          ],
        }),
      );
    return rows.length
      ? { state: 'ready', data: rows }
      : { state: 'empty', heading: this.t('staff.correction.empty'), icon: 'list' };
  });

  /** A press on an absence opens its dialog (spec 003645). */
  open(id: string): void {
    const absence = this.absences().find((a) => a.id === id);
    if (absence) this.dialogs.absence(this.store.scope(), absence);
  }
}
