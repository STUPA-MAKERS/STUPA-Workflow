import type { DocumentItem, DocumentVersion } from '@core/api/documents.service';

/** A document of the tab "Dokumente", with the fields of `over`. */
export function documentItem(over: Partial<DocumentItem> = {}): DocumentItem {
  return {
    id: 'd-1',
    number: 'D-7K3QX9MD',
    type: 'VS-FIN-KAS-01',
    edition: '2026-12.1',
    title: 'Ausgabe Handkasse',
    correspondent: null,
    from: { kind: 'application', id: 'a-1' },
    variant: null,
    current: 2,
    origin: 'generated',
    signature: 'valid',
    createdAt: '2026-12-01T10:00:00Z',
    updatedAt: '2026-12-02T10:00:00Z',
    canManage: true,
    ...over,
  };
}

/** A version of a document, with the fields of `over`. */
export function documentVersion(over: Partial<DocumentVersion> = {}): DocumentVersion {
  return {
    number: 1,
    origin: 'generated',
    size: 1200,
    signature: 'valid',
    readSource: null,
    readDate: null,
    createdAt: '2026-12-01T10:00:00Z',
    current: false,
    ...over,
  };
}
