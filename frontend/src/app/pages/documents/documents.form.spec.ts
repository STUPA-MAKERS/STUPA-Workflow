import type { RecommendedForm } from '@core/api/documents.service';
import { errorSlot, formValues, recommendedForm, slotValues } from './documents.form';

const FORM: RecommendedForm = {
  sections: [
    {
      kind: 'fields',
      title: 'Angaben',
      fields: [
        { label: 'Ort', kind: 'text' },
        { label: 'Datum', kind: 'date' },
        { label: 'Betrag', kind: 'amount' },
        { label: 'IBAN', kind: 'iban' },
      ],
      columns: [],
      total: null,
      rows: [],
    },
    {
      kind: 'table',
      title: 'Positionen',
      fields: [],
      columns: [{ key: 'name', label: 'Bezeichnung' }],
      total: 'Summe EUR',
      rows: [],
    },
    { kind: 'table', title: null, fields: [], columns: [], total: null, rows: [] },
    { kind: 'sums', title: null, fields: [], columns: [], total: null, rows: [{ label: 'Quote', style: null }] },
    { kind: 'text', title: null, fields: [], columns: [], total: null, rows: [] },
    { kind: 'text', title: 'Begründung', fields: [], columns: [], total: null, rows: [] },
  ],
  signatures: [{ role: 'Empfang', statement: null }],
  slots: [],
};
const TEXTS = { date: 'Datum des Dokuments', signatures: 'Unterschriften', text: 'Text', addRow: 'Zeile hinzufügen', rows: 'Zeilen' };

describe('recommendedForm', () => {
  it('keeps the sections and labels and gives each value its kind', () => {
    const def = recommendedForm(FORM, TEXTS);
    expect(def.sections.map((s) => [s.key, s.label])).toEqual([
      ['date', undefined],
      ['s0', 'Angaben'],
      ['s1', 'Positionen'],
      ['s3', undefined],
      ['s4', undefined],
      ['s5', undefined],
      ['g', 'Unterschriften'],
    ]);
    expect(def.sections[1]?.fields.map((f) => f.kind)).toEqual(['text', 'date', 'money', 'iban']);
    expect(def.sections[2]?.fields).toEqual([
      {
        key: 's1.rows',
        label: 'Zeilen',
        kind: 'repeat',
        addLabel: 'Zeile hinzufügen',
        fields: [{ key: 'name', label: 'Bezeichnung', kind: 'text', width: 'full' }],
      },
      { key: 's1.total', label: 'Summe EUR', kind: 'text' },
    ]);
    expect(def.sections[4]?.fields[0]).toEqual({ key: 's4.body', label: 'Text', kind: 'markdown' });
    expect(def.sections[5]?.fields[0]?.label).toBe('Begründung');
    expect(def.sections[6]?.fields).toEqual([{ key: 'g0.name', label: 'Empfang', kind: 'text' }]);
    const plain = recommendedForm({ ...FORM, sections: [{ ...FORM.sections[1]!, title: null, total: null }], signatures: [] }, TEXTS);
    expect(plain.sections.map((s) => s.key)).toEqual(['date', 's0']);
    expect(plain.sections[1]?.label).toBeUndefined();
    expect(plain.sections[1]?.fields[0]?.label).toBe('Zeilen');
  });

  it('puts two columns in a line and gives an odd last column the whole line', () => {
    const columns = [
      { key: 'a', label: 'A' },
      { key: 'b', label: 'B' },
      { key: 'c', label: 'C' },
    ];
    const def3 = recommendedForm(
      { ...FORM, sections: [{ ...FORM.sections[1]!, columns, total: null }], signatures: [] },
      TEXTS,
    );
    const rows = def3.sections[1]?.fields[0];
    expect(rows?.kind === 'repeat' ? rows.fields.map((f) => f.width) : []).toEqual(['half', 'half', 'full']);
    expect(def3.sections[1]?.fields).toHaveLength(1);
  });
});

describe('formValues and slotValues', () => {
  const def = recommendedForm(FORM, TEXTS);
  it('reads the values of the slots into the form', () => {
    const value = formValues(def, {
      date: '2026-12-07T10:00:00Z',
      's0.f0': 'Reutlingen',
      's0.f2': '12,50',
      's1.rows': [{ name: 'Stifte' }, null],
      's3.r0': 3,
    });
    expect(value).toMatchObject({
      date: '2026-12-07',
      's0.f0': 'Reutlingen',
      's0.f1': '',
      's0.f2': 12.5,
      's0.f3': '',
      's1.rows': [{ name: 'Stifte' }, { name: '' }],
      's1.total': '',
      's3.r0': '3',
    });
    expect(formValues(def, { 's0.f2': 'viel', 's1.rows': 'x' })).toMatchObject({ 's0.f2': null, 's1.rows': [] });
  });
  it('gives the values of the filled slots', () => {
    expect(
      slotValues(def, { 's0.f0': 'Reutlingen', 's0.f1': '', 's0.f2': null, 's1.rows': [{ name: 'A' }, { name: '' }], 'g0.name': 'Kim' }),
    ).toEqual({ 's0.f0': 'Reutlingen', 's1.rows': [{ name: 'A' }], 'g0.name': 'Kim' });
    expect(slotValues(def, {})).toEqual({ 's1.rows': [] });
  });
});

describe('errorSlot', () => {
  it('finds the slot of a path of data', () => {
    expect(errorSlot('sections.0.fields.2.value')).toBe('s0.f2');
    expect(errorSlot('sections.1.rows.0.name')).toBe('s1.rows');
    expect(errorSlot('sections.1.total.value')).toBe('s1.total');
    expect(errorSlot('signatures.0.name')).toBe('g0.name');
    expect(errorSlot('date')).toBe('date');
    expect(errorSlot('watermark')).toBeNull();
  });
});
