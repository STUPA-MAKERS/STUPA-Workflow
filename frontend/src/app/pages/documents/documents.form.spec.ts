import type { FieldDef, RepeatFieldDef } from '@stupa-makers/ui-kit';
import { FORM_CONTENT } from '../../../testing/document-fixtures';
import { documentForm, documentValues, errorField } from './documents.form';

const TEXTS = { signatures: 'Unterschriften', addRow: 'Zeile hinzufügen', rows: 'Zeilen' };

describe('documents.form', () => {
  it('builds one field for each value of the form and skips a text section', () => {
    const form = documentForm(FORM_CONTENT, TEXTS);
    expect(form.sections.map((s) => [s.key, s.label])).toEqual([
      ['s0', 'Angaben'],
      ['s1', 'Posten'],
      ['s2', undefined],
      ['g', 'Unterschriften'],
    ]);
    const kinds = form.sections[0]!.fields.map((f: FieldDef) => [f.key, f.label, f.kind]);
    expect(kinds).toEqual([
      ['s0.f0', 'Name', 'text'],
      ['s0.f1', 'Betrag', 'money'],
      ['s0.f2', 'Am', 'date'],
      ['s0.f3', 'Art', 'multi-select'],
      ['s0.f4', 'Matrikel', 'text'],
    ]);
    const table = form.sections[1]!.fields;
    const rows = table[0] as RepeatFieldDef;
    expect(rows).toMatchObject({ key: 's1.rows', hideLabel: true, addLabel: 'Zeile hinzufügen' });
    expect(rows.fields.map((f) => [f.key, f.label, f.width])).toEqual([
      ['c1', 'Was', 'half'],
      ['c2', 'Betrag', 'half'],
    ]);
    expect(table[1]).toMatchObject({ key: 's1.total', label: 'Summe' });
    expect(form.sections[2]!.fields[0]).toMatchObject({ key: 's2.r0', label: 'Gesamt' });
    expect(form.sections[3]!.fields).toEqual([{ key: 'g0', label: 'Kassenwart', kind: 'text' }]);
  });

  it('gives an odd last column the whole line and needs no signature section', () => {
    const content = {
      sections: [
        {
          kind: 'table' as const,
          columns: [
            { label: 'A', align: null, width: null },
            { label: 'B', align: null, width: null },
            { label: 'C', align: null, width: null },
          ],
          total: null,
          emptyRows: 0,
        },
        { kind: 'fields' as const, rows: [{ label: 'X', value: { kind: 'iban' as const } }, { label: 'Y', value: { kind: 'markdown' as const } }] },
      ],
      signatures: [],
    };
    const form = documentForm(content, TEXTS);
    expect(form.sections.map((s) => s.key)).toEqual(['s0', 's1']);
    const rows = form.sections[0]!.fields[0] as RepeatFieldDef;
    expect(rows.fields.map((f) => f.width)).toEqual(['half', 'half', 'full']);
    expect(form.sections[0]!.fields).toHaveLength(1);
    expect(form.sections[1]!.fields.map((f) => f.kind)).toEqual(['iban', 'markdown']);
  });

  it('types the values by section: cents, lists, rows without empty ones', () => {
    const values = documentValues(FORM_CONTENT, {
      's0.f0': ' Ada ',
      's0.f1': 12.5,
      's0.f2': '2026-12-01',
      's0.f3': ['Bar'],
      's0.f4': '',
      's1.rows': [{ c1: 'Brot', c2: '3,00' }, { c1: ' ', c2: null }],
      's1.total': '3,00',
      's2.r0': '3,00',
      g0: 'Bert',
    });
    expect(values).toEqual({
      sections: [
        { values: ['Ada', 1250, '2026-12-01', ['Bar'], null] },
        { rows: [['Brot', '3,00']], total: '3,00' },
        { values: ['3,00'] },
        {},
      ],
      signatures: ['Bert'],
    });
    const empty = documentValues(FORM_CONTENT, { 's0.f1': 'x', 's0.f3': 'Bar', 's1.rows': null });
    expect(empty.sections[0]).toEqual({ values: [null, null, null, [], null] });
    expect(empty.sections[1]).toEqual({ rows: [], total: null });
    expect(empty.signatures).toEqual([null]);
  });

  it('maps an error of the service to its field', () => {
    expect(errorField('sections.0.fields.1.value')).toBe('s0.f1');
    expect(errorField('sections.2.rows.0.value')).toBe('s2.r0');
    expect(errorField('sections.1.rows.3.cells')).toBe('s1.rows');
    expect(errorField('sections.1.total')).toBe('s1.total');
    expect(errorField('signatures.0.name')).toBe('g0');
    expect(errorField('title')).toBeNull();
  });

  it('reads sparse sections with defaults', () => {
    const content = {
      sections: [
        { kind: 'fields' as const, rows: [{ label: 'A' } as never, { label: 'B', value: { kind: 'choice' as const } }] },
        { kind: 'fields' as const },
        { kind: 'table' as const },
        { kind: 'sums' as const },
      ],
      signatures: [],
    };
    const form = documentForm(content, TEXTS);
    expect(form.sections.map((s) => s.key)).toEqual(['s0', 's2']);
    expect(form.sections[0]!.fields.map((f) => f.kind)).toEqual(['text', 'multi-select']);
    expect(form.sections[0]!.fields[1]).toMatchObject({ options: [] });
    expect(documentValues(content, { 's0.f0': 'x' })).toEqual({
      sections: [{ values: ['x', []] }, { values: [] }, { rows: [], total: null }, { values: [] }],
      signatures: [],
    });
  });
});
