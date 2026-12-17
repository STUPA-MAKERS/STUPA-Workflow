import type { RowMenuItem, RowMenuSection } from '@stupa-makers/ui-kit';
import type { TranslationKey } from '@core/i18n/translations';

type Translate = (key: TranslationKey) => string;

/** What decides the actions of a booking, for its row and its detail (spec 003432). */
export interface BookingActionFacts {
  readonly isSub: boolean;
  readonly canDuplicate: boolean;
  /** `org.finance.booking.manage` and the fiscal year of the booking is not closed. */
  readonly canChange: boolean;
  readonly hasInvoiceFile: boolean;
}

/** The actions of a booking: the ⋮ menu of its row and of its detail (spec 003432). */
export function bookingActions(facts: BookingActionFacts, t: Translate): readonly RowMenuSection[] {
  const duplicate: RowMenuItem = { id: 'duplicate', label: t('expenses.action.duplicate'), icon: 'copy' };
  const sub: RowMenuItem = { id: 'sub', label: t('expenses.sub.add'), icon: 'plus' };
  const file: RowMenuItem = { id: 'file', label: t('invoices.openFile'), icon: 'file' };
  const items: RowMenuItem[] = [
    ...(facts.canDuplicate && !facts.isSub ? [duplicate] : []),
    ...(facts.canChange && !facts.isSub ? [sub] : []),
    ...(facts.hasInvoiceFile ? [file] : []),
  ];
  return [...(items.length ? [{ items }] : []), ...(facts.canChange ? [deleteSection(t)] : [])];
}

/** The actions of a transfer: only Löschen (spec 003432). */
export function transferActions(canChange: boolean, t: Translate): readonly RowMenuSection[] {
  return canChange ? [deleteSection(t)] : [];
}

function deleteSection(t: Translate): RowMenuSection {
  return { items: [{ id: 'delete', label: t('action.delete'), icon: 'trash', danger: true }] };
}
