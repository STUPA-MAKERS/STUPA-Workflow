import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { USE_MOCK_API } from '@core/api/api.config';
import { mockApiInterceptor } from '@core/api/mock-api.interceptor';
import { mockStaff, resetMockStaff } from '@core/api/mock-staff';
import type { StaffEmploymentDetail, StaffMe } from '@core/api/staff.service';
import { StaffAccessService } from '@core/staff/staff-access.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { render, screen, waitFor } from '@testing-library/angular';
import { of } from 'rxjs';
import { ME } from '../../../../testing/staff-fixtures';
import { toastMock } from '../../../../testing/toast';
import type { StaffUiService } from '../../staff/staff-ui.service';
import { StaffEmploymentComponent } from './staff-employment.component';

const LENA = 'e0000000-0000-0000-0000-000000000004';
const MANAGER: StaffMe = { ...ME, employment: null, manages: true };

interface Page {
  ui: StaffUiService;
  detail(): StaffEmploymentDetail | undefined;
  missing(): boolean;
  heading(): string;
  groups(): readonly { key: string; rows: readonly { key: string; value?: string }[] }[];
  act(key: string): void;
  valueSet(id: string | null, key?: string): void;
  startValue(id: string | null, key?: string): void;
  correction(): void;
  entitlement(id: string): void;
}

