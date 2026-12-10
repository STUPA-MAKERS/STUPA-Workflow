/**
 * The kit forms of the editors of the page /admin/documents: the editor of a document form
 * (spec 003338, 003339) and the editor of an assignment (spec 003311, 003349, 003350).
 * The field keys are the flat keys of `documents-admin.util.ts`.
 */
import {
  ELEMENT_KINDS,
  FORMAT_KINDS,
  PROTOCOL_FACTS,
  SECTION_KINDS,
  type SectionKind,
  VALUE_KINDS,
} from '@core/api/documents.service';
import type { FieldDef, FormDef, FormSection } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import { MAX_EMPTY_ROWS, MAX_SIGNATURES, countOf } from './documents-admin.util';

/** The translation of the page. */
type Translate = (key: string, params?: Readonly<Record<string, string | number>>) => string;

const ALIGNS = ['left', 'right'] as const;
/** The settings of a row that only one value kind uses (spec 003340). */
const CHOICE = { field: 'kind', values: ['choice'] } as const;
const BOXES = { field: 'kind', values: ['boxes'] } as const;
const TEXT = { field: 'kind', values: ['text'] } as const;
const ELEMENT = { field: 'kind', values: ['element'] } as const;
const PATTERN = { field: 'format', values: ['pattern'] } as const;
const SUM_STYLES = ['row', 'result', 'total'] as const;

function options(values: readonly string[], prefix: string, t: Translate) {
  return values.map((value) => ({ value, label: t(`${prefix}.${value}`) }));
}

/**
 * The format of a text value with the regular expression and the error text of the kind
 * `pattern` (spec 003423). `when` shows the format only for a row with the value kind text.
 */
function formatFields(t: Translate, when?: typeof TEXT): readonly FieldDef[] {
  return [
    {
      key: 'format',
      kind: 'select',
      label: t('admin.documents.field.format'),
      width: 'half',
      options: options(FORMAT_KINDS, 'admin.documents.format', t),
      ...(when ? { shownWhen: when } : {}),
    },
    {
      key: 'pattern',
      kind: 'text',
      label: t('admin.documents.field.pattern'),
      required: true,
      maxLength: 500,
      width: 'half',
      shownWhen: PATTERN,
    },
    {
      key: 'patternError',
      kind: 'text',
      label: t('admin.documents.field.patternError'),
      required: true,
      maxLength: 200,
      shownWhen: PATTERN,
    },
  ];
}

/** The ID, the edition and the title of a form or an assignment (rule 000040 of templates). */
function headFields(t: Translate, required: boolean): readonly FieldDef[] {
  return [
    {
      key: 'key',
      kind: 'text',
      label: t('admin.documents.field.key'),
      required,
      maxLength: 40,
      width: 'half',
    },
    {
      key: 'edition',
      kind: 'text',
      label: t('admin.documents.field.edition'),
      required,
      maxLength: 20,
      width: 'half',
    },
    {
      key: 'title',
      kind: 'text',
      label: t('admin.documents.field.title'),
      required,
      maxLength: 40,
    },
  ];
}

function kindFields(i: number, kind: SectionKind, t: Translate): readonly FieldDef[] {
  switch (kind) {
    case 'fields':
      return [
        {
          key: `s${i}.rows`,
          kind: 'repeat',
          label: t('admin.documents.field.rows'),
          addLabel: t('admin.documents.addRow'),
          fields: [
            {
              key: 'label',
              kind: 'text',
              label: t('admin.documents.field.label'),
              required: true,
              width: 'half',
            },
            {
              key: 'kind',
              kind: 'select',
              label: t('admin.documents.field.valueKind'),
              required: true,
              width: 'half',
              options: options(VALUE_KINDS, 'admin.documents.value', t),
            },
            {
              key: 'options',
              kind: 'text',
              label: t('admin.documents.field.options'),
              required: true,
              shownWhen: CHOICE,
            },
            {
              key: 'groups',
              kind: 'text',
              label: t('admin.documents.field.groups'),
              required: true,
              width: 'half',
              shownWhen: BOXES,
            },
            {
              key: 'between',
              kind: 'text',
              label: t('admin.documents.field.between'),
              width: 'half',
              shownWhen: BOXES,
            },
            {
              key: 'after',
              kind: 'text',
              label: t('admin.documents.field.after'),
              shownWhen: BOXES,
            },
            {
              key: 'kinds',
              kind: 'multi-select',
              label: t('admin.documents.field.elementKinds'),
              required: true,
              shownWhen: ELEMENT,
              options: options(ELEMENT_KINDS, 'todos.linkKind', t),
            },
            ...formatFields(t, TEXT),
            { key: 'required', kind: 'switch', label: t('admin.documents.field.required') },
          ],
        },
      ];
    case 'table':
      return [
        {
          key: `s${i}.columns`,
          kind: 'repeat',
          label: t('admin.documents.field.columns'),
          addLabel: t('admin.documents.addColumn'),
          min: 1,
          fields: [
            { key: 'label', kind: 'text', label: t('admin.documents.field.label'), required: true },
            {
              key: 'align',
              kind: 'select',
              label: t('admin.documents.field.align'),
              width: 'half',
              options: options(ALIGNS, 'admin.documents.align', t),
            },
            {
              key: 'width',
              kind: 'number',
              label: t('admin.documents.field.width'),
              min: 1,
              width: 'half',
            },
            ...formatFields(t),
          ],
        },
        {
          key: `s${i}.total`,
          kind: 'text',
          label: t('admin.documents.field.total'),
          width: 'half',
        },
        {
          key: `s${i}.emptyRows`,
          kind: 'number',
          label: t('admin.documents.field.emptyRows'),
          min: 0,
          max: MAX_EMPTY_ROWS,
          step: 1,
          width: 'half',
        },
      ];
    case 'sums':
      return [
        {
          key: `s${i}.sums`,
          kind: 'repeat',
          label: t('admin.documents.field.sums'),
          addLabel: t('admin.documents.addRow'),
          fields: [
            {
              key: 'label',
              kind: 'text',
              label: t('admin.documents.field.label'),
              required: true,
              width: 'half',
            },
            {
              key: 'style',
              kind: 'select',
              label: t('admin.documents.field.style'),
              width: 'half',
              options: options(SUM_STYLES, 'admin.documents.style', t),
            },
            ...formatFields(t),
          ],
        },
      ];
    case 'text':
      return [
        {
          key: `s${i}.body`,
          kind: 'markdown',
          label: t('admin.documents.field.body'),
          required: true,
        },
      ];
  }
}

