import type { EventDetail, EventInput, EventPeriod, EventQuery } from '@core/api/events.service';
import { EVENT_PERIODS } from '@core/api/events.service';
import type { TranslationKey } from '@core/i18n/translations';
import type { Action, ListQuery } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import { dayMonthYear } from '@shared/date-format';
import { eventDays } from '../../features/todos/todos.util';

/** The label of each value of the chip Zeitraum (spec 003442). */
export const PERIOD_LABEL: Readonly<Record<EventPeriod, TranslationKey>> = {
  upcoming: 'events.period.upcoming',
  past: 'events.period.past',
};

/** The value of the choice "Neue Reihe …" in the field Reihe. */
export const NEW_SERIES = 'new';

export const isPeriod = (value: unknown): value is EventPeriod => EVENT_PERIODS.includes(value as EventPeriod);

const text = (value: unknown): string | undefined =>
  typeof value === 'string' && value.trim() !== '' ? value.trim() : undefined;

const orNull = (value: unknown): string | null => text(value) ?? null;

/** `19:00:00` → `19:00`. */
export const shortTime = (value: string | null): string | null => (value ? value.slice(0, 5) : null);

/** "12.03.2027, 18:00": one day of an Event and, when set, its time. */
export function eventMoment(day: string, time: string | null, locale: string): string {
  const date = dayMonthYear(day, locale);
  const short = shortTime(time);
  return short ? `${date}, ${short}` : date;
}

/** The filter of the API from the query of the screen. */
export function eventQuery(query: ListQuery): EventQuery {
  const f = query.filters;
  return {
    period: isPeriod(f['period']) ? f['period'] : undefined,
    team: text(f['team']),
    series: text(f['series']),
    q: text(query.search),
  };
}

/** "20.11.2026 19:00–21.11.2026 02:00": the days and, when set, the times of an Event. */
export function eventWhen(
  e: Pick<EventDetail, 'startsOn' | 'endsOn' | 'startTime' | 'endTime'>,
  locale: string,
): string | null {
  const days = eventDays(e.startsOn, e.endsOn, locale);
  if (!days) return null;
  const start = shortTime(e.startTime);
  const end = shortTime(e.endTime);
  const times = start && end ? `${start}–${end}` : (start ?? (end ? `–${end}` : null));
  return times ? `${days}, ${times}` : days;
}

/** The value of the form for an Event, or the empty form for a new one. */
export function eventFormValue(e: EventDetail | null): FormValue {
  return {
    teamId: e?.teamId ?? '',
    title: e?.title ?? '',
    status: e?.status ?? '',
    descriptionMd: e?.descriptionMd ?? '',
    startsOn: e?.startsOn ?? '',
    startTime: shortTime(e?.startTime ?? null) ?? '',
    endsOn: e?.endsOn ?? '',
    endTime: shortTime(e?.endTime ?? null) ?? '',
    place: e?.place ?? '',
    participants: e?.participants ?? null,
    seriesId: e?.seriesId ?? '',
    seriesName: '',
    shopUrl: e?.shopUrl ?? '',
  };
}

/**
 * The form of `Folgeveranstaltung anlegen` (spec 003030): the name, the description, the
 * place, the shop, the team and the series of the Event, and no dates, status or links.
 */
export function followUpValue(e: EventDetail): FormValue {
  return {
    ...eventFormValue(null),
    teamId: e.teamId,
    title: e.title,
    descriptionMd: e.descriptionMd ?? '',
    place: e.place ?? '',
    shopUrl: e.shopUrl ?? '',
    seriesId: e.seriesId ?? '',
  };
}

const time = (value: unknown): string | null => {
  const t = text(value);
  return t ? (t.length === 5 ? `${t}:00` : t) : null;
};

const count = (value: unknown): number | null => {
  if (value === null || value === undefined || value === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? Math.trunc(n) : null;
};

/** The body of a create or a change; `seriesId` is the id of the series to save. */
export function eventBody(value: FormValue, seriesId: string | null): EventInput {
  return {
    teamId: text(value['teamId']),
    title: text(value['title']) ?? '',
    ...(text(value['status']) ? { status: text(value['status']) } : {}),
    descriptionMd: orNull(value['descriptionMd']),
    startsOn: orNull(value['startsOn']),
    startTime: time(value['startTime']),
    endsOn: orNull(value['endsOn']),
    endTime: time(value['endTime']),
    place: orNull(value['place']),
    participants: count(value['participants']),
    seriesId,
    shopUrl: orNull(value['shopUrl']),
  };
}

/**
 * The actions of an Event, for its detail and for its row (spec github.com/STUPA-MAKERS/ui-kit:003405):
 * Bearbeiten, Folgeveranstaltung anlegen, Löschen.
 */
export function eventActions(id: string, t: (key: TranslationKey) => string): readonly Action[] {
  return [
    {
      key: 'edit',
      label: t('action.edit'),
      icon: 'edit',
      priority: 'head',
      route: { commands: ['/events', id, 'edit'] },
    },
    {
      key: 'followUp',
      label: t('events.menu.followUp'),
      icon: 'repeat',
      priority: 'menu',
      route: { commands: ['/events', 'new'], query: { from: id } },
    },
    { key: 'delete', label: t('action.delete'), icon: 'trash', kind: 'danger', priority: 'menu' },
  ];
}

/** The actions of an Event that its row shows: Folgeveranstaltung anlegen and Löschen (spec 003407). */
const ROW_ACTIONS: ReadonlySet<string> = new Set(['followUp', 'delete']);

/** The entries of the ⋮ of an Event row (spec 003407). */
export const eventRowActions = (id: string, t: (key: TranslationKey) => string): readonly Action[] =>
  eventActions(id, t).filter((a) => ROW_ACTIONS.has(a.key));
