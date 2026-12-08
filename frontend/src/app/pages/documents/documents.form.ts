/**
 * The form of a document type from its recommended content (spec 003313).
 *
 * The catalog gives each edition the recommended content of STUPA-MAKERS/templates, read
 * by the server into sections, labels and slots (spec 003305). A slot is one value of the
 * document: `date`, `s<i>.f<j>` (a field), `s<i>.rows` (the rows of a table), `s<i>.total`,
 * `s<i>.r<j>` (a row of sums), `s<i>.body` (a text) and `g<k>.name` (a signature). The form
 * keeps each section and label; the person fills the values and the rows of a table. The
 * server builds the `data` of the document from the values of the slots.
 */
import type { FieldDef, FormDef } from '@stupa-makers/ui-kit';
import type { RecommendedForm, RecommendedSection, ValueKind } from '@core/api/documents.service';

/** The texts of the form that the app gives. */
export interface FormTexts {
  readonly date: string;
  readonly signatures: string;
  readonly text: string;
  readonly addRow: string;
  readonly rows: string;
}

type Values = Readonly<Record<string, unknown>>;

const FIELD_KIND: Readonly<Record<ValueKind, FieldDef['kind']>> = {
  text: 'text',
  date: 'date',
  iban: 'iban',
  bic: 'text',
  'student-id': 'text',
  amount: 'money',
};

function valueField(key: string, label: string, kind: ValueKind): FieldDef {
  const def = FIELD_KIND[kind];
  return def === 'money'
    ? { key, label, kind: 'money', currency: 'EUR' }
    : ({ key, label, kind: def } as FieldDef);
}

function sectionFields(i: number, section: RecommendedSection, texts: FormTexts): readonly FieldDef[] {
  switch (section.kind) {
    case 'fields':
      return section.fields.map((f, j) => valueField(`s${i}.f${j}`, f.label, f.kind));
    case 'table':
      return section.columns.length
        ? [
            {
              key: `s${i}.rows`,
              label: texts.rows,
              kind: 'repeat',
              addLabel: texts.addRow,
              fields: section.columns.map((c, j) => ({
                key: c.key,
                label: c.label,
                kind: 'text' as const,
                width: halfWidth(j, section.columns.length) ? ('half' as const) : ('full' as const),
              })),
            },
            ...(section.total ? [{ key: `s${i}.total`, label: section.total, kind: 'text' as const }] : []),
          ]
        : [];
    case 'sums':
      return section.rows.map((r, j) => ({ key: `s${i}.r${j}`, label: r.label, kind: 'text' as const }));
    case 'text':
      return [{ key: `s${i}.body`, label: section.title ?? texts.text, kind: 'markdown' }];
  }
}

/** The columns of a row stand two in a line; an odd last column takes the whole line. */
function halfWidth(j: number, count: number): boolean {
  return count > 1 && !(count % 2 === 1 && j === count - 1);
}

/**
 * The sections of the form: the date (section `date`, which the page puts with the type
 * and the source), each section of the recommended content with its title, and the
 * signature fields. The rows of a table are a list below the title of the table.
 */
export function recommendedForm(form: RecommendedForm, texts: FormTexts): FormDef {
  const sections = form.sections
    .map((section, i) => ({
      key: `s${i}`,
      label: section.kind === 'text' ? undefined : (section.title ?? undefined),
      fields: sectionFields(i, section, texts),
    }))
    .filter((s) => s.fields.length);
  const signatures = form.signatures.map((g, k) => ({ key: `g${k}.name`, label: g.role, kind: 'text' as const }));
  return {
    sections: [
      { key: 'date', fields: [{ key: 'date', label: texts.date, kind: 'date' }] },
      ...sections,
      ...(signatures.length ? [{ key: 'g', label: texts.signatures, fields: signatures }] : []),
    ],
  };
}

function text(value: unknown): string {
  return value === undefined || value === null ? '' : String(value);
}

function amount(value: unknown): number | null {
  const parsed = Number(text(value).replace(/\s/g, '').replace(',', '.'));
  return text(value) !== '' && Number.isFinite(parsed) ? parsed : null;
}

/** The value of the form from the values of the slots, for example of a prefill. */
export function formValues(def: FormDef, values: Values): Record<string, unknown> {
  return Object.fromEntries(
    def.sections.flatMap((section) =>
      section.fields.map((field): [string, unknown] => {
        const v = values[field.key];
        if (field.kind === 'repeat') {
          const rows = Array.isArray(v) ? (v as readonly Values[]) : [];
          return [
            field.key,
            rows.map((row) => Object.fromEntries(field.fields.map((c) => [c.key, text(row?.[c.key])]))),
          ];
        }
        if (field.kind === 'money') return [field.key, amount(v)];
        if (field.kind === 'date') return [field.key, text(v).slice(0, 10)];
        return [field.key, text(v)];
      }),
    ),
  );
}

/** The values of the slots from the value of the form; an empty value stays out. */
export function slotValues(def: FormDef, value: Values): Record<string, unknown> {
  return Object.fromEntries(
    def.sections.flatMap((section) =>
      section.fields.flatMap((field): readonly [string, unknown][] => {
        const v = value[field.key];
        if (field.kind === 'repeat') {
          const rows = (Array.isArray(v) ? (v as readonly Values[]) : [])
            .map((row) => Object.fromEntries(field.fields.map((c) => [c.key, text(row?.[c.key]) || null])))
            .filter((row) => Object.values(row).some((cell) => cell !== null));
          return [[field.key, rows]];
        }
        return v === undefined || v === null || v === '' ? [] : [[field.key, v]];
      }),
    ),
  );
}

/**
 * The slot of an error of the service: its path in `data` (`sections.0.fields.1.value`)
 * names a section and a value of the recommended content; null for another path.
 */
export function errorSlot(path: string): string | null {
  const field = /^sections\.(\d+)\.fields\.(\d+)/.exec(path);
  if (field) return `s${field[1]}.f${field[2]}`;
  const part = /^sections\.(\d+)\.(rows|total|body)/.exec(path);
  if (part) return `s${part[1]}.${part[2]}`;
  const signature = /^signatures\.(\d+)/.exec(path);
  if (signature) return `g${signature[1]}.name`;
  return path.startsWith('date') ? 'date' : null;
}
