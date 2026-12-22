import type {
  AnswerKey,
  AppointmentInput,
  CalendarEntry,
  EntryKind,
} from '@core/api/calendar.service';
import type { TranslationKey } from '@core/i18n/translations';
import { shortTime } from '@shared/date-format';
import { LIST_CHUNK, filterKind, shiftDay } from '@stupa-makers/ui-kit/views/calendar';
import type { CalendarView, DayRange, Spanned } from '@stupa-makers/ui-kit/views/calendar';

/*
 * The calendar helpers of the views are in the kit (`/views/calendar`, ui-kit 002272); this file
 * adds the parts of the page: the stored view, the routes, the Termin form and the text keys of
 * the app catalogue.
 */
export {
  CELL_ROOM,
  FILTER_KINDS,
  HOUR_REM,
  LIST_CHUNK,
  MIN_BLOCK,
  OPEN_HOUR,
  OVERLAP_HEAD,
  OVERLAP_INDENT,
  SHORT_BLOCK,
  DAY_HOURS,
  allDayOf,
  answerKind,
  dayBlocks,
  dayList,
  daysBetween,
  entryIcon,
  entryTime,
  filterKind,
  hasEnded,
  hoursOf,
  isSpan,
  isTimed,
  laneCount,
  mergeEntries,
  monthRows,
  onDay,
  openHour,
  singleDay,
  spanText,
  visibleEntries,
  weekBars,
} from '@stupa-makers/ui-kit/views/calendar';
export type {
  Bar,
  Block,
  CalendarView,
  DayRange,
  FilterKind,
  MonthCell,
  MonthRow,
  Spanned,
} from '@stupa-makers/ui-kit/views/calendar';

/** The key in `localStorage` that kept the chosen view before the calendar screen of the kit stored it. */
export const VIEW_STORAGE_KEY = 'ap.calendar.view';

/**
 * The view that this browser chose last under the old key, else the month: the first value
 * of the page until the screen stores a pick. A blocked storage gives the month.
 */
export function readStoredView(): CalendarView {
  try {
    return localStorage.getItem(VIEW_STORAGE_KEY) === 'week' ? 'week' : 'month';
  } catch {
    return 'month';
  }
}

/**
 * The days of `range` in parts of at most `size` days, the first part from the first day.
 * The server answers at most 100 days in one read.
 */
export function rangeChunks(range: DayRange, size: number = LIST_CHUNK): readonly DayRange[] {
  const end = shiftDay(range.from, size - 1);
  return end >= range.to
    ? [range]
    : [{ from: range.from, to: end }, ...rangeChunks({ from: shiftDay(end, 1), to: range.to }, size)];
}

/** The text key of the kind of an entry. */
export function kindKey(kind: EntryKind): TranslationKey {
  return `calendar.kind.${filterKind(kind)}`;
}

/**
 * The route that an entry opens, or null for a Termin and an external entry (a dialog). The
 * page has no entry of the kit kind `plain`; it has no route.
 */
export function entryLink(e: { readonly kind: EntryKind | 'plain'; readonly id: string }): {
  readonly commands: readonly string[];
  readonly queryParams?: Readonly<Record<string, string>>;
} | null {
  switch (e.kind) {
    case 'meeting':
      return { commands: ['/meetings', e.id] };
    case 'card':
      return { commands: ['/todos'], queryParams: { card: e.id } };
    case 'event':
      return { commands: ['/events'], queryParams: { id: e.id } };
    case 'appointment':
    case 'external':
    case 'plain':
      return null;
  }
}

/** The form of the Termin dialog. The times are `HH:MM`, and empty for an all-day Termin. */
export interface AppointmentForm {
  readonly title: string;
  readonly allDay: boolean;
  readonly startsOn: string;
  readonly endsOn: string;
  readonly startTime: string;
  readonly endTime: string;
  readonly place: string;
  readonly description: string;
  readonly forAll: boolean;
  readonly public: boolean;
}

/** A new Termin on `day`: all-day, one day. */
export function emptyForm(day: string): AppointmentForm {
  return {
    title: '',
    allDay: true,
    startsOn: day,
    endsOn: day,
    startTime: '09:00',
    endTime: '10:00',
    place: '',
    description: '',
    forAll: false,
    public: false,
  };
}

/** The reason why a form cannot be saved, or null. */
export type FormError = 'title' | 'days' | 'times';

export function formError(form: AppointmentForm): FormError | null {
  if (!form.title.trim()) return 'title';
  if (!form.startsOn || !form.endsOn || form.endsOn < form.startsOn) return 'days';
  if (form.allDay) return null;
  if (!form.startTime || !form.endTime) return 'times';
  return form.endsOn === form.startsOn && form.endTime <= form.startTime ? 'times' : null;
}

/** The request body of a form with its invitations. */
export function toInput(
  form: AppointmentForm,
  teamIds: readonly string[],
  principalIds: readonly string[],
): AppointmentInput {
  return {
    title: form.title.trim(),
    startsOn: form.startsOn,
    endsOn: form.endsOn,
    startTime: form.allDay ? null : `${shortTime(form.startTime)}:00`,
    endTime: form.allDay ? null : `${shortTime(form.endTime)}:00`,
    place: form.place.trim() || null,
    description: form.description.trim() || null,
    forAll: form.forAll,
    public: form.public,
    teamIds,
    principalIds,
  };
}

/** The text key of an answer. */
export function answerKey(answer: AnswerKey): TranslationKey {
  return `calendar.answer.${answer}`;
}

/** The entry of the grid that stands for a Termin, so a save shows without a second read. */
export function entryOf(
  a: Spanned & { readonly id: string; readonly title: string; readonly place: string | null },
  teams: readonly { readonly id: string; readonly name: string }[],
  myAnswer: AnswerKey | null,
): CalendarEntry {
  return {
    kind: 'appointment',
    id: a.id,
    title: a.title,
    startsOn: a.startsOn,
    endsOn: a.endsOn,
    startTime: a.startTime,
    endTime: a.endTime,
    place: a.place,
    source: teams[0]?.name ?? null,
    teamIds: teams.map((t) => t.id),
    mine: true,
    myAnswer,
  };
}
