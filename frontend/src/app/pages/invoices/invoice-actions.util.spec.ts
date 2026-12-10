import { invoiceActions, type InvoiceActionFacts } from './invoice-actions.util';

const t = (key: string): string => key;
const ids = (sections: readonly { readonly items: readonly { readonly id: string }[] }[]): string[] =>
  sections.flatMap((s) => s.items.map((i) => i.id));
const all: InvoiceActionFacts = { canManage: true, canBook: true, isOpen: true, hasFile: true };

/** One function gives the row and the detail of an invoice their actions (spec 003432). */
describe('invoiceActions', () => {
  it('lists every action of an open invoice with a file', () => {
    expect(ids(invoiceActions(all, t))).toEqual(['paid', 'book', 'file', 'delete']);
  });

  it('leaves out the omitted ids of the detail', () => {
    expect(ids(invoiceActions(all, t, ['paid', 'file']))).toEqual(['book', 'delete']);
  });

  it('offers no payment for a paid invoice and no receipt without a file', () => {
    expect(ids(invoiceActions({ ...all, isOpen: false, hasFile: false }, t))).toEqual(['book', 'delete']);
  });

  it('gives a reader only the receipt', () => {
    expect(ids(invoiceActions({ ...all, canManage: false, canBook: false }, t))).toEqual(['file']);
    expect(invoiceActions({ canManage: false, canBook: false, isOpen: true, hasFile: false }, t)).toEqual([]);
  });
});
