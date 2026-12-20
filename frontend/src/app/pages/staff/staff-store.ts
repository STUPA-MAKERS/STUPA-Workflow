import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import {
  StaffApiService,
  type StaffAbsence,
  type StaffApprovals,
  type StaffEmployment,
  type StaffEmploymentDetail,
  type StaffKind,
  type StaffMonth,
  type StaffMonthRow,
} from '@core/api/staff.service';
import { StaffAccessService } from '@core/staff/staff-access.service';
import { isoDay } from '@shared/date-format';
import { CALENDAR_NOW, type DayRange } from '@stupa-makers/ui-kit/views/calendar';
import { type Observable, catchError, forkJoin, map, of } from 'rxjs';
import type { DialogScope } from './staff-dialogs.service';
import {
  ALL,
  type EmployeeData,
  type StaffAddress,
  type StaffView,
  type YearMonth,
  addressParams,
  monthKey,
  monthOfDay,
  monthsBetween,
  monthsOfYear,
  readAddress,
  threeMonths,
  valueSetAt,
} from './staff.util';

/** What the reader is for the shown data (spec 003602, 003603, 003643). */
export interface StaffRights {
  /** The shown data is the own. */
  readonly own: boolean;
  readonly manages: boolean;
  readonly approves: boolean;
}

/** The data of one employee: the months of the shown span, the absences and the corrections. */
export interface PersonData {
  readonly id: string;
  readonly months: readonly StaffMonth[];
  readonly absences: readonly StaffAbsence[];
  readonly detail: StaffEmploymentDetail | null;
}

/** The data of the view of all employees: each employee and the queue. */
export interface AllData {
  readonly employees: readonly EmployeeData[];
  readonly approvals: StaffApprovals;
}

const NO_APPROVALS: StaffApprovals = { requests: [], months: [] };

/** A read that answers `fallback` for a refusal: the server decides what a person reads. */
const soft = <T>(read: Observable<T>, fallback: T): Observable<T> =>
  read.pipe(catchError(() => of(fallback)));

/** Each read of a list of reads, or an empty list for none (`forkJoin` of nothing never answers). */
const each = <T>(reads: readonly Observable<T>[]): Observable<readonly T[]> =>
  reads.length ? forkJoin([...reads]) : of([]);

const yearsOf = (months: readonly YearMonth[]): readonly number[] => [
  ...new Set(months.map((m) => m.year)),
];

/**
 * The state of the page Personal (spec 003632): the address with the level, the day and the
 * person (spec 003647), what the reader is, and the data of the shown span. The address is the
 * one source of the level, the day and the person; a change navigates. Each change of the span
 * or of the person reads again and drops the answer of an older read.
 */
