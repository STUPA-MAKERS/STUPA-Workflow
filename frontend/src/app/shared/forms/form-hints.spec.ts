import type { FormFieldDef } from '@core/api/models';
import { fillHint, hintText } from './form-hints';

const FIELDS: readonly FormFieldDef[] = [
  { key: 'title', type: 'text', label: { de: 'Titel' } },
  { key: 'people', type: 'number', label: { de: 'Personen' } },
  { key: 'budget', type: 'currency', label: { de: 'Budget' } },
  { key: 'agreed', type: 'checkbox', label: { de: 'Zugestimmt' } },
  { key: 'costs', type: 'positions', label: { de: 'Kosten' } },
];

/** (spec 003010) */
describe('form hints', () => {
  it('reads the text of a hint in the language of the form, else nothing', () => {
    expect(hintText({ below: { de: ' Bitte prüfen ', en: 'Check' } }, 'below', 'de')).toBe('Bitte prüfen');
    expect(hintText(undefined, 'below', 'de')).toBe('');
  });

  it('shows nothing for an empty text', () => {
    expect(fillHint('', FIELDS, {}, 'de-DE')).toBe('');
  });

  it('fills text, number, money and the values of the caller', () => {
    const data = { title: 'Sommerfest', people: 1200, budget: 15.5 };
    const text = fillHint('{title} {people} {budget} {noOffersSwitch}', FIELDS, data, 'de-DE', {
      noOffersSwitch: 'Keine Angebote',
    });
    expect(text).toBe('Sommerfest 1.200 15,50 € Keine Angebote');
  });

  it('inserts nothing for an unknown key, an empty value, a bad number or another kind of value', () => {
    const data = { title: '', people: Number.NaN, agreed: true, budget: 'x' };
    expect(fillHint('[{nope}][{title}][{people}][{agreed}][{budget}]', FIELDS, data, 'de-DE')).toBe('[][][][][]');
  });

  it('inserts nothing for a list of positions without a sum', () => {
    expect(fillHint('[{costs}]', FIELDS, {}, 'de-DE')).toBe('[]');
  });
});
