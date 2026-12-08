import { expressionOf, expressionText } from './documents-admin.util';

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
