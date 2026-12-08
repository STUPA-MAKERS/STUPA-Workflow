import type { FieldDef } from '@stupa-makers/ui-kit';
import {
  ITEM,
  formData,
  formFields,
  formValue,
  mappingPaths,
  numericChoices,
  schemaForm,
} from './documents.schema';

const SCHEMA = {
  title: 'Ausgabe',
  type: 'object',
  required: ['place', 'date', 'recipient', 'denominations'],
  $defs: { name: { type: 'string', minLength: 1, maxLength: 200 } },
  properties: {
    place: { type: 'string', maxLength: 200 },
    date: { type: 'string', pattern: '^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$' },
    day: { type: ['string', 'null'], format: 'date' },
    note: { type: 'string', maxLength: 2000 },
    free: { type: 'string' },
    code: { type: 'string', pattern: '^[0-9]+$' },
    mail: { type: 'string', format: 'email' },
    site: { type: 'string', format: 'uri' },
    paid: { type: 'boolean' },
    total: { type: 'number', minimum: 0, maximum: 10 },
    logo: { type: 'string', contentEncoding: 'base64' },
    recipient: {
      type: 'object',
      title: 'Empfänger',
      required: ['name'],
      properties: { name: { $ref: '#/$defs/name', title: 'Name' }, student_id: { type: 'string', maxLength: 12 } },
    },
    denominations: {
      type: 'array',
      minItems: 1,
      maxItems: 14,
      items: {
        type: 'object',
        required: ['value'],
        properties: {
          value: { type: 'integer', enum: [1, 2, 5] },
          count: { type: 'integer', minimum: 0 },
        },
      },
    },
    tags: { type: 'array', items: { type: 'string', maxLength: 20 } },
    files: { type: 'array', items: { type: 'string', contentEncoding: 'base64' } },
    plain: { properties: { a: { type: 'string', maxLength: 5 } } },
    unknown: { $ref: 'https://example.org/x', type: 'string', maxLength: 9 },
    missing: { $ref: '#/$defs/nothing', type: 'string', maxLength: 9 },
    nothing: { maxLength: 3 },
    broken: 1,
    deep: { $ref: '#/title/x', type: 'string', maxLength: 9 },
    nulls: { type: ['null'], maxLength: 4 },
    bare: { type: 'array' },
    rate: { type: 'number', enum: [0.5, 1] },
  },
} as const;

const form = schemaForm(SCHEMA, 'Add');
const fields = formFields(form);
const field = (key: string): FieldDef | undefined => fields.find((f) => f.key === key);

describe('schemaForm', () => {
  it('puts the plain values first and each object and list in a section of its own', () => {
    expect(form.sections.map((s) => s.key)).toEqual(['main', 'recipient', 'denominations', 'tags', 'plain', 'bare']);
    expect(form.sections[1]?.label).toBe('Empfänger');
  });

  it('picks the kind of each value', () => {
    expect(field('place')).toMatchObject({ kind: 'text', required: true, maxLength: 200 });
    expect(field('date')?.kind).toBe('date');
    expect(field('day')?.kind).toBe('date');
    expect(field('note')?.kind).toBe('textarea');
    expect(field('free')?.kind).toBe('textarea');
    expect(field('code')?.kind).toBe('text');
    expect(field('mail')?.kind).toBe('email');
    expect(field('site')?.kind).toBe('url');
    expect(field('paid')?.kind).toBe('checkbox');
    expect(field('total')).toMatchObject({ kind: 'number', min: 0, max: 10, step: undefined });
    expect(field('logo')).toBeUndefined();
    expect(field('unknown')?.kind).toBe('text');
    expect(field('missing')?.kind).toBe('text');
    expect(field('nothing')?.kind).toBe('text');
    expect(field('deep')?.kind).toBe('text');
    expect(field('nulls')?.kind).toBe('text');
    expect(field('bare')?.kind).toBe('repeat');
  });

  it('nests the fields of an object under its path and follows a local reference', () => {
    expect(field('recipient.name')).toMatchObject({ kind: 'text', label: 'Name', required: true, maxLength: 200 });
    expect(field('recipient.student_id')).toMatchObject({ required: false });
    expect(field('plain.a')?.kind).toBe('text');
  });

  it('makes a repeat of a list', () => {
    const repeat = field('denominations');
    expect(repeat).toMatchObject({ kind: 'repeat', min: 1, max: 14, addLabel: 'Add', required: true });
    const inner = repeat?.kind === 'repeat' ? repeat.fields : [];
    expect(inner.map((f) => [f.key, f.kind])).toEqual([
      ['value', 'select'],
      ['count', 'number'],
    ]);
    const tags = field('tags');
    expect(tags?.kind === 'repeat' ? tags.fields.map((f) => f.key) : []).toEqual([ITEM]);
    expect(field('files')).toBeUndefined();
  });

  it('has no main section without plain values', () => {
    expect(schemaForm({ type: 'object', properties: { a: { type: 'object', properties: { b: { type: 'boolean' } } } } }, 'x').sections.map((s) => s.key)).toEqual(['a']);
    expect(schemaForm({ type: 'object' }, 'x').sections).toEqual([]);
  });
});

describe('formValue and formData', () => {
  const data = {
    place: 'Reutlingen',
    paid: true,
    total: 3,
    recipient: { name: 'Mika', student_id: '42' },
    rate: 0.5,
    denominations: [{ value: 5, count: 2 }],
    tags: ['a', 'b'],
  };

  it('reads the data into the form and back', () => {
    const value = formValue(fields, data);
    expect(value).toMatchObject({
      place: 'Reutlingen',
      date: '',
      paid: true,
      total: 3,
      'recipient.name': 'Mika',
      denominations: [{ value: '5', count: 2 }],
      tags: [{ [ITEM]: 'a' }, { [ITEM]: 'b' }],
    });
    expect(formValue(fields, {})).toMatchObject({ total: null, paid: false, denominations: [] });
    expect(formData(fields, value, numericChoices(SCHEMA))).toEqual(data);
  });

  it('leaves out empty values, empty rows and an unticked box', () => {
    const value = {
      ...formValue(fields, {}),
      denominations: [{ value: '', count: null }],
      tags: [{ [ITEM]: '' }],
    };
    expect(formData(fields, value)).toEqual({});
    expect(formData(fields, { place: 'x', denominations: 'no list', free: [] })).toEqual({ place: 'x' });
  });

  it('keeps a choice of text as text', () => {
    const choice: FieldDef[] = [{ key: 'kind', label: 'kind', kind: 'select', options: [] }];
    expect(formData(choice, { kind: 'a' })).toEqual({ kind: 'a' });
    expect(formValue(choice, { kind: null })).toEqual({ kind: '' });
  });
});

describe('numericChoices', () => {
  it('names the choices of numbers at any depth', () => {
    expect([...numericChoices(SCHEMA)]).toEqual(['value', 'rate']);
    expect([
      ...numericChoices({ type: 'object', properties: { list: { type: 'array', items: { type: 'integer', enum: [1] } } } }),
    ]).toEqual([ITEM]);
  });
});

describe('mappingPaths', () => {
  it('lists each value and each list by its dot path, without files', () => {
    expect(mappingPaths(SCHEMA)).toEqual([
      'place',
      'date',
      'day',
      'note',
      'free',
      'code',
      'mail',
      'site',
      'paid',
      'total',
      'recipient.name',
      'recipient.student_id',
      'denominations',
      'tags',
      'files',
      'plain.a',
      'unknown',
      'missing',
      'nothing',
      'deep',
      'nulls',
      'bare',
      'rate',
    ]);
  });
});
