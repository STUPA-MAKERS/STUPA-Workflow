import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { USE_MOCK_API } from '@core/api/api.config';
import { mockApiInterceptor } from '@core/api/mock-api.interceptor';
import { resetMockStaff } from '@core/api/mock-staff';
import { StaffApiService } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { CALENDAR_NOW } from '@stupa-makers/ui-kit/views/calendar';
import { render, screen, waitFor } from '@testing-library/angular';
import { throwError } from 'rxjs';
import { toastMock } from '../../../../testing/toast';
import { StaffUiService } from '../../staff/staff-ui.service';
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

/** The page Personal of the administration (spec 003636). */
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
        { provide: CALENDAR_NOW, useValue: () => new Date(2026, 11, 18, 10, 20) },
      ],
    });
    const page = view.fixture.componentInstance as unknown as Record<string, (...args: unknown[]) => unknown> & {
      ui: StaffUiService;
      form: { draft(): Record<string, unknown>; dirty(): boolean; save(): void; state(): string };
      year(): number;
    };
    const ui = page.ui;
    const settle = async (): Promise<void> => {
      await new Promise((done) => setTimeout(done, 0));
      view.fixture.detectChanges();
      await view.fixture.whenStable();
    };
    const save = async (value: Record<string, unknown>): Promise<void> => {
      ui.dialog()?.save?.(value);
      await waitFor(() => expect(ui.busy()).toBe(false));
      await settle();
    };
    return { view, page, ui, toast, settle, save, api: view.fixture.debugElement.injector.get(StaffApiService) };
  }

  it('shows the four sections with the stored values', async () => {
    const { page } = await setup();
    await waitFor(() => expect(screen.getByText('Regeln und Grenzen')).toBeTruthy());
    await waitFor(() => expect(screen.getByText('Urlaub')).toBeTruthy());
    expect(screen.getByText('Hinweistexte')).toBeTruthy();
    expect(screen.getByText('Freie Tage')).toBeTruthy();
    expect(page.form.draft()['firstWork']).toBe('6:00');
    await waitFor(() => expect(screen.getByText('1. Weihnachtstag')).toBeTruthy());
  });

  it('saves a changed limit with the bar', async () => {
    const { page, settle } = await setup();
    await waitFor(() => expect(page.form.state()).toBe('ok'));
    page['patch']({ ...page.form.draft(), retentionYears: 5 });
    expect(page.form.dirty()).toBe(true);
    page.form.save();
    await settle();
    await waitFor(() => expect(page.form.dirty()).toBe(false));
    expect(page.form.draft()['retentionYears']).toBe(5);
  });

  it('adds, changes and deletes an absence kind in a dialog', async () => {
    const { page, ui, save } = await setup();
    await waitFor(() => expect(screen.getByText('Urlaub')).toBeTruthy());
    page['editKind'](null);
    expect(ui.dialog()?.value).toMatchObject({ effect: 'none', active: true });
    await save({ name: ' Fortbildung ', effect: 'ist_equals_soll', needsDecision: true, active: false });
    await waitFor(() => expect(screen.getByText('Fortbildung')).toBeTruthy());
    expect(screen.getAllByText('Nicht aktiv')).toHaveLength(2);
    expect(ui.version()).toBeGreaterThan(0);
    const made = (await import('@core/api/mock-staff')).mockStaff('GET', '/api/admin/staff/kinds', { get: () => null }, null);
    const id = (made?.body as { id: string; name: string }[]).find((k) => k.name === 'Fortbildung')?.id as string;
    page['kindRowAct'](id, 'edit');
    expect(ui.dialog()?.value).toMatchObject({ name: 'Fortbildung', needsDecision: true });
    await save({ name: 'Schulung', effect: 'none', needsDecision: false, active: true });
    await waitFor(() => expect(screen.getByText('Schulung')).toBeTruthy());
    page['kindRowAct'](id, 'remove');
    expect(ui.dialog()?.danger).toBe(true);
    await save({});
    await waitFor(() => expect(screen.queryByText('Schulung')).toBeNull());
    page['kindRowAct']('unknown', 'edit');
    expect(ui.dialog()).toBeNull();
  });

  it('adds, changes and deletes a free day and picks the year of the list', async () => {
    const { page, ui, save, toast } = await setup();
    await waitFor(() => expect(screen.getByText('1. Weihnachtstag')).toBeTruthy());
    page['dayAct']();
    expect(ui.dialog()?.value).toEqual({ date: '', name: '', half: false });
    await save({ date: '2026-12-24', name: ' Heiligabend ', half: true });
    await waitFor(() => expect(screen.getByText(/Heiligabend/)).toBeTruthy());
    const days = (await import('@core/api/mock-staff')).mockStaff(
      'GET',
      '/api/admin/staff/free-days',
      { get: () => '2026' },
      null,
    )?.body as { id: string; name: string }[];
    const id = days.find((d) => d.name === 'Heiligabend')?.id as string;
    page['dayRowAct'](id, 'edit');
    expect(ui.dialog()?.value).toMatchObject({ date: '2026-12-24', half: true });
    await save({ date: '2026-12-25', name: null, half: false });
    expect(Object.keys(ui.errors()).length + toast.show.mock.calls.length).toBeGreaterThan(0);
    ui.close();
    page['dayRowAct'](id, 'remove');
    await save({});
    await waitFor(() => expect(screen.queryByText(/Heiligabend/)).toBeNull());
    page['dayRowAct']('unknown', 'remove');
    expect(ui.dialog()).toBeNull();
    page['pick']({ year: '2027' });
    expect(page.year()).toBe(2027);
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
      adminKinds: jest.fn(() => throwError(() => new HttpErrorResponse({ status: 500 }))),
      freeDays: jest.fn(() => throwError(() => new HttpErrorResponse({ status: 500 }))),
    };
    const view = await render(StaffSettingsComponent, {
      providers: [
        provideRouter([]),
        { provide: StaffApiService, useValue: api },
        { provide: AuthService, useValue: { can: () => true } },
        { provide: ToastService, useValue: toastMock() },
        { provide: CALENDAR_NOW, useValue: () => new Date(2026, 11, 18, 10, 20) },
      ],
    });
    const page = view.fixture.componentInstance as unknown as { screenState(): { state: string; retry?: () => void } };
    await waitFor(() => expect(page.screenState().state).toBe('error'));
    page.screenState().retry?.();
    expect(api.settings).toHaveBeenCalledTimes(2);
  });

  it('builds the draft and the body of the save', () => {
    const draft = draftOf(SETTINGS);
    expect(draft).toMatchObject({ region: 'DE-BW', firstWork: '6:00', dayWork: '10:00', hint_missing_break: 'Bitte trage die Pause nach.' });
    expect(settingsBody(draft)).toEqual(SETTINGS);
    expect(draftOf({ ...(SETTINGS as object), region: null } as never)['region']).toBe('');
    expect(settingsBody({ ...draft, region: '' })?.region).toBeNull();
    expect(settingsBody({ ...draft, firstWork: 'x' })).toBeNull();
    expect(settingsBody({ ...draft, firstWork: '25:00' })).toBeNull();
    expect(settingsBody({ ...draft, firstBreak: '' })).toBeNull();
    expect(settingsBody({ ...draft, firstBreak: 1.5 })).toBeNull();
    expect(settingsBody({ ...draft, retentionYears: 0 })).toBeNull();
    expect(settingsBody({})).toBeNull();
  });
});
