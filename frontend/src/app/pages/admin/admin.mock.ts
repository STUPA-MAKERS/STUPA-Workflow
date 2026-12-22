/**
 * Mock seed data for the admin area. It stays active only while the admin API and the
 * site-config are not fully merged (`USE_MOCK_API`). Delete this file together with the
 * mock branches in `AdminApiService` once the backend merge lands.
 */
import type {
  AdminPrincipal,
  AuditActor,
  AuditEntry,
  AuditVerification,
  Backup,
  ErasureRequest,
  ApplicationTypeFull,
  ApplicationTypeGroupFull,
  Branding,
  CdVariant,
  ConfigRevision,
  FlowGraph,
  FormDraft,
  GuestSettings,
  TeamDefaults,
  MeetingPeriods,
  MeetingSettings,
  FeatureSwitches,
  HelpSettings,
  PaperlessConnection,
  PaperlessImportState,
  PaperlessTag,
  LoginSettings,
  MailTemplate,
  FormOverviewItem,
  Team,
  TeamMembership,
  TeamMembershipMapping,
  TeamRole,
  TeamRoleMapping,
  GroupMapping,
  MergeArea,
  MergeConflict,
  MergePreview,
  Role,
  WebhookCatalogEvent,
  WebhookConfig,
  WebhookDeliveryStatus,
  RoleMembership,
} from './admin.models';
import { MERGE_AREAS } from './admin.models';

/**
 * A copy of `T` whose fields can change. The mock store is the in-memory stand-in for the
 * database, so its rows change in place like ORM rows, while the DTO types stay readonly.
 */
export type MockRow<T> = T extends readonly (infer U)[]
  ? MockRow<U>[]
  : T extends object
    ? { -readonly [K in keyof T]: MockRow<T[K]> }
    : T;

/**
 * The permission catalogue of mock mode: the keys of `backend/app/shared/permissions.py`
 * (spec 003537). A contract test compares the two lists.
 */
export const MOCK_PERMISSIONS: readonly string[] = [
  'org.application.view',
  'org.application.view_all',
  'org.application.status.change',
  'org.application.status.force',
  'org.application.decision.record',
  'org.application.decision.amend',
  'org.application.edit',
  'org.application.edit_locked',
  'org.application.delete',
  'org.application.archive',
  'org.application.create_on_behalf',
  'org.application.type.change',
  'org.application.export',
  'org.finance.budget.view',
  'org.finance.budget.configure',
  'org.finance.booking.manage',
  'org.finance.plan.manage',
  'org.finance.export',
  'org.finance.order.manage',
  'org.finance.invoice.manage',
  'org.calendar.manage',
  'org.calendar.publish',
  'org.document.view',
  'org.document.manage',
  'org.graph.view',
  'org.integration.paperless.use',
  'org.integration.pretix.use',
  'org.integration.mcp.use',
  'org.admin.site.manage',
  'org.admin.feature.manage',
  'org.admin.translation.manage',
  'org.admin.team.manage',
  'org.admin.role.manage',
  'org.admin.office.assign',
  'org.admin.user.manage',
  'org.admin.user.merge',
  'org.admin.user.revoke_groups',
  'org.admin.type.manage',
  'org.admin.type.delete',
  'org.admin.form.manage',
  'org.admin.flow.manage',
  'org.admin.status.manage',
  'org.admin.deadline.manage',
  'org.admin.cd_variant.manage',
  'org.admin.doc_template.manage',
  'org.admin.integration.manage',
  'org.admin.notification.manage',
  'org.admin.webhook.manage',
  'org.admin.staff.manage',
  'org.staff.absence.view',
  'org.staff.approve',
  'org.staff.manage',
  'org.audit.view',
  'org.audit.revert',
  'org.privacy.erase',
  'org.privacy.export',
  'org.admin.privacy.manage',
  'org.backup.manage',
  'team.view',
  'team.role.manage',
  'team.info.edit',
  'team.member.notify',
  'team.meeting.view',
  'team.meeting.edit',
  'team.meeting.run',
  'team.meeting.delete_final',
  'team.vote.run',
  'team.vote.cast',
  'team.protocol.edit',
  'team.protocol.finalize',
  'team.board.view',
  'team.board.edit',
  'team.board.configure',
  'team.vote.substitute',
];

/**
 * The persons of the admin mock. The first entries are accounts of an earlier OIDC
 * provider: these persons log in with a new `sub` and appear twice. The first one can be
 * merged into Robin Mitglied without a conflict; a merge into Alex Admin shows the
 * conflicts.
 */
export const MOCK_PRINCIPALS: readonly AdminPrincipal[] = [
  {
    id: 'p-old-1',
    sub: 'e03ad7d7-5c1e-4f0a-9a3b-6f2a1d9c8b70',
    email: 'robin.mitglied@stupa-alt.example',
    displayName: 'Robin Mitglied (Keycloak)',
    lastLogin: '2025-11-14T08:30:00+00:00',
    oidcGroups: ['stupa-mitglieder'],
    assignments: [],
  },
  {
    id: 'p-old-2',
    sub: '7b9c1f20-0d4e-4a51-8b6f-2c3e4d5f6a7b',
    email: 'alex@stupa-alt.example',
    displayName: 'Alex Admin (Keycloak)',
    lastLogin: '2025-10-02T12:00:00+00:00',
    oidcGroups: [],
    assignments: [],
    active: false,
    mergedIntoId: 'p-1',
    mergedIntoName: 'Alex Admin',
    mergedAt: '2026-10-05T09:12:00+00:00',
  },
  {
    id: 'p-1',
    sub: 'kc|alex.admin',
    email: 'alex@stupa.example',
    displayName: 'Alex Admin',
    lastLogin: '2026-06-06T18:20:00+00:00',
    oidcGroups: ['stupa-admins'],
    assignments: [
      {
        id: 'a-1',
        principalId: 'p-1',
        roleId: 'r-admin',
        grantedBy: 'bootstrap',
      },
    ],
  },
  {
    id: 'p-2',
    sub: 'kc|robin.member',
    email: 'robin@stupa.example',
    displayName: 'Robin Mitglied',
    lastLogin: '2026-06-05T09:00:00+00:00',
    oidcGroups: ['stupa-mitglieder'],
    assignments: [
      {
        id: 'a-2',
        principalId: 'p-2',
        roleId: 'r-member',
        grantedBy: 'kc|alex.admin',
      },
    ],
  },
  {
    id: 'p-3',
    sub: 'kc|sam.neu',
    email: 'sam@stupa.example',
    displayName: 'Sam Neu',
    lastLogin: null,
    oidcGroups: [],
    assignments: [],
  },
  {
    id: 'p-4',
    sub: 'kc|kim.kasse',
    email: 'kim@stupa.example',
    displayName: 'Kim Kasse',
    lastLogin: '2026-06-04T07:45:00+00:00',
    oidcGroups: ['stupa-mitglieder', 'stupa-referate', 'asta-referate'],
    assignments: [],
  },
  {
    id: 'p-5',
    sub: 'kc|jo.alt',
    email: 'jo@stupa.example',
    displayName: 'Jo Ehemalig',
    lastLogin: '2026-02-11T12:10:00+00:00',
    active: false,
    oidcGroups: ['stupa-mitglieder'],
    assignments: [],
  },
  ...(
    [
      ['p-6', 'pat.protokoll', 'Pat Protokoll', ['stupa-mitglieder', 'stupa-protokoll']],
      ['p-7', 'toni.vorsitz', 'Toni Vorsitz', ['stupa-mitglieder', 'stupa-sitzungsleitung', 'asta-referate', 'asta-vorstand']],
      ['p-8', 'mika.muster', 'Mika Muster', ['stupa-mitglieder']],
      ['p-9', 'charlie.probe', 'Charlie Probe', ['stupa-mitglieder']],
      ['p-10', 'dana.demo', 'Dana Demo', ['stupa-mitglieder']],
      ['p-11', 'eli.exempel', 'Eli Exempel', ['stupa-mitglieder']],
    ] as const
  ).map(
    ([id, user, name, groups]): AdminPrincipal => ({
      id,
      sub: `kc|${user}`,
      email: `${user}@stupa.example`,
      displayName: name,
      lastLogin: '2026-06-03T16:00:00+00:00',
      oidcGroups: [...groups],
      assignments: [],
    }),
  ),
];

