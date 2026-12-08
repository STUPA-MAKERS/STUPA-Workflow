import { EXPRESSION, expressionOf, expressionOfSource, expressionText, mappingSlots, sourceOf } from './documents-admin.util';

describe('expressionText', () => {
  it('shows a plain path for a var of a path and JSON for anything else', () => {
    expect(expressionText(undefined)).toBe('');
    expect(expressionText(null)).toBe('');
    expect(expressionText({ var: 'answers.title' })).toBe('answers.title');
    expect(expressionText({ var: 'a b' })).toBe('{"var":"a b"}');
    expect(expressionText({ var: 1 })).toBe('{"var":1}');
    expect(expressionText({ cat: ['a', 'b'] })).toBe('{"cat":["a","b"]}');
    expect(expressionText(['x'])).toBe('["x"]');
  });
});

describe('expressionOf', () => {
  it('reads a path, JSON, an empty text and a wrong text', () => {
    expect(expressionOf('  ')).toBeUndefined();
    expect(expressionOf('answers.title')).toEqual({ var: 'answers.title' });
    expect(expressionOf('{"cat": ["a", {"var": "b"}]}')).toEqual({ cat: ['a', { var: 'b' }] });
    expect(expressionOf('{oops')).toBeNull();
  });
});

describe('sourceOf and expressionOfSource', () => {
  const known = new Set(['application.title', 'answers.place']);
  it('reads a known path as a source and anything else as an expression', () => {
    expect(sourceOf(undefined, known)).toEqual({ source: '', expr: '' });
    expect(sourceOf({ var: 'application.title' }, known)).toEqual({ source: 'application.title', expr: '' });
    expect(sourceOf({ var: 'answers.other' }, known)).toEqual({ source: EXPRESSION, expr: 'answers.other' });
    expect(sourceOf({ cat: ['a'] }, known)).toEqual({ source: EXPRESSION, expr: '{"cat":["a"]}' });
  });
  it('gives the stored expression of a field', () => {
    expect(expressionOfSource({ source: '', expr: '' })).toBeUndefined();
    expect(expressionOfSource({ source: 'answers.place', expr: '' })).toEqual({ var: 'answers.place' });
    expect(expressionOfSource({ source: EXPRESSION, expr: '{"cat":["a"]}' })).toEqual({ cat: ['a'] });
    expect(expressionOfSource({ source: EXPRESSION, expr: '' })).toBeNull();
    expect(expressionOfSource({ source: EXPRESSION, expr: '{oops' })).toBeNull();
  });
});

describe('mappingSlots', () => {
  const texts = {
    date: 'Datum',
    rows: 'Zeilen',
    column: (l: string) => `Spalte ${l}`,
    total: 'Summe',
    text: 'Text',
    signature: (r: string) => `Unterschrift ${r}`,
  };
  it('labels each slot with its section', () => {
    const form = {
      sections: [
        { kind: 'fields', title: null, fields: [{ label: 'Ort', kind: 'text' }], columns: [], total: null, rows: [] },
        { kind: 'table', title: 'T', fields: [], columns: [{ key: 'n', label: 'Nr.' }], total: null, rows: [] },
        { kind: 'sums', title: 'S', fields: [], columns: [], total: null, rows: [{ label: 'Quote', style: null }] },
        { kind: 'text', title: null, fields: [], columns: [], total: null, rows: [] },
      ],
      signatures: [],
      slots: ['date', 's0.f0', 's0.f9', 's1.rows', 's1.c.n', 's1.c.x', 's1.total', 's2.r0', 's2.r5', 's3.body', 'g0.name', 's9.f0'],
    } as const;
    expect(mappingSlots(form as never, texts).map((s) => s.label)).toEqual([
      'Datum',
      'Ort',
      's0.f9',
      'T › Zeilen',
      'T › Spalte Nr.',
      'T › Spalte x',
      'T › Summe',
      'S › Quote',
      'S › s2.r5',
      'Text',
      'Unterschrift ',
      'Datum',
    ]);
  });
});
