import { provideRouter } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { render, screen } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { absence, month, monthRow, staffApiMock } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { StaffApproveComponent } from './staff-approve.component';
import { staffNow } from './staff-month.component';
import { StaffMonthsComponent } from './staff-months.component';
import { StaffUiService } from './staff-ui.service';

interface Inner {
  act(key: string): void;
  pick(value: Record<string, unknown>): void;
  rowAct(id: string, key: string): void;
  requestAct(id: string, key: string): void;
  monthAct(id: string, key: string): void;
  rows(): { retry?: () => void };
  requests(): { retry?: () => void };
}

async function setup<T>(component: new (...args: never[]) => T, api: Record<string, jest.Mock>, inputs: Record<string, unknown> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const opened = jest.fn();
  const view = await render(component as never, {
    inputs,
    on: component === (StaffMonthsComponent as unknown) ? ({ opened } as never) : undefined,
    providers: [
      provideRouter([]),
      StaffUiService,
      { provide: StaffApiService, useValue: api },
      { provide: ToastService, useValue: toastMock() },
    ],
  });
  const settle = async (): Promise<void> => {
    view.fixture.detectChanges();
    await view.fixture.whenStable();
    view.fixture.detectChanges();
  };
  await settle();
  const ui = view.fixture.debugElement.injector.get(StaffUiService);
  return { ...view, ui, settle, opened, inner: view.fixture.componentInstance as unknown as Inner };
}

describe('StaffMonthsComponent (spec 003619, 003630)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('lists the months of the year, opens one and closes one', async () => {
    const api = staffApiMock();
    api['months'].mockReturnValue(of([monthRow(), monthRow({ month: 1, state: 'signed_off' })]));
    const { inner, ui, opened, settle } = await setup(StaffMonthsComponent, api, { employmentId: 'e-1', own: true, name: 'Erika' });
    expect(api['months']).toHaveBeenCalledWith('e-1', 2026);
    expect(screen.getByRole('heading', { name: 'Monate 2026' })).toBeInTheDocument();
    expect(screen.getByText('Februar 2026')).toBeInTheDocument();
    inner.rowAct('e-1:2026-02', 'open');
    expect(opened).toHaveBeenCalledWith({ year: 2026, month: 2 });
    inner.rowAct('e-1:2026-02', 'close');
    expect(ui.dialog()?.subtitle).toBe('Erika · Februar 2026');
    inner.rowAct('bad', 'open');
    inner.pick({ year: '2025' });
    await settle();
    expect(api['months']).toHaveBeenLastCalledWith('e-1', 2025);
    inner.pick({ year: '2026' });
    await settle();
    const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    inner.act('export');
    expect(api['exportUrl']).toHaveBeenCalledWith('e-1', 2026, 'de');
    expect(click).toHaveBeenCalled();
  });

  it('gives a reader no export, and shows the empty list and an error', async () => {
    const api = staffApiMock();
    api['months'].mockReturnValue(of([]));
    const { inner, ui, settle } = await setup(StaffMonthsComponent, api, { employmentId: 'e-1' });
    expect(screen.queryByRole('button', { name: /Jahr als XLSX/ })).toBeNull();
    expect(screen.getByText('Kein Monat in diesem Jahr')).toBeInTheDocument();
    api['months'].mockReturnValue(throwError(() => new Error('x')));
    ui.version.update((v) => v + 1);
    await settle();
    inner.rows().retry?.();
  });
});

describe('StaffApproveComponent (spec 003632, 003603)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('lists the open requests and the closed months of the others with their steps', async () => {
    const api = staffApiMock();
    api['approvals'].mockReturnValue(of({ requests: [absence()], months: [monthRow({ state: 'closed' })] }));
    api['month'].mockReturnValue(of(month({ year: 2026, month: 2, state: 'closed' })));
    const { inner, ui, settle } = await setup(StaffApproveComponent, api);
    expect(screen.getByRole('heading', { name: 'Offene Anträge' })).toBeInTheDocument();
    expect(screen.getByText('Erika Beispiel · Urlaub')).toBeInTheDocument();
    expect(screen.getByText('Erika Beispiel · Februar 2026')).toBeInTheDocument();
    inner.requestAct('a-1', 'approve');
    expect(ui.dialog()?.heading).toBe('Genehmigen');
    ui.close();
    inner.requestAct('none', 'approve');
    expect(ui.dialog()).toBeNull();
    inner.monthAct('e-1:2026-02', 'signOff');
    expect(ui.dialog()?.subtitle).toBe('Erika Beispiel · Februar 2026');
    ui.close();
    inner.monthAct('e-1:2026-07', 'signOff');
    inner.monthAct('bad', 'open');
    expect(ui.dialog()).toBeNull();
    inner.monthAct('e-1:2026-02', 'open');
    await settle();
    expect(api['month']).toHaveBeenCalledWith('e-1', 2026, 2);
    expect(screen.getByRole('heading', { name: 'Februar 2026 · Abgeschlossen' })).toBeInTheDocument();
  });

  it('shows the empty lists and an error', async () => {
    const api = staffApiMock();
    api['approvals'].mockReturnValue(of({ requests: [], months: [] }));
    const { inner, ui, settle } = await setup(StaffApproveComponent, api);
    expect(screen.getByText('Kein offener Antrag')).toBeInTheDocument();
    expect(screen.getByText('Kein Monat wartet')).toBeInTheDocument();
    api['approvals'].mockReturnValue(throwError(() => new Error('x')));
    ui.version.update((v) => v + 1);
    await settle();
    inner.requests().retry?.();
  });
});