/**
 * The id of the mock Studierendenparlament. It is the id of the core mock API
 * (`mock-api.interceptor.ts`), where the mock principal manages this Team
 * (`session_manage_teams`). With the same id, "Neue Sitzung" offers it.
 */
export const MOCK_TEAM_STUPA_ID = 'g0000000-0000-0000-0000-000000000001';

export const MOCK_TEAMS: readonly Team[] = [
  { id: MOCK_TEAM_STUPA_ID, name: 'Studierendenparlament', cdVariantId: 'cd-stupa', defaultLang: 'de', allowVoteDelegation: true, delegationLeadMinutes: 60, delegationAllowExternal: false, delegationMaxPerDelegate: 2, delegationInElections: false, quorumPercent: 50 },
  { id: 'g-asta', name: 'AStA', cdVariantId: 'cd-asta', defaultLang: 'de', allowVoteDelegation: false, delegationLeadMinutes: 0, delegationAllowExternal: false, quorumPercent: null },
];

/**
 * Fallback role list for the options provider, while the roles of the root team stay
 * empty or absent. It mirrors the seed roles from `auth/seed`
 * (member/referent/vorstand/admin).
 */
export const MOCK_ROLES: readonly Role[] = [
  { id: 'r-member', key: 'member', label: { de: 'Mitglied', en: 'Member' }, permissions: ['org.application.view'] },
  { id: 'r-referent', key: 'referent', label: { de: 'Referent:in', en: 'Officer' }, permissions: ['org.application.view', 'org.application.edit', 'org.application.status.change'] },
  { id: 'r-vorstand', key: 'vorstand', label: { de: 'Vorstand', en: 'Board' }, permissions: ['org.application.view', 'org.finance.budget.view', 'team.meeting.view'], terms: { source: 'manual', holderLimit: 2, termEndDay: 30, termEndMonth: 9 } },
  { id: 'r-admin', key: 'admin', label: { de: 'Administration', en: 'Administration' }, permissions: [...MOCK_PERMISSIONS] },
];

/**
 * The forced roles of each mock team (mirror of `FORCED_TEAM_ROLES` in the backend)
 * and one own role of the Studierendenparlament.
 */
export const MOCK_TEAM_ROLES: readonly TeamRole[] = [
  ...MOCK_TEAMS.map((g) => ({ g, k: g.id === MOCK_TEAM_STUPA_ID ? 'stupa' : 'asta' })).flatMap(({ g, k }) => [
    { id: `gr-${k}-vorstand`, teamId: g.id, key: 'vorstand', name: { de: 'Vorstand', en: 'Board' }, forced: true, permissions: ['team.meeting.run', 'team.vote.run', 'team.vote.cast', 'team.protocol.edit', 'team.protocol.finalize'] },
    { id: `gr-${k}-manager`, teamId: g.id, key: 'manager', name: { de: 'Manager', en: 'Manager' }, forced: true, permissions: ['team.meeting.run', 'team.vote.run', 'team.vote.cast', 'team.protocol.edit', 'team.protocol.finalize'] },
    { id: `gr-${k}-member`, teamId: g.id, key: 'member', name: { de: 'Mitglied', en: 'Member' }, forced: true, permissions: ['team.vote.cast'] },
  ]),
  { id: 'gr-stupa-protokoll', teamId: MOCK_TEAM_STUPA_ID, key: 'protokoll', name: { de: 'Protokoll', en: 'Minutes' }, forced: false, permissions: ['team.vote.cast', 'team.protocol.edit'], terms: { source: 'manual', holderLimit: 1, termEndDay: null, termEndMonth: null } },
  { id: 'gr-stupa-substitute', teamId: MOCK_TEAM_STUPA_ID, key: 'stellvertretung', name: { de: 'Stellvertretung', en: 'Substitute' }, forced: false, permissions: ['team.view', 'team.meeting.view', 'team.vote.substitute'] },
];

/** The memberships of the roles that the page "Inhaber" shows (spec 003549). */
export const MOCK_ROLE_MEMBERSHIPS: readonly RoleMembership[] = [
  { id: 'ms-1', roleId: 'r-vorstand', principalId: 'p-1', displayName: 'Alex Admin', validFrom: '2026-10-01', validUntil: '2027-09-30', source: 'manual', represents: [] },
  { id: 'ms-2', roleId: 'r-vorstand', principalId: 'p-4', displayName: 'Kim Kasse', validFrom: '2026-10-01', validUntil: null, source: 'manual', represents: [] },
  { id: 'ms-3', roleId: 'r-vorstand', principalId: 'p-5', displayName: 'Jo Ehemalig', validFrom: '2025-10-01', validUntil: '2026-09-30', source: 'manual', represents: [] },
  { id: 'ms-4', roleId: 'r-referent', principalId: 'p-2', displayName: 'Robin Mitglied', validFrom: '2026-04-01', validUntil: null, source: 'oidc', represents: [] },
  { id: 'ms-5', roleId: 'gr-stupa-protokoll', principalId: 'p-3', displayName: 'Sam Neu', validFrom: '2026-11-01', validUntil: null, source: 'manual', represents: [] },
];

