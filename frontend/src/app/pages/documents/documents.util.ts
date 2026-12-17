import {
  type DocumentItem,
  type DocumentOrigin,
  type DocumentSignature,
  type DocumentVersion,
  typeLabel,
} from '@core/api/documents.service';
import type { TranslationKey } from '@core/i18n/translations';
import { dayMonthYear } from '@shared/date-format';
import type { Action, ListRow, StatusKind } from '@stupa-makers/ui-kit';
import { LINK_KIND_LABEL } from '../../features/todos/todos.util';
import type { TodoLinkKind } from '@core/api/todos.service';

type Translate = (key: TranslationKey) => string;

/** The words of the state of a signature (rule 000041 of STUPA-MAKERS/templates). */
export const SIGNATURE_LABEL: Readonly<Record<DocumentSignature, TranslationKey>> = {
  signed: 'documents.signature.signed',
  valid: 'documents.signature.valid',
  invalid: 'documents.signature.invalid',
  unknown_key: 'documents.signature.unknownKey',
  absent: 'documents.signature.absent',
};

/** The tone of the state of a signature. */
export const SIGNATURE_TONE: Readonly<Record<DocumentSignature, StatusKind>> = {
  signed: 'accent',
  valid: 'accent',
  invalid: 'error',
  unknown_key: 'warn',
  absent: 'muted',
};

/** The label and the colour of a signature (spec 003475). */
export interface SignatureStatus {
  readonly label: string;
  readonly kind: StatusKind;
}

/** The number of key characters that a signature shows (spec 003475). */
export const KEY_CHARS = 8;

/**
 * A signature with a stored key shows the first 8 characters of its key: `accent` for the key
 * of the platform, `neutral` for another key. Each other state keeps its words (spec 003475).
 */
export const signatureStatus = (
  state: DocumentSignature,
  key: string | null | undefined,
  own: boolean | undefined,
  t: Translate,
): SignatureStatus =>
  (state === 'signed' || state === 'valid') && key
    ? { label: key.slice(0, KEY_CHARS), kind: own ? 'accent' : 'neutral' }
    : { label: t(SIGNATURE_LABEL[state]), kind: SIGNATURE_TONE[state] };

/** The words of how a version came. */
export const ORIGIN_LABEL: Readonly<Record<DocumentOrigin, TranslationKey>> = {
  generated: 'documents.origin.generated',
  uploaded: 'documents.origin.uploaded',
  paperless: 'documents.origin.paperless',
};

/** The words of where the read of an upload found its facts (spec 003332). */
export const READ_SOURCE_LABEL: Readonly<
  Record<NonNullable<DocumentVersion['readSource']>, TranslationKey>
> = {
  attachment: 'documents.read.attachment',
  markers: 'documents.read.markers',
  none: 'documents.read.none',
};

/** The pages of the elements of a document; a kind without a page shows as text. */
const SOURCE_PAGE: Readonly<Record<string, string>> = {
  application: '/applications',
  order: '/orders',
  event: '/events',
};

/** The name of a document: its title, else the name of its element, else its ID, else its number. */
export const documentTitle = (doc: DocumentItem): string =>
  doc.title || (doc.from ? doc.fromTitle : '') || doc.type || doc.number;

/** The words of the kind of the element of a document; empty for a kind the app does not know. */
export function sourceLabel(doc: DocumentItem, t: Translate): string {
  const kind = doc.from?.kind as TodoLinkKind | undefined;
  return kind && kind in LINK_KIND_LABEL ? t(LINK_KIND_LABEL[kind]) : '';
}

/** The route of the element of a document, when its kind has a page. */
export function sourcePage(doc: DocumentItem): readonly string[] | undefined {
  const page = doc.from ? SOURCE_PAGE[doc.from.kind] : undefined;
  return page && doc.from ? [page, doc.from.id] : undefined;
}

/**
 * One row of the list of the tab (spec 003313): the number, the title, the ID with the title of
 * the type (spec 003420), the
 * correspondent and the date; a document of an element also names its element.
 */
export function documentRow(doc: DocumentItem, locale: string, t: Translate): ListRow {
  const title = documentTitle(doc);
  return {
    id: doc.id,
    title,
    meta: [
      title === doc.number ? '' : doc.number,
      typeLabel(doc.typeTitle, doc.type),
      doc.correspondent ?? '',
      doc.from ? doc.fromTitle || sourceLabel(doc, t) : '',
    ].filter((part, index, parts): part is string => !!part && part !== title && parts.indexOf(part) === index),
    trailing: dayMonthYear(doc.date, locale) || undefined,
    link: { commands: ['/documents', doc.id] },
  };
}

/**
 * The actions of a document, for its detail and for its row (spec github.com/STUPA-MAKERS/ui-kit:003405):
 * Öffnen, Herunterladen, Umbenennen for `org.document.manage`, Löschen when the person can delete it.
 */
export function documentActions(doc: DocumentItem, t: Translate, pdfUrl: string): readonly Action[] {
  const read: readonly Action[] = [
    { key: 'open', label: t('documents.detail.open'), icon: 'ext', priority: 'head' },
    { key: 'download', label: t('documents.detail.download'), icon: 'download', priority: 'menu', href: pdfUrl },
  ];
  const manage: readonly Action[] = doc.canManage
    ? [{ key: 'rename', label: t('documents.detail.rename'), icon: 'edit', priority: 'menu' }]
    : [];
  const remove: readonly Action[] = doc.canDelete
    ? [{ key: 'delete', label: t('action.delete'), icon: 'trash', kind: 'danger', priority: 'menu' }]
    : [];
  return [...read, ...manage, ...remove];
}

/** The actions of a document that its row shows: Herunterladen and Löschen (spec 003404). */
const ROW_ACTIONS: ReadonlySet<string> = new Set(['download', 'delete']);

/** The entries of the ⋮ of a document row (spec 003404). */
export const documentRowActions = (doc: DocumentItem, t: Translate, pdfUrl: string): readonly Action[] =>
  documentActions(doc, t, pdfUrl).filter((a) => ROW_ACTIONS.has(a.key));
