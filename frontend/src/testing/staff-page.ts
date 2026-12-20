import { computed, signal } from '@angular/core';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { StaffApiService, type StaffMe } from '@core/api/staff.service';
import { StaffAccessService } from '@core/staff/staff-access.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { CALENDAR_NOW } from '@stupa-makers/ui-kit/views/calendar';
import { BehaviorSubject, of } from 'rxjs';
import { matchMediaQueries } from './meeting-fixtures';
import { BALANCES, DETAIL, KINDS, month, staffApiMock } from './staff-fixtures';
import { toastMock } from './toast';

/** What a spec of a page of the feature Personal sets up. */
export interface StaffPageSetup {
  readonly me: StaffMe | null;
  readonly query?: Readonly<Record<string, string>>;
  readonly params?: Readonly<Record<string, string>>;
  readonly now?: Date;
  readonly media?: readonly string[];
}

/** A month of the API mock for the year and the month that the page asks for. */
export const monthOf = (id: string, year: number, m: number) =>
  month({ employmentId: id, year, month: m, days: [], soll: 0, ist: 0, balances: BALANCES });

/**
 * The providers of a page of the feature Personal: the API mock with an answer for each read,
 * who the person is, a fixed day of today, and a route whose query follows each navigation.
 */
export function staffPage(setup: StaffPageSetup) {
  const api = staffApiMock();
  api['hints'].mockReturnValue(of({ hints: {} }));
  api['kinds'].mockReturnValue(of(KINDS));
  api['month'].mockImplementation((id: string, year: number, m: number) => of(monthOf(id, year, m)));
  api['absences'].mockReturnValue(of([]));
  api['months'].mockReturnValue(of([]));
  api['approvals'].mockReturnValue(of({ requests: [], months: [] }));
  api['employments'].mockReturnValue(of([]));
  api['employment'].mockReturnValue(of(DETAIL));
  const me = signal(setup.me);
  const access = {
    me,
    loaded: signal(true),
    hasPage: computed(() => {
      const m = me();
      return !!m && (m.employment !== null || m.approves || m.manages);
    }),
    reload: jest.fn(),
  };
  const query = new BehaviorSubject(convertToParamMap(setup.query ?? {}));
  const route = {
    snapshot: {
      get queryParamMap() {
        return query.value;
      },
      paramMap: convertToParamMap(setup.params ?? {}),
    },
    queryParamMap: query,
    paramMap: of(convertToParamMap(setup.params ?? {})),
  };
  const restore = setup.media ? matchMediaQueries(...setup.media) : () => undefined;
  const toast = toastMock();
  localStorage.setItem('ap.locale', 'de');
  return {
    api,
    access,
    me,
    query,
    toast,
    restore,
    providers: [
      provideRouter([]),
      { provide: StaffApiService, useValue: api },
      { provide: StaffAccessService, useValue: access },
      { provide: ToastService, useValue: toast },
      { provide: ActivatedRoute, useValue: route },
      { provide: CALENDAR_NOW, useValue: () => setup.now ?? new Date(2026, 11, 18, 10, 20) },
    ],
    /** Let each navigation of the page change the query of the route. */
    follow(router: Router): jest.SpyInstance {
      return jest.spyOn(router, 'navigate').mockImplementation((_commands, extras) => {
        if (extras?.queryParams && extras.relativeTo) {
          query.next(convertToParamMap(extras.queryParams as Record<string, string>));
        }
        return Promise.resolve(true);
      });
    },
  };
}
