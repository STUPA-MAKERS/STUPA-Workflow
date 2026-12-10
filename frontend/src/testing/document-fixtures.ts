import type {
  DocumentAssignment,
  DocumentForm,
  DocumentItem,
  DocumentVersion,
  FormContent,
} from '@core/api/documents.service';

/** A document of the tab "Dokumente", with the fields of `over`. */
export function documentItem(over: Partial<DocumentItem> = {}): DocumentItem {
  return {
    id: 'd-1',
    number: 'D-7K3QX9MD',
    format: 'form',
    type: 'VS-FIN-KAS-01',
    typeTitle: 'Ausgabe Handkasse',
    edition: '2026-12.1',
    title: 'Ausgabe Handkasse',
    correspondent: null,
    from: { kind: 'application', id: 'a-1' },
    fromTitle: 'Antrag Sommerfest',
    variant: null,
    current: 2,
    origin: 'generated',
    signature: 'signed',
    date: '2026-12-02',
    createdAt: '2026-12-01T10:00:00Z',
    updatedAt: '2026-12-02T10:00:00Z',
    canManage: true,
    canDelete: false,
    ...over,
  };
}

/** A version of a document, with the fields of `over`. */
export function documentVersion(over: Partial<DocumentVersion> = {}): DocumentVersion {
  return {
    number: 1,
    origin: 'generated',
    size: 1200,
    signature: 'signed',
    edition: '2026-12.1',
    readSource: null,
    readDate: null,
    fields: [],
    printedVersion: null,
    pages: [],
    scanState: null,
    scanFields: [],
    createdBy: 'Ada Admin',
    createdAt: '2026-12-01T10:00:00Z',
    current: false,
    ...over,
  };
}

/** The content of a document form with one section of each kind and one signature field. */
export const FORM_CONTENT: FormContent = {
  sections: [
    {
      kind: 'fields',
      title: 'Angaben',
      rows: [
        { label: 'Name', value: { kind: 'text' } },
        { label: 'Betrag', value: { kind: 'amount' } },
        { label: 'Am', value: { kind: 'date' } },
        { label: 'Art', value: { kind: 'choice', options: ['Bar', 'Karte'] } },
        { label: 'Matrikel', value: { kind: 'boxes', groups: [4, 4], between: '-', after: null } },
      ],
    },
    {
      kind: 'table',
      title: 'Posten',
      columns: [
        { label: 'Was', align: null, width: null },
        { label: 'Betrag', align: 'right', width: 30 },
      ],
      total: 'Summe',
      emptyRows: 3,
    },
    { kind: 'sums', title: null, sums: [{ label: 'Gesamt', style: 'total' }] },
    { kind: 'text', title: 'Hinweis', body: 'Bitte **vollständig** ausfüllen.' },
  ],
  signatures: [{ role: 'Kassenwart', statement: 'Geprüft' }],
};

/** A document form, with the fields of `over`. */
export function documentForm(over: Partial<DocumentForm> = {}): DocumentForm {
  return {
    id: 'f-1',
    key: 'VS-FIN-KAS-01',
    edition: '2026-12.1',
    title: 'Ausgabe Handkasse',
    content: FORM_CONTENT,
    active: true,
    revision: 3,
    updatedAt: '2026-12-01T10:00:00Z',
    ...over,
  };
}

/** An assignment, with the fields of `over`. */
export function documentAssignment(over: Partial<DocumentAssignment> = {}): DocumentAssignment {
  return {
    typeId: 't-1',
    kind: 'application',
    applicationTypeId: 'at-1',
    name: 'Förderantrag',
    key: 'VS-ANT-FOE-01',
    edition: '2026-12.1',
    title: 'Förderantrag',
    protocol: null,
    revision: 1,
    ...over,
  };
}
