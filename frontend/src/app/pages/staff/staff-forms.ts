/**
 * The forms of the dialogs of the feature Personal (spec 003645, 003646) and the bodies that
 * the API takes from their values. Pure: a page gives the texts.
 */
import type {
  StaffAbsenceIn,
  StaffCorrectionIn,
  StaffEntryIn,
  StaffKind,
  StaffValueSetIn,
} from '@core/api/staff.service';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import type { FieldDef, FormDef } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import { momentOf, parseHours } from './staff.util';

/** `8:00` or `8,5`. */
export const HOURS = '^\\d{1,3}(:[0-5]\\d|[.,]\\d{1,2})?$';
/** The same with a sign. */
export const SIGNED_HOURS = '^[-−+]?\\d{1,4}(:[0-5]\\d|[.,]\\d{1,2})?$';

/** The keys of the SOLL fields of a value set, Monday first. */
export const SOLL_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const;

const WEEKDAYS: readonly TranslationKey[] = [
  'staff.weekday.mon',
  'staff.weekday.tue',
  'staff.weekday.wed',
  'staff.weekday.thu',
  'staff.weekday.fri',
  'staff.weekday.sat',
  'staff.weekday.sun',
];

/** The short name of a weekday, Monday is 0. */
export function weekdayLabel(index: number, t: Translate): string {
  return t(WEEKDAYS[index]);
}

const text = (value: FormValue, key: string): string => String(value[key] ?? '').trim();

/** The form of a time entry; `locked` adds the reason of a month that is not open (spec 003621). */
export function entryForm(t: Translate, endRequired: boolean, locked: boolean): FormDef {
  return {
    sections: [
      {
        key: 'entry',
        fields: [
          { key: 'day', kind: 'date', label: t('staff.field.day'), required: true },
          { key: 'begin', kind: 'time', label: t('staff.field.begin'), required: true, width: 'half' },
          { key: 'end', kind: 'time', label: t('staff.field.end'), required: endRequired, width: 'half' },
          { key: 'break', kind: 'number', label: t('staff.field.break'), min: 0, max: 1440, step: 1 },
          { key: 'remark', kind: 'text', label: t('staff.field.remark'), maxLength: 500 },
          {
            key: 'reason',
            kind: 'textarea',
            label: t('staff.field.reason'),
            required: true,
            visible: locked,
            maxLength: 500,
          },
        ],
      },
    ],
  };
}

/** The body of a time entry from the value of its form. */
export function entryBody(value: FormValue): StaffEntryIn {
  const day = text(value, 'day');
  return {
    beginsAt: momentOf(day, text(value, 'begin')),
    endsAt: text(value, 'end') ? momentOf(day, text(value, 'end')) : null,
    breakMinutes: Number(value['break'] ?? 0) || 0,
    remark: text(value, 'remark') || null,
    reason: text(value, 'reason') || null,
  };
}

/**
 * The form of an absence (spec 003611, 003615). A kind without a decision is an entered
 * absence: it has the mark for a certificate, and for a holder of the staff data the reason.
 */
export function absenceForm(options: {
  readonly t: Translate;
  readonly kinds: readonly StaffKind[];
  readonly kindId: unknown;
  /** The kind of the absence that the dialog changes; it stays an option. */
  readonly currentKindId: string | null;
  readonly manages: boolean;
}): FormDef {
  const { t, kinds } = options;
  const picked = kinds.find((k) => k.id === options.kindId);
  const entered = !!picked && !picked.needsDecision;
  return {
    sections: [
      {
        key: 'absence',
        fields: [
          {
            key: 'kindId',
            kind: 'select',
            label: t('staff.field.kind'),
            required: true,
            options: kinds
              .filter((k) => k.active || k.id === options.currentKindId)
              .map((k) => ({ value: k.id, label: k.name })),
          },
          { key: 'firstDay', kind: 'date', label: t('staff.field.firstDay'), required: true, width: 'half' },
          { key: 'lastDay', kind: 'date', label: t('staff.field.lastDay'), required: true, width: 'half' },
          { key: 'firstHalf', kind: 'switch', label: t('staff.field.firstHalf') },
          { key: 'lastHalf', kind: 'switch', label: t('staff.field.lastHalf') },
          { key: 'remark', kind: 'text', label: t('staff.field.remark'), maxLength: 500 },
          { key: 'certificate', kind: 'switch', label: t('staff.field.certificate'), visible: entered },
          {
            key: 'reason',
            kind: 'textarea',
            label: t('staff.field.reasonLocked'),
            visible: entered && options.manages,
            maxLength: 500,
          },
        ],
      },
    ],
  };
}

