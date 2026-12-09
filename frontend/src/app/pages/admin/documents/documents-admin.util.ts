/**
 * The editors of the page /admin/documents as values of the kit form (spec 003338-003341,
 * 003348-003350).
 *
 * A document form is flat in the form: `key`, `edition`, `title`, `active`, for each
 * section `s<i>.kind`, `s<i>.title`, `s<i>.rows`, `s<i>.columns`, `s<i>.total`,
 * `s<i>.emptyRows`, `s<i>.sums`, `s<i>.body`, and for each signature field `g<k>.role` and
 * `g<k>.statement`. The page moves and removes a section or a signature field on the
 * content and then writes the flat value again.
 */
import type {
  AssignmentChange,
  DocumentAssignment,
  DocumentFormChange,
  FormContent,
  FormSectionDef,
  ProtocolContent,
  ProtocolFact,
  SectionKind,
  SignatureDef,
  ValueKindName,
} from '@core/api/documents.service';
import type { FormValue } from '@stupa-makers/ui-kit/screens';

type Row = Readonly<Record<string, unknown>>;

/** The most empty rows of a table (rule 000055 of STUPA-MAKERS/templates). */
export const MAX_EMPTY_ROWS = 40;
/** The most signature fields of a form or of the protocol (rule 000053). */
export const MAX_SIGNATURES = 6;

function text(value: unknown): string {
  return value === undefined || value === null ? '' : String(value).trim();
}

function optional(value: unknown): string | null {
  return text(value) || null;
}

function rowsOf(value: unknown): readonly Row[] {
  return Array.isArray(value) ? (value as readonly Row[]) : [];
}

/** A list typed with commas: `Ja, Nein` (the options of a choice). */
function list(value: unknown): readonly string[] {
  return text(value)
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean);
}

/** The groups of the kind boxes, typed as numbers with spaces: `4 4 4 4 2`. */
function groups(value: unknown): readonly number[] {
  return text(value)
    .split(/[\s,]+/)
    .map(Number)
    .filter((n) => Number.isInteger(n) && n > 0);
}

/** The number of indexed entries with this prefix in a flat value (`s` gives `s0.kind`, …). */
export function countOf(value: FormValue, prefix: string, field: string): number {
  const pattern = new RegExp(`^${prefix}(\\d+)\\.${field}$`);
  return Object.keys(value).reduce((most, key) => {
    const found = pattern.exec(key);
    return found ? Math.max(most, Number(found[1]) + 1) : most;
  }, 0);
}

function sectionOf(value: FormValue, i: number): FormSectionDef {
  const at = (field: string): unknown => value[`s${i}.${field}`];
  const kind = (text(at('kind')) || 'fields') as SectionKind;
  const title = optional(at('title'));
  switch (kind) {
    case 'fields':
      return {
        kind,
        title,
        rows: rowsOf(at('rows')).map((row) => {
          const valueKind = (text(row['kind']) || 'text') as ValueKindName;
          return {
            label: text(row['label']),
            value: {
              kind: valueKind,
              ...(valueKind === 'choice' ? { options: list(row['options']) } : {}),
              ...(valueKind === 'boxes'
                ? {
                    groups: groups(row['groups']),
                    between: optional(row['between']),
                    after: optional(row['after']),
                  }
                : {}),
            },
          };
        }),
      };
    case 'table': {
      const empty = Number(at('emptyRows'));
      return {
        kind,
        title,
        columns: rowsOf(at('columns')).map((row) => ({
          label: text(row['label']),
          align: (optional(row['align']) as 'left' | 'right' | null) ?? null,
          width: typeof row['width'] === 'number' ? row['width'] : null,
        })),
        total: optional(at('total')),
        emptyRows: Number.isInteger(empty) && empty > 0 ? Math.min(empty, MAX_EMPTY_ROWS) : 0,
      };
    }
    case 'sums':
      return {
        kind,
        title,
        sums: rowsOf(at('sums')).map((row) => ({
          label: text(row['label']),
          style: (optional(row['style']) as 'row' | 'result' | 'total' | null) ?? null,
        })),
      };
    case 'text':
      return { kind, title, body: text(at('body')) };
  }
}

/** The content of a document form from the flat value of the editor. */
export function contentOf(value: FormValue): FormContent {
  const sections = countOf(value, 's', 'kind');
  const signatures = countOf(value, 'g', 'role');
  return {
    sections: Array.from({ length: sections }, (_, i) => sectionOf(value, i)),
    signatures: Array.from(
      { length: signatures },
      (_, k): SignatureDef => ({
        role: text(value[`g${k}.role`]),
        statement: optional(value[`g${k}.statement`]),
      }),
    ),
  };
}

/** The values of a document form that the page saves. */
export function formChange(value: FormValue): DocumentFormChange {
  return {
    key: text(value['key']),
    edition: text(value['edition']),
    title: text(value['title']),
    content: contentOf(value),
  };
}

