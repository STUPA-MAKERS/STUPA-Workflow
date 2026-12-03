import { toastWith } from '../../../../testing/load-error';
import { of } from 'rxjs';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AdminApiService } from '../admin-api.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { AuthService } from '@core/auth/auth.service';
import { AdminDeadlinesComponent } from './deadlines.component';

function makeApi() {
  return {
    getMeetingSettings: jest.fn(() => of({ openLeadMinutes: 60 })),
    putMeetingSettings: jest.fn((b: object) => of({ ...b, updatedAt: null })),
    getMeetingPeriods: jest.fn(() =>
      of({
        inviteDaysOrdinary: 7,
        inviteDaysExtraordinary: 3,
        lateExcuseDays: 7,
        absenceLimit: 3,
        circularMinDays: 3,
        termStartMonth: 10,
        planVoteRule: 'members_majority',
        circularVoteRule: 'members_majority',
        guestsWatchWithQuorum: true,
        attendanceKinds: ['ordinary'],
      }),
    ),
    putMeetingPeriods: jest.fn((b: object) => of(b)),
    getGuestSettings: jest.fn(() => of({ confirmTtlHours: 12, linkTtlDays: null })),
    putGuestSettings: jest.fn((b: object) => of(b)),
  };
}

async function setup(api = makeApi()) {
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(AdminDeadlinesComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      { provide: AuthService, useValue: { can: () => true } },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, api, toast };
}

describe('AdminDeadlinesComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows the title and no floating button while nothing changed', async () => {
    await setup();
    expect(screen.getByRole('heading', { name: 'Fristen & Fenster' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000635) */
  it('"Verwerfen" sets the fields back and hides with "Speichern"', async () => {
    const { api, fixture } = await setup();
    const hours = screen.getByLabelText<HTMLInputElement>('Unbestätigte Anträge verwerfen nach');
    const before = hours.value;
    await userEvent.clear(hours);
    await userEvent.type(hours, '48');
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(hours.value).toBe(before);
    expect(api.putGuestSettings).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Verwerfen' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('shows "Speichern" while a settings section has changes and saves only that section', async () => {
    const { api } = await setup();
    const hours = screen.getByLabelText('Unbestätigte Anträge verwerfen nach');
    await userEvent.clear(hours);
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeDisabled();
    await userEvent.type(hours, '48');
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.putGuestSettings).toHaveBeenCalledWith({ confirmTtlHours: 48, linkTtlDays: null });
    expect(api.putMeetingSettings).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });
});
