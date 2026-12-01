import { PLACEHOLDER_LIST, textBody, unknownPlaceholders } from './booking-texts';

describe('booking texts (spec 003243)', () => {
  it('finds the names that are no placeholder', () => {
    expect(unknownPlaceholders('Ticket {code} – {event}')).toEqual([]);
    expect(unknownPlaceholders('{name} {code} {name} {}')).toEqual(['', 'name']);
  });

  it('lists the placeholders and trims the body', () => {
    expect(PLACEHOLDER_LIST).toBe('{event}, {code}, {id}, {reference}');
    expect(textBody('  Ticket {code} ')).toBe('Ticket {code}');
    expect(textBody('   ')).toBeNull();
  });
});
