import type { FeatureKey } from '@core/features/feature.service';
import type { TranslationKey } from '@core/i18n/translations';
import type { IconName } from '@stupa-makers/ui-kit';

/** A group of the admin navigation, in navigation order. */
export type AdminGroupKey =
  | 'people'
  | 'teams'
  | 'applications'
  | 'finance'
  | 'appearance'
  | 'communication'
  | 'security';

/** One page of the admin area: an entry of the admin navigation. */
export interface AdminPage {
  /** The path below `/admin`. */
  readonly link: string;
  readonly title: TranslationKey;
  /** One functional line under the title (the home page and the settings search). */
  readonly desc: TranslationKey;
  readonly icon: IconName;
  readonly group: AdminGroupKey;
  /**
   * Visible when the principal holds at least ONE of these permissions. The list is the
   * same as the gate of the route in `app.routes.ts`, so an entry never leads to the
   * 403 page. This is UX only; the server stays authoritative.
   */
  readonly permissions: readonly string[];
  /** The feature of the page. The page does not show while the feature is off. */
  readonly feature?: FeatureKey;
}

/** The groups of the admin navigation, in order. */
export const ADMIN_GROUPS: readonly {
  readonly key: AdminGroupKey;
  readonly title: TranslationKey;
}[] = [
  { key: 'people', title: 'admin.nav.group.people' },
  { key: 'teams', title: 'admin.nav.group.teams' },
  { key: 'applications', title: 'admin.nav.group.applications' },
  { key: 'finance', title: 'admin.nav.group.finance' },
  { key: 'appearance', title: 'admin.nav.group.appearance' },
  { key: 'communication', title: 'admin.nav.group.communication' },
  { key: 'security', title: 'admin.nav.group.security' },
];

/**
 * Every admin page. The admin navigation, the admin home page and the permission list
 * of the "Verwaltung" rail entry (`ADMIN_AREA_PERMISSIONS`) all follow this list.
 *
 * - The kill switch for agent tokens of any person (`oauth-grants`) and the lifetimes of an
 *   SSO login (`login-settings`) need the users permission, because they belong to the
 *   people that permission manages.
 * - The flow editor route and its save both accept either key.
 */
