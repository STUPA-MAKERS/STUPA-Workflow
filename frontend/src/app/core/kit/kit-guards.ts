/**
 * The bridge of the flow editor to the old names of the ui-kit (spec 003702): the guard
 * operators and the inputs and outputs of the kit views. It sits apart from `kit-names.ts`,
 * so only the lazy flow editor loads it. Delete it with `kit-names.ts`.
 */
import { OLD, VALUES, VALUES_BACK } from './kit-names';

/** The keys of a guard object renamed by `names`, its children too (`and`, `or`, `not`). */
function renameGuard(g: unknown, names: Readonly<Record<string, string>>): unknown {
  if (Array.isArray(g)) return g.map((c) => renameGuard(c, names));
  if (g === null || typeof g !== 'object') return g;
  return Object.fromEntries(
    Object.entries(g).map(([op, v]) => [
      names[op] ?? op,
      op === 'and' || op === 'or' || op === 'not' ? renameGuard(v, names) : v,
    ]),
  );
}

/** A guard of the app with the operator names of the kit guard editor. */
export function kitGuard<G>(g: G): G {
  return renameGuard(g, VALUES) as G;
}

/** A guard of the kit guard editor with the operator names of the app. */
export function appGuard<G>(g: G): G {
  return renameGuard(g, VALUES_BACK) as G;
}

/** The inputs and outputs of the kit views with the old word, by the name of the app. */
const BINDINGS: Readonly<Record<string, string>> = {
  teamOptions: `${OLD}Options`,
  teamChange: `${OLD}Change`,
  teamSourceChange: `${OLD}SourceChange`,
};

/** The name of an input or an output of a kit view, by the name of the app. */
export function kitBinding(appName: string): string {
  return BINDINGS[appName] ?? appName;
}

