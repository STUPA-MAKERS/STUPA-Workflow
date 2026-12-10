import { FORM_CONTENT, documentAssignment } from '../../../../testing/document-fixtures';
import {
  assignmentChange,
  assignmentValue,
  contentOf,
  countOf,
  formChange,
  formErrorField,
  formValue,
  headOf,
  missingHead,
  moved,
  protocolOf,
  protocolValue,
  without,
} from './documents-admin.util';

const HEAD = { key: 'K', edition: 'E', title: 'T', active: true };

describe('documents-admin.util', () => {
  it('writes a form as a flat value and reads it back', () => {
    const value = formValue(HEAD, FORM_CONTENT);
    expect(value).toMatchObject({
      key: 'K',
      's0.kind': 'fields',
      's0.title': 'Angaben',
      's1.kind': 'table',
      's1.emptyRows': 3,
      's2.kind': 'sums',
      's3.body': 'Bitte **vollständig** ausfüllen.',
      'g0.role': 'Kassenwart',
    });
    expect((value['s0.rows'] as readonly Record<string, unknown>[])[3]).toEqual({
      label: 'Art',
      kind: 'choice',
      options: 'Bar, Karte',
      groups: '',
      between: '',
      after: '',
      kinds: [],
      required: false,
      format: '',
      pattern: '',
      patternError: '',
    });
    expect((value['s0.rows'] as readonly Record<string, unknown>[])[4]).toMatchObject({
      groups: '4 4',
      between: '-',
    });
    expect(countOf(value, 's', 'kind')).toBe(4);
    expect(countOf(value, 'g', 'role')).toBe(1);
    expect(contentOf(value)).toEqual({
      sections: [
        {
          ...FORM_CONTENT.sections[0],
          rows: FORM_CONTENT.sections[0]!.rows!.map((row) =>
            row.value?.kind === 'boxes' ? { ...row, value: { ...row.value, after: null } } : row,
          ),
        },
        FORM_CONTENT.sections[1],
        FORM_CONTENT.sections[2],
        FORM_CONTENT.sections[3],
      ],
      signatures: FORM_CONTENT.signatures,
    });
    expect(formChange(value)).toEqual({
      key: 'K',
      edition: 'E',
      title: 'T',
      content: contentOf(value),
    });
  });

  it('reads a sparse value with defaults', () => {
    const content = contentOf({
      's0.kind': '',
      's0.rows': [{ label: ' A ', kind: '' }],
      's1.kind': 'table',
      's1.columns': [{ label: 'X', align: '', width: 'wide' }],
      's1.emptyRows': 99,
      's2.kind': 'table',
      's2.emptyRows': -1,
      's3.kind': 'sums',
      's3.sums': 'nope',
      'g0.role': null,
    });
    expect(content.sections[0]).toEqual({
      kind: 'fields',
      title: null,
      rows: [{ label: 'A', value: { kind: 'text' } }],
    });
    expect(content.sections[1]).toMatchObject({
      columns: [{ label: 'X', align: null, width: null }],
      emptyRows: 40,
    });
    expect(content.sections[2]).toMatchObject({ columns: [], total: null, emptyRows: 0 });
    expect(content.sections[3]).toEqual({ kind: 'sums', title: null, sums: [] });
    expect(content.signatures).toEqual([{ role: '', statement: null }]);
    expect(formValue({}, { sections: [{ kind: 'text' }], signatures: [] })).toMatchObject({
      's0.title': '',
      's0.rows': [],
      's0.columns': [],
      's0.sums': [],
      's0.emptyRows': 0,
      's0.body': '',
    });
  });

  it('writes and reads the format, the required mark and the kinds of elements', () => {
    const content = {
      sections: [
        {
          kind: 'fields' as const,
          title: null,
          rows: [
            { label: 'Telefon', required: true, format: { kind: 'phone' as const }, value: { kind: 'text' as const } },
            {
              label: 'Kürzel',
              format: { kind: 'pattern' as const, pattern: '[A-Z]{3}', error: 'Drei Großbuchstaben.' },
              value: { kind: 'text' as const },
            },
            { label: 'Antrag', value: { kind: 'element' as const, kinds: ['application' as const] } },
          ],
        },
        {
          kind: 'table' as const,
          title: null,
          columns: [{ label: 'Mail', align: null, width: null, format: { kind: 'email' as const } }],
          total: null,
          emptyRows: 0,
        },
        {
          kind: 'sums' as const,
          title: null,
          sums: [{ label: 'Summe', style: null, format: { kind: 'number' as const } }],
        },
      ],
      signatures: [],
    };
    const value = formValue(HEAD, content);
    expect((value['s0.rows'] as readonly Record<string, unknown>[])[1]).toMatchObject({
      format: 'pattern',
      pattern: '[A-Z]{3}',
      patternError: 'Drei Großbuchstaben.',
    });
    expect(contentOf(value)).toEqual(content);
  });

  it('drops the format of a row with another value kind than text', () => {
    const content = contentOf({
      's0.kind': 'fields',
      's0.rows': [{ label: 'IBAN', kind: 'iban', format: 'phone', required: 'yes' }],
    });
    expect(content.sections[0]!.rows).toEqual([{ label: 'IBAN', value: { kind: 'iban' } }]);
  });

  it('keeps the head and moves or removes an entry', () => {
    expect(headOf({ key: 'K', other: 1 })).toEqual({
      key: 'K',
      edition: '',
      title: '',
      active: true,
    });
    expect(headOf(HEAD)).toEqual(HEAD);
    expect(moved(['a', 'b', 'c'], 0, 2)).toEqual(['b', 'c', 'a']);
    expect(moved(['a', 'b', 'c'], 2, 0)).toEqual(['c', 'a', 'b']);
    const items = ['a'];
    expect(moved(items, 0, 1)).toBe(items);
    expect(moved(items, -1, 0)).toBe(items);
    expect(without(['a', 'b'], 0)).toEqual(['b']);
  });

  it('writes the protocol part and reads it back', () => {
    const protocol = {
      sections: [{ title: 'Sitzung', rows: [{ label: 'Gremium', fact: 'gremium' as const }] }],
      signatures: [
        { role: 'Protokoll', statement: null, signer: 'keepers' as const },
        { role: 'Vorsitz', statement: null, signer: 'chair' as const },
      ],
    };
    const value = protocolValue(protocol);
    expect(value).toEqual({
      sections: [{ title: 'Sitzung', rows: [{ label: 'Gremium', fact: 'gremium' }] }],
      signatures: [
        { role: 'Protokoll', statement: '', signer: 'keepers' },
        { role: 'Vorsitz', statement: '', signer: 'chair' },
      ],
    });
    expect(protocolOf(value)).toEqual(protocol);
    expect(protocolValue(null)).toEqual({ sections: [], signatures: [] });
    expect(
      protocolOf({
        sections: [{ title: '', rows: [{ label: 'X', fact: '' }] }],
        signatures: [
          { role: 'R', signer: 'x' },
          { role: 'V', signer: 'chair' },
        ],
      }),
    ).toEqual({
      sections: [{ title: null, rows: [{ label: 'X', fact: 'gremium' }] }],
      signatures: [
        { role: 'R', statement: null, signer: 'none' },
        { role: 'V', statement: null, signer: 'chair' },
      ],
    });
  });

  it('writes an assignment and checks all or none', () => {
    expect(assignmentValue(documentAssignment())).toEqual({
      key: 'VS-ANT-FOE-01',
      edition: '2026-12.1',
      title: 'Förderantrag',
    });
    const protocol = assignmentValue(
      documentAssignment({ kind: 'protocol', key: null, edition: null, title: null }),
    );
    expect(protocol).toEqual({ key: '', edition: '', title: '', sections: [], signatures: [] });
    expect(missingHead({ key: '', edition: '', title: '' })).toEqual([]);
    expect(missingHead({ key: 'K', edition: ' ', title: '' })).toEqual(['edition', 'title']);
    expect(missingHead({ key: 'K', edition: 'E', title: 'T' })).toEqual([]);
    expect(assignmentChange({ key: ' K ', edition: 'E', title: 'T' }, false)).toEqual({
      key: 'K',
      edition: 'E',
      title: 'T',
    });
    expect(assignmentChange(protocol, true)).toEqual({
      key: null,
      edition: null,
      title: null,
      protocol: { sections: [], signatures: [] },
    });
  });

  it('maps an error of the server to its field', () => {
    expect(formErrorField('content.sections.2.rows.0.label')).toBe('s2.kind');
    expect(formErrorField('content.signatures.1.role')).toBe('g1.role');
    expect(formErrorField('edition')).toBe('edition');
    expect(formErrorField('')).toBe('');
  });

  it('writes sparse rows and reads a head without values', () => {
    const value = formValue(
      {},
      {
        sections: [
          { kind: 'fields', rows: [{ label: 'A' } as never] },
          { kind: 'sums', sums: [{ label: 'S' } as never] },
        ],
        signatures: [],
      },
    );
    expect((value['s0.rows'] as readonly Record<string, unknown>[])[0]).toMatchObject({
      kind: 'text',
    });
    expect((value['s1.sums'] as readonly Record<string, unknown>[])[0]).toEqual({
      label: 'S',
      style: '',
      format: '',
      pattern: '',
      patternError: '',
    });
    expect(
      contentOf({ 's0.kind': 'sums', 's0.sums': [{ label: 'S', style: '' }] }).sections[0],
    ).toEqual({
      kind: 'sums',
      title: null,
      sums: [{ label: 'S', style: null }],
    });
    expect(headOf({})).toEqual({ key: '', edition: '', title: '', active: true });
    expect(protocolValue({ sections: [{ rows: [] }], signatures: [] })).toEqual({
      sections: [{ title: '', rows: [] }],
      signatures: [],
    });
  });
});