/** Read-only memberships. In the real backend the OIDC group sync writes them. */
export const MOCK_TEAM_MEMBERSHIPS: readonly TeamMembership[] = [
  { id: 'gms-1', principalId: 'p-1', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-vorstand' },
  { id: 'gms-2', principalId: 'p-2', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-member' },
  { id: 'gms-3', principalId: 'p-6', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-protokoll' },
  { id: 'gms-4', principalId: 'p-7', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-manager' },
  { id: 'gms-5', principalId: 'p-4', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-member' },
  { id: 'gms-6', principalId: 'p-8', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-member' },
  { id: 'gms-7', principalId: 'p-9', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-member' },
  { id: 'gms-8', principalId: 'p-10', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-member' },
  { id: 'gms-9', principalId: 'p-11', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-member' },
  { id: 'gms-10', principalId: 'p-4', teamId: 'g-asta', teamRoleId: 'gr-asta-member' },
  { id: 'gms-11', principalId: 'p-7', teamId: 'g-asta', teamRoleId: 'gr-asta-vorstand' },
];

/** OIDC group → global role. */
export const MOCK_GROUP_MAPPINGS: readonly GroupMapping[] = [
  { id: 'gm-1', oidcGroup: 'stupa-admins', roleId: 'r-admin' },
  { id: 'gm-2', oidcGroup: 'stupa-referate', roleId: 'r-referent' },
];

/** OIDC group → team membership. */
export const MOCK_TEAM_MEMBERSHIP_MAPPINGS: readonly TeamMembershipMapping[] = [
  { id: 'gmm-1', teamId: MOCK_TEAM_STUPA_ID, oidcGroup: 'stupa-mitglieder' },
  { id: 'gmm-2', teamId: 'g-asta', oidcGroup: 'asta-referate' },
];

/** OIDC group → role of one team. */
export const MOCK_TEAM_ROLE_MAPPINGS: readonly TeamRoleMapping[] = [
  { id: 'grm-1', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-vorstand', oidcGroup: 'stupa-praesidium' },
  { id: 'grm-2', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-manager', oidcGroup: 'stupa-sitzungsleitung' },
  { id: 'grm-3', teamId: MOCK_TEAM_STUPA_ID, teamRoleId: 'gr-stupa-protokoll', oidcGroup: 'stupa-protokoll' },
  { id: 'grm-4', teamId: 'g-asta', teamRoleId: 'gr-asta-vorstand', oidcGroup: 'asta-vorstand' },
];

/** Seed for the forms overview, until `/admin/application-types` is real. */
export const MOCK_FORMS: readonly FormOverviewItem[] = [
  { id: 'f-foerderung', name: { de: 'Förderantrag', en: 'Funding application' }, teamId: MOCK_TEAM_STUPA_ID, status: 'active', version: 3 },
  { id: 'f-veranstaltung', name: { de: 'Veranstaltungsantrag', en: 'Event application' }, teamId: 'g-asta', status: 'active', version: 2 },
  { id: 'f-anschaffung', name: { de: 'Anschaffungsantrag', en: 'Procurement application' }, teamId: MOCK_TEAM_STUPA_ID, status: 'draft', version: 1 },
  { id: 'f-altfall', name: { de: 'Härtefallantrag', en: 'Hardship application' }, teamId: 'g-asta', status: 'inactive', version: 5 },
];

/** Application types/forms for the forms builder — mock until the backend is real. */
export const MOCK_APP_TYPES: readonly ApplicationTypeFull[] = [
  { id: 'f-foerderung', name: { de: 'Förderantrag', en: 'Funding application' }, teamId: MOCK_TEAM_STUPA_ID, hasBudget: true, activeFormVersionId: 'fv-foerderung-3', activeFormVersion: 3, groupId: 'atg-projekte', position: 0, signatureRows: [{ label: 'Sachlich richtig', signer: 'Finanzreferent:in' }, { label: 'Ausführungsermächtigt', signer: 'Haushaltsbeauftragte:r' }], comparisonOffers: { required: true, minCount: 3 } },
  { id: 'f-veranstaltung', name: { de: 'Veranstaltungsantrag', en: 'Event application' }, teamId: 'g-asta', hasBudget: false, activeFormVersionId: 'fv-veranstaltung-2', activeFormVersion: 2, groupId: 'atg-projekte', position: 1, public: false, teamIds: ['a8000000-0000-4000-8000-000000000001', 'a8000000-0000-4000-8000-000000000002'] },
  { id: 'f-anschaffung', name: { de: 'Anschaffungsantrag', en: 'Procurement application' }, teamId: MOCK_TEAM_STUPA_ID, hasBudget: true, activeFormVersionId: null, activeFormVersion: null, groupId: null, position: 0 },
];

/** The groups of Antragsarten (spec 001180). */
export const MOCK_APP_TYPE_GROUPS: readonly ApplicationTypeGroupFull[] = [
  {
    id: 'atg-projekte',
    name: { de: 'Projektanträge', en: 'Project applications' },
    text: {
      de: 'Anträge mit **Kostenaufstellung**. Pro Kostenposition sind mindestens drei Vergleichsangebote nötig.',
      en: 'Applications with a **cost list**. Each cost item needs at least three comparison offers.',
    },
    position: 0,
  },
  { id: 'atg-spezial', name: { de: 'Speziellere Anträge', en: 'Special applications' }, text: {}, position: 1 },
];

/** Form drafts per type — raw fields + description of the forms editor. */
export const MOCK_FORM_DRAFTS: Record<string, FormDraft> = {
  'f-foerderung': {
    applicationTypeId: 'f-foerderung',
    formVersionId: 'fv-foerderung-3',
    version: 3,
    active: true,
    rules: [
      { logic: { '>=': [{ var: 'amount' }, 500] }, message: { de: 'Ab 500 € braucht der Antrag drei Angebote.', en: 'From 500 € the application needs three offers.' }, severity: 'warn' },
      { logic: { '<=': [{ var: 'amount' }, 0] }, message: { de: 'Der Betrag muss größer als 0 € sein.', en: 'The amount must be above 0 €.' }, severity: 'block' },
    ],
    description: {
      de: 'Bitte beschreibe dein Förderprojekt möglichst genau.\n\nAnträge werden im STUPA beraten.',
      en: 'Please describe your funding project as precisely as possible.',
    },
    /**
     * Two steps with one field of each family that has its own options: choice options,
     * cost positions, a currency range and a computed field.
     */
    fields: [
      { key: 'section_0', type: 'section', label: { de: 'Vorhaben', en: 'Project' } },
      { key: 'title', type: 'text', label: { de: 'Projekttitel', en: 'Project title' }, required: true },
      { key: 'description', type: 'textarea', label: { de: 'Beschreibung', en: 'Description' }, help: { de: 'Worum geht es?', en: 'What is it about?' }, required: true },
      { key: 'datum', type: 'date', label: { de: 'Datum', en: 'Date' } },
      { key: 'teilnehmende', type: 'number', label: { de: 'Erwartete Teilnehmende', en: 'Expected participants' } },
      {
        key: 'kategorie',
        type: 'multiselect',
        label: { de: 'Kategorie', en: 'Category' },
        help: { de: 'Mehrere Kategorien möglich.', en: 'Several categories possible.' },
        options: [
          { value: 'kultur', label: { de: 'Kultur', en: 'Culture' } },
          { value: 'bildung', label: { de: 'Bildung', en: 'Education' } },
          { value: 'sport', label: { de: 'Sport', en: 'Sports' } },
        ],
      },
      { key: 'section_1', type: 'section', label: { de: 'Kosten', en: 'Costs' } },
      { key: 'kosten', type: 'positions', label: { de: 'Kostenaufstellung', en: 'Cost breakdown' }, required: true, validation: { minOffers: 2, minPositions: 1 } },
      { key: 'amount', type: 'currency', label: { de: 'Beantragte Summe', en: 'Requested amount' }, required: true, validation: { min: 0 }, isPromoted: true, promoteTarget: 'amount' },
      {
        key: 'einnahmen',
        type: 'computed',
        label: { de: 'Erwartete Einnahmen', en: 'Expected income' },
        visibleIf: { '>': [{ var: 'teilnehmende' }, 0] },
        compute: { '*': [{ var: 'teilnehmende' }, 5] },
      },
      { key: 'iban', type: 'iban', label: { de: 'IBAN für die Auszahlung', en: 'IBAN for the payout' }, required: true, isPII: true },
    ],
  },
  'f-veranstaltung': {
    applicationTypeId: 'f-veranstaltung',
    formVersionId: 'fv-veranstaltung-2',
    version: 2,
    active: true,
    description: { de: '', en: '' },
    fields: [
      { key: 'event_name', type: 'text', label: { de: 'Name der Veranstaltung', en: 'Event name' }, required: true },
      { key: 'date', type: 'date', label: { de: 'Datum', en: 'Date' }, required: true },
    ],
  },
};

const NO_FILTER = { teamIds: [], typeIds: [], stateKeys: [] } as const;

export const MOCK_WEBHOOKS: readonly WebhookConfig[] = [
  {
    id: 'wh-1',
    name: 'Matrix-Bridge',
    url: 'https://hooks.example.org/matrix',
    active: true,
    subscriptions: [
      { event: 'application.created', fields: ['title', 'type', 'team', 'amount', 'url'] },
      { event: 'application.transition', fields: ['title', 'toStatus', 'url'] },
    ],
    ...NO_FILTER,
  },
  {
    id: 'wh-2',
    name: 'Archiv-Export',
    url: 'https://archive.example.org/api/hooks/protocols/receive-and-store-every-final-protocol',
    active: true,
    subscriptions: [
      { event: 'protocol.finalized', fields: ['meetingTitle', 'team', 'publicUrl'] },
    ],
    ...NO_FILTER,
  },
  {
    id: 'wh-3',
    name: 'Kalender',
    url: 'https://calendar.example.org/hook',
    active: true,
    subscriptions: [
      { event: 'meeting.created', fields: ['title', 'date', 'startTime', 'location'] },
    ],
    ...NO_FILTER,
  },
  {
    id: 'wh-4',
    name: 'Test-Endpunkt',
    url: 'https://test.example.org/hook',
    active: false,
    subscriptions: [],
    ...NO_FILTER,
  },
];
/** The webhook event catalog of the backend (`app/modules/webhooks/catalog.py`). */
export const MOCK_WEBHOOK_CATALOG: readonly WebhookCatalogEvent[] = [
  {
    name: 'application.created',
    group: 'applications',
    idKeys: ['applicationId'],
    fields: [
      { key: 'title', personal: false, example: 'Zuschuss Sommerfest' },
      {
        key: 'type',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Finanzantrag' },
      },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      {
        key: 'status',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Eingereicht' },
      },
      { key: 'amount', personal: false, example: '125.00' },
      { key: 'currency', personal: false, example: 'EUR' },
      { key: 'approvedAmount', personal: false, example: null },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/applications/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
      { key: 'applicantName', personal: true, example: 'Erika Mustermann' },
      { key: 'applicantEmail', personal: true, example: 'erika@example.org' },
      { key: 'answers', personal: true, example: { title: 'Zuschuss Sommerfest' } },
    ],
  },
  {
    name: 'application.updated',
    group: 'applications',
    idKeys: ['applicationId'],
    fields: [
      { key: 'title', personal: false, example: 'Zuschuss Sommerfest' },
      {
        key: 'type',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Finanzantrag' },
      },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      {
        key: 'status',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Eingereicht' },
      },
      { key: 'amount', personal: false, example: '125.00' },
      { key: 'currency', personal: false, example: 'EUR' },
      { key: 'approvedAmount', personal: false, example: null },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/applications/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
      { key: 'applicantName', personal: true, example: 'Erika Mustermann' },
      { key: 'applicantEmail', personal: true, example: 'erika@example.org' },
      { key: 'answers', personal: true, example: { title: 'Zuschuss Sommerfest' } },
    ],
  },
  {
    name: 'application.transition',
    group: 'applications',
    idKeys: ['applicationId', 'transitionId', 'statusEventId'],
    fields: [
      { key: 'title', personal: false, example: 'Zuschuss Sommerfest' },
      {
        key: 'type',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Finanzantrag' },
      },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      {
        key: 'status',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Eingereicht' },
      },
      { key: 'amount', personal: false, example: '125.00' },
      { key: 'currency', personal: false, example: 'EUR' },
      { key: 'approvedAmount', personal: false, example: null },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/applications/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
      { key: 'applicantName', personal: true, example: 'Erika Mustermann' },
      { key: 'applicantEmail', personal: true, example: 'erika@example.org' },
      { key: 'answers', personal: true, example: { title: 'Zuschuss Sommerfest' } },
      {
        key: 'fromStatus',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Eingereicht' },
      },
      {
        key: 'toStatus',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Genehmigt' },
      },
      { key: 'note', personal: true, example: 'Einstimmig' },
    ],
  },
  {
    name: 'application.archived',
    group: 'applications',
    idKeys: ['applicationId'],
    fields: [
      { key: 'title', personal: false, example: 'Zuschuss Sommerfest' },
      {
        key: 'type',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Finanzantrag' },
      },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      {
        key: 'status',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Eingereicht' },
      },
      { key: 'amount', personal: false, example: '125.00' },
      { key: 'currency', personal: false, example: 'EUR' },
      { key: 'approvedAmount', personal: false, example: null },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/applications/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
      { key: 'applicantName', personal: true, example: 'Erika Mustermann' },
      { key: 'applicantEmail', personal: true, example: 'erika@example.org' },
      { key: 'answers', personal: true, example: { title: 'Zuschuss Sommerfest' } },
    ],
  },
  {
    name: 'comment.created',
    group: 'applications',
    idKeys: ['commentId', 'applicationId'],
    fields: [
      { key: 'visibility', personal: false, example: 'internal' },
      { key: 'applicationTitle', personal: false, example: 'Zuschuss Sommerfest' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/applications/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
      { key: 'body', personal: true, example: 'Bitte Angebot nachreichen.' },
      { key: 'authorName', personal: true, example: 'Max Mustermann' },
    ],
  },
  {
    name: 'vote.opened',
    group: 'votes',
    idKeys: ['voteId'],
    fields: [
      { key: 'question', personal: false, example: 'Zuschuss Sommerfest bewilligen?' },
      { key: 'kind', personal: false, example: 'vote' },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      { key: 'meetingId', personal: false, example: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f' },
      { key: 'applicationId', personal: false, example: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f' },
      { key: 'closesAt', personal: false, example: '2026-11-23T20:00:00+00:00' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/voting/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'vote.closed',
    group: 'votes',
    idKeys: ['voteId'],
    fields: [
      { key: 'question', personal: false, example: 'Zuschuss Sommerfest bewilligen?' },
      { key: 'kind', personal: false, example: 'vote' },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      { key: 'meetingId', personal: false, example: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f' },
      { key: 'applicationId', personal: false, example: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f' },
      { key: 'closesAt', personal: false, example: '2026-11-23T20:00:00+00:00' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/voting/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
      { key: 'result', personal: false, example: 'passed' },
      { key: 'counts', personal: false, example: { yes: 9, no: 2, abstain: 1 } },
    ],
  },
  {
    name: 'meeting.created',
    group: 'meetings',
    idKeys: ['meetingId'],
    fields: [
      { key: 'title', personal: false, example: '3. ordentliche Sitzung' },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      { key: 'date', personal: false, example: '2026-11-23' },
      { key: 'startTime', personal: false, example: '18:00:00' },
      { key: 'endTime', personal: false, example: '20:00:00' },
      { key: 'location', personal: false, example: 'Raum 9-012' },
      { key: 'status', personal: false, example: 'planned' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/meetings/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'meeting.started',
    group: 'meetings',
    idKeys: ['meetingId'],
    fields: [
      { key: 'title', personal: false, example: '3. ordentliche Sitzung' },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      { key: 'date', personal: false, example: '2026-11-23' },
      { key: 'startTime', personal: false, example: '18:00:00' },
      { key: 'endTime', personal: false, example: '20:00:00' },
      { key: 'location', personal: false, example: 'Raum 9-012' },
      { key: 'status', personal: false, example: 'planned' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/meetings/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'meeting.closed',
    group: 'meetings',
    idKeys: ['meetingId'],
    fields: [
      { key: 'title', personal: false, example: '3. ordentliche Sitzung' },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      { key: 'date', personal: false, example: '2026-11-23' },
      { key: 'startTime', personal: false, example: '18:00:00' },
      { key: 'endTime', personal: false, example: '20:00:00' },
      { key: 'location', personal: false, example: 'Raum 9-012' },
      { key: 'status', personal: false, example: 'planned' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/meetings/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'protocol.finalized',
    group: 'protocols',
    idKeys: ['protocolId', 'meetingId'],
    fields: [
      { key: 'meetingTitle', personal: false, example: '3. ordentliche Sitzung' },
      {
        key: 'team',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'StuPa' },
      },
      { key: 'finalizedAt', personal: false, example: '2026-11-24T09:00:00+00:00' },
      {
        key: 'publicUrl',
        personal: false,
        example: 'https://example.org/public/protocols/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'booking.created',
    group: 'budget',
    idKeys: ['bookingId'],
    fields: [
      { key: 'kind', personal: false, example: 'expense' },
      { key: 'amount', personal: false, example: '125.00' },
      {
        key: 'costCentre',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Kultur' },
      },
      {
        key: 'fiscalYear',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: '2026' },
      },
      { key: 'description', personal: false, example: 'Sommerfest Technik' },
      { key: 'applicationId', personal: false, example: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/expenses?id=3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'invoice.created',
    group: 'budget',
    idKeys: ['invoiceId'],
    fields: [
      { key: 'number', personal: false, example: 'RE-2026-0042' },
      { key: 'supplier', personal: false, example: 'Veranstaltungstechnik GmbH' },
      { key: 'grossAmount', personal: false, example: '119.00' },
      { key: 'currency', personal: false, example: 'EUR' },
      { key: 'issueDate', personal: false, example: '2026-11-20' },
      { key: 'dueDate', personal: false, example: '2026-12-04' },
      {
        key: 'costCentre',
        personal: false,
        example: { id: '3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f', name: 'Kultur' },
      },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/invoices?id=3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'order.created',
    group: 'budget',
    idKeys: ['orderId', 'applicationId'],
    fields: [
      { key: 'number', personal: false, example: 'B-7K3QX9MD' },
      { key: 'title', personal: false, example: 'Beamer' },
      { key: 'kind', personal: false, example: 'order' },
      { key: 'status', personal: false, example: 'planned' },
      { key: 'supplier', personal: false, example: 'Technikhaus' },
      { key: 'plannedAmount', personal: false, example: '369.00' },
      { key: 'actualAmount', personal: false, example: '381.50' },
      { key: 'applicationTitle', personal: false, example: 'Technik für den Sitzungssaal' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/orders/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
  {
    name: 'order.status_changed',
    group: 'budget',
    idKeys: ['orderId', 'applicationId'],
    fields: [
      { key: 'number', personal: false, example: 'B-7K3QX9MD' },
      { key: 'title', personal: false, example: 'Beamer' },
      { key: 'kind', personal: false, example: 'order' },
      { key: 'status', personal: false, example: 'delivered' },
      { key: 'fromStatus', personal: false, example: 'ordered' },
      { key: 'supplier', personal: false, example: 'Technikhaus' },
      { key: 'plannedAmount', personal: false, example: '369.00' },
      { key: 'actualAmount', personal: false, example: '381.50' },
      { key: 'applicationTitle', personal: false, example: 'Technik für den Sitzungssaal' },
      {
        key: 'url',
        personal: false,
        example: 'https://example.org/orders/3f6c1d2e-8a4b-4c5d-9e6f-7a8b9c0d1e2f',
      },
    ],
  },
];

/** The delivery state of the mock webhooks: one of each state. */
export const MOCK_WEBHOOK_STATUS: readonly WebhookDeliveryStatus[] = [
  { webhookId: 'wh-1', lastState: 'sent', reasonClass: 'delivered', responseCode: 200, attempts: 1, lastAt: '2026-10-04T16:20:00Z' },
  { webhookId: 'wh-2', lastState: 'dead', reasonClass: 'target_server_error', responseCode: 502, attempts: 5, lastAt: '2026-10-04T18:12:00Z' },
  { webhookId: 'wh-3', lastState: 'pending', reasonClass: 'in_progress', responseCode: null, attempts: 2, lastAt: '2026-10-05T07:45:00Z' },
  { webhookId: 'wh-4', lastState: 'never', reasonClass: 'no_deliveries', responseCode: null, attempts: 0, lastAt: null },
];

/** The guest settings of the mock backend (the server defaults). */
export const MOCK_GUEST_SETTINGS: GuestSettings = { confirmTtlHours: 12, linkTtlDays: null };
export const MOCK_TEAM_DEFAULTS: TeamDefaults = {
  quorumPercent: 40,
  repeatQuorumPercent: 25,
  guestsMayVote: false,
  allowVoteDelegation: false,
  delegationLeadMinutes: 120,
  delegationMaxPerDelegate: 2,
};
export const MOCK_MEETING_SETTINGS: MeetingSettings = { openLeadMinutes: 60 };

export const MOCK_MEETING_PERIODS: MeetingPeriods = {
  inviteDaysOrdinary: 7,
  inviteDaysExtraordinary: 3,
  lateExcuseDays: 7,
  absenceLimit: 3,
  circularMinDays: 3,
  termStartMonth: 10,
  planVoteRule: 'members_majority',
  circularVoteRule: 'members_majority',
  guestsWatchWithQuorum: true,
  attendanceKinds: ['ordinary'],
};

/** The settings of the page "Hilfe" of the mock. */
export const MOCK_HELP: HelpSettings = {
  wikiUrl: 'https://wiki.example.org/books/antragsplattform',
  reportUrl: 'https://forms.example.org/problem',
};

/** The Paperless connection of the mock: connected, the insert off. */
export const MOCK_PAPERLESS: PaperlessConnection = {
  baseUrl: 'https://paperless.example.org',
  publicUrl: null,
  tokenSet: true,
  insertEnabled: false,
  allowedHosts: ['paperless.example.org'],
  importEnabled: true,
  importTagInbox: 2,
  importTagDone: 3,
  importTagRefused: 1,
  importInterval: 5,
  importBatch: 20,
};

/** The Paperless tags of the mock. */
export const MOCK_PAPERLESS_TAGS: readonly PaperlessTag[] = [
  { id: 1, name: 'Abgelehnt' },
  { id: 4, name: 'Rechnung' },
  { id: 3, name: 'Übernommen' },
  { id: 2, name: 'Workflow' },
];

/** The last run of the import of the mock: one refused scan. */
export const MOCK_PAPERLESS_IMPORT: PaperlessImportState = {
  startedAt: '2026-12-13T21:40:00Z',
  accepted: 3,
  refused: 1,
  error: null,
  refusals: [
    {
      paperlessId: 3417,
      code: 'document_not_recognized: no_revision',
      processedAt: '2026-12-13T21:40:04Z',
      url: 'https://paperless.example.org/documents/3417/details',
    },
    {
      paperlessId: 3388,
      code: 'malware_found',
      processedAt: '2026-12-13T20:15:02Z',
      url: 'https://paperless.example.org/documents/3388/details',
    },
  ],
};

/** The feature switches of the mock: every feature on, as the backend defaults them. */
export const MOCK_FEATURES: FeatureSwitches = {
  activity: true,
  todos: true,
  calendar: true,
  meetings: true,
  voting: true,
  budget: true,
  invoices: true,
  orders: true,
  events: true,
  graph: true,
  public: true,
  push: true,
  paperless: true,
  pretix: true,
  mollie: true,
  nextcloud: true,
  documents: true,
  staff: true,
};

/** The SSO login lifetimes of the mock: the defaults of the server. */
export const MOCK_LOGIN_SETTINGS: LoginSettings = {
  webSessionDays: 90,
  pwaSessionDays: 180,
  updatedAt: null,
  updatedBy: null,
};

/** CD variants of the mock teams. */
export const MOCK_CD_VARIANTS: readonly CdVariant[] = [
  {
    id: 'cd-stupa',
    key: 'stupa',
    name: 'STUPA',
    logos: [
      { id: 'cdl-1', slot: 'title', position: 0, vendoredName: 'HSRT' },
      { id: 'cdl-2', slot: 'title', position: 1, fileName: 'stupa-mark.svg', mime: 'image/svg+xml', size: 3_172 },
      { id: 'cdl-3', slot: 'footer', position: 0, fileName: 'stupa-wordmark.pdf', mime: 'application/pdf', size: 45_311 },
    ],
  },
  { id: 'cd-asta', key: 'asta', name: 'AStA', logos: [{ id: 'cdl-4', slot: 'title', position: 0, vendoredName: 'ASTA' }] },
  { id: 'cd-bericht', key: 'bericht', name: 'Bericht', logos: [] },
];

/** A part of the builtin mail catalogue, one template with an override. */
export const MOCK_MAIL_TEMPLATES: readonly MailTemplate[] = [
  {
    id: null,
    key: 'magic_link',
    subjectI18n: { de: 'Dein Link zu {{ platformName }}', en: 'Your link to {{ platformName }}' },
    bodyI18n: { de: 'Hallo,\n\nmit diesem Link öffnest du deinen Antrag:\n{{ link }}', en: 'Hello,\n\nopen your application with this link:\n{{ link }}' },
    bodyHtmlI18n: {},
    placeholders: { link: 'https://antraege.example.org/status#t=…' },
    source: 'builtin',
  },
  {
    id: 'mt-1',
    key: 'status_update',
    subjectI18n: { de: 'Dein Antrag „{{ applicationTitle }}“: {{ status }}', en: 'Your application "{{ applicationTitle }}": {{ status }}' },
    bodyI18n: {
      de: 'Hallo,\n\nder Status deines Antrags „{{ applicationTitle }}“ hat sich geändert:\n{{ status }}\n\nDen aktuellen Stand siehst du über deinen Link.',
      en: 'Hello,\n\nthe status of your application "{{ applicationTitle }}" changed:\n{{ status }}',
    },
    bodyHtmlI18n: {},
    placeholders: {
      applicationTitle: 'Erstsemester-Party',
      status: 'Auf Tagesordnung',
      applicationId: 'a1b2c3d4',
      requestedAmount: '1.250,00 €',
      approvedAmount: '900,00 €',
      amountDeviates: 'true',
      conditions: 'Belege bis 31.12. einreichen',
    },
    source: 'override',
  },
  {
    id: null,
    key: 'task_reminder',
    subjectI18n: { de: 'Erinnerung: offene Aufgabe', en: 'Reminder: open task' },
    bodyI18n: { de: 'Hallo,\n\nder Antrag „{{ applicationTitle }}“ wartet auf dich.', en: 'Hello,\n\nthe application "{{ applicationTitle }}" waits for you.' },
    bodyHtmlI18n: {},
    placeholders: { applicationTitle: 'Erstsemester-Party' },
    source: 'builtin',
  },
  {
    id: null,
    key: 'erasure_requested',
    subjectI18n: { de: 'Neuer Löschantrag', en: 'New erasure request' },
    bodyI18n: { de: 'Hallo,\n\nein neuer Löschantrag wartet auf eine Entscheidung.', en: 'Hello,\n\na new erasure request waits for a decision.' },
    bodyHtmlI18n: {},
    placeholders: {},
    source: 'builtin',
  },
];

/** The versions of the site config in the mock backend, newest first. */
export const MOCK_SITE_REVISIONS: readonly ConfigRevision[] = [
  { id: 'rev-form-3', entityType: 'form', entityId: 'f-foerderung', version: 3, at: '2026-09-24T08:14:00Z', createdBy: 'p-1', createdByName: 'Mara Keller', isCurrent: true },
  { id: 'rev-form-2', entityType: 'form', entityId: 'f-foerderung', version: 2, at: '2026-09-12T15:02:00Z', createdBy: 'p-1', createdByName: 'Mara Keller', isCurrent: false },
  { id: 'rev-flow-12', entityType: 'flow', entityId: 'global', version: 12, at: '2026-09-28T10:30:00Z', createdBy: 'p-1', createdByName: 'Mara Keller', isCurrent: true },
  { id: 'rev-flow-11', entityType: 'flow', entityId: 'global', version: 11, at: '2026-09-02T07:45:00Z', createdBy: null, createdByName: null, isCurrent: false },
  { id: 'rev-site-3', entityType: 'site_config', entityId: 'global', version: 3, at: '2026-10-02T09:12:00Z', createdBy: 'p-1', createdByName: 'Mara Keller', isCurrent: true },
  { id: 'rev-site-2', entityType: 'site_config', entityId: 'global', version: 2, at: '2026-09-14T15:40:00Z', createdBy: 'p-1', createdByName: 'Mara Keller', isCurrent: false },
  { id: 'rev-site-1', entityType: 'site_config', entityId: 'global', version: 1, at: '2026-08-30T08:00:00Z', createdBy: null, createdByName: null, isCurrent: false },
];

export const MOCK_BRANDING: Branding = {
  logos: {},
  copyright: { de: '© Studierendenschaft', en: '© Student body' },
  legalLinks: [
    { label: { de: 'Impressum', en: 'Imprint' }, url: 'https://example.org/impressum' },
    { label: { de: 'Datenschutz', en: 'Privacy' }, url: 'https://example.org/privacy' },
  ],
  freetexts: {
    loginHint: { de: 'Mit Hochschul-Account anmelden.', en: 'Sign in with your university account.' },
    welcome: { de: 'Willkommen bei STUPA Workflow.', en: 'Welcome to STUPA Workflow.' },
    support: { de: 'Bei Fragen: support@example.org', en: 'Questions? support@example.org' },
    emailFooter: { de: 'Automatische Nachricht – nicht antworten.', en: 'Automated message – do not reply.' },
    submittedInternal: {},
    submittedExternal: {},
    accessibilityStatement: {
      de: '## Stand der Vereinbarkeit\n\nDiese Plattform ist **teilweise vereinbar**.',
      en: '## Compliance status\n\nThis platform is **partially compliant**.',
    },
  },
};

/** Seed for the backup catalogue in mock mode. */
export const MOCK_BACKUPS: readonly Backup[] = [
  {
    id: 'b-nightly',
    kind: 'scheduled',
    status: 'done',
    createdAt: '2026-09-01T04:00:00Z',
    finishedAt: '2026-09-01T04:03:12Z',
    createdBy: null,
    sizeBytes: 48_234_496,
    objectCount: 137,
    checksum: '3f5a9c1e2b7d4088a1c6e0f2b8d4a7c19e3f5b8d2a6c0e4f7b1d9a3c5e7f0b2d',
    pinned: false,
  },
  {
    id: 'b-before-vote',
    kind: 'manual',
    status: 'done',
    createdAt: '2026-08-28T18:12:00Z',
    finishedAt: '2026-08-28T18:15:41Z',
    createdBy: 'admin-sub',
    sizeBytes: 47_112_192,
    objectCount: 131,
    note: 'Vor der Haushaltsabstimmung',
    pinned: true,
  },
];

/** Seed for the erasure queue in mock mode: two open requests and two handled ones. */
export const MOCK_ERASURES: readonly ErasureRequest[] = [
  {
    id: 'e-1',
    createdAt: '2026-06-05T09:12:00+00:00',
    subjectType: 'applicant',
    applicationId: 'a1000000-0000-0000-0000-000000000001',
    email: 'antrag@example.org',
    status: 'open',
  },
  {
    id: 'e-2',
    createdAt: '2026-06-03T16:40:00+00:00',
    subjectType: 'principal',
    principalId: 'p-5',
    email: 'jo@stupa.example',
    status: 'open',
  },
  {
    id: 'e-3',
    createdAt: '2026-05-20T11:00:00+00:00',
    subjectType: 'applicant',
    email: null,
    status: 'executed',
    handledAt: '2026-05-21T08:00:00+00:00',
  },
  {
    id: 'e-4',
    createdAt: '2026-05-02T14:30:00+00:00',
    subjectType: 'applicant',
    email: 'frage@example.org',
    status: 'rejected',
    reason: 'Aufbewahrungspflicht',
  },
];

/** The newest stored check of the audit chain in mock mode (the nightly job). */
export const MOCK_AUDIT_VERIFICATION: AuditVerification = {
  id: 'av-1',
  startedAt: '2026-06-07T02:30:00+00:00',
  finishedAt: '2026-06-07T02:30:04+00:00',
  valid: true,
  checked: 1284,
  brokenAt: null,
  reason: null,
  trigger: 'cron',
  triggeredBy: null,
};

/** Actors of the mock audit log. */
export const MOCK_AUDIT_ACTORS: readonly AuditActor[] = [
  { sub: 'kc|alex.admin', name: 'Alex Admin' },
  { sub: 'kc|kim.kasse', name: 'Kim Kasse' },
];

/** A short mock audit log, newest first. Entry 7 is a revertable config change. */
export const MOCK_AUDIT_ENTRIES: readonly AuditEntry[] = [
  {
    id: 8,
    at: '2026-06-07T14:12:00+00:00',
    actor: 'kc|alex.admin',
    actorName: 'Alex Admin',
    action: 'pii_export',
    targetType: 'export',
    targetId: 'auskunft.xlsx',
    targetLabel: null,
    data: {},
    hash: 'h8',
    prevHash: 'h7',
  },
  {
    id: 7,
    at: '2026-06-07T09:30:00+00:00',
    actor: 'kc|alex.admin',
    actorName: 'Alex Admin',
    action: 'config_activation',
    targetType: 'flow',
    targetId: 'global',
    targetLabel: null,
    data: { revisionId: 'rev-12', version: 12 },
    revertable: true,
    hash: 'h7',
    prevHash: 'h6',
  },
  {
    id: 6,
    at: '2026-06-06T18:30:00+00:00',
    actor: 'kc|robin.member',
    actorName: 'Robin Mitglied',
    action: 'delegation_grant',
    targetType: 'meeting',
    targetId: 'm0000000-0000-0000-0000-000000000001',
    targetLabel: 'Sitzung des Studierendenparlaments',
    data: {},
    hash: 'h6',
    prevHash: 'h5',
  },
  {
    id: 5,
    at: '2026-06-06T14:20:00+00:00',
    actor: 'kc|alex.admin',
    actorName: 'Alex Admin',
    action: 'status_change',
    targetType: 'application',
    targetId: 'a1000000-0000-0000-0000-000000000001',
    targetLabel: 'Zuschuss für das Sommerfest',
    data: { from: 'submitted', to: 'review' },
    revertable: true,
    hash: 'h5',
    prevHash: 'h4',
  },
  {
    id: 4,
    at: '2026-06-06T08:05:00+00:00',
    actor: 'kc|kim.kasse',
    actorName: 'Kim Kasse',
    action: 'budget_expense_create',
    targetType: 'budget_expense',
    targetId: 'x0000000-0000-0000-0000-000000000001',
    targetLabel: 'Getränke für das Erstsemester-Frühstück',
    data: {},
    hash: 'h4',
    prevHash: 'h3',
  },
  {
    id: 3,
    at: '2026-06-06T01:30:00+00:00',
    actor: null,
    actorName: null,
    action: 'retention_anonymize',
    targetType: 'application',
    targetId: 'a1000000-0000-0000-0000-000000000009',
    targetLabel: 'Sommerfest 2024',
    data: {},
    hash: 'h3',
    prevHash: 'h2',
  },
  {
    id: 2,
    at: '2026-06-05T16:15:00+00:00',
    actor: 'kc|alex.admin',
    actorName: 'Alex Admin',
    action: 'role_change',
    targetType: 'role',
    targetId: 'r-referent',
    targetLabel: 'Referent:in',
    data: {},
    hash: 'h2',
    prevHash: 'h1',
  },
];

/**
 * The global flow of mock mode: a review step, a request for more details that comes
 * back automatically, and a vote of the STUPA with its pass and fail branches. The
 * positions put it on the grid of the flow editor.
 */
export const MOCK_FLOW: FlowGraph = {
  states: [
    { key: 'entwurf', label: { de: 'Entwurf', en: 'Draft' }, isInitial: true },
    { key: 'eingereicht', label: { de: 'Eingereicht', en: 'Submitted' } },
    { key: 'pruefung', label: { de: 'In Prüfung', en: 'In review' }, color: '#f18700' },
    { key: 'nachforderung', label: { de: 'Nachforderung', en: 'More details' }, color: '#f18700' },
    {
      key: 'tagesordnung',
      label: { de: 'Auf Tagesordnung', en: 'On the agenda' },
      kind: 'vote',
      editAllowed: false,
      config: { teamId: MOCK_TEAM_STUPA_ID },
    },
    {
      key: 'team_abstimmung',
      label: { de: 'Team-Abstimmung', en: 'Team vote' },
      kind: 'vote',
      editAllowed: false,
      /** The team comes from the cost center of the application. */
      config: { teamSource: 'budget' },
    },
    { key: 'bewilligt', label: { de: 'Bewilligt', en: 'Approved' }, color: '#72a384', isTerminal: true, isApproved: true, editAllowed: false },
    { key: 'abgelehnt', label: { de: 'Abgelehnt', en: 'Rejected' }, color: '#ce1625', isTerminal: true, isDenied: true, editAllowed: false },
    { key: 'zurueckgezogen', label: { de: 'Zurückgezogen', en: 'Withdrawn' }, isTerminal: true, editAllowed: false },
  ],
  transitions: [
    { from: 'entwurf', to: 'eingereicht', label: { de: 'Einreichen', en: 'Submit' }, guard: { actorIsApplicant: true } },
    {
      from: 'eingereicht',
      to: 'pruefung',
      label: { de: 'Prüfung beginnen', en: 'Start review' },
      guard: { roleIs: 'referent' },
      actions: [
        { type: 'assignBudgetFromApplicantTeam', parentId: 'b1000000-0000-0000-0000-000000000020' },
        {
          type: 'assignBudgetFromMap',
          field: 'fachschaft',
          map: { technik: 'b1000000-0000-0000-0000-000000000021', wirtschaft: 'b1000000-0000-0000-0000-000000000022' },
        },
      ],
    },
    { from: 'eingereicht', to: 'zurueckgezogen', label: { de: 'Zurückziehen', en: 'Withdraw' }, guard: { actorIsApplicant: true }, requiresAction: false },
    { from: 'pruefung', to: 'nachforderung', label: { de: 'Nachforderung stellen', en: 'Ask for details' }, color: '#f18700', actions: [{ type: 'notify', recipients: [{ kind: 'applicant' }] }] },
    { from: 'nachforderung', to: 'eingereicht', label: { de: 'Angaben ergänzt', en: 'Details added' }, automatic: true, guard: { hasField: 'iban' } },
    {
      from: 'pruefung',
      to: 'tagesordnung',
      label: { de: 'Auf Tagesordnung setzen', en: 'Put on the agenda' },
      color: '#72a384',
      guard: { and: [{ isInTeam: MOCK_TEAM_STUPA_ID }, { compare: { field: 'amount', op: '>', value: 1000 } }] },
      actions: [
        { type: 'addToNextSession', teamId: MOCK_TEAM_STUPA_ID },
        { type: 'notify', recipients: [{ kind: 'applicant' }, { kind: 'team', ref: MOCK_TEAM_STUPA_ID }] },
      ],
    },
    { from: 'pruefung', to: 'abgelehnt', label: { de: 'Ablehnen', en: 'Reject' }, color: '#ce1625' },
    {
      from: 'pruefung',
      to: 'team_abstimmung',
      label: { de: 'Team entscheidet', en: 'Team decides' },
      guard: { and: [{ roleIs: 'referent' }, { budgetHasDecisionTeam: true }] },
      actions: [
        { type: 'addToNextSession' },
        { type: 'notify', recipients: [{ kind: 'voteTeam' }, { kind: 'applicant' }] },
      ],
    },
    {
      from: 'team_abstimmung',
      to: 'tagesordnung',
      label: { de: 'An das STUPA abgeben', en: 'Hand over to the STUPA' },
      guard: { isInVoteTeam: true },
    },
    { from: 'team_abstimmung', to: 'bewilligt', branch: 'pass' },
    { from: 'team_abstimmung', to: 'abgelehnt', branch: 'fail' },
    { from: 'tagesordnung', to: 'bewilligt', branch: 'pass' },
    { from: 'tagesordnung', to: 'abgelehnt', branch: 'fail' },
  ],
  layout: {
    positions: {
      entwurf: { x: 40, y: 60 },
      eingereicht: { x: 300, y: 60 },
      pruefung: { x: 560, y: 60 },
      zurueckgezogen: { x: 40, y: 260 },
      nachforderung: { x: 560, y: 260 },
      tagesordnung: { x: 560, y: 460 },
      team_abstimmung: { x: 820, y: 260 },
      bewilligt: { x: 300, y: 660 },
      abgelehnt: { x: 820, y: 660 },
    },
  },
};

/**
 * The mock answer of `GET /admin/principals/{id}/merge-preview`. A merge of the
 * Keycloak account of Robin into Alex Admin conflicts (both voted in the same vote, both
 * delegated their seat in the same meeting); every other pair merges cleanly. Into Sam
 * Neu it lists two extra rights that the demo admin holds. Null when
 * one of the accounts is unknown.
 */
export function mockMergePreview(
  principals: readonly AdminPrincipal[],
  sourceId: string,
  targetId: string,
): MergePreview | null {
  const source = principals.find((p) => p.id === sourceId);
  const target = principals.find((p) => p.id === targetId);
  if (!source || !target) return null;
  const side = (p: AdminPrincipal) => ({
    id: p.id,
    displayName: p.displayName ?? null,
    email: p.email ?? null,
    lastLogin: p.lastLogin ?? null,
  });
  const counts: Partial<Record<MergeArea, [number, number, number]>> = {
    applications: [4, 0, 0],
    versions: [7, 0, 0],
    timeline: [12, 0, 0],
    comments: [3, 0, 0],
    votes: [9, 0, 0],
    delegations: [1, 0, 0],
    substitutes: [1, 1, 0],
    attendance: [6, 2, 0],
    meetings: [2, 0, 0],
    notifications: [0, 3, 0],
    roles: [0, 1, 0],
    sessions: [0, 0, 2],
    memberships: [0, 0, 1],
    calendar: [0, 0, 1],
  };
  const conflicts: MergeConflict[] =
    sourceId === 'p-old-1' && targetId === 'p-1'
      ? [
          { kind: 'ballot_same_vote', label: 'Haushalt 2026 beschließen' },
          { kind: 'delegation_same_meeting', label: 'STUPA-Sitzung 12. Mai' },
          { kind: 'erasure_open', label: null },
        ]
      : [];
  return {
    source: side(source),
    target: side(target),
    areas: MERGE_AREAS.map((area) => {
      const [rewritten, combined, removed] = counts[area] ?? [0, 0, 0];
      return { area, rewritten, combined, removed };
    }),
    conflicts,
    extraPermissions:
      targetId === 'p-3'
        ? [{ key: 'team.vote.cast', team: 'STUPA' }, { key: 'org.finance.budget.view', team: null }]
        : [],
    actorHoldsExtra: true,
    canMerge: conflicts.length === 0,
  };
}
