import type { FieldDef, RepeatFieldDef } from '@stupa-makers/ui-kit';
import { FORM_CONTENT } from '../../../../testing/document-fixtures';
import { assignmentForm, editorForm } from './documents-admin.form';
import { formValue } from './documents-admin.util';

const t = (key: string, params?: Readonly<Record<string, string | number>>): string =>
  params ? `${key}:${Object.values(params).join(',')}` : key;

const fieldKeys = (fields: readonly FieldDef[]): string[] => fields.map((f) => f.key);

describe('documents-admin.form', () => {
  it('builds the editor of a form with each section by its kind', () => {
    const form = editorForm(formValue({ key: 'K' }, FORM_CONTENT), t);
    expect(form.sections.map((s) => [s.key, s.label])).toEqual([
      ['head', undefined],
      ['s0', 'admin.documents.section:1'],
      ['s1', 'admin.documents.section:2'],
      ['s2', 'admin.documents.section:3'],
      ['s3', 'admin.documents.section:4'],
      ['add', undefined],
      ['signatures', 'admin.documents.signatures'],
    ]);
    expect(fieldKeys(form.sections[0]!.fields)).toEqual(['key', 'edition', 'title', 'active']);
    expect(fieldKeys(form.sections[1]!.fields)).toEqual([
      's0.tools',
      's0.kind',
      's0.title',
      's0.rows',
    ]);
    expect(fieldKeys((form.sections[1]!.fields[3] as RepeatFieldDef).fields)).toEqual([
      'label',
      'kind',
      'options',
      'groups',
      'between',
      'after',
      'kinds',
      'format',
      'pattern',
      'patternError',
      'required',
    ]);
    expect(fieldKeys(form.sections[2]!.fields)).toEqual([
      's1.tools',
      's1.kind',
      's1.title',
      's1.columns',
      's1.total',
      's1.emptyRows',
    ]);
    expect(fieldKeys(form.sections[3]!.fields)).toEqual([
      's2.tools',
      's2.kind',
      's2.title',
      's2.sums',
    ]);
    expect(fieldKeys(form.sections[4]!.fields)).toEqual([
      's3.tools',
      's3.kind',
      's3.title',
      's3.body',
    ]);
    expect(fieldKeys(form.sections[6]!.fields)).toEqual([
      'g0.tools',
      'g0.role',
      'g0.statement',
      '__addSignature',
    ]);
    expect(form.sections[1]!.fields[1]).toMatchObject({
      options: expect.arrayContaining([{ value: 'table', label: 'admin.documents.kind.table' }]),
    });
  });

  it('builds an empty editor and treats a section without kind as fields', () => {
    const form = editorForm({ 's0.kind': '' }, t);
    expect(form.sections.map((s) => s.key)).toEqual(['head', 's0', 'add', 'signatures']);
    expect(fieldKeys(form.sections[1]!.fields)).toContain('s0.rows');
    expect(fieldKeys(form.sections[3]!.fields)).toEqual(['__addSignature']);
  });

  it('builds the editor of an assignment, for the protocol with its first page', () => {
    const plain = assignmentForm(false, t);
    expect(plain.sections.map((s) => s.key)).toEqual(['head']);
    expect(plain.sections[0]!.fields.every((f) => !f.required)).toBe(true);
    const protocol = assignmentForm(true, t);
    expect(protocol.sections.map((s) => s.key)).toEqual(['head', 'firstPage', 'signatures']);
    const sections = protocol.sections[1]!.fields[0] as RepeatFieldDef;
    expect(fieldKeys(sections.fields)).toEqual(['title', 'rows']);
    expect(fieldKeys((sections.fields[1] as RepeatFieldDef).fields)).toEqual(['label', 'fact']);
    const signatures = protocol.sections[2]!.fields[0] as RepeatFieldDef;
    expect(signatures.max).toBe(6);
    expect(fieldKeys(signatures.fields)).toEqual(['role', 'statement', 'signer']);
    expect(
      (signatures.fields[2] as { options: readonly { value: string }[] }).options.map(
        (o) => o.value,
      ),
    ).toEqual(['none', 'keepers', 'chair']);
  });
});
