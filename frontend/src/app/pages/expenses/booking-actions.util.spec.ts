import { bookingActions, transferActions, type BookingActionFacts } from './booking-actions.util';

const t = (key: string): string => key;
const ids = (sections: readonly { readonly items: readonly { readonly id: string }[] }[]): string[] =>
  sections.flatMap((s) => s.items.map((i) => i.id));
const all: BookingActionFacts = { isSub: false, canDuplicate: true, canChange: true, hasInvoiceFile: true };

/** One function gives the row and the detail of a booking their actions (spec 003432). */
describe('bookingActions', () => {
  it('lists every action for a booker in an open year', () => {
    const sections = bookingActions(all, t);
    expect(ids(sections)).toEqual(['duplicate', 'sub', 'file', 'delete']);
    expect(sections[1].items[0]).toEqual({ id: 'delete', label: 'action.delete', icon: 'trash', danger: true });
  });

  it('keeps a closed year to Duplizieren and the receipt', () => {
    expect(ids(bookingActions({ ...all, canChange: false }, t))).toEqual(['duplicate', 'file']);
  });

  it('gives a sub-booking neither Duplizieren nor a new sub-booking', () => {
    expect(ids(bookingActions({ ...all, isSub: true }, t))).toEqual(['file', 'delete']);
  });

  it('gives a reader without a receipt nothing', () => {
    expect(bookingActions({ isSub: false, canDuplicate: false, canChange: false, hasInvoiceFile: false }, t)).toEqual([]);
  });
});

describe('transferActions', () => {
  it('has only Löschen, and only with the right', () => {
    expect(ids(transferActions(true, t))).toEqual(['delete']);
    expect(transferActions(false, t)).toEqual([]);
  });
});