function sectionForm(value: FormValue, i: number, t: Translate): FormSection {
  const kind = String(value[`s${i}.kind`] || 'fields') as SectionKind;
  return {
    key: `s${i}`,
    label: t('admin.documents.section', { n: i + 1 }),
    fields: [
      { key: `s${i}.tools`, kind: 'slot', label: t('admin.documents.section', { n: i + 1 }) },
      {
        key: `s${i}.kind`,
        kind: 'select',
        label: t('admin.documents.field.sectionKind'),
        required: true,
        width: 'half',
        options: options(SECTION_KINDS, 'admin.documents.kind', t),
      },
      {
        key: `s${i}.title`,
        kind: 'text',
        label: t('admin.documents.field.sectionTitle'),
        width: 'half',
      },
      ...kindFields(i, kind, t),
    ],
  };
}

function signatureFields(k: number, t: Translate): readonly FieldDef[] {
  return [
    { key: `g${k}.tools`, kind: 'slot', label: t('admin.documents.signature', { n: k + 1 }) },
    {
      key: `g${k}.role`,
      kind: 'text',
      label: t('admin.documents.field.role'),
      required: true,
      width: 'half',
    },
    {
      key: `g${k}.statement`,
      kind: 'text',
      label: t('admin.documents.field.statement'),
      width: 'half',
    },
  ];
}

/** The editor of a document form for the flat value (spec 003338, 003339). */
export function editorForm(value: FormValue, t: Translate): FormDef {
  const sections = countOf(value, 's', 'kind');
  const signatures = countOf(value, 'g', 'role');
  return {
    sections: [
      {
        key: 'head',
        fields: [
          ...headFields(t, true),
          { key: 'active', kind: 'switch', label: t('admin.documents.field.active') },
        ],
      },
      ...Array.from({ length: sections }, (_, i) => sectionForm(value, i, t)),
      {
        key: 'add',
        fields: [{ key: '__addSection', kind: 'slot', label: t('admin.documents.addSection') }],
      },
      {
        key: 'signatures',
        label: t('admin.documents.signatures'),
        fields: [
          ...Array.from({ length: signatures }, (_, k) => signatureFields(k, t)).flat(),
          { key: '__addSignature', kind: 'slot', label: t('admin.documents.addSignature') },
        ],
      },
    ],
  };
}

/**
 * The editor of an assignment (spec 003311): the ID, the edition and the title of the type
 * that the platform gives the service, all three or none; for the protocol also the first
 * page and the signature fields (spec 003349, 003350).
 */
export function assignmentForm(protocol: boolean, t: Translate): FormDef {
  return {
    sections: [
      { key: 'head', fields: headFields(t, false) },
      ...(protocol
        ? [
            {
              key: 'firstPage',
              fields: [
                {
                  key: 'sections',
                  kind: 'repeat',
                  label: t('admin.documents.firstPage'),
                  addLabel: t('admin.documents.addSection'),
                  fields: [
                    { key: 'title', kind: 'text', label: t('admin.documents.field.sectionTitle') },
                    {
                      key: 'rows',
                      kind: 'repeat',
                      label: t('admin.documents.field.rows'),
                      addLabel: t('admin.documents.addRow'),
                      fields: [
                        {
                          key: 'label',
                          kind: 'text',
                          label: t('admin.documents.field.label'),
                          required: true,
                          width: 'half',
                        },
                        {
                          key: 'fact',
                          kind: 'select',
                          label: t('admin.documents.field.fact'),
                          required: true,
                          width: 'half',
                          options: options(PROTOCOL_FACTS, 'admin.documents.fact', t),
                        },
                      ],
                    },
                  ],
                },
              ],
            } satisfies FormSection,
            {
              key: 'signatures',
              fields: [
                {
                  key: 'signatures',
                  kind: 'repeat',
                  label: t('admin.documents.signatures'),
                  addLabel: t('admin.documents.addSignature'),
                  max: MAX_SIGNATURES,
                  fields: [
                    {
                      key: 'role',
                      kind: 'text',
                      label: t('admin.documents.field.role'),
                      required: true,
                      width: 'half',
                    },
                    {
                      key: 'statement',
                      kind: 'text',
                      label: t('admin.documents.field.statement'),
                      width: 'half',
                    },
                    {
                      key: 'signer',
                      kind: 'select',
                      label: t('admin.documents.field.signer'),
                      required: true,
                      options: options(['none', 'keepers', 'chair'], 'admin.documents.signer', t),
                    },
                  ],
                },
              ],
            } satisfies FormSection,
          ]
        : []),
    ],
  };
}
