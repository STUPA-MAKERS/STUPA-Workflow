import type { FieldDef, LookupFieldDef, RepeatFieldDef } from '@stupa-makers/ui-kit';
import { fieldError } from '@stupa-makers/ui-kit/screens';
import { of } from 'rxjs';
import type { FormContent } from '@core/api/documents.service';
import { FORM_CONTENT } from '../../../testing/document-fixtures';
import {
  MARKDOWN_MAX,
  cleanCode,
  documentForm,
  documentValues,
  elementValue,
  errorField,
  longMarkdown,
} from './documents.form';

const TEXTS = {
  signatures: 'Unterschriften',
  addRow: 'Zeile hinzufügen',
  rows: 'Zeilen',
  number: 'Keine Zahl.',
  phone: 'Keine Telefonnummer.',
  bic: 'Keine BIC.',
  studentId: 'Keine Matrikelnummer.',
  elementEmpty: 'Nichts gefunden.',
  elementClear: 'Entfernen',
};
const SEARCH = jest.fn((kinds: readonly string[]) => () => of(kinds.map((k) => ({ value: k, label: k }))));

/** A form with one section `fields` with these rows. */
const rowsForm = (rows: NonNullable<FormContent['sections'][number]['rows']>): FormContent => ({
  sections: [{ kind: 'fields', rows }],
  signatures: [],
});

/** The error text or kind of the field of the first row for a value. */
function errorOf(content: FormContent, value: unknown): string | null {
  const field = documentForm(content, TEXTS, SEARCH).sections[0]!.fields[0]!;
  const error = fieldError(field, value);
  return error ? (error.text ?? error.kind) : null;
}