function sectionValue(i: number, section: FormSectionDef): FormValue {
  return {
    [`s${i}.kind`]: section.kind,
    [`s${i}.title`]: section.title ?? '',
    [`s${i}.rows`]: (section.rows ?? []).map((row) => ({
      label: row.label,
      kind: row.value?.kind ?? 'text',
      options: (row.value?.options ?? []).join(', '),
      groups: (row.value?.groups ?? []).join(' '),
      between: row.value?.between ?? '',
      after: row.value?.after ?? '',
    })),
    [`s${i}.columns`]: (section.columns ?? []).map((c) => ({
      label: c.label,
      align: c.align ?? '',
      width: c.width ?? null,
    })),
    [`s${i}.total`]: section.total ?? '',
    [`s${i}.emptyRows`]: section.emptyRows ?? 0,
    [`s${i}.sums`]: (section.sums ?? []).map((row) => ({
      label: row.label,
      style: row.style ?? '',
    })),
    [`s${i}.body`]: section.body ?? '',
  };
}

/** The flat value of the editor; `head` holds the ID, the edition, the title and the switch. */
export function formValue(head: FormValue, content: FormContent): FormValue {
  return Object.assign(
    { ...head },
    ...content.sections.map((section, i) => sectionValue(i, section)),
    ...content.signatures.map((g, k) => ({
      [`g${k}.role`]: g.role,
      [`g${k}.statement`]: g.statement ?? '',
    })),
  ) as FormValue;
}

/** The ID, the edition, the title and the switch of a flat value. */
export function headOf(value: FormValue): FormValue {
  return {
    key: value['key'] ?? '',
    edition: value['edition'] ?? '',
    title: value['title'] ?? '',
    active: value['active'] ?? true,
  };
}

/** A list with the entry at `from` moved to `to`; an index outside the list changes nothing. */
export function moved<T>(items: readonly T[], from: number, to: number): readonly T[] {
  if (from < 0 || to < 0 || from >= items.length || to >= items.length) return items;
  const rest = items.filter((_, i) => i !== from);
  return [...rest.slice(0, to), items[from], ...rest.slice(to)];
}

/** A list without the entry at `index`. */
export function without<T>(items: readonly T[], index: number): readonly T[] {
  return items.filter((_, i) => i !== index);
}

/** The first page and the signature fields of the protocol from the flat value (spec 003349). */
export function protocolOf(value: FormValue): ProtocolContent {
  return {
    sections: rowsOf(value['sections']).map((section) => ({
      title: optional(section['title']),
      rows: rowsOf(section['rows']).map((row) => ({
        label: text(row['label']),
        fact: (text(row['fact']) || 'gremium') as ProtocolFact,
      })),
    })),
    signatures: rowsOf(value['signatures']).map((g) => ({
      role: text(g['role']),
      statement: optional(g['statement']),
      ...signerOf(text(g['signer']), text(g['roleKey'])),
    })),
  };
}

/** The flat value of the protocol part of the assignment. */
export function protocolValue(content: ProtocolContent | null): FormValue {
  return {
    sections: (content?.sections ?? []).map((s) => ({
      title: s.title ?? '',
      rows: s.rows.map((r) => ({ label: r.label, fact: r.fact })),
    })),
    signatures: (content?.signatures ?? []).map((g) => ({
      role: g.role,
      statement: g.statement ?? '',
      signer: g.signer,
      roleKey: g.roleKey ?? '',
    })),
  };
}

/** The signer of a signature field of the protocol, with its role key for `role` (spec 003350). */
function signerOf(
  signer: string,
  roleKey: string,
): Pick<ProtocolContent['signatures'][number], 'signer' | 'roleKey'> {
  switch (signer) {
    case 'keepers':
      return { signer: 'keepers' };
    case 'role':
      return { signer: 'role', roleKey: roleKey || null };
    default:
      return { signer: 'none' };
  }
}

/**
 * The field of an error of the server on a document form: `content.sections.0.rows.1.label`
 * names the section; an error of `key`, `edition` or `title` names its field.
 */
export function formErrorField(path: string): string {
  const section = /^content\.sections\.(\d+)/.exec(path);
  if (section) return `s${section[1]}.kind`;
  const signature = /^content\.signatures\.(\d+)/.exec(path);
  if (signature) return `g${signature[1]}.role`;
  return path.replace(/\..*$/su, '');
}

const HEAD_KEYS = ['key', 'edition', 'title'] as const;

/** The flat value of the editor of an assignment. */
export function assignmentValue(row: DocumentAssignment): FormValue {
  return {
    key: row.key ?? '',
    edition: row.edition ?? '',
    title: row.title ?? '',
    ...(row.kind === 'protocol' ? protocolValue(row.protocol) : {}),
  };
}

/** The fields of the head that are empty while another one is filled (spec 003311). */
export function missingHead(value: FormValue): readonly string[] {
  const empty = HEAD_KEYS.filter((key) => !text(value[key]));
  return empty.length === HEAD_KEYS.length ? [] : empty;
}

/** The values of an assignment that the page saves; three empty fields remove it. */
export function assignmentChange(value: FormValue, protocol: boolean): AssignmentChange {
  return {
    key: optional(value['key']),
    edition: optional(value['edition']),
    title: optional(value['title']),
    ...(protocol ? { protocol: protocolOf(value) } : {}),
  };
}
