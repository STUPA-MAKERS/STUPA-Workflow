import { computed, signal } from '@angular/core';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { StaffApiService, type StaffMe } from '@core/api/staff.service';
import { StaffAccessService } from '@core/staff/staff-access.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { of } from 'rxjs';
import { ME, month, staffApiMock, tDe } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { staffNow } from './staff-month.component';
import { StaffPageComponent } from './staff-page.component';

interface Inner {
  act(key: string): void;
  openMonth(at: { year: number; month: number }): void;
  month(): { year: number; month: number } | null;
  ui: { confirm(heading: string, subtitle: string, label: string, save: () => void): void; dialog(): unknown };
}

async function setup(me: StaffMe | null, query: Record<string, string> = {}) {
  const api = staffApiMock();
  api['hints'].mockReturnValue(of({ hints: {} }));
  api['kinds'].mockReturnValue(of([]));
  api['month'].mockReturnValue(of(month()));
  api['absences'].mockReturnValue(of([]));
  api['months'].mockReturnValue(of([]));
  api['approvals'].mockReturnValue(of({ requests: [], months: [] }));
  api['employments'].mockReturnValue(of([]));
  const state = signal(me);
  const access = {
    me: state,
    hasPage: computed(() => {
      const m = state();
      return !!m && (m.employment !== null || m.approves || m.manages);
    }),
    reload: jest.fn(),
  };
  localStorage.setItem('ap.locale', 'de');
  const view = await render(StaffPageComponent, {
    providers: [
      provideRouter([]),
      { provide: StaffApiService, useValue: api },
      { provide: StaffAccessService, useValue: access },
      { provide: ToastService, useValue: toastMock() },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { queryParamMap: convertToParamMap(query) }, queryParamMap: of(convertToParamMap(query)) },
      },
    ],
  });
  view.fixture.detectChanges();
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, api, access, state, inner: view.fixture.componentInstance as unknown as Inner };
}

const tabs = (): (string | undefined)[] => screen.queryAllByRole('tab').map((t) => t.textContent?.trim());

describe('StaffPageComponent (spec 003632, 003606)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('gives an employee the views Times, Absences and Months and the clock', async () => {
    const { api, access, state, fixture } = await setup(ME);
    expect(tabs()).toEqual(['Zeiten', 'Abwesenheiten', 'Monate']);
    await userEvent.click(screen.getByRole('button', { name: 'Kommen' }));
    expect(api['clockIn']).toHaveBeenCalled();
    expect(access.reload).toHaveBeenCalled();
    state.set({ ...ME, clockedInSince: '2026-03-14T08:00:00' });
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Gehen' }));
    expect(api['clockOut']).toHaveBeenCalled();
  });

  it('gives a holder of only the approve permission only the view to approve', async () => {
    await setup({ ...ME, employment: null, approves: true });
    expect(tabs()).toEqual(['Genehmigen']);
    expect(screen.queryByRole('button', { name: 'Kommen' })).toBeNull();
  });

  it('gives a holder of the manage permission the employees, and no clock after the end', async () => {
    await setup({ ...ME, employment: { ...ME.employment!, active: false }, manages: true });
    expect(tabs()).toEqual(['Zeiten', 'Abwesenheiten', 'Monate', 'Beschäftigte']);
    expect(screen.queryByRole('button', { name: 'Kommen' })).toBeNull();
  });

  it('shows no view to a person outside the feature', async () => {
    await setup(null);
    expect(screen.getByText(tDe('staff.page.none'))).toBeInTheDocument();
    expect(tabs()).toEqual([]);
  });

  it('opens the month of the address and a month of the list in the view Times', async () => {
    const { inner, api, fixture } = await setup(ME, { month: '2026-02' });
    expect(inner.month()).toEqual({ year: 2026, month: 2 });
    expect(api['month']).toHaveBeenCalledWith('e-1', 2026, 2);
    const navigate = jest.spyOn(fixture.debugElement.injector.get(Router), 'navigate').mockResolvedValue(true);
    inner.openMonth({ year: 2026, month: 1 });
    expect(inner.month()).toEqual({ year: 2026, month: 1 });
    expect(navigate).toHaveBeenCalledWith([], expect.objectContaining({ queryParams: { tab: 'times' } }));
  });

  it('shows the one dialog of the views and closes it', async () => {
    const { inner, fixture } = await setup(ME);
    inner.ui.confirm('Monat abschließen', 'März 2026', 'Abschließen', jest.fn());
    fixture.detectChanges();
    expect(screen.getByRole('dialog', { name: /Monat abschließen/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(inner.ui.dialog()).toBeNull();
  });
});
