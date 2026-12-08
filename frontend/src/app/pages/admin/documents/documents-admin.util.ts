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