/** The sub page of an employment (spec 003646). */
describe('StaffEmploymentComponent', () => {
  async function setup(
    options: {
      me?: StaffMe | null;
      id?: string;
      query?: Record<string, string>;
      fresh?: boolean;
    } = {},
  ) {
    resetMockStaff();
    localStorage.setItem('ap.locale', 'de');
    localStorage.setItem('mockStaffRole', 'manager');
    jest.useFakeTimers({
      doNotFake: ['setTimeout', 'setInterval', 'queueMicrotask', 'nextTick', 'setImmediate'],
    });
    jest.setSystemTime(new Date('2026-12-18T10:20:00+01:00'));
    const made = options.fresh
      ? (mockStaff(
          'POST',
          '/api/staff/employments',
          { get: () => null },
          {
            principalId: 'p-new',
            startsOn: '2026-10-01',
            values: {
              validFrom: '2026-10-01',
              sollMinutes: [480, 480, 480, 480, 480, 0, 0],
              vacationDays: '30.0',
            },
          },
        )?.body as StaffEmploymentDetail)
      : null;
    const params = convertToParamMap({ id: made?.id ?? options.id ?? LENA });
    const query = convertToParamMap(options.query ?? { view: 'month', day: '2026-12-18' });
    const view = await render(StaffEmploymentComponent, {
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([mockApiInterceptor])),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: true },
        { provide: ToastService, useValue: toastMock() },
        {
          provide: StaffAccessService,
          useValue: {
            me: signal(options.me === undefined ? MANAGER : options.me),
            loaded: signal(true),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: { paramMap: params, queryParamMap: query },
            paramMap: of(params),
            queryParamMap: of(query),
          },
        },
      ],
    });
    const page = view.fixture.componentInstance as unknown as Page;
    const navigate = jest
      .spyOn(view.fixture.debugElement.injector.get(Router), 'navigate')
      .mockResolvedValue(true);
    const save = async (value: Record<string, unknown>): Promise<void> => {
      page.ui.dialog()?.save?.(value);
      await waitFor(() => expect(page.ui.busy()).toBe(false));
      await new Promise((done) => setTimeout(done, 0));
      view.fixture.detectChanges();
    };
    return { view, page, save, navigate };
  }

  afterEach(() => {
    jest.useRealTimers();
    localStorage.removeItem('mockStaffRole');
  });

  it('shows the four sections in this order and the back action to the list (spec 003646)', async () => {
    const { page, view } = await setup();
    await waitFor(() => expect(page.detail()).toBeDefined());
    await waitFor(() =>
      expect(screen.getByRole('heading', { level: 1, name: 'Lena Hoffmann' })).toBeTruthy(),
    );
    for (const heading of [
      'Beschäftigung',
      'Wertesätze',
      'Startwerte',
      'Korrekturen',
      'Anspruch',
    ]) {
      expect(screen.getByText(heading)).toBeTruthy();
    }
    const sections = [...view.container.querySelectorAll('h2')].map((h) => h.textContent?.trim());
    expect(sections).toEqual(['Beschäftigung', 'Startwerte', 'Korrekturen', 'Anspruch']);
    expect(view.container.querySelector('app-breadcrumbs[back]')).not.toBeNull();
    expect(view.container.querySelector('app-settings-screen')).not.toBeNull();
    expect(screen.getByText('Vorschlag')).toBeTruthy();
    expect(screen.getByText('Keine Korrektur')).toBeTruthy();
    expect(screen.getByRole('button', { name: /Beschäftigung löschen/ })).toBeTruthy();
    expect(page.missing()).toBe(false);
  });

  it('changes the span and asks before the delete of the employment', async () => {
    const end = (): string | undefined =>
      page.groups()[0].rows.find((r) => r.key === 'endsOn')?.value;
    const { page, save, navigate } = await setup();
    page.act('edit');
    expect(page.ui.dialog()).toBeNull();
    await waitFor(() => expect(page.detail()).toBeDefined());
    page.act('edit');
    expect(page.ui.dialog()?.value).toEqual({ startsOn: '2026-04-01', endsOn: '' });
    await save({ startsOn: '2026-04-01', endsOn: '2026-06-30' });
    await waitFor(() => expect(end()).toBe('30.06.2026'));
    page.act('edit');
    await save({ startsOn: '2026-04-01', endsOn: null });
    await waitFor(() => expect(end()).toBe('–'));
    page.act('remove');
    expect(page.ui.dialog()?.danger).toBe(true);
    await save({});
    expect(page.ui.dialog()).not.toBeNull();
    page.ui.close();
    expect(navigate).not.toHaveBeenCalled();
  });

  it('goes back to the list after the delete of an employment without entries', async () => {
    const { page, save, navigate } = await setup({ fresh: true });
    await waitFor(() => expect(page.detail()).toBeDefined());
    page.act('remove');
    await save({});
    expect(page.ui.dialog()).toBeNull();
    expect(navigate).toHaveBeenCalledWith(['/admin/employments']);
  });

  it('keeps the value sets, the start values, the corrections and the entitlement', async () => {
    const { page, save } = await setup();
    page.valueSet(null);
    page.startValue(null);
    page.correction();
    page.entitlement('2026');
    expect(page.ui.dialog()).toBeNull();
    await waitFor(() => expect(page.detail()).toBeDefined());
    const week = {
      mon: '6:00',
      tue: '6:00',
      wed: '6:00',
      thu: '6:00',
      fri: '6:00',
      sat: '',
      sun: '',
    };

    page.valueSet(null);
    expect(page.ui.dialog()?.value).toMatchObject({ validFrom: '', mon: '' });
    await save({ validFrom: '2027-01-01', ...week, vacationDays: 28 });
    await waitFor(() => expect(page.detail()?.valueSets).toHaveLength(2));
    const added = page.detail()?.valueSets.find((s) => s.validFrom === '2027-01-01');
    page.valueSet(added?.id ?? '');
    expect(page.ui.dialog()?.value).toMatchObject({
      validFrom: '2027-01-01',
      mon: '6:00',
      vacationDays: 28,
    });
    page.ui.close();
    page.valueSet(added?.id ?? '', 'remove');
    await save({});
    await waitFor(() => expect(page.detail()?.valueSets).toHaveLength(1));

    const start = page.detail()?.startValues[0];
    page.startValue(start?.id ?? '');
    expect(page.ui.dialog()?.value).toMatchObject({ onDate: '2026-04-01', credit: '4:00' });
    await save({ onDate: '2026-04-01', credit: '5:00', vacationDays: 1 });
    await waitFor(() => expect(page.detail()?.startValues[0].creditMinutes).toBe(300));
    page.startValue(null);
    expect(page.ui.dialog()?.value).toMatchObject({ onDate: '', credit: '' });
    page.ui.close();
    page.startValue(page.detail()?.startValues[0].id ?? '', 'remove');
    await save({});
    await waitFor(() => expect(page.detail()?.startValues).toEqual([]));

    page.correction();
    await save({ onDate: '2026-11-01', credit: '-1:30', vacationDays: 0.5, reason: 'Nachtrag' });
    await waitFor(() => expect(page.detail()?.corrections).toHaveLength(1));
    expect(screen.getByText(/Nachtrag/)).toBeTruthy();

    page.entitlement('1999');
    expect(page.ui.dialog()).toBeNull();
    page.entitlement('2026');
    expect(page.ui.dialog()?.value).toEqual({ days: 22.5 });
    await save({ days: 23 });
    await waitFor(() =>
      expect(page.detail()?.entitlements[0]).toMatchObject({ days: '23.0', proposal: false }),
    );
    expect(screen.queryByText('Vorschlag')).toBeNull();
    page.entitlement('2026');
    expect(page.ui.dialog()?.heading).not.toBe('');
  });

  it('is the page for a missing element for a person who does not hold the staff data', async () => {
    const { page } = await setup({ me: { ...ME, manages: false } });
    expect(page.missing()).toBe(true);
    expect(page.heading()).toBe('Beschäftigte');
  });

  it('is the page for a missing element for an unknown employment', async () => {
    const { page } = await setup({ id: 'unknown', query: {} });
    await waitFor(() => expect(page.missing()).toBe(true));
  });
});
