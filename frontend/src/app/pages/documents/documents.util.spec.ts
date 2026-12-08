import { documentItem } from '../../../testing/document-fixtures';
import { documentRow, documentTitle, sourceLabel } from './documents.util';

const t = (key: string): string => key;

describe('documents.util', () => {
  it('names a document by its title, its type or its number', () => {
    expect(documentTitle(documentItem())).toBe('Ausgabe Handkasse');
    expect(documentTitle(documentItem({ title: null }))).toBe('VS-FIN-KAS-01');
    expect(documentTitle(documentItem({ title: null, type: null }))).toBe('D-7K3QX9MD');
  });

  it('names the kind of the source', () => {
    expect(sourceLabel(documentItem(), t)).toBe('todos.linkKind.application');
    expect(sourceLabel(documentItem({ from: null }), t)).toBe('');
    expect(sourceLabel(documentItem({ from: { kind: 'other', id: 'x' } }), t)).toBe('');
  });

  it('builds a row of the list', () => {
    expect(documentRow(documentItem(), 'de-DE', t)).toMatchObject({
      id: 'd-1',
      title: 'Ausgabe Handkasse',
      meta: ['D-7K3QX9MD', 'VS-FIN-KAS-01 2026-12.1', 'todos.linkKind.application'],
      trailing: '02.12.2026',
      link: { commands: ['/documents', 'd-1'] },
    });
    expect(
      documentRow(documentItem({ type: null, from: null, updatedAt: '' }), 'de-DE', t),
    ).toMatchObject({ meta: ['D-7K3QX9MD', 'documents.page.unassigned'], trailing: undefined });
    expect(documentRow(documentItem({ title: null, type: null }), 'de-DE', t).meta).toEqual([
      'todos.linkKind.application',
    ]);
  });
});
