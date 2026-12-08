import type { RecommendedForm } from '@core/api/documents.service';

/**
 * The text of a mapping expression on the admin page (spec 003312). A plain path such as
 * `answers.title` stands for `{"var": "answers.title"}`; any other expression is JSON.
 */

const PATH = /^[A-Za-z_][\w-]*(\.[\w-]+)*$/;

/** The text of a stored expression. */
export function expressionText(expr: unknown): string {
  if (expr === undefined || expr === null) return '';
  if (
    typeof expr === 'object' &&
    !Array.isArray(expr) &&
    Object.keys(expr).length === 1 &&
    typeof (expr as Record<string, unknown>)['var'] === 'string' &&
    PATH.test((expr as Record<string, string>)['var'])
  ) {
    return (expr as Record<string, string>)['var'];
  }
  return JSON.stringify(expr);
}

/** The expression of a text; `undefined` for an empty text, `null` for a text that is no JSON. */
export function expressionOf(text: string): unknown {
  const trimmed = text.trim();
  if (!trimmed) return undefined;
  if (PATH.test(trimmed)) return { var: trimmed };
  try {
    return JSON.parse(trimmed) as unknown;
  } catch {
    return null;
  }
}

/** The source of a field that holds an expression instead of one source field. */
export const EXPRESSION = '__expr';

/** The fields of an Antrag that every mapping reads (spec 003312), with their text key. */
export const APPLICATION_SOURCES: readonly string[] = [
  'title',
  'type',
  'gremium',
  'status',
  'receivedOn',
  'applicant',
  'applicantEmail',
  'version',
  'currency',
  'decision.result',
  'decision.approved',
  'decision.approvedAmount',
  'decision.decidedAt',
  'decision.gremium',
];

/** One document field on the page: its source field, or `EXPRESSION` and the expression text. */
export interface FieldSource {
  readonly source: string;
  readonly expr: string;
}

/** The source of a stored expression: a known source path, else the expression. */
export function sourceOf(expr: unknown, known: ReadonlySet<string>): FieldSource {
  const text = expressionText(expr);
  if (text === '') return { source: '', expr: '' };
  return known.has(text) ? { source: text, expr: '' } : { source: EXPRESSION, expr: text };
}

/** The stored expression of a field; `undefined` when it stays empty, `null` when invalid. */
export function expressionOfSource(field: FieldSource): unknown {
  return field.source === EXPRESSION ? (expressionOf(field.expr) ?? null) : expressionOf(field.source);
}

/** One slot of the mapping page: its key, its label with the title of its section, its kind. */
export interface MappingSlot {
  readonly key: string;
  readonly label: string;
  /** `column`: a field of one entry of the rows of its table, typed as a plain path. */
  readonly kind: 'value' | 'rows' | 'column';
}

/** The texts of the slots that the app gives. */
export interface SlotTexts {
  readonly date: string;
  readonly rows: string;
  readonly column: (label: string) => string;
  readonly total: string;
  readonly text: string;
  readonly signature: (role: string) => string;
}

/** The slots of the recommended content, each with its label (spec 003310). */
export function mappingSlots(form: RecommendedForm, texts: SlotTexts): readonly MappingSlot[] {
  const named = (title: string | null, label: string): string => (title ? `${title} › ${label}` : label);
  return form.slots.map((key): MappingSlot => {
    const sig = /^g(\d+)\.name$/.exec(key);
    if (sig) return { key, label: texts.signature(form.signatures[Number(sig[1])]?.role ?? ''), kind: 'value' };
    const at = /^s(\d+)\.(f(\d+)|r(\d+)|rows|total|body|c\.(.+))$/.exec(key);
    const section = at ? form.sections[Number(at[1])] : undefined;
    if (!at || !section) return { key, label: texts.date, kind: 'value' };
    const title = section.title;
    if (at[3] !== undefined) return { key, label: named(title, section.fields[Number(at[3])]?.label ?? key), kind: 'value' };
    if (at[4] !== undefined) return { key, label: named(title, section.rows[Number(at[4])]?.label ?? key), kind: 'value' };
    if (at[5] !== undefined) {
      const column = section.columns.find((c) => c.key === at[5]);
      return { key, label: named(title, texts.column(column?.label ?? at[5])), kind: 'column' };
    }
    if (at[2] === 'rows') return { key, label: named(title, texts.rows), kind: 'rows' };
    if (at[2] === 'total') return { key, label: named(title, section.total ?? texts.total), kind: 'value' };
    return { key, label: title ?? texts.text, kind: 'value' };
  });
}
