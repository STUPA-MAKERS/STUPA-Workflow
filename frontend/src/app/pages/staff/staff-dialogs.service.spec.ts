import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { firstValueFrom, of, throwError, type Observable } from 'rxjs';
import { KINDS, absence, entry, monthRow, staffApiMock } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { StaffDialogs, type DialogScope } from './staff-dialogs.service';
import type { StaffDialog } from './staff-form-dialog.component';
import { StaffUiService } from './staff-ui.service';

const SCOPE: DialogScope = { employmentId: 'e-1', own: true, manages: false, kinds: KINDS, hints: {} };
const MANAGER: DialogScope = { ...SCOPE, own: false, manages: true };

/** The dialogs of the page Personal (spec 003645). */
describe('StaffDialogs', () => {
  function setup() {
    localStorage.setItem('ap.locale', 'de');
    const api = staffApiMock();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        StaffDialogs,
        StaffUiService,
        { provide: StaffApiService, useValue: api },
        { provide: ToastService, useValue: toastMock() },
      ],
    });
    const ui = TestBed.inject(StaffUiService);
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const open = (): StaffDialog => ui.dialog() as StaffDialog;
    const step = (key: string, value: Record<string, unknown> = {}): void =>
      open().steps?.find((s) => s.key === key)?.run(value);
    return { api, ui, navigate, open, step, dialogs: TestBed.inject(StaffDialogs) };
  }

  it('adds a time entry', () => {
    const { dialogs, api, open } = setup();
    dialogs.entry(SCOPE, null, '2026-12-18', false);
    expect(open().value).toMatchObject({ day: '2026-12-18', begin: '', end: '', break: 0 });
    expect(open().steps).toEqual([]);
    expect(open().errorField).toBe('begin');
    open().save?.({ day: '2026-12-18', begin: '08:00', end: '16:00' });
    expect(api['addEntry']).toHaveBeenCalledWith('e-1', expect.objectContaining({ breakMinutes: 0 }));
  });

  it('changes and deletes a time entry, in a locked month only with a reason', () => {
    const { dialogs, api, ui, open, step } = setup();
    dialogs.entry(SCOPE, entry({ remark: 'Büro' }), '2026-03-02', true);
    expect(open().value).toMatchObject({ begin: '08:00', end: '16:30', break: 30, remark: 'Büro' });
    expect(open().errorField).toBe('reason');
    step('remove', {});
    expect(ui.errors()['reason']).toBeTruthy();
    expect(api['removeEntry']).not.toHaveBeenCalled();
    step('remove', { reason: ' falsch ' });
    expect(api['removeEntry']).toHaveBeenCalledWith('en-1', 'falsch');

    dialogs.entry(SCOPE, entry({ endsAt: null }), '2026-03-02', false);
    expect(open().value).toMatchObject({ end: '' });
    open().save?.({ day: '2026-03-02', begin: '09:00' });
    expect(api['updateEntry']).toHaveBeenCalledWith('en-1', expect.objectContaining({ endsAt: null }));
    dialogs.entry(SCOPE, entry(), '2026-03-02', false);
    step('remove', {});
    expect(api['removeEntry']).toHaveBeenLastCalledWith('en-1', null);
  });

  it('requests an absence with the preview of the server', () => {
    const { dialogs, api, ui, open } = setup();
    api['previewAbsence'].mockReturnValue(
      of({ workDays: '3.0', effect: 'vacation', vacationAfter: '-1.0', creditAfter: null, overBalance: true }),
    );
    dialogs.absence(SCOPE, null);
    const form = open().form as unknown as (value: Record<string, unknown>) => { sections: unknown[] };
    expect(form({ kindId: 'k-vac' }).sections).toHaveLength(1);
    open().changed?.({ kindId: 'k-vac' });
    expect(ui.facts()).toEqual([]);
    const value = { kindId: 'k-vac', firstDay: '2026-03-09', lastDay: '2026-03-11' };
    open().changed?.(value);
    expect(ui.facts()).toHaveLength(2);
    expect(ui.marks()).toHaveLength(1);
    api['previewAbsence'].mockReturnValue(
      of({ workDays: '1.0', effect: 'time_off', vacationAfter: null, creditAfter: -60, overBalance: false }),
    );
    open().changed?.(value);
    expect(ui.facts()).toHaveLength(2);
    expect(ui.marks()).toEqual([]);
    api['previewAbsence'].mockReturnValue(throwError(() => new Error('refused')));
    open().changed?.(value);
    expect(ui.facts()).toEqual([]);
    open().save?.({ kindId: 'k-vac' });
    expect(api['addAbsence']).not.toHaveBeenCalled();
    open().save?.(value);
    expect(api['addAbsence']).toHaveBeenCalledWith('e-1', expect.objectContaining({ kindId: 'k-vac' }));
  });

  it('lets a holder of the staff data change and delete an entered absence', () => {
    const { dialogs, api, open, step } = setup();
    const sick = absence({ kindId: 'k-sick', kind: 'Krankheit', state: 'approved', certificate: true, remark: 'r' });
    dialogs.absence(MANAGER, sick);
    expect(open().value).toMatchObject({ kindId: 'k-sick', certificate: true, remark: 'r' });
    step('remove', { reason: ' doppelt ' });
    expect(api['removeAbsence']).toHaveBeenCalledWith('a-1', 'doppelt');
    dialogs.absence(MANAGER, sick);
    step('remove', {});
    expect(api['removeAbsence']).toHaveBeenLastCalledWith('a-1', null);
    dialogs.absence(MANAGER, sick);
    open().save?.({ kindId: 'k-sick', firstDay: '2026-03-09', lastDay: '2026-03-12' });
    expect(api['updateAbsence']).toHaveBeenCalledWith('a-1', expect.objectContaining({ lastDay: '2026-03-12' }));
  });

  it('shows a request with its values and lets the employee withdraw it', () => {
    const { dialogs, api, ui, open, step } = setup();
    dialogs.absence(
      SCOPE,
      absence({ firstHalf: true, lastHalf: true, remark: 'Reise', sender: 'Dana Meier', noApprover: true }),
    );
    expect(open().steps?.map((s) => s.key)).toEqual(['withdraw']);
    expect(ui.facts().length).toBeGreaterThanOrEqual(5);
    step('withdraw');
    expect(api['withdrawAbsence']).toHaveBeenCalledWith('a-1');
  });

  it('opens the document of a decided absence and cancels it with an optional reason', () => {
    const { dialogs, api, ui, navigate, open, step } = setup();
    const approved = absence({
      state: 'approved',
      decidedBy: 'Vera Vorstand',
      decidedAt: '2026-03-01T10:00:00Z',
      reason: 'ok',
      documentId: 'd-1',
      firstHalf: true,
    });
    dialogs.absence(SCOPE, approved);
    expect(open().steps?.map((s) => s.key)).toEqual(['document', 'cancel']);
    expect(ui.facts().some((f) => f.value === 'Vera Vorstand')).toBe(true);
    step('document');
    expect(navigate).toHaveBeenCalledWith(['/documents', 'd-1']);
    expect(ui.dialog()).toBeNull();
    dialogs.absence(SCOPE, approved);
    step('cancel');
    expect(open().danger).toBe(true);
    open().save?.({ reason: '' });
    expect(api['cancelAbsence']).toHaveBeenCalledWith('a-1', null);
    dialogs.absence(SCOPE, { ...approved, lastHalf: true, firstHalf: false });
    step('cancel');
    open().save?.({ reason: 'krank' });
    expect(api['cancelAbsence']).toHaveBeenLastCalledWith('a-1', 'krank');
  });

  it('gives a reader who does not write the absence no step', () => {
    const { dialogs, open } = setup();
    dialogs.absence({ ...SCOPE, own: false }, absence());
    expect(open().steps).toEqual([]);
    dialogs.absence({ ...SCOPE, own: false }, absence({ state: 'approved', decidedBy: 'V' }));
    expect(open().steps).toEqual([]);
    dialogs.absence(SCOPE, absence({ state: 'rejected' }));
    expect(open().steps).toEqual([]);
  });

  it('approves and rejects a request', () => {
    const { dialogs, api, open } = setup();
    dialogs.approve(absence());
    expect(api['approveAbsence']).toHaveBeenCalledWith('a-1');
    dialogs.reject(absence());
    expect(open().subtitle).toContain('Erika Beispiel');
    open().save?.({ reason: 'zu viele fehlen' });
    expect(api['rejectAbsence']).toHaveBeenCalledWith('a-1', 'zu viele fehlen');
  });

  it('closes, signs off and returns a month', () => {
    const { dialogs, api, open } = setup();
    dialogs.close('e-1', { year: 2026, month: 11 });
    open().save?.({});
    expect(api['closeMonth']).toHaveBeenCalledWith('e-1', 2026, 11);
    const row = monthRow({ employmentId: 'e-2', year: 2026, month: 11, name: 'Mira Vogel' });
    dialogs.signOff(row);
    expect(open().subtitle).toContain('Mira Vogel');
    open().save?.({});
    expect(api['signOffMonth']).toHaveBeenCalledWith('e-2', 2026, 11);
    dialogs.returnMonth({ ...row, name: '' });
    expect(open().subtitle).not.toContain('Mira Vogel');
    open().save?.({ reason: 'Pause fehlt' });
    expect(api['returnMonth']).toHaveBeenCalledWith('e-2', 2026, 11, 'Pause fehlt');
  });

  it('makes an employment for a found account and opens its sub page', async () => {
    const { dialogs, api, navigate, open } = setup();
    api['people'].mockReturnValue(of([{ id: 'p-1', name: 'Aylin Kaya' }]));
    api['createEmployment'].mockReturnValue(of({ id: 'e-9' }));
    dialogs.employment();
    const lookup = (open().form as unknown as { sections: { fields: { search: (q: string) => Observable<unknown> }[] }[] })
      .sections[0].fields[0];
    expect(await firstValueFrom(lookup.search('ay'))).toEqual([{ value: 'p-1', label: 'Aylin Kaya' }]);
    open().save?.({ person: { value: 'p-1', label: 'Aylin Kaya' }, startsOn: '2027-01-01' });
    expect(api['createEmployment']).toHaveBeenCalledWith(
      expect.objectContaining({ principalId: 'p-1', startsOn: '2027-01-01', endsOn: null }),
    );
    expect(navigate).toHaveBeenCalledWith(['/staff/employees', 'e-9']);
    dialogs.employment();
    open().save?.({ person: null });
    expect(api['createEmployment']).toHaveBeenLastCalledWith(expect.objectContaining({ principalId: '', startsOn: '' }));
  });
});