@Injectable()
export class StaffStore {
  private readonly api = inject(StaffApiService);
  private readonly access = inject(StaffAccessService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  readonly now = inject(CALENDAR_NOW);

  private readonly query = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });

  readonly me = this.access.me;
  /** The server said what the person is. */
  readonly loaded = this.access.loaded;
  readonly today = computed(() => isoDay(this.now()));

  private readonly address = computed<StaffAddress>(() => readAddress(this.query(), this.today()));
  readonly day = computed(() => this.address().day);

  /** The person chooses between employees (spec 003643). */
  readonly chooses = computed(() => {
    const me = this.me();
    return !!me && (me.approves || me.manages);
  });

  /**
   * The shown person: `all`, or the id of an employment. A person who cannot choose always
   * gets the own data, and a person without an employment all employees.
   */
  readonly person = computed<string>(() => {
    const me = this.me();
    const own = me?.employment?.id ?? '';
    const asked = this.address().person;
    if (!this.chooses()) return own;
    if (asked) return asked;
    return own || ALL;
  });
  readonly all = computed(() => this.person() === ALL);

  readonly rights = computed<StaffRights>(() => {
    const me = this.me();
    return {
      own: !!me?.employment && me.employment.id === this.person(),
      manages: !!me?.manages,
      approves: !!me?.approves,
    };
  });
  /** The reader sees the time entries and the day summaries of the shown person (spec 003602). */
  readonly seesEntries = computed(() => this.rights().own || this.rights().manages);

  /** The reader writes time entries and absences of the shown person (spec 003605, 003643). */
  readonly writes = computed(() => !this.all() && this.seesEntries());

  /** The level; an approver without the staff data has no level `Woche` of a person (spec 003643). */
  readonly view = computed<StaffView>(() => {
    const view = this.address().view;
    return view === 'week' && !this.all() && !this.seesEntries() ? 'month' : view;
  });

  readonly kinds = signal<readonly StaffKind[]>([]);
  readonly hints = signal<Readonly<Record<string, string>>>({});
  readonly employments = signal<readonly StaffEmployment[]>([]);

  /** The days that the screen shows. */
  readonly range = signal<DayRange | null>(null);
  /** Goes up after each write: the data is read again. */
  private readonly version = signal(0);

  readonly personData = signal<PersonData | null>(null);
  readonly allData = signal<AllData | null>(null);
  readonly loading = signal(false);
  readonly failed = signal(false);

  /** The months of the table of all employees: three for a week or a month, twelve for a year. */
  readonly tableMonths = computed<readonly YearMonth[]>(() =>
    this.view() === 'year'
      ? monthsOfYear(monthOfDay(this.day()).year)
      : threeMonths(this.day()),
  );

  /** The month of the chosen day of the shown person. */
  readonly month = computed<StaffMonth | null>(() => {
    const key = this.day().slice(0, 7);
    return this.personData()?.months.find((m) => monthKey(m) === key) ?? null;
  });

  /** The shown employment: the own, or the one of the list. */
  readonly employment = computed<StaffEmployment | null>(() => {
    const id = this.person();
    const own = this.me()?.employment;
    if (own && own.id === id) return own;
    return this.employments().find((e) => e.id === id) ?? null;
  });

  /** Whose data a dialog writes. */
  readonly scope = computed<DialogScope>(() => ({
    employmentId: this.person(),
    own: this.rights().own,
    manages: this.rights().manages,
    kinds: this.kinds(),
    hints: this.hints(),
  }));

  /** The month of a day is not open: a change there needs a reason (spec 003621). */
  locked(day: string): boolean {
    const month = this.personData()?.months.find((m) => monthKey(m) === day.slice(0, 7));
    return !!month && month.state !== 'open';
  }

  constructor() {
    effect(() => {
      const me = this.me();
      untracked(() => {
        if (!me) return;
        this.api.kinds().subscribe({ next: (k) => this.kinds.set(k), error: () => undefined });
        this.api
          .hints()
          .subscribe({ next: (h) => this.hints.set(h.hints), error: () => undefined });
      });
    });
    effect(() => {
      const chooses = this.chooses();
      this.version();
      untracked(() => {
        if (!chooses) return;
        this.api
          .employments()
          .subscribe({ next: (list) => this.employments.set(list), error: () => undefined });
      });
    });
    effect((onCleanup) => {
      const person = this.person();
      const range = this.range();
      const view = this.view();
      const table = this.tableMonths();
      const list = this.employments();
      this.version();
      if (!person || !range) return;
      untracked(() => {
        this.loading.set(true);
        const read =
          person === ALL
            ? this.readAll(list, this.daysMonths(view, range, table), table)
            : this.readPerson(person, monthsBetween(range.from, range.to));
        const running = read.subscribe({
          next: () => {
            this.failed.set(false);
            this.loading.set(false);
          },
          error: () => {
            this.failed.set(true);
            this.loading.set(false);
          },
        });
        onCleanup(() => running.unsubscribe());
      });
    });
  }

  /**
   * The months whose days the view of all employees reads: those of the shown days, and on
   * the level `Jahr` only the month of today, for its difference up to yesterday.
   */
  private daysMonths(
    view: StaffView,
    range: DayRange,
    table: readonly YearMonth[],
  ): readonly YearMonth[] {
    if (view !== 'year') return monthsBetween(range.from, range.to);
    const running = untracked(this.today).slice(0, 7);
    return table.filter((m) => monthKey(m) === running);
  }

  private readPerson(id: string, months: readonly YearMonth[]): Observable<unknown> {
    const rights = untracked(this.rights);
    return forkJoin({
      months: each(months.map((m) => this.api.month(id, m.year, m.month))),
      absences: each(yearsOf(months).map((year) => this.api.absences(id, year))),
      detail:
        rights.own || rights.manages
          ? soft<StaffEmploymentDetail | null>(this.api.employment(id), null)
          : of(null),
    }).pipe(
      map(({ months: read, absences, detail }) => {
        this.allData.set(null);
        this.personData.set({ id, months: read, absences: unique(absences.flat()), detail });
      }),
    );
  }

  private readAll(
    list: readonly StaffEmployment[],
    months: readonly YearMonth[],
    table: readonly YearMonth[],
  ): Observable<unknown> {
    const rights = untracked(this.rights);
    const day = untracked(this.day);
    const years = yearsOf([...months, ...table]);
    return forkJoin({
      employees: each(
        list.map((employment) =>
          forkJoin({
            months: each(
              months.map((m) => soft(this.api.month(employment.id, m.year, m.month), null)),
            ),
            absences: each(
              years.map((year) => soft(this.api.absences(employment.id, year), [])),
            ),
            table: each(
              yearsOf(table).map((year) =>
                soft<readonly StaffMonthRow[]>(this.api.months(employment.id, year), []),
              ),
            ),
            detail: rights.manages
              ? soft<StaffEmploymentDetail | null>(this.api.employment(employment.id), null)
              : of(null),
          }).pipe(
            map(({ months: read, absences, table: rows, detail }): EmployeeData => {
              const values = detail ? valueSetAt(detail.valueSets, day) : undefined;
              return {
                employment,
                months: read.filter((m): m is StaffMonth => m !== null),
                absences: unique(absences.flat()),
                table: rows.flat(),
                weekSoll: values ? values.sollMinutes.reduce((sum, m) => sum + m, 0) : null,
              };
            }),
          ),
        ),
      ),
      approvals: soft(this.api.approvals(), NO_APPROVALS),
    }).pipe(
      map((data) => {
        this.personData.set(null);
        this.allData.set(data);
      }),
    );
  }

  /** Read the data again, after a write. */
  reload(): void {
    this.version.update((v) => v + 1);
    this.access.reload();
  }

  /** Change the address: the level, the day or the person (spec 003647). */
  go(change: Partial<StaffAddress>): void {
    const next = { ...this.address(), view: this.view(), ...change };
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: addressParams(next),
      replaceUrl: true,
    });
  }

  /** The query parameters of the shown view, for the way back of the sub page. */
  params(): Readonly<Record<string, string>> {
    return addressParams({ ...this.address(), view: this.view() });
  }
}

/** A list of absences without the double of an absence that two years hold. */
function unique(absences: readonly StaffAbsence[]): readonly StaffAbsence[] {
  return [...new Map(absences.map((a) => [a.id, a])).values()];
}
