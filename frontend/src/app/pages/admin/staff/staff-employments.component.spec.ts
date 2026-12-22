import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { Router, provideRouter } from '@angular/router';
import { USE_MOCK_API } from '@core/api/api.config';
import { mockApiInterceptor } from '@core/api/mock-api.interceptor';
import { resetMockStaff } from '@core/api/mock-staff';
import { StaffApiService } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { type ListRow, type LoadState, ToastService } from '@stupa-makers/ui-kit';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';
import { NEVER, type Observable, firstValueFrom, of, throwError } from 'rxjs';
import { toastMock } from '../../../../testing/toast';
import type { StaffUiService } from '../../staff/staff-ui.service';
import StaffEmploymentsComponent from './staff-employments.component';

const LIST = [
  {
    id: 'e-1',
    principalId: 'p-1',
    name: 'Mira Vogel',
    active: true,
    startsOn: '2025-03-01',
    endsOn: null,
  },
  {
    id: 'e-2',
    principalId: 'p-2',
    name: 'Anton Berg',
    active: false,
    startsOn: '2024-01-01',
    endsOn: '2025-06-30',
  },
  { id: 'e-3', principalId: 'p-3', name: '', active: true, startsOn: '2026-01-01', endsOn: null },
  {
    id: 'e-4',
    principalId: 'p-4',
    name: 'Aylin Kaya',
    active: true,
    startsOn: '2026-02-01',
    endsOn: null,
  },
];

/** The page "Beschäftigte" of the administration (spec 003646). */
describe('StaffEmploymentsComponent', () => {
  async function setup(options: { allowed?: boolean; api?: Record<string, jest.Mock> } = {}) {
    resetMockStaff();
    localStorage.setItem('ap.locale', 'de');
    const api = {
      employments: jest.fn(() => of(LIST)),
      people: jest.fn(() => of([{ id: 'p-1', name: 'Aylin Kaya' }])),
      createEmployment: jest.fn(() => of({ id: 'e-9' })),
      ...options.api,
    };
    const view = await render(StaffEmploymentsComponent, {
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([mockApiInterceptor])),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: true },
        { provide: StaffApiService, useValue: api },
        { provide: AuthService, useValue: { can: () => options.allowed ?? true } },
        { provide: ToastService, useValue: toastMock() },
      ],
    });
    const page = view.fixture.componentInstance as unknown as {
      ui: StaffUiService;
      search: { set(text: string): void };
    };
    const navigate = jest
      .spyOn(view.fixture.debugElement.injector.get(Router), 'navigate')
      .mockResolvedValue(true);
    return { view, page, api, navigate };
  }

  it('shows one row per employment, the ended ones last, and the action for a new one', async () => {
    const { view } = await setup();
    await waitFor(() => expect(screen.getByText('Mira Vogel')).toBeTruthy());
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('Beschäftigte');
    const titles = [...view.container.querySelectorAll('app-list-item')].map(
      (r) => r.textContent ?? '',
    );
    expect(titles).toHaveLength(4);
    expect(titles[0]).toContain('Gelöschte Person');
    expect(titles[1]).toContain('Aylin Kaya');
    expect(titles[2]).toContain('Mira Vogel');
    expect(titles[3]).toContain('Anton Berg');
    expect(titles[3]).toContain('bis 30.06.2025');
    expect(view.container.querySelector('a[href="/admin/employments/e-1"]')).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Beschäftigung anlegen' })).toBeTruthy();
  });

  it('filters the rows by the search and names a search without a hit', async () => {
    const { view, page } = await setup();
    await waitFor(() => expect(screen.getByText('Mira Vogel')).toBeTruthy());
    page.search.set('mira');
    view.fixture.detectChanges();
    expect(view.container.querySelectorAll('app-list-item')).toHaveLength(1);
    page.search.set('zzz');
    view.fixture.detectChanges();
    expect(screen.getByText('Keine Treffer.')).toBeTruthy();
  });

  it('makes an employment for a found account and opens its sub page', async () => {
    const { page, api, navigate } = await setup();
    await waitFor(() => expect(screen.getByText('Mira Vogel')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Beschäftigung anlegen' }));
    const open = (): NonNullable<ReturnType<StaffUiService['dialog']>> => page.ui.dialog() as never;
    const lookup = (
      open().form as unknown as {
        sections: { fields: { search: (q: string) => Observable<unknown> }[] }[];
      }
    ).sections[0].fields[0];
    expect(await firstValueFrom(lookup.search('ay'))).toEqual([
      { value: 'p-1', label: 'Aylin Kaya' },
    ]);
    open().save?.({ person: { value: 'p-1', label: 'Aylin Kaya' }, startsOn: '2027-01-01' });
    expect(api.createEmployment).toHaveBeenCalledWith(
      expect.objectContaining({ principalId: 'p-1', startsOn: '2027-01-01', endsOn: null }),
    );
    await waitFor(() => expect(navigate).toHaveBeenCalledWith(['/admin/employments', 'e-9']));
    fireEvent.click(screen.getByRole('button', { name: 'Beschäftigung anlegen' }));
    open().save?.({ person: null });
    expect(api.createEmployment).toHaveBeenLastCalledWith(
      expect.objectContaining({ principalId: '', startsOn: '' }),
    );
  });

  it('shows the empty list', async () => {
    await setup({ api: { employments: jest.fn(() => of([])) } });
    await waitFor(() => expect(screen.getByText('Noch keine Beschäftigung')).toBeTruthy());
  });

  it('shows a failed read', async () => {
    await setup({ api: { employments: jest.fn(() => throwError(() => new Error('down'))) } });
    await waitFor(() => expect(screen.getByText('Laden fehlgeschlagen')).toBeTruthy());
  });

  it('reads again on the retry of a failed read', async () => {
    const employments = jest.fn(() => throwError(() => new Error('down')));
    const { view } = await setup({ api: { employments } });
    await waitFor(() => expect(screen.getByText('Laden fehlgeschlagen')).toBeTruthy());
    const rows = (
      view.fixture.componentInstance as unknown as { rows(): LoadState<readonly ListRow[]> }
    ).rows();
    if (rows.state === 'error') rows.retry?.();
    view.fixture.detectChanges();
    await waitFor(() => expect(employments).toHaveBeenCalledTimes(2));
  });

  it('is loading before the first answer', async () => {
    const { view } = await setup({ api: { employments: jest.fn(() => NEVER) } });
    const rows = (
      view.fixture.componentInstance as unknown as { rows(): LoadState<readonly ListRow[]> }
    ).rows();
    expect(rows.state).toBe('loading');
  });

  it('shows the page for a missing element to a person without the permission', async () => {
    const { view } = await setup({ allowed: false });
    expect(view.container.querySelector('app-not-found')).not.toBeNull();
    expect(view.container.querySelector('app-records-screen')).toBeNull();
  });
});
