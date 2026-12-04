import { type Observable, concat, last, of } from 'rxjs';
import { type PretixDateOption, type PretixEventOption, SalesApiService } from '@core/api/sales.service';
import type { SelectOption } from '@stupa-makers/ui-kit';

/**
 * The pretix event, its date and the field "Einnahmen-Kostenstelle" of an Event in its form.
 * `subeventId` is the id of the date as text; empty links the whole event (spec 003083).
 */
export interface PretixChoice {
  readonly slug: string;
  readonly subeventId: string;
  readonly incomeBudgetId: string;
}

export const NO_PRETIX: PretixChoice = { slug: '', subeventId: '', incomeBudgetId: '' };

/** The three fields of the form of a link. */
export function pretixValue(choice: PretixChoice): Readonly<Record<string, string>> {
  return { pretixSlug: choice.slug, pretixDate: choice.subeventId, incomeBudgetId: choice.incomeBudgetId };
}

/** The choice of the form value. */
export function pretixChoice(value: Readonly<Record<string, unknown>>): PretixChoice {
  return {
    slug: String(value['pretixSlug'] ?? ''),
    subeventId: String(value['pretixDate'] ?? ''),
    incomeBudgetId: String(value['incomeBudgetId'] ?? ''),
  };
}

function label(name: string, dateFrom: string | null, date: (iso: string) => string): string {
  return dateFrom ? `${name} · ${date(dateFrom)}` : name;
}

/** The picker "Pretix-Veranstaltung": none, then each event that no other Event links (spec 003083). */
export function pretixOptions(
  events: readonly PretixEventOption[],
  own: string,
  none: string,
  date: (iso: string) => string,
): readonly SelectOption[] {
  return [
    { value: '', label: none },
    ...events
      .filter((e) => !e.taken || e.slug === own)
      .map((e) => ({ value: e.slug, label: label(e.name, e.dateFrom, date) })),
  ];
}

/**
 * The picker "Pretix-Termin" of a series: "Ganze Reihe", then each date that no other Event
 * links, the newest first (spec 003083).
 */
export function pretixDateOptions(
  dates: readonly PretixDateOption[],
  own: string,
  whole: string,
  date: (iso: string) => string,
): readonly SelectOption[] {
  return [
    { value: '', label: whole },
    ...dates
      .filter((d) => !d.taken || String(d.id) === own)
      .map((d) => ({ value: String(d.id), label: label(d.name, d.dateFrom, date) })),
  ];
}

/**
 * The calls that bring the link of the Event from `before` to `after`: link or unlink, then
 * the field "Einnahmen-Kostenstelle" when the person may book (spec 003086). Nothing to do is one
 * `null`.
 */
export function pretixSteps(
  api: SalesApiService,
  eventId: string,
  before: PretixChoice,
  after: PretixChoice,
  mayBook: boolean,
): Observable<unknown> {
  const same = after.slug === before.slug && after.subeventId === before.subeventId;
  const target = after.subeventId ? Number(after.subeventId) : null;
  const link = same ? [] : [after.slug ? api.link(eventId, after.slug, target) : api.unlink(eventId)];
  const was = same ? before.incomeBudgetId : '';
  const budgetChanged = !!after.slug && mayBook && after.incomeBudgetId !== was;
  const budget = budgetChanged ? [api.setIncomeBudget(eventId, after.incomeBudgetId || null)] : [];
  return concat(of(null), ...link, ...budget).pipe(last());
}
