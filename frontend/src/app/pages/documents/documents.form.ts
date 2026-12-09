/**
 * The dialog of a document form (spec 003343, 003344).
 *
 * The dialog shows each section of the form with its title and one field for each value,
 * with the label of the form: `s<i>.f<j>` (a row of `fields`), `s<i>.rows` (the rows of a
 * table), `s<i>.total`, `s<i>.r<j>` (a row of `sums`) and `g<k>` (a signature field). A
 * section `text` has no value. The typed values go to the server by section; the server
 * builds `data`.
 */
import type { FieldDef, FormDef } from '@stupa-makers/ui-kit';
import type {
  DocumentValues,
  FormContent,
  FormSectionDef,
  ValueKind,
} from '@core/api/documents.service';

/** The texts of the dialog that the app gives. */
export interface FormTexts {
  readonly signatures: string;
  readonly addRow: string;
  /** The name of a table for screen readers when its section has no title. */
  readonly rows: string;
}

type Values = Readonly<Record<string, unknown>>;

function valueField(key: string, label: string, value: ValueKind | undefined): FieldDef {
  switch (value?.kind ?? 'text') {
    case 'amount':
      return { key, label, kind: 'money', currency: 'EUR' };
    case 'date':
      return { key, label, kind: 'date' };
    case 'iban':
      return { key, label, kind: 'iban' };
    case 'markdown':
      return { key, label, kind: 'markdown' };
    case 'choice':
      return {
        key,
        label,
        kind: 'multi-select',
        options: (value?.options ?? []).map((o) => ({ value: o, label: o })),
      };
    default:
      return { key, label, kind: 'text' };
  }
}

/** The columns of a row stand two in a line; an odd last column takes the whole line. */
function halfWidth(j: number, count: number): boolean {
  return count > 1 && !(count % 2 === 1 && j === count - 1);
}

function sectionFields(i: number, section: FormSectionDef, texts: FormTexts): readonly FieldDef[] {
  switch (section.kind) {
    case 'fields':
      return (section.rows ?? []).map((row, j) => valueField(`s${i}.f${j}`, row.label, row.value));
    case 'table': {
      const columns = section.columns ?? [];
      return [
        {
          key: `s${i}.rows`,
          label: section.title || texts.rows,
          hideLabel: true,
          kind: 'repeat',
          addLabel: texts.addRow,
          fields: columns.map((c, j) => ({
            key: `c${j + 1}`,
            label: c.label,
            kind: 'text' as const,
            width: halfWidth(j, columns.length) ? ('half' as const) : ('full' as const),
          })),
        },
        ...(section.total ? [{ key: `s${i}.total`, label: section.total, kind: 'text' as const }] : []),
      ];
    }
    case 'sums':
      return (section.sums ?? []).map((row, j) => ({
        key: `s${i}.r${j}`,
        label: row.label,
        kind: 'text' as const,
      }));
    case 'text':
      return [];
  }
}

/** The sections of the dialog: each section of the form with a value, then the signatures. */
export function documentForm(content: FormContent, texts: FormTexts): FormDef {
  const sections = content.sections
    .map((section, i) => ({
      key: `s${i}`,
      label: section.title ?? undefined,
      fields: sectionFields(i, section, texts),
    }))
    .filter((s) => s.fields.length);
  const signatures = content.signatures.map((g, k) => ({
    key: `g${k}`,
    label: g.role,
    kind: 'text' as const,
  }));
  return {
    sections: [
      ...sections,
      ...(signatures.length ? [{ key: 'g', label: texts.signatures, fields: signatures }] : []),
    ],
  };
}

function text(value: unknown): string | null {
  const found = value === undefined || value === null ? '' : String(value).trim();
  return found || null;
}

/** An amount of the dialog in euro as cents (rule 000060). */
function cents(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? Math.round(value * 100) : null;
}

function typedValue(value: ValueKind | undefined, raw: unknown): unknown {
  switch (value?.kind ?? 'text') {
    case 'amount':
      return cents(raw);
    case 'choice':
      return Array.isArray(raw) ? raw : [];
    default:
      return text(raw);
  }
}

function typedSection(i: number, section: FormSectionDef, value: Values): DocumentValues['sections'][number] {
  switch (section.kind) {
    case 'fields':
      return { values: (section.rows ?? []).map((row, j) => typedValue(row.value, value[`s${i}.f${j}`])) };
    case 'table': {
      const columns = section.columns ?? [];
      const raw = value[`s${i}.rows`];
      const rows = (Array.isArray(raw) ? (raw as readonly Values[]) : [])
        .map((row) => columns.map((_, j) => text(row?.[`c${j + 1}`])))
        .filter((row) => row.some((cell) => cell !== null));
      return { rows, total: text(value[`s${i}.total`]) };
    }
    case 'sums':
      return { values: (section.sums ?? []).map((_, j) => text(value[`s${i}.r${j}`])) };
    case 'text':
      return {};
  }
}

/** The typed values of the dialog, by section of the form (spec 003344). */
export function documentValues(content: FormContent, value: Values): DocumentValues {
  return {
    sections: content.sections.map((section, i) => typedSection(i, section, value)),
    signatures: content.signatures.map((_, k) => text(value[`g${k}`])),
  };
}

/**
 * The field of an error of the service: its path in `data` (`sections.0.fields.1.value`)
 * names a section and a value of the form; null for another path.
 */
export function errorField(path: string): string | null {
  const field = /^sections\.(\d+)\.fields\.(\d+)/.exec(path);
  if (field) return `s${field[1]}.f${field[2]}`;
  const sums = /^sections\.(\d+)\.rows\.(\d+)\.value/.exec(path);
  if (sums) return `s${sums[1]}.r${sums[2]}`;
  const part = /^sections\.(\d+)\.(rows|total)/.exec(path);
  if (part) return `s${part[1]}.${part[2]}`;
  const signature = /^signatures\.(\d+)/.exec(path);
  return signature ? `g${signature[1]}` : null;
}