export const ADMIN_PAGES: readonly AdminPage[] = [
  { link: 'users', title: 'admin.nav.users', desc: 'admin.nav.usersDesc', icon: 'users', group: 'people', permissions: ['admin.users'] },
  { link: 'roles', title: 'admin.nav.roles', desc: 'admin.nav.rolesDesc', icon: 'shield', group: 'people', permissions: ['admin.roles'] },
  { link: 'group-mappings', title: 'admin.nav.groupMappings', desc: 'admin.nav.groupMappingsDesc', icon: 'link', group: 'people', permissions: ['admin.roles'] },
  { link: 'oauth-grants', title: 'admin.nav.oauthGrants', desc: 'admin.nav.oauthGrantsDesc', icon: 'handshake', group: 'people', permissions: ['admin.users'] },
  { link: 'staff', title: 'admin.nav.staff', desc: 'admin.nav.staffDesc', icon: 'user', group: 'people', permissions: ['org.admin.staff.manage'], feature: 'staff' },
  { link: 'teams', title: 'admin.nav.teams', desc: 'admin.nav.teamsDesc', icon: 'landmark', group: 'teams', permissions: ['admin.teams'] },
  { link: 'delegations', title: 'admin.nav.delegations', desc: 'admin.nav.delegationsDesc', icon: 'repeat', group: 'teams', permissions: ['admin.offices'], feature: 'meetings' },
  { link: 'calendars', title: 'admin.nav.calendars', desc: 'admin.nav.calendarsDesc', icon: 'cal', group: 'teams', permissions: ['admin.integrations'], feature: 'calendar' },
  { link: 'forms', title: 'admin.nav.forms', desc: 'admin.nav.formsDesc', icon: 'form', group: 'applications', permissions: ['form.configure'] },
  { link: 'flow', title: 'admin.nav.flow', desc: 'admin.nav.flowDesc', icon: 'flow', group: 'applications', permissions: ['flow.configure', 'admin.types'] },
  { link: 'forced-status', title: 'admin.nav.forced', desc: 'admin.nav.forcedDesc', icon: 'bolt', group: 'applications', permissions: ['audit.read'] },
  { link: 'order-statuses', title: 'admin.nav.orderStatuses', desc: 'admin.nav.orderStatusesDesc', icon: 'package', group: 'applications', permissions: ['admin.statuses'], feature: 'orders' },
  { link: 'event-statuses', title: 'admin.nav.eventStatuses', desc: 'admin.nav.eventStatusesDesc', icon: 'tag', group: 'applications', permissions: ['admin.statuses'], feature: 'events' },
  { link: 'documents', title: 'admin.nav.documents', desc: 'admin.nav.documentsDesc', icon: 'template', group: 'applications', permissions: ['admin.documents'], feature: 'documents' },
  { link: 'deadlines', title: 'admin.nav.deadlines', desc: 'admin.nav.deadlinesDesc', icon: 'clock', group: 'applications', permissions: ['admin.deadlines'] },
  { link: 'budgets', title: 'admin.nav.budgets', desc: 'admin.nav.budgetsDesc', icon: 'euro', group: 'finance', permissions: ['budget.structure'], feature: 'budget' },
  { link: 'branding', title: 'admin.nav.branding', desc: 'admin.nav.brandingDesc', icon: 'palette', group: 'appearance', permissions: ['admin.site'] },
  { link: 'texts', title: 'admin.nav.texts', desc: 'admin.nav.textsDesc', icon: 'heading', group: 'appearance', permissions: ['admin.site'] },
  { link: 'translations', title: 'admin.nav.translations', desc: 'admin.nav.translationsDesc', icon: 'globe', group: 'appearance', permissions: ['admin.translations'] },
  { link: 'features', title: 'admin.nav.features', desc: 'admin.nav.featuresDesc', icon: 'power', group: 'appearance', permissions: ['admin.features'] },
  { link: 'link-hosts', title: 'admin.nav.linkHosts', desc: 'admin.nav.linkHostsDesc', icon: 'ext', group: 'appearance', permissions: ['admin.integrations'] },
  { link: 'cd-variants', title: 'admin.nav.cdVariants', desc: 'admin.nav.cdVariantsDesc', icon: 'file', group: 'appearance', permissions: ['admin.cd_variants'] },
  { link: 'notifications', title: 'admin.nav.notifications', desc: 'admin.nav.notificationsDesc', icon: 'bell', group: 'communication', permissions: ['admin.notifications'] },
  { link: 'mail-templates', title: 'admin.nav.mailTemplates', desc: 'admin.nav.mailTemplatesDesc', icon: 'mail', group: 'communication', permissions: ['admin.notifications'] },
  { link: 'webhooks', title: 'admin.nav.webhooks', desc: 'admin.nav.webhooksDesc', icon: 'webhook', group: 'communication', permissions: ['webhook.manage'] },
  { link: 'paperless', title: 'admin.nav.paperless', desc: 'admin.nav.paperlessDesc', icon: 'archive', group: 'communication', permissions: ['admin.integrations'], feature: 'paperless' },
  { link: 'pretix', title: 'admin.nav.pretix', desc: 'admin.nav.pretixDesc', icon: 'ticket', group: 'communication', permissions: ['admin.integrations'], feature: 'pretix' },
  { link: 'mollie', title: 'admin.nav.mollie', desc: 'admin.nav.mollieDesc', icon: 'receipt', group: 'communication', permissions: ['admin.integrations'], feature: 'mollie' },
  { link: 'help', title: 'admin.nav.help', desc: 'admin.nav.helpDesc', icon: 'help', group: 'communication', permissions: ['admin.site'] },
  { link: 'audit', title: 'admin.nav.audit', desc: 'admin.nav.auditDesc', icon: 'shieldok', group: 'security', permissions: ['audit.read'] },
  { link: 'login-settings', title: 'admin.nav.loginSettings', desc: 'admin.nav.loginSettingsDesc', icon: 'key', group: 'security', permissions: ['admin.users'] },
  { link: 'privacy', title: 'admin.nav.privacy', desc: 'admin.nav.privacyDesc', icon: 'lock', group: 'security', permissions: ['privacy.erase', 'privacy.export', 'admin.privacy'] },
  { link: 'backups', title: 'admin.nav.backups', desc: 'admin.nav.backupsDesc', icon: 'db', group: 'security', permissions: ['backup.manage'] },
];
