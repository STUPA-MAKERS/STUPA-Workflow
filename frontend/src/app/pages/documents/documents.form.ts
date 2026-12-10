/**
 * The dialog of a document form (spec 003343, 003344).
 *
 * The dialog shows each section of the form with its title and one field for each value,
 * with the label of the form: `s<i>.f<j>` (a row of `fields`), `s<i>.rows` (the rows of a
 * table), `s<i>.total`, `s<i>.r<j>` (a row of `sums`) and `g<k>` (a signature field). A
 * section `text` has no value. The typed values go to the server by section; the server
 * builds `data`.
 *
 * Each field has the limits of the form language (spec 003422), the format of its row
 * (spec 003423) and the required mark of its row (spec 003424). A row `element` is a
 * `lookup` field that searches the link targets (spec 003426).
 */
import type { FieldDef, FormDef, LookupOption, LookupSearch } from '@stupa-makers/ui-kit';
import type {
  DocumentValues,
  ElementKind,
  FieldRowDef,
  FormContent,
  FormSectionDef,
  ValueFormat,
  ValueKind,
} from '@core/api/documents.service';

/** The texts of the dialog that the app gives. */
export interface FormTexts {
  readonly signatures: string;
  readonly addRow: string;
  /** The name of a table for screen readers when its section has no title. */
  readonly rows: string;
  /** The error texts of the formats and value kinds without an error of the kit. */
  readonly number: string;
  readonly phone: string;
  readonly bic: string;
  readonly studentId: string;
  /** The texts of a field `element`. */
  readonly elementEmpty: string;
  readonly elementClear: string;
}

/** The search of a field `element` for the kinds of its row (spec 003426). */
export type ElementSearch = (kinds: readonly ElementKind[]) => LookupSearch;

type Values = Readonly<Record<string, unknown>>;

/** The limits of the form language (spec 003422). */
export const TEXT_MAX = 2000;
export const MARKDOWN_MAX = 20000;
export const NAME_MAX = 200;
/** The largest amount in euro: 99 999 999 cents. */
const AMOUNT_MAX = 999_999.99;

/** The patterns of the kit form match the whole value. */
const NUMBER = '[+-]?[0-9]+(?:[.,][0-9]+)?';
const PHONE = '(?=(?:[^0-9]*[0-9]){5})\\+?[0-9 ()/\\-]+';
/** A BIC and a student ID before the dialog removes the spaces. */
const BIC = '\\s*(?:[A-Za-z0-9]\\s*){8}(?:(?:[A-Za-z0-9]\\s*){3})?';
const STUDENT_ID = '\\s*[0-9]{6}\\s*';

/** A pattern of an admin that the browser cannot read is checked by the backend only. */
function readable(pattern: string): boolean {
  try {
    return new RegExp(`^(?:${pattern})$`, 'u') instanceof RegExp;
  } catch {
    return false;
  }
}

/** A text field with the limit and the format of its row, column or sum (spec 003423). */
function textField(
  key: string,
  label: string,
  format: ValueFormat | null | undefined,
  texts: FormTexts,
): FieldDef {
  const base = { key, label, maxLength: TEXT_MAX };
  switch (format?.kind) {
    case 'email':
      return { ...base, kind: 'email' };
    case 'url':
      return { ...base, kind: 'url' };
    case 'number':
      return { ...base, kind: 'text', pattern: NUMBER, patternError: texts.number };
    case 'phone':
      return { ...base, kind: 'text', pattern: PHONE, patternError: texts.phone };
    case 'pattern':
      return format.pattern && readable(format.pattern)
        ? { ...base, kind: 'text', pattern: format.pattern, patternError: format.error ?? undefined }
        : { ...base, kind: 'text' };
    default:
      return { ...base, kind: 'text' };
  }
}

/** The value of an option of a field `element`: the kind and the id of the element. */
export const elementValue = (kind: string, id: string): string => `${kind}:${id}`;

