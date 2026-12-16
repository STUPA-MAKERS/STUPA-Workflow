/**
 * The kit form of the own page of a team in the Verwaltung (spec 003598). The settings of each
 * team come first; the sections of a team with `meetings` on follow only while it is on.
 */
import type { TranslationKey } from '@core/i18n/translations';
import type { FieldDef, FormDef, SelectOption } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import {
  MAX_DELEGATION_LEAD_MINUTES,
  MAX_DELEGATIONS_PER_DELEGATE,
  TEAM_FEATURES,
  meetingsOn,
  percentOrNull,
} from './team-settings.util';

type Translate = (key: TranslationKey) => string;

/** The choices of the select fields, which the page reads from the API. */
export interface TeamSettingsChoices {
  /** Empty for the root team: it has no parent (spec 003529). */
  readonly parents: readonly SelectOption[];
  readonly langs: readonly SelectOption[];
  readonly cdVariants: readonly SelectOption[];
  /** `null` for a new team: it has no roles yet. */
  readonly roles: readonly SelectOption[] | null;
  readonly months: readonly SelectOption[];
}

/** The form of the page for the current value; `locked` disables each field (spec 003568). */
export function teamSettingsForm(
  value: FormValue,
  choices: TeamSettingsChoices,
  root: boolean,
  locked: boolean,
  t: Translate,
): FormDef {
  const off = locked ? { disabled: true } : {};
  const delegation = value['allowVoteDelegation'] === true;
  const team: readonly FieldDef[] = [
    { key: 'name', kind: 'text', label: t('admin.teams.name'), required: true, maxLength: 120, ...off },
    ...(root
      ? []
      : [
          {
            key: 'parentId',
            kind: 'select',
            label: t('admin.teams.parent'),
            required: true,
            search: true,
            options: choices.parents,
            ...off,
          } satisfies FieldDef,
        ]),
    {
      key: 'features',
      kind: 'multi-select',
      label: t('admin.teams.features'),
      options: TEAM_FEATURES.map((f) => ({
        value: f,
        label: t(`admin.teams.feature.${f}` as TranslationKey),
      })),
      ...off,
    },
    {
      key: 'defaultLang',
      kind: 'select',
      label: t('admin.teams.defaultLang'),
      width: 'half',
      options: choices.langs,
      ...off,
    },
    {
      key: 'cdVariantId',
      kind: 'select',
      label: t('admin.teams.cdVariant'),
      width: 'half',
      options: [{ value: '', label: t('admin.teams.cdVariantNone') }, ...choices.cdVariants],
      ...off,
    },
  ];
  if (!meetingsOn(value)) return { sections: [{ key: 'team', label: t('admin.teams.section.team'), fields: team }] };
  return {
    sections: [
      { key: 'team', label: t('admin.teams.section.team'), fields: team },
      {
        key: 'meetings',
        label: t('admin.teams.section.meetings'),
        fields: [
          ...(choices.roles
            ? [
                {
                  key: 'chairRoleId',
                  kind: 'select',
                  label: t('admin.teams.chairRole'),
                  width: 'half',
                  options: [{ value: '', label: t('admin.teams.chairRoleNone') }, ...choices.roles],
                  ...off,
                } satisfies FieldDef,
              ]
            : []),
          {
            key: 'termStartMonth',
            kind: 'select',
            label: t('admin.teams.termStartMonth'),
            width: 'half',
            options: choices.months,
            ...off,
          },
          { key: 'protocolsPublic', kind: 'switch', label: t('admin.teams.public'), ...off },
          {
            key: 'guestsMayVote',
            kind: 'switch',
            label: t('admin.teams.guestsMayVote'),
            disabled: locked || percentOrNull(value['quorumPercent']) !== null,
          },
        ],
      },
      {
        key: 'delegation',
        label: t('admin.teams.section.delegation'),
        fields: [
          { key: 'allowVoteDelegation', kind: 'switch', label: t('admin.teams.delegation'), ...off },
          {
            key: 'delegationLeadMinutes',
            kind: 'number',
            label: t('admin.teams.delegationLead'),
            min: 0,
            max: MAX_DELEGATION_LEAD_MINUTES,
            width: 'half',
            visible: delegation,
            ...off,
          },
          {
            key: 'delegationMaxPerDelegate',
            kind: 'number',
            label: t('admin.teams.delegationMax'),
            min: 1,
            max: MAX_DELEGATIONS_PER_DELEGATE,
            width: 'half',
            visible: delegation,
            ...off,
          },
          {
            key: 'delegationAllowExternal',
            kind: 'switch',
            label: t('admin.teams.delegationExternal'),
            visible: delegation,
            ...off,
          },
          {
            key: 'delegationInElections',
            kind: 'switch',
            label: t('admin.teams.delegationInElections'),
            visible: delegation,
            ...off,
          },
        ],
      },
      {
        key: 'quorum',
        label: t('admin.teams.section.quorum'),
        fields: [
          { key: 'quorumPercent', kind: 'number', label: t('admin.teams.quorum'), min: 0, max: 100, width: 'half', ...off },
          {
            key: 'quorumMinPresent',
            kind: 'number',
            label: t('admin.teams.quorumMinPresent'),
            min: 1,
            max: 1000,
            width: 'half',
            ...off,
          },
          {
            key: 'repeatQuorumPercent',
            kind: 'number',
            label: t('admin.teams.repeatQuorum'),
            min: 0,
            max: 100,
            width: 'half',
            ...off,
          },
        ],
      },
      {
        key: 'mail',
        label: t('admin.teams.section.mail'),
        fields: [{ key: 'mailRecipients', kind: 'textarea', label: t('admin.teams.mailRecipients'), ...off }],
      },
    ],
  };
}
