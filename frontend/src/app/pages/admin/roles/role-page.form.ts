/**
 * The form and the permission groups of the page of a role (spec 003903), and the mapping
 * between the role and the value of the form.
 */
import type { I18nMap } from '@core/api/models';
import type { TranslationKey } from '@core/i18n/translations';
import type { FieldDef, FormDef, SelectOption } from '@stupa-makers/ui-kit';
import type { FormValue, SettingsGroup } from '@stupa-makers/ui-kit/screens';
import { NO_ROLE_TERMS, ROLE_KEY_PATTERN, type RoleTerms, type TeamRole } from '../admin.models';
import { permissionSections } from './permission-sections';

type Translate = (key: TranslationKey, params?: Record<string, string | number>) => string;

/** What the form needs beside its value. */
export interface RoleFormChoices {
  readonly isNew: boolean;
  /** The source of a protected role never changes. */
  readonly sourceFixed: boolean;
  readonly langs: readonly string[];
  readonly months: readonly SelectOption[];
}

const nameKey = (lang: string): string => `name.${lang}`;

/** The value of the form for a role; a new role starts with the source `manual`. */
export function roleValue(role: TeamRole | null, langs: readonly string[]): FormValue {
  const terms = role ? (role.terms ?? NO_ROLE_TERMS) : { ...NO_ROLE_TERMS, source: 'manual' as const };
  return {
    key: role?.key ?? '',
    ...Object.fromEntries(langs.map((l) => [nameKey(l), role?.name[l] ?? ''])),
    source: terms.source,
    holderLimit: terms.holderLimit,
    termEndDay: terms.termEndDay,
    termEndMonth: terms.termEndMonth === null ? '' : String(terms.termEndMonth),
  };
}

const whole = (value: unknown): number | null => {
  const n = Number.parseInt(String(value ?? ''), 10);
  return Number.isFinite(n) && n > 0 ? n : null;
};

/** The terms of the value; a role with the source `oidc` has no limit and no default end. */
export function termsOfValue(value: FormValue): RoleTerms {
  if (value['source'] !== 'manual') return NO_ROLE_TERMS;
  return {
    source: 'manual',
    holderLimit: whole(value['holderLimit']),
    termEndDay: whole(value['termEndDay']),
    termEndMonth: whole(value['termEndMonth']),
  };
}

/** The name of the value: each language with a text. */
export function nameOfValue(value: FormValue, langs: readonly string[]): I18nMap {
  return Object.fromEntries(
    langs.map((l) => [l, String(value[nameKey(l)] ?? '').trim()] as const).filter(([, text]) => text),
  );
}

export function keyOfValue(value: FormValue): string {
  return String(value['key'] ?? '').trim();
}

export function keyValid(value: FormValue): boolean {
  return ROLE_KEY_PATTERN.test(keyOfValue(value));
}

/** The fields of the role: the key, the name in each language, the source and the terms. */
export function roleForm(value: FormValue, choices: RoleFormChoices, off: boolean, t: Translate): FormDef {
  const manual = value['source'] === 'manual';
  const fields: readonly FieldDef[] = [
    {
      key: 'key',
      kind: 'text',
      label: t('admin.roles.roleKey'),
      required: choices.isNew,
      maxLength: 64,
      code: true,
      disabled: off || !choices.isNew,
    },
    ...choices.langs.map(
      (l): FieldDef => ({
        key: nameKey(l),
        kind: 'text',
        label: t('admin.roles.name', { lang: l.toUpperCase() }),
        maxLength: 120,
        width: 'half',
        disabled: off,
      }),
    ),
    {
      key: 'source',
      kind: 'select',
      label: t('admin.roleTerms.source'),
      width: 'half',
      options: [
        { value: 'manual', label: t('admin.roleTerms.source.manual') },
        { value: 'oidc', label: t('admin.roleTerms.source.oidc') },
      ],
      disabled: off || choices.sourceFixed,
    },
    {
      key: 'holderLimit',
      kind: 'number',
      label: t('admin.roleTerms.limit'),
      min: 1,
      width: 'half',
      visible: manual,
      disabled: off,
    },
    {
      key: 'termEndDay',
      kind: 'number',
      label: t('admin.roleTerms.endDay'),
      min: 1,
      max: 31,
      width: 'half',
      visible: manual,
      disabled: off,
    },
    {
      key: 'termEndMonth',
      kind: 'select',
      label: t('admin.roleTerms.endMonth'),
      width: 'half',
      options: [{ value: '', label: t('admin.roleTerms.endNone') }, ...choices.months],
      visible: manual,
      disabled: off,
    },
  ];
  return { sections: [{ key: 'role', fields }] };
}

/**
 * The permissions of the catalogue as groups of switches. The label of a switch is the name
 * of the permission and the line below it the key; a key without a name is the label
 * (spec 003018). `all` marks each permission as held (the role `admin` of the root team).
 */
export function permissionGroups(
  catalogue: readonly string[],
  held: ReadonlySet<string>,
  off: boolean,
  all: boolean,
  t: Translate,
): readonly SettingsGroup[] {
  return permissionSections(catalogue).map((section) => ({
    key: section.key,
    label: t(section.title),
    rows: section.keys.map((perm) => {
      const nameId = `admin.perm.${perm}` as TranslationKey;
      const name = t(nameId);
      return {
        key: perm,
        label: name === nameId ? perm : name,
        ...(name === nameId ? {} : { meta: perm, code: 'meta' as const }),
        control: 'switch' as const,
        value: all || held.has(perm),
        disabled: off || all,
      };
    }),
  }));
}
