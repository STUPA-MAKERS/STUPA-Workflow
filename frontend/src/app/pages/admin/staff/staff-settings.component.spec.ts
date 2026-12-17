import { provideRouter } from '@angular/router';
import { StaffApiService, type StaffSettingsOut } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { render, screen } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { KINDS, staffApiMock, tDe } from '../../../../testing/staff-fixtures';
import { toastMock } from '../../../../testing/toast';
import { staffNow } from '../../staff/staff-month.component';
import { StaffSettingsComponent, draftOf, settingsBody } from './staff-settings.component';

const STORED: StaffSettingsOut = {
  region: 'DE-BW',
  firstWork: 360,
  firstBreak: 30,
  secondWork: 540,
  secondBreak: 45,
  dayWork: 600,
  retentionYears: 3,
  hints: { missing_break: 'Bitte die Pause prüfen' },
  regions: ['DE-BW', 'DE-BY'],
};

const DAY = { id: 'd-1', date: '2026-12-24', name: 'Heiligabend', half: true };

interface Dialog {
  heading: string;
  value: Record<string, unknown>;
  save(value: Record<string, unknown>): void;
}

interface Inner {
  form: { draft(): Record<string, unknown>; dirty(): boolean; valid(): boolean; save(): void; reload(): void };
  ui: { dialog(): Dialog | null; close(): void; version: { update(fn: (v: number) => number): void } };
  year(): number;
  patch(value: Record<string, unknown>): void;
  screenState(): { state: string; retry?: () => void };
  dayRows(): { retry?: () => void };
  kindRows(): { retry?: () => void };
  dayAct(key: string): void;
  dayRowAct(id: string, key: string): void;
  kindRowAct(id: string, key: string): void;
  editKind(kind: null): void;
}

async function setup(allowed: boolean, api: Record<string, jest.Mock>) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(StaffSettingsComponent, {
    providers: [
      provideRouter([]),
      { provide: StaffApiService, useValue: api },
      { provide: AuthService, useValue: { can: () => allowed } },
      { provide: ToastService, useValue: toastMock() },
    ],
  });
  const settle = async (): Promise<void> => {
    view.fixture.detectChanges();
    await view.fixture.whenStable();
    view.fixture.detectChanges();
  };
  await settle();
  return { ...view, api, settle, inner: view.fixture.componentInstance as unknown as Inner };
}

function stored(): Record<string, jest.Mock> {
  const api = staffApiMock();
  api['settings'].mockReturnValue(of(STORED));
  api['freeDays'].mockReturnValue(of([DAY, { ...DAY, id: 'd-2', date: '2026-12-25', name: '', half: false }]));
  api['adminKinds'].mockReturnValue(of(KINDS));
  api['putSettings'].mockImplementation((body: object) => of({ ...STORED, ...body }));
  return api;
}

