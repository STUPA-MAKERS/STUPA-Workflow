import { documentItem } from '../../../testing/document-fixtures';
import { documentRow, documentTitle, sourceLabel, sourcePage } from './documents.util';

const t = (key: string): string => key;

describe('documents.util', () => {
  it('names a document by its title, its type or its number', () => {
    expect(documentTitle(documentItem())).toBe('Ausgabe Handkasse');
    expect(documentTitle(documentItem({ title: null }))).toBe('Antrag Sommerfest');
    expect(documentTitle(documentItem({ title: null, from: null }))).toBe('VS-FIN-KAS-01');
    expect(documentTitle(documentItem({ title: null, fromTitle: null }))).toBe('VS-FIN-KAS-01');
    expect(documentTitle(documentItem({ title: null, type: null, from: null }))).toBe('D-7K3QX9MD');
  });

  it('names the kind of the element and its page', () => {
    expect(sourceLabel(documentItem(), t)).toBe('todos.linkKind.application');
    expect(sourceLabel(documentItem({ from: null }), t)).toBe('');
    expect(sourceLabel(documentItem({ from: { kind: 'other', id: 'x' } }), t)).toBe('');
    expect(sourcePage(documentItem())).toEqual(['/applications', 'a-1']);
    expect(sourcePage(documentItem({ from: { kind: 'protocol', id: 'p' } }))).toBeUndefined();
    expect(sourcePage(documentItem({ from: null }))).toBeUndefined();
  });

  it('builds a row of the list', () => {
    expect(documentRow(documentItem({ correspondent: 'Kasse' }), 'de-DE', t)).toMatchObject({
      id: 'd-1',
      title: 'Ausgabe Handkasse',
      meta: ['D-7K3QX9MD', 'Ausgabe Handkasse (VS-FIN-KAS-01)', 'Kasse', 'Antrag Sommerfest'],
      trailing: '02.12.2026',
      link: { commands: ['/documents', 'd-1'] },
    });
    expect(
      documentRow(documentItem({ type: null, from: null, date: '' }), 'de-DE', t),
    ).toMatchObject({ meta: ['D-7K3QX9MD'], trailing: undefined });
    expect(documentRow(documentItem({ typeTitle: null }), 'de-DE', t).meta).toContain('VS-FIN-KAS-01');
    expect(documentRow(documentItem({ fromTitle: null }), 'de-DE', t).meta).toContain(
      'todos.linkKind.application',
    );
    expect(documentRow(documentItem({ title: null, type: null }), 'de-DE', t)).toMatchObject({
      title: 'Antrag Sommerfest',
      meta: ['D-7K3QX9MD'],
    });
  });
});