/** The body of an absence from the value of its form, or null while a required value is missing. */
export function absenceBody(value: FormValue): StaffAbsenceIn | null {
  const kindId = text(value, 'kindId');
  const firstDay = text(value, 'firstDay');
  const lastDay = text(value, 'lastDay');
  if (!kindId || !firstDay || !lastDay) return null;
  return {
    kindId,
    firstDay,
    lastDay,
    firstHalf: value['firstHalf'] === true,
    lastHalf: value['lastHalf'] === true,
    remark: text(value, 'remark') || null,
    certificate: value['certificate'] === true,
    reason: text(value, 'reason') || null,
  };
}

/** The fields of the start and the end of an employment. */
export function spanFields(t: Translate): readonly FieldDef[] {
  return [
    { key: 'startsOn', kind: 'date', label: t('staff.field.startsOn'), required: true, width: 'half' },
    { key: 'endsOn', kind: 'date', label: t('staff.field.endsOn'), width: 'half' },
  ];
}

/** The form of a value set (spec 003604). */
export function valueSetForm(t: Translate): FormDef {
  return {
    sections: [
      {
        key: 'values',
        fields: [
          { key: 'validFrom', kind: 'date', label: t('staff.field.validFrom'), required: true },
          ...SOLL_KEYS.map(
            (key, i): FieldDef => ({
              key,
              kind: 'text',
              label: t('staff.field.soll', { day: weekdayLabel(i, t) }),
              pattern: HOURS,
              patternError: t('staff.error.hours'),
              width: 'half',
            }),
          ),
          {
            key: 'vacationDays',
            kind: 'number',
            label: t('staff.field.vacationDays'),
            required: true,
            min: 0,
            max: 366,
            step: 0.5,
          },
        ],
      },
    ],
  };
}

/** The body of a value set from the value of its form; an empty SOLL is 0. */
export function valueSetBody(value: FormValue): StaffValueSetIn {
  return {
    validFrom: text(value, 'validFrom'),
    sollMinutes: SOLL_KEYS.map((key) => parseHours(text(value, key)) ?? 0),
    vacationDays: (Number(value['vacationDays'] ?? 0) || 0).toFixed(1),
  };
}

/** The form of start values, and with `reason` of a correction (spec 003616, 003618). */
export function balanceForm(t: Translate, reason: boolean): FormDef {
  return {
    sections: [
      {
        key: 'balance',
        fields: [
          { key: 'onDate', kind: 'date', label: t('staff.field.onDate'), required: true },
          {
            key: 'credit',
            kind: 'text',
            label: t('staff.field.credit'),
            pattern: SIGNED_HOURS,
            patternError: t('staff.error.hours'),
            width: 'half',
          },
          {
            key: 'vacationDays',
            kind: 'number',
            label: t('staff.field.vacationDelta'),
            min: -366,
            max: 366,
            step: 0.5,
            width: 'half',
          },
          {
            key: 'reason',
            kind: 'textarea',
            label: t('staff.field.reason'),
            required: true,
            visible: reason,
            maxLength: 500,
          },
        ],
      },
    ],
  };
}

/** The body of start values or of a correction from the value of its form. */
export function balanceBody(value: FormValue): StaffCorrectionIn {
  return {
    onDate: text(value, 'onDate'),
    creditMinutes: parseHours(text(value, 'credit').replace('+', '')) ?? 0,
    vacationDays: (Number(value['vacationDays'] ?? 0) || 0).toFixed(1),
    reason: text(value, 'reason'),
  };
}

/** How many years before the current one the year field offers. */
const YEARS_BACK = 10;

/** The field of the year of a list: the next year, the current one and the years before it. */
export function yearForm(now: number, shown: number, label: string): FormDef {
  const near = Array.from({ length: YEARS_BACK + 2 }, (_, i) => now + 1 - i);
  const all = near.includes(shown) ? near : [shown, ...near];
  return {
    sections: [
      {
        key: 'year',
        fields: [
          {
            key: 'year',
            kind: 'select',
            label,
            required: true,
            options: [...all].sort((a, b) => b - a).map((y) => ({ value: String(y), label: String(y) })),
          },
        ],
      },
    ],
  };
}
