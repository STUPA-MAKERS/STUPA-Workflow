import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { USE_MOCK_API } from '@core/api/api.config';
import { mockApiInterceptor } from '@core/api/mock-api.interceptor';
import { resetMockStaff } from '@core/api/mock-staff';
import { StaffApiService } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { render, screen, waitFor } from '@testing-library/angular';
import { throwError } from 'rxjs';
import { toastMock } from '../../../../testing/toast';
import { StaffSettingsComponent, draftOf, settingsBody } from './staff-settings.component';

const SETTINGS = {
  region: 'DE-BW',
  firstWork: 360,
  firstBreak: 30,
  secondWork: 540,
  secondBreak: 45,
  dayWork: 600,
  retentionYears: 2,
  hints: { missing_break: 'Bitte trage die Pause nach.' },
} as never;

/** The page "Regeln und Hinweistexte" of the administration (spec 003636). */
describe('StaffSettingsComponent', () => {
  async function setup(allowed = true) {
    resetMockStaff();
    localStorage.setItem('ap.locale', 'de');
    const toast = toastMock();
    const view = await render(StaffSettingsComponent, {
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([mockApiInterceptor])),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: true },
        { provide: AuthService, useValue: { can: () => allowed } },
        { provide: ToastService, useValue: toast },
      ],
    });
    const page = view.fixture.componentInstance as unknown as Record<
      string,
      (...args: unknown[]) => unknown
    > & {
      form: { draft(): Record<string, unknown>; dirty(): boolean; save(): void; state(): string };
    };
    const settle = async (): Promise<void> => {
      await new Promise((done) => setTimeout(done, 0));
      view.fixture.detectChanges();
      await view.fixture.whenStable();
    };
    return {
      view,
      page,
      toast,
      settle,
      api: view.fixture.debugElement.injector.get(StaffApiService),
    };
  }

  it('shows the two headings in this order and no list (spec 003636)', async () => {
    const { page, view } = await setup();
    await waitFor(() => expect(screen.getByText('Regeln und Grenzen')).toBeTruthy());
    const headings = [...view.container.querySelectorAll('h2')].map((h) => h.textContent?.trim());
    expect(headings).toEqual(['Regeln und Grenzen', 'Hinweistexte']);
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain(
      'Regeln und Hinweistexte',
    );
    expect(view.container.querySelector('app-record-section, [role="list"], ul')).toBeNull();
    expect(page.form.draft()['firstWork']).toBe('6:00');
  });

  it('saves a changed limit with the bar and keeps the stored region', async () => {
    const { page, settle, api } = await setup();
    const put = jest.spyOn(api, 'putSettings');
    await waitFor(() => expect(page.form.state()).toBe('ok'));
    page['patch']({ ...page.form.draft(), retentionYears: 5 });
    expect(page.form.dirty()).toBe(true);
    page.form.save();
    await settle();
    await waitFor(() => expect(page.form.dirty()).toBe(false));
    expect(page.form.draft()['retentionYears']).toBe(5);
    expect(put.mock.calls[0][0]).toHaveProperty('region');
  });

  it('shows no value to a person without the permission', async () => {
    const { page } = await setup(false);
    await waitFor(() => expect(page.form.state()).toBe('forbidden'));
    expect(screen.queryByText('Regeln und Grenzen')).toBeNull();
  });

  it('offers to read again after a failed read', async () => {
    resetMockStaff();
    localStorage.setItem('ap.locale', 'de');
    const api = {
      settings: jest.fn(() => throwError(() => new HttpErrorResponse({ status: 500 }))),
    };
    const view = await render(StaffSettingsComponent, {
      providers: [
        provideRouter([]),
        { provide: StaffApiService, useValue: api },
        { provide: AuthService, useValue: { can: () => true } },
        { provide: ToastService, useValue: toastMock() },
      ],
    });
    const page = view.fixture.componentInstance as unknown as {
      screenState(): { state: string; retry?: () => void };
    };
    await waitFor(() => expect(page.screenState().state).toBe('error'));
    page.screenState().retry?.();
    expect(api.settings).toHaveBeenCalledTimes(2);
  });

  it('builds the draft and the body of the save', () => {
    const draft = draftOf(SETTINGS);
    expect(draft).toMatchObject({
      firstWork: '6:00',
      dayWork: '10:00',
      hint_missing_break: 'Bitte trage die Pause nach.',
    });
    expect(draft).not.toHaveProperty('region');
    expect(settingsBody(draft, 'DE-BW')).toEqual(SETTINGS);
    expect(settingsBody(draft, null)?.region).toBeNull();
    expect(settingsBody({ ...draft, firstWork: 'x' }, null)).toBeNull();
    expect(settingsBody({ ...draft, firstWork: '25:00' }, null)).toBeNull();
    expect(settingsBody({ ...draft, firstBreak: '' }, null)).toBeNull();
    expect(settingsBody({ ...draft, firstBreak: 1.5 }, null)).toBeNull();
    expect(settingsBody({ ...draft, retentionYears: 0 }, null)).toBeNull();
    expect(settingsBody({}, null)).toBeNull();
  });
});