describe('StaffSettingsComponent (spec 003636)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('shows the sections limits, texts, retention, free days and kinds', async () => {
    const { api, inner } = await setup(true, stored());
    for (const key of ['limits', 'hints', 'retention', 'freeDays', 'kinds']) {
      expect(screen.getAllByText(tDe(`admin.staff.group.${key}`)).length).toBeGreaterThan(0);
    }
    expect(inner.form.draft()).toEqual(expect.objectContaining({ firstWork: '6:00', firstBreak: 30, region: 'DE-BW' }));
    expect(api['freeDays']).toHaveBeenCalledWith(2026);
    expect(screen.getByText('24.12.2026')).toBeInTheDocument();
    expect(screen.getByText('Heiligabend', { exact: false })).toBeInTheDocument();
    expect(screen.getByText('Urlaub')).toBeInTheDocument();
    expect(screen.getByText(tDe('admin.staff.kind.inactive'))).toBeInTheDocument();
  });

  it('saves the limits, the texts and the region with the bar and reads the free days again', async () => {
    const { api, inner, settle } = await setup(true, stored());
    expect(inner.form.dirty()).toBe(false);
    inner.patch({ ...inner.form.draft(), dayWork: 'x' });
    expect(inner.form.valid()).toBe(false);
    inner.patch({ ...inner.form.draft(), dayWork: '9:30', region: '', hint_long_day: ' Zu lang ' });
    expect(inner.form.dirty()).toBe(true);
    inner.form.save();
    expect(api['putSettings']).toHaveBeenCalledWith({
      region: null,
      firstWork: 360,
      firstBreak: 30,
      secondWork: 540,
      secondBreak: 45,
      dayWork: 570,
      retentionYears: 3,
      hints: { missing_break: 'Bitte die Pause prüfen', long_day: 'Zu lang' },
    });
    await settle();
    expect(api['freeDays'].mock.calls.length).toBeGreaterThan(1);
  });

  it('adds, changes and deletes a free day and changes the year', async () => {
    const { api, inner, settle } = await setup(true, stored());
    inner.dayAct('add');
    expect(inner.ui.dialog()?.value).toEqual({ date: '', name: '', half: false });
    inner.ui.dialog()?.save({ date: '2026-05-15', name: ' Brückentag ', half: true });
    expect(api['addFreeDay']).toHaveBeenCalledWith({ date: '2026-05-15', name: 'Brückentag', half: true });
    inner.dayRowAct('d-1', 'edit');
    expect(inner.ui.dialog()?.value).toEqual({ date: '2026-12-24', name: 'Heiligabend', half: true });
    inner.ui.dialog()?.save({ date: '2026-12-24' });
    expect(api['updateFreeDay']).toHaveBeenCalledWith('d-1', { date: '2026-12-24', name: '', half: false });
    inner.dayRowAct('d-1', 'remove');
    inner.ui.dialog()?.save({});
    expect(api['removeFreeDay']).toHaveBeenCalledWith('d-1');
    inner.dayRowAct('none', 'edit');
    expect(inner.ui.dialog()).toBeNull();
    inner.dayAct('previous');
    await settle();
    expect(api['freeDays']).toHaveBeenLastCalledWith(2025);
    inner.dayAct('next');
    inner.dayAct('next');
    expect(inner.year()).toBe(2027);
  });

  it('adds, changes and deletes an absence kind', async () => {
    const { api, inner } = await setup(true, stored());
    inner.editKind(null);
    expect(inner.ui.dialog()?.value).toEqual({ name: '', effect: 'none', needsDecision: false, active: true });
    inner.ui.dialog()?.save({ name: ' Fortbildung ', effect: 'ist_equals_soll', needsDecision: true, active: true });
    expect(api['addKind']).toHaveBeenCalledWith({ name: 'Fortbildung', effect: 'ist_equals_soll', needsDecision: true, active: true });
    inner.kindRowAct('k-vac', 'edit');
    inner.ui.dialog()?.save({ name: 'Urlaub', effect: 'vacation' });
    expect(api['updateKind']).toHaveBeenCalledWith('k-vac', { name: 'Urlaub', effect: 'vacation', needsDecision: false, active: false });
    inner.kindRowAct('k-vac', 'remove');
    inner.ui.dialog()?.save({});
    expect(api['removeKind']).toHaveBeenCalledWith('k-vac');
    inner.kindRowAct('none', 'edit');
    expect(inner.ui.dialog()).toBeNull();
  });

  it('shows no form without the permission', async () => {
    const { inner } = await setup(false, stored());
    expect(inner.screenState().state).toBe('forbidden');
    expect(screen.getByText(tDe('admin.staff.forbidden'))).toBeInTheDocument();
  });

  it('shows the errors of the reads with a retry and the empty lists', async () => {
    const api = staffApiMock();
    api['settings'].mockReturnValue(throwError(() => new Error('x')));
    api['freeDays'].mockReturnValue(of([]));
    api['adminKinds'].mockReturnValue(of([]));
    const { inner, settle } = await setup(true, api);
    expect(inner.screenState().state).toBe('error');
    api['settings'].mockReturnValue(of({ ...STORED, region: null, regions: [] }));
    inner.screenState().retry?.();
    await settle();
    expect(inner.screenState().state).toBe('ready');
    expect(screen.getByText(tDe('admin.staff.freeDay.none'))).toBeInTheDocument();
    expect(screen.getByText(tDe('admin.staff.kind.none'))).toBeInTheDocument();
    api['freeDays'].mockReturnValue(throwError(() => new Error('x')));
    api['adminKinds'].mockReturnValue(throwError(() => new Error('x')));
    inner.ui.version.update((v) => v + 1);
    await settle();
    inner.dayRows().retry?.();
    inner.kindRows().retry?.();
  });
});

describe('the draft and the body of the staff settings', () => {
  it('turns the stored values into the draft and back', () => {
    expect(settingsBody(draftOf(STORED))).toEqual({ ...STORED, regions: undefined });
    expect(draftOf({ ...STORED, region: null })['region']).toBe('');
  });

  it.each([
    [{ firstBreak: '' }],
    [{ firstBreak: 1.5 }],
    [{ secondBreak: 1441 }],
    [{ retentionYears: 0 }],
    [{ retentionYears: 100 }],
    [{ firstWork: '' }],
    [{ dayWork: '25:00' }],
  ])('gives no body for %j', (patch) => {
    expect(settingsBody({ ...draftOf(STORED), ...patch })).toBeNull();
  });
});