function valueField(
  key: string,
  row: FieldRowDef,
  texts: FormTexts,
  search: ElementSearch,
): FieldDef {
  const value: ValueKind | undefined = row.value;
  const base = { key, label: row.label, required: !!row.required };
  switch (value?.kind ?? 'text') {
    case 'amount':
      return { ...base, kind: 'money', currency: 'EUR', min: -AMOUNT_MAX, max: AMOUNT_MAX };
    case 'date':
      return { ...base, kind: 'date' };
    case 'iban':
      return { ...base, kind: 'iban' };
    case 'bic':
      return { ...base, kind: 'text', pattern: BIC, patternError: texts.bic };
    case 'student-id':
      return { ...base, kind: 'text', pattern: STUDENT_ID, patternError: texts.studentId };
    case 'boxes':
      return {
        ...base,
        kind: 'text',
        maxLength: (value?.groups ?? []).reduce((sum, n) => sum + n, 0) || TEXT_MAX,
      };
    case 'markdown':
      return { ...base, kind: 'markdown' };
    case 'choice':
      return {
        ...base,
        kind: 'multi-select',
        options: (value?.options ?? []).map((o) => ({ value: o, label: o })),
      };
    case 'element':
      return {
        ...base,
        kind: 'lookup',
        search: search(value?.kinds ?? []),
        emptyLabel: texts.elementEmpty,
        clearLabel: texts.elementClear,
      };
    default:
      return { ...textField(key, row.label, row.format, texts), required: base.required };
  }
}

/** The columns of a row stand two in a line; an odd last column takes the whole line. */
function halfWidth(j: number, count: number): boolean {
  return count > 1 && !(count % 2 === 1 && j === count - 1);
}

function sectionFields(
  i: number,
  section: FormSectionDef,
  texts: FormTexts,
  search: ElementSearch,
): readonly FieldDef[] {
  switch (section.kind) {
    case 'fields':
      return (section.rows ?? []).map((row, j) => valueField(`s${i}.f${j}`, row, texts, search));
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
            ...textField(`c${j + 1}`, c.label, c.format, texts),
            width: halfWidth(j, columns.length) ? ('half' as const) : ('full' as const),
          })),
        },
        ...(section.total ? [textField(`s${i}.total`, section.total, null, texts)] : []),
      ];
    }
    case 'sums':
      return (section.sums ?? []).map((row, j) => textField(`s${i}.r${j}`, row.label, row.format, texts));
    case 'text':
      return [];
  }
}

/** The sections of the dialog: each section of the form with a value, then the signatures. */
export function documentForm(content: FormContent, texts: FormTexts, search: ElementSearch): FormDef {
  const sections = content.sections
    .map((section, i) => ({
      key: `s${i}`,
      label: section.title ?? undefined,
      fields: sectionFields(i, section, texts, search),
    }))
    .filter((s) => s.fields.length);
  const signatures = content.signatures.map((g, k) => ({
    key: `g${k}`,
    label: g.role,
    kind: 'text' as const,
    maxLength: NAME_MAX,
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

/** An IBAN or a BIC without spaces and in capitals (spec 003422). */
export function cleanCode(value: unknown): string | null {
  return text(value)?.replace(/\s+/g, '').toUpperCase() ?? null;
}

/** The kind and the id of the chosen element, without its title (spec 003426). */
function chosenElement(raw: unknown): { readonly kind: string; readonly id: string } | null {
  const value = (raw as LookupOption | null)?.value ?? '';
  const at = value.indexOf(':');
  return at > 0 ? { kind: value.slice(0, at), id: value.slice(at + 1) } : null;
}

function typedValue(value: ValueKind | undefined, raw: unknown): unknown {
  switch (value?.kind ?? 'text') {
    case 'amount':
      return cents(raw);
    case 'choice':
      return Array.isArray(raw) ? raw : [];
    case 'iban':
    case 'bic':
      return cleanCode(raw);
    case 'element':
      return chosenElement(raw);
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
 * The keys of the values `markdown` over the limit of the form language (spec 003422): the
 * kit field `markdown` has no limit of its own.
 */
export function longMarkdown(content: FormContent, value: Values): readonly string[] {
  return content.sections.flatMap((section, i) =>
    section.kind === 'fields'
      ? (section.rows ?? [])
          .map((row, j) => ({ row, key: `s${i}.f${j}` }))
          .filter(
            ({ row, key }) =>
              row.value?.kind === 'markdown' && String(value[key] ?? '').length > MARKDOWN_MAX,
          )
          .map(({ key }) => key)
      : [],
  );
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
