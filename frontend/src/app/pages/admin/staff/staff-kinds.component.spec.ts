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
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';
import { throwError } from 'rxjs';
import { toastMock } from '../../../../testing/toast';
import { StaffUiService } from '../../staff/staff-ui.service';
import { StaffKindsComponent } from './staff-kinds.component';

/** The page "Abwesenheitsarten" of the administration (spec 003906). */
describe('StaffKindsComponent', () => {
  async function setup(allowed = true) {
    resetMockStaff();
    localStorage.setItem('ap.locale', 'de');
    const toast = toastMock();
    const view = await render(StaffKindsComponent, {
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

  it('shows one row per kind and the action that adds a kind, and nothing else (spec 003906)', async () => {
    const { view } = await setup();
    await waitFor(() => expect(screen.getByText('Urlaub')).toBeTruthy());
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('Abwesenheitsarten');
    expect(view.container.querySelectorAll('ul')).toHaveLength(1);
    expect(view.container.querySelectorAll('h2')).toHaveLength(0);
    expect(screen.getByRole('button', { name: 'Art anlegen' })).toBeTruthy();
  });

  it('adds, changes and deletes an absence kind in a dialog', async () => {
    const { ui, save, menu, view } = await setup();
    await waitFor(() => expect(screen.getByText('Urlaub')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Art anlegen' }));
    expect(ui.dialog()?.value).toMatchObject({ effect: 'none', active: true });
    await save({
      name: ' Fortbildung ',
      effect: 'ist_equals_soll',
      needsDecision: true,
      active: false,
    });
    await waitFor(() => expect(screen.getByText('Fortbildung')).toBeTruthy());
    expect(
      within(view.container.querySelector('ul') as HTMLElement).getAllByText('Nicht aktiv').length,
    ).toBeGreaterThan(0);
    await menu('Fortbildung', 'Bearbeiten');
    expect(ui.dialog()?.value).toMatchObject({ name: 'Fortbildung', needsDecision: true });
    await save({ name: 'Schulung', effect: 'none', needsDecision: false, active: true });
    await waitFor(() => expect(screen.getByText('Schulung')).toBeTruthy());
    await menu('Schulung', 'Löschen');
    expect(ui.dialog()?.danger).toBe(true);
    await save({});
    await waitFor(() => expect(screen.queryByText('Schulung')).toBeNull());
  });

  it('does nothing for a row that is gone', async () => {
    const { page, ui } = await setup();
    await waitFor(() => expect(screen.getByText('Urlaub')).toBeTruthy());
    page['act']('unknown', 'edit');
    expect(ui.dialog()).toBeNull();
  });

  it('shows the page for a missing element to a person without the permission', async () => {
    const { view } = await setup(false);
    expect(view.container.querySelector('app-not-found')).not.toBeNull();
    expect(view.container.querySelector('app-records-screen')).toBeNull();
  });

  it('offers to read again after a failed read', async () => {
    localStorage.setItem('ap.locale', 'de');
    const api = { adminKinds: jest.fn(() => throwError(() => new Error('down'))) };
    await render(StaffKindsComponent, {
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
