import { Injectable, computed, inject } from '@angular/core';
import { StaffApiService } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { clock, weekdayDate } from '@shared/date-format';
import type { ListRow, LoadState } from '@stupa-makers/ui-kit';
import { StaffDialogs } from './staff-dialogs.service';
import { StaffStore } from './staff-store';
import { StaffUiService } from './staff-ui.service';
import {
  absenceIdOf,
  absenceStatus,
  entryIdOf,
  entrySpan,
  hoursText,
  isOver,
  kindName,
  marksOf,
  monthOfDay,
  monthState,
  monthSums,
  monthTitle,
  signedHours,
  statusOf,
} from './staff.util';

/**
 * The panel of the levels `Woche` and `Monat` (spec 003640): the clock for the own data, the
 * chosen day, the sums of its month, and the state of the month with its close (spec 003642).
 */
@Injectable()
export class StaffDayPanel {
  readonly store = inject(StaffStore);
  readonly ui = inject(StaffUiService);
  private readonly dialogs = inject(StaffDialogs);
  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  /** The clock, for the own data only: the time of the begin while an entry runs. */
  readonly clock = computed(() => {
    if (!this.store.rights().own) return null;
    const since = this.store.me()?.clockedInSince ?? null;
    return { since: since ? clock(since, this.i18n.formatLocale()) : '' };
  });

  private readonly info = computed(
    () => this.store.month()?.days.find((d) => d.day === this.store.day()) ?? null,
  );

  readonly heading = computed(() =>
    weekdayDate(this.store.day(), this.i18n.formatLocale()),
  );

  /** The time entries and the absences of the chosen day. */
  readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const day = this.store.day();
    const locale = this.i18n.formatLocale();
    const entries = this.store.seesEntries() ? (this.info()?.entries ?? []) : [];
    const absences = (this.store.personData()?.absences ?? []).filter(
      (a) =>
        (a.state === 'requested' || a.state === 'approved') && a.firstDay <= day && a.lastDay >= day,
    );
    const rows: readonly ListRow[] = [
      ...entries.map(
        (e): ListRow => ({
          id: `entry:${e.id}`,
          title: entrySpan(e, locale),
          meta: [
            e.breakMinutes > 0 ? this.t('staff.entry.break', { minutes: e.breakMinutes }) : '',
            e.remark ?? '',
          ].filter(Boolean),
        }),
      ),
      ...absences.map(
        (a): ListRow => ({
          id: `absence:${a.id}`,
          title: kindName(a, this.t),
          status: absenceStatus(a.state, this.t),
        }),
      ),
    ];
    if (rows.length) return { state: 'ready', data: rows };
    return this.store.loading() && !this.store.month()
      ? { state: 'loading' }
      : { state: 'empty', heading: this.t('staff.day.empty'), icon: 'clock' };
  });

  readonly soll = computed(() => {
    const info = this.info();
    return info && this.store.seesEntries() ? hoursText(info.soll) : null;
  });

  readonly marks = computed(() =>
    this.store.seesEntries()
      ? marksOf(this.info()?.marks ?? [], this.store.hints(), this.t)
      : [],
  );

  /** The block Month: the sums of the month of the chosen day. */
  readonly sums = computed(() => {
    const month = this.store.month();
    if (!month) return null;
    const sums = monthSums(month, this.store.today());
    return {
      title: monthTitle(month, this.i18n.formatLocale()),
      ist: hoursText(sums.ist),
      soll: hoursText(sums.soll),
      running: sums.running,
      difference: signedHours(sums.difference),
      credit: signedHours(month.balances.creditMinutes),
    };
  });

  /** The block State: the state, the reason of a return, the mark, the close and the record. */
  readonly state = computed(() => {
    const month = this.store.month();
    if (!month) return null;
    const rights = this.store.rights();
    return {
      status: statusOf(monthState(month.state, this.t)),
      reason: month.state === 'open' ? (month.reason ?? '') : '',
      marks: marksOf(month.noApprover ? ['no_approver'] : [], this.store.hints(), this.t),
      closes:
        month.state === 'open' &&
        isOver(month, this.store.today()) &&
        (rights.own || rights.manages),
      document: month.state === 'signed_off' ? month.documentId : null,
    };
  });

  toggleClock(): void {
    const running = !!this.store.me()?.clockedInSince;
    this.ui.run(running ? this.api.clockOut() : this.api.clockIn());
  }

  /** A press on a row: the dialog of the entry or of the absence (spec 003645). */
  open(id: string): void {
    const absenceId = absenceIdOf(id);
    const absence = this.store.personData()?.absences.find((a) => a.id === absenceId);
    if (absence) {
      this.dialogs.absence(this.store.scope(), absence);
      return;
    }
    const entry = this.info()?.entries.find((e) => e.id === entryIdOf(id));
    if (entry && this.store.writes()) {
      this.dialogs.entry(this.store.scope(), entry, entry.day, this.store.locked(entry.day));
    }
  }

  close(): void {
    this.dialogs.close(this.store.person(), monthOfDay(this.store.day()));
  }
}
