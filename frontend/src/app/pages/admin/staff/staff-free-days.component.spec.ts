import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { USE_MOCK_API } from '@core/api/api.config';
import { mockApiInterceptor } from '@core/api/mock-api.interceptor';
import { resetMockStaff } from '@core/api/mock-staff';
import { StaffApiService } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { CALENDAR_NOW } from '@stupa-makers/ui-kit/views/calendar';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';
import { throwError } from 'rxjs';
import { toastMock } from '../../../../testing/toast';
import { StaffUiService } from '../../staff/staff-ui.service';
import { StaffFreeDaysComponent } from './staff-free-days.component';

/** The page "Freie Tage" of the administration (spec 003907). */
describe('StaffFreeDaysComponent', () => {
  async function setup(allowed = true) {
    resetMockStaff();
    localStorage.setItem('ap.locale', 'de');
    const toast = toastMock();
    const view = await render(StaffFreeDaysComponent, {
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
    const page = view.fixture.componentInstance as unknown as Record<
      string,
      (...args: unknown[]) => unknown
    > & {
      ui: StaffUiService;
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
    const menu = async (row: string, item: string): Promise<void> => {
      fireEvent.click(screen.getByRole('button', { name: new RegExp(`: ${row}$`) }));
      await settle();
      fireEvent.click(screen.getByRole('menuitem', { name: item }));
      await settle();
    };
    return {
      view,
      page,
      ui,
      toast,
      settle,
      save,
      menu,
      api: view.fixture.debugElement.injector.get(StaffApiService),
    };
  }

  it('shows the region, the year and one row per free day of that year (spec 003907)', async () => {
    const { view, page, settle } = await setup();
    await waitFor(() => expect(screen.getByText('1. Weihnachtstag')).toBeTruthy());
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('Freie Tage');
    expect(view.container.querySelectorAll('ul')).toHaveLength(1);
    await waitFor(() => expect(screen.getByRole('button', { name: /^Region: / })).toBeTruthy());
    expect(view.container.querySelector('app-filter-select')?.textContent).toContain('2026');
    (page as unknown as { year: { set(y: number): void } }).year.set(2027);
    await settle();
    await waitFor(() =>
      expect(view.container.querySelector('app-filter-select')?.textContent).toContain('2027'),
    );
  });

  it('adds, changes and deletes a free day in a dialog', async () => {
    const { ui, save, menu, toast } = await setup();
    await waitFor(() => expect(screen.getByText('1. Weihnachtstag')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Freien Tag anlegen' }));
    expect(ui.dialog()?.value).toEqual({ date: '', name: '', half: false });
    await save({ date: '2026-12-24', name: ' Heiligabend ', half: true });
    await waitFor(() => expect(screen.getByText(/Heiligabend/)).toBeTruthy());
    await menu('24\\.12\\.2026', 'Bearbeiten');
    expect(ui.dialog()?.value).toMatchObject({ date: '2026-12-24', half: true });
    await save({ date: '2026-12-25', name: null, half: false });
    expect(Object.keys(ui.errors()).length + toast.show.mock.calls.length).toBeGreaterThan(0);
    ui.close();
    await menu('24\\.12\\.2026', 'Löschen');
    await save({});
    await waitFor(() => expect(screen.queryByText(/Heiligabend/)).toBeNull());
  });

  it('changes the region in a dialog and keeps the other settings', async () => {
    const { ui, save, api, page } = await setup();
    const put = jest.spyOn(api, 'putSettings');
    await waitFor(() => expect(screen.getByRole('button', { name: /^Region: / })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /^Region: / }));
    expect(ui.dialog()?.value).toHaveProperty('region');
    await save({ region: '' });
    expect(put).toHaveBeenCalledWith(
      expect.objectContaining({ region: null, retentionYears: expect.any(Number) }),
    );
    expect(put.mock.calls[0][0]).not.toHaveProperty('regions');
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Region: Keine Vorbelegung' })).toBeTruthy(),
    );
    page['act']('unknown', 'remove');
    expect(ui.dialog()).toBeNull();
  });

  it('saves a chosen region and treats a missing value as no region', async () => {
    const { save, api } = await setup();
    const put = jest.spyOn(api, 'putSettings');
    await waitFor(() => expect(screen.getByRole('button', { name: /^Region: / })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /^Region: / }));
    await save({ region: 'DE-BY' });
    expect(put).toHaveBeenLastCalledWith(expect.objectContaining({ region: 'DE-BY' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Region: DE-BY' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Region: DE-BY' }));
    await save({});
    expect(put).toHaveBeenLastCalledWith(expect.objectContaining({ region: null }));
  });

  it('shows the page for a missing element to a person without the permission', async () => {
    const { view } = await setup(false);
    expect(view.container.querySelector('app-not-found')).not.toBeNull();
  });

  it('offers to read again after a failed read', async () => {
    localStorage.setItem('ap.locale', 'de');
    const api = {
      freeDays: jest.fn(() => throwError(() => new Error('down'))),
      settings: jest.fn(() => throwError(() => new Error('down'))),
    };
    await render(StaffFreeDaysComponent, {
      providers: [
        provideRouter([]),
        { provide: StaffApiService, useValue: api },
        { provide: AuthService, useValue: { can: () => true } },
        { provide: ToastService, useValue: toastMock() },
        { provide: CALENDAR_NOW, useValue: () => new Date(2026, 11, 18, 10, 20) },
      ],
    });
    await waitFor(() => expect(screen.getByText('Laden fehlgeschlagen')).toBeTruthy());
  });
});
