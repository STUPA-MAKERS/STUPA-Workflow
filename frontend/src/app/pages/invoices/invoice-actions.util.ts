import type { RowMenuItem, RowMenuSection } from '@stupa-makers/ui-kit';
import type { TranslationKey } from '@core/i18n/translations';

type Translate = (key: TranslationKey) => string;

/** What decides the actions of an invoice, for its row and its detail (spec 003432). */
export interface InvoiceActionFacts {
  /** `org.finance.invoice.manage` or `org.finance.booking.manage`. */
  readonly canManage: boolean;
  readonly canBook: boolean;
  readonly isOpen: boolean;
  readonly hasFile: boolean;
}

/**
 * The actions of an invoice: the ⋮ menu of its row (spec 003432). The detail shows "Als
 * bezahlt markieren" as its main button and, on a wide screen, "Beleg öffnen" in its head,
 * so it leaves those ids out with `omit`.
 */
export function invoiceActions(
  facts: InvoiceActionFacts,
  t: Translate,
  omit: readonly string[] = [],
): readonly RowMenuSection[] {
  const paid: RowMenuItem = { id: 'paid', label: t('invoices.markPaid'), icon: 'check' };
  // "Buchung anlegen" also stands in the head menu of the detail (spec 001292).
  const book: RowMenuItem = { id: 'book', label: t('invoices.createBooking'), icon: 'plus' };
  const file: RowMenuItem = { id: 'file', label: t('invoices.openFile'), icon: 'file' };
  const items = [
    ...(facts.canManage && facts.isOpen ? [paid] : []),
    ...(facts.canBook ? [book] : []),
    ...(facts.hasFile ? [file] : []),
  ].filter((item) => !omit.includes(item.id));
  const remove: RowMenuSection = {
    items: [{ id: 'delete', label: t('action.delete'), icon: 'trash', danger: true }],
  };
  return [...(items.length ? [{ items }] : []), ...(facts.canManage ? [remove] : [])];
}
