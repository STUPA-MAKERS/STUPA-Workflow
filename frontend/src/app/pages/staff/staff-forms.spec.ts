import type { StaffKind } from '@core/api/staff.service';
import type { Translate } from '@core/i18n/translations';
import {
  absenceBody,
  absenceForm,
  balanceBody,
  balanceForm,
  entryBody,
  entryForm,
  spanFields,
  valueSetBody,
  valueSetForm,
  weekdayLabel,
  yearForm,
} from './staff-forms';

const t = ((key: string) => key) as unknown as Translate;

const KINDS: readonly StaffKind[] = [
  { id: 'k-1', name: 'Urlaub', effect: 'vacation', needsDecision: true, active: true },
  { id: 'k-2', name: 'Krankheit', effect: 'ist_equals_soll', needsDecision: false, active: true },
  { id: 'k-3', name: 'Dienstreise', effect: 'ist_equals_soll', needsDecision: true, active: false },
];

const field = (form: { sections: readonly { fields: readonly { key: string }[] }[] }, key: string) =>
  form.sections[0].fields.find((f) => f.key === key) as Record<string, unknown>;

/** The forms of the dialogs of the feature Personal (spec 003645). */
describe('the forms of the feature Personal', () => {
  it('names a weekday', () => {
    expect(weekdayLabel(0, t)).toBe('staff.weekday.mon');
  });

  it('asks for the reason of a time entry only in a month that is not open', () => {
    expect(field(entryForm(t, true, false), 'reason')['visible']).toBe(false);
    expect(field(entryForm(t, false, true), 'reason')['visible']).toBe(true);
    expect(field(entryForm(t, true, false), 'end')['required']).toBe(true);
  });

  it('builds the body of a time entry', () => {
    const full = entryBody({ day: '2026-12-18', begin: '08:00', end: '16:30', break: 30, remark: ' Büro ', reason: ' x ' });
    expect(full).toMatchObject({ breakMinutes: 30, remark: 'Büro', reason: 'x' });
    expect(new Date(full.beginsAt).getTime()).toBeLessThan(new Date(full.endsAt as string).getTime());
    expect(entryBody({ day: '2026-12-18', begin: '08:00' })).toMatchObject({
      endsAt: null,
      breakMinutes: 0,
      remark: null,
      reason: null,
    });
  });

  it('offers the active kinds and the kind of the changed absence', () => {
    const asked = absenceForm({ t, kinds: KINDS, kindId: 'k-1', currentKindId: null, manages: true });
    expect((field(asked, 'kindId')['options'] as unknown[]).length).toBe(2);
    expect(field(asked, 'certificate')['visible']).toBe(false);
    expect(field(asked, 'reason')['visible']).toBe(false);
    const entered = absenceForm({ t, kinds: KINDS, kindId: 'k-2', currentKindId: 'k-3', manages: true });
    expect((field(entered, 'kindId')['options'] as unknown[]).length).toBe(3);
    expect(field(entered, 'certificate')['visible']).toBe(true);
    expect(field(entered, 'reason')['visible']).toBe(true);
    const own = absenceForm({ t, kinds: KINDS, kindId: 'k-2', currentKindId: null, manages: false });
    expect(field(own, 'reason')['visible']).toBe(false);
    expect(field(absenceForm({ t, kinds: KINDS, kindId: '', currentKindId: null, manages: true }), 'certificate')['visible']).toBe(false);
  });

  it('builds the body of an absence, and none while a required value is missing', () => {
    expect(absenceBody({ kindId: 'k-1', firstDay: '2026-12-28' })).toBeNull();
    expect(absenceBody({ kindId: '', firstDay: '2026-12-28', lastDay: '2026-12-30' })).toBeNull();
    expect(absenceBody({ kindId: 'k-1', lastDay: '2026-12-30' })).toBeNull();
    expect(absenceBody({ kindId: 'k-1', firstDay: '2026-12-28', lastDay: '2026-12-30' })).toEqual({
      kindId: 'k-1',
      firstDay: '2026-12-28',
      lastDay: '2026-12-30',
      firstHalf: false,
      lastHalf: false,
      remark: null,
      certificate: false,
      reason: null,
    });
    expect(
      absenceBody({
        kindId: 'k-2',
        firstDay: '2026-12-28',
        lastDay: '2026-12-30',
        firstHalf: true,
        lastHalf: true,
        remark: 'r',
        certificate: true,
        reason: 'late',
      }),
    ).toMatchObject({ firstHalf: true, lastHalf: true, remark: 'r', certificate: true, reason: 'late' });
  });

  it('builds the forms and the bodies of a value set and of a balance', () => {
    expect(spanFields(t).map((f) => f.key)).toEqual(['startsOn', 'endsOn']);
    expect(valueSetForm(t).sections[0].fields).toHaveLength(9);
    expect(valueSetBody({ validFrom: '2027-01-01', mon: '8:00', tue: '7,5', vacationDays: 30 })).toEqual({
      validFrom: '2027-01-01',
      sollMinutes: [480, 450, 0, 0, 0, 0, 0],
      vacationDays: '30.0',
    });
    expect(valueSetBody({}).vacationDays).toBe('0.0');
    expect(field(balanceForm(t, true), 'reason')['visible']).toBe(true);
    expect(field(balanceForm(t, false), 'reason')['visible']).toBe(false);
    expect(balanceBody({ onDate: '2026-11-01', credit: '+1:30', vacationDays: 0.5, reason: ' why ' })).toEqual({
      onDate: '2026-11-01',
      creditMinutes: 90,
      vacationDays: '0.5',
      reason: 'why',
    });
    expect(balanceBody({})).toEqual({ onDate: '', creditMinutes: 0, vacationDays: '0.0', reason: '' });
  });

  it('offers the next year, the current one, ten before, and a shown year outside of them', () => {
    const options = (form: ReturnType<typeof yearForm>) =>
      (field(form, 'year')['options'] as { value: string }[]).map((o) => o.value);
    expect(options(yearForm(2026, 2026, 'Jahr'))).toEqual(
      Array.from({ length: 12 }, (_, i) => String(2027 - i)),
    );
    expect(options(yearForm(2026, 2001, 'Jahr')).at(-1)).toBe('2001');
  });
});
