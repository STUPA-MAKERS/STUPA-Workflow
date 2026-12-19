/**
 * The bridge to the old names that the ui-kit still uses (spec 003702).
 *
 * The platform names a team "team" everywhere (spec 003702). The views of the ui-kit
 * (`@stupa-makers/ui-kit`, board, calendar, flow editor, meeting, protocol) still name
 * some fields, values and text keys with the old word. The ui-kit changes in its own
 * repository first (spec github.com/STUPA-MAKERS/ui-kit:000056); until then this file is
 * the one place of the app that holds the old names. `toKit` gives an object of the app
 * the names of the kit, `fromKit` gives an object of the kit the names of the app.
 *
 * Delete this file once the ui-kit uses the new names.
 */
import { KEYS, KEYS_BACK, OLD, Old, invert, withKitNames, withoutKitNames } from './kit-core';

export { OLD, kitTextKey, withKitNames, withoutKitNames } from './kit-core';

/** Values of the flow language and of the link kinds: the app value and the kit value. */
export const VALUES: Readonly<Record<string, string>> = {
  team: OLD,
  voteTeam: `vote${Old}`,
  budgetTeam: `budget${Old}`,
  isInTeam: 'isInCommittee',
  isInVoteTeam: `isInVote${Old}`,
  applicantTeamIs: 'applicantCommitteeIs',
  budgetHasDecisionTeam: `budgetHasDecision${Old}`,
  assignBudgetFromApplicantTeam: `assignBudgetFromApplicant${Old}`,
  team_select: `${OLD}_select`,
};

/** Values that stay as they are in a deep copy: the kind `team` of a board is the same in the kit. */
const PLAIN = new Set(['team', OLD]);

/** The fields whose string value is a name of the flow language or a kind. */
const VALUE_FIELDS = new Set(['op', 'type', 'kind', 'rhsKind', 'lhs', 'rhs', 'action']);

export const VALUES_BACK = invert(VALUES);

function map(
  x: unknown,
  keys: Readonly<Record<string, string>>,
  values: Readonly<Record<string, string>>,
  field: string | null,
): unknown {
  if (typeof x === 'string') {
    return field !== null && VALUE_FIELDS.has(field) && !PLAIN.has(x) ? (values[x] ?? x) : x;
  }
  if (Array.isArray(x)) return x.map((v) => map(v, keys, values, field));
  if (x === null || typeof x !== 'object' || Object.getPrototypeOf(x) !== Object.prototype) return x;
  return Object.fromEntries(Object.entries(x).map(([k, v]) => [keys[k] ?? k, map(v, keys, values, k)]));
}

/** A value of the app with the field names of the kit too, typed as the kit type `K`. */
export function kitView<K>(x: unknown): K {
  return withKitNames(x) as K;
}

/** The type of the kit for a value that carries the names of the kit (`withKitNames`). */
export function asKit<K>(x: unknown): K {
  return x as K;
}

/**
 * An object of the app with the names of the kit (a deep copy of plain objects). Only the
 * fields of the app count: a twin that an answer of the API carries is dropped first, so
 * a field that the app changed or removed never shows its old value in the kit.
 */
export function toKit<K>(x: unknown): K {
  return map(withoutKitNames(x), KEYS, VALUES, null) as K;
}

/** An object of the kit with the names of the app. */
export function fromKit<A>(x: unknown): A {
  return map(x, KEYS_BACK, VALUES_BACK, null) as A;
}

/** A value of the flow language or a kind, with the name of the kit. */
export function kitValue(v: string): string {
  return VALUES[v] ?? v;
}

/** A value of the kit with the name of the app. */
export function appValue(v: string): string {
  return VALUES_BACK[v] ?? v;
}

/** A public meeting of the calendar with the field name of the kit for its team. */
export function kitPublicMeeting<K>(m: { readonly team: string }): K {
  const { team, ...rest } = m;
  return { ...rest, [OLD]: team } as K;
}

/** The kind of value of a guard operator of the kit, with the name of the app. */
export function appGuardValueKind<K extends string>(kind: K): Exclude<K, 'committee'> | 'team' {
  return (kind === 'committee' ? 'team' : kind) as Exclude<K, 'committee'> | 'team';
}

/** A recipient kind of the app as the kit names it. */
export function kitRecipientKind(kind: string): string {
  return VALUES[kind] ?? kind;
}