describe('documents.form', () => {
  it('builds one field for each value of the form and skips a text section', () => {
    const form = documentForm(FORM_CONTENT, TEXTS, SEARCH);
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
    expect(form.sections[3]!.fields).toEqual([
      { key: 'g0', label: 'Kassenwart', kind: 'text', maxLength: 200 },
    ]);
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
    const form = documentForm(content, TEXTS, SEARCH);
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
    const form = documentForm(content, TEXTS, SEARCH);
    expect(form.sections.map((s) => s.key)).toEqual(['s0', 's2']);
    expect(form.sections[0]!.fields.map((f) => f.kind)).toEqual(['text', 'multi-select']);
    expect(form.sections[0]!.fields[1]).toMatchObject({ options: [] });
    expect(documentValues(content, { 's0.f0': 'x' })).toEqual({
      sections: [{ values: ['x', []] }, { values: [] }, { rows: [], total: null }, { values: [] }],
      signatures: [],
    });
  });

  it('checks a BIC, a student ID, boxes, an amount and the length of a text (spec 003422)', () => {
    const bic = rowsForm([{ label: 'BIC', value: { kind: 'bic' } }]);
    expect(errorOf(bic, 'GENODEF1S0')).toBe('Keine BIC.');
    expect(errorOf(bic, 'genodef1 s02')).toBeNull();
    expect(errorOf(bic, 'GENODEF1')).toBeNull();
    const id = rowsForm([{ label: 'Matrikel', value: { kind: 'student-id' } }]);
    expect(errorOf(id, '12345')).toBe('Keine Matrikelnummer.');
    expect(errorOf(id, ' 123456 ')).toBeNull();
    const boxes = rowsForm([{ label: 'Kästchen', value: { kind: 'boxes', groups: [2, 2] } }]);
    expect(errorOf(boxes, '12345')).toBe('maxLength');
    expect(errorOf(rowsForm([{ label: 'B', value: { kind: 'boxes' } }]), 'x'.repeat(2001))).toBe('maxLength');
    const amount = rowsForm([{ label: 'Betrag', value: { kind: 'amount' } }]);
    expect(errorOf(amount, 1_000_000)).toBe('max');
    expect(errorOf(amount, 999_999.99)).toBeNull();
    const text = rowsForm([{ label: 'Name' }]);
    expect(errorOf(text, 'x'.repeat(2001))).toBe('maxLength');
    expect(errorOf(rowsForm([{ label: 'IBAN', value: { kind: 'iban' } }]), 'DE89 3704 0044 0532 0130 01')).toBe('iban');
  });

  it('checks the format of a text and only a filled value (spec 003423)', () => {
    const phone = rowsForm([{ label: 'Telefon', format: { kind: 'phone' } }]);
    expect(errorOf(phone, 'dsfsadf')).toBe('Keine Telefonnummer.');
    expect(errorOf(phone, '1234')).toBe('Keine Telefonnummer.');
    expect(errorOf(phone, '07121 271-0')).toBeNull();
    expect(errorOf(phone, '+49 (7121) 271/0')).toBeNull();
    expect(errorOf(phone, '')).toBeNull();
    const number = rowsForm([{ label: 'Zahl', format: { kind: 'number' } }]);
    expect(errorOf(number, '-3,5')).toBeNull();
    expect(errorOf(number, '3,')).toBe('Keine Zahl.');
    expect(errorOf(rowsForm([{ label: 'Mail', format: { kind: 'email' } }]), 'ada@')).toBe('email');
    expect(errorOf(rowsForm([{ label: 'Web', format: { kind: 'url' } }]), 'example.org')).toBe('url');
    const own = rowsForm([{ label: 'K', format: { kind: 'pattern', pattern: '[A-Z]{3}', error: 'Drei Buchstaben.' } }]);
    expect(errorOf(own, 'AB')).toBe('Drei Buchstaben.');
    expect(errorOf(own, 'ABC')).toBeNull();
    const python = rowsForm([{ label: 'K', format: { kind: 'pattern', pattern: '(?P<x>a)', error: 'E' } }]);
    expect(errorOf(python, 'b')).toBeNull();
    const table = documentForm(
      {
        sections: [
          {
            kind: 'table',
            columns: [{ label: 'Mail', format: { kind: 'email' } }],
            total: 'Summe',
          },
          { kind: 'sums', sums: [{ label: 'Gesamt', format: { kind: 'number' } }] },
        ],
        signatures: [],
      },
      TEXTS,
      SEARCH,
    );
    expect((table.sections[0]!.fields[0] as RepeatFieldDef).fields[0]).toMatchObject({ kind: 'email', maxLength: 2000 });
    expect(table.sections[0]!.fields[1]).toMatchObject({ kind: 'text', maxLength: 2000 });
    expect(table.sections[1]!.fields[0]).toMatchObject({ patternError: 'Keine Zahl.' });
  });

  it('marks a required row and needs a value there (spec 003424)', () => {
    const content = rowsForm([{ label: 'Name', required: true }, { label: 'Antrag', required: true, value: { kind: 'element', kinds: ['application'] } }]);
    const fields = documentForm(content, TEXTS, SEARCH).sections[0]!.fields;
    expect(fields.map((f) => f.required)).toEqual([true, true]);
    expect(fieldError(fields[0]!, ' ')?.kind).toBe('required');
    expect(fieldError(fields[1]!, null)?.kind).toBe('required');
    expect(errorOf(rowsForm([{ label: 'Name' }]), '')).toBeNull();
  });

  it('cleans an IBAN and a BIC before it sends them (spec 003422)', () => {
    const content = rowsForm([{ label: 'IBAN', value: { kind: 'iban' } }, { label: 'BIC', value: { kind: 'bic' } }]);
    expect(documentValues(content, { 's0.f0': 'de89 3704 0044 0532 0130 00', 's0.f1': ' genodef1s02 ' })).toEqual({
      sections: [{ values: ['DE89370400440532013000', 'GENODEF1S02'] }],
      signatures: [],
    });
    expect(cleanCode('  ')).toBeNull();
  });

  it('makes a row element a lookup field and sends the kind and the id (spec 003426)', () => {
    const content = rowsForm([{ label: 'Antrag', value: { kind: 'element', kinds: ['application', 'order'] } }, { label: 'Leer', value: { kind: 'element' } }]);
    const fields = documentForm(content, TEXTS, SEARCH).sections[0]!.fields as readonly LookupFieldDef[];
    expect(fields[0]).toMatchObject({ kind: 'lookup', label: 'Antrag', emptyLabel: 'Nichts gefunden.', clearLabel: 'Entfernen' });
    expect(SEARCH).toHaveBeenCalledWith(['application', 'order']);
    expect(SEARCH).toHaveBeenCalledWith([]);
    const chosen = { value: elementValue('application', 'a-1'), label: 'A-1 Tisch' };
    expect(documentValues(content, { 's0.f0': chosen, 's0.f1': null })).toEqual({
      sections: [{ values: [{ kind: 'application', id: 'a-1' }, null] }],
      signatures: [],
    });
    expect(documentValues(content, { 's0.f0': { value: 'broken', label: 'x' } }).sections[0]).toEqual({ values: [null, null] });
  });

  it('finds a Markdown value over the limit (spec 003422)', () => {
    const content: FormContent = {
      sections: [{ kind: 'text' }, { kind: 'fields', rows: [{ label: 'Text', value: { kind: 'markdown' } }, { label: 'Name' }] }],
      signatures: [],
    };
    expect(longMarkdown(content, { 's1.f0': 'x'.repeat(MARKDOWN_MAX + 1), 's1.f1': 'x'.repeat(MARKDOWN_MAX + 1) })).toEqual(['s1.f0']);
    expect(longMarkdown(content, { 's1.f0': 'x'.repeat(MARKDOWN_MAX) })).toEqual([]);
  });
});
