import type {
  DocumentItem,
  DocumentOrigin,
  DocumentSignature,
} from '@core/api/documents.service';
import type { TranslationKey } from '@core/i18n/translations';
import { dayMonthYear } from '@shared/date-format';
import type { ListRow, StatusKind } from '@stupa-makers/ui-kit';
import { LINK_KIND_LABEL } from '../../features/todos/todos.util';
import type { TodoLinkKind } from '@core/api/todos.service';

type Translate = (key: TranslationKey) => string;

/** The words of the state of a signature (rule 000041 of templates). */
export const SIGNATURE_LABEL: Readonly<Record<DocumentSignature, TranslationKey>> = {
  valid: 'documents.signature.valid',
  invalid: 'documents.signature.invalid',
  unknown_key: 'documents.signature.unknownKey',
  absent: 'documents.signature.absent',
};

/** The tone of the state of a signature. */
export const SIGNATURE_TONE: Readonly<Record<DocumentSignature, StatusKind>> = {
  valid: 'accent',
  invalid: 'error',
  unknown_key: 'warn',
  absent: 'muted',
};

/** The words of how a version came. */
export const ORIGIN_LABEL: Readonly<Record<DocumentOrigin, TranslationKey>> = {
  generated: 'documents.origin.generated',
  uploaded: 'documents.origin.uploaded',
};

/** The name of a document: its title, else its type, else its number. */
export const documentTitle = (doc: DocumentItem): string => doc.title || doc.type || doc.number;

/** The words of the kind of the source of a document; empty for a kind the app does not know. */
export function sourceLabel(doc: DocumentItem, t: Translate): string {
  const kind = doc.from?.kind as TodoLinkKind | undefined;
  return kind && kind in LINK_KIND_LABEL ? t(LINK_KIND_LABEL[kind]) : '';
}

/** One row of the list of the tab. */
export function documentRow(doc: DocumentItem, locale: string, t: Translate): ListRow {
  const type = doc.type ? [doc.type, doc.edition].filter(Boolean).join(' ') : '';
  const title = documentTitle(doc);
  return {
    id: doc.id,
    title,
    meta: [title === doc.number ? '' : doc.number, type, sourceLabel(doc, t) || t('documents.page.unassigned')].filter(
      (part): part is string => !!part,
    ),
    trailing: dayMonthYear(doc.updatedAt, locale) || undefined,
    link: { commands: ['/documents', doc.id] },
  };
}
