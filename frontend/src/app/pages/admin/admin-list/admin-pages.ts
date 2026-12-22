import type { FeatureKey } from '@core/features/feature.service';
import type { TranslationKey } from '@core/i18n/translations';
import type { IconName } from '@stupa-makers/ui-kit';

/** A group of the admin navigation, in navigation order. */
export type AdminGroupKey =
  | 'people'
  | 'staff'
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
  { key: 'staff', title: 'admin.nav.group.staff' },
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
  { link: 'users', title: 'admin.nav.users', desc: 'admin.nav.usersDesc', icon: 'users', group: 'people', permissions: ['org.admin.user.manage'] },
  { link: 'roles', title: 'admin.nav.roles', desc: 'admin.nav.rolesDesc', icon: 'shield', group: 'people', permissions: ['org.admin.role.manage', 'org.admin.office.assign'] },
  { link: 'oauth-grants', title: 'admin.nav.oauthGrants', desc: 'admin.nav.oauthGrantsDesc', icon: 'handshake', group: 'people', permissions: ['org.admin.user.manage'] },
  { link: 'employments', title: 'admin.nav.staffEmployments', desc: 'admin.nav.staffEmploymentsDesc', icon: 'user', group: 'staff', permissions: ['org.staff.manage'], feature: 'staff' },
  { link: 'absence-kinds', title: 'admin.nav.staffKinds', desc: 'admin.nav.staffKindsDesc', icon: 'list', group: 'staff', permissions: ['org.admin.staff.manage'], feature: 'staff' },
  { link: 'free-days', title: 'admin.nav.staffFreeDays', desc: 'admin.nav.staffFreeDaysDesc', icon: 'sun', group: 'staff', permissions: ['org.admin.staff.manage'], feature: 'staff' },
  { link: 'staff-rules', title: 'admin.nav.staffRules', desc: 'admin.nav.staffRulesDesc', icon: 'tune', group: 'staff', permissions: ['org.admin.staff.manage'], feature: 'staff' },
  { link: 'teams', title: 'admin.nav.teams', desc: 'admin.nav.teamsDesc', icon: 'landmark', group: 'teams', permissions: ['org.admin.team.manage'] },
  { link: 'delegations', title: 'admin.nav.delegations', desc: 'admin.nav.delegationsDesc', icon: 'repeat', group: 'teams', permissions: ['org.admin.office.assign'], feature: 'meetings' },
  { link: 'calendars', title: 'admin.nav.calendars', desc: 'admin.nav.calendarsDesc', icon: 'cal', group: 'teams', permissions: ['org.admin.integration.manage'], feature: 'calendar' },
  { link: 'forms', title: 'admin.nav.forms', desc: 'admin.nav.formsDesc', icon: 'form', group: 'applications', permissions: ['org.admin.form.manage'] },
  { link: 'flow', title: 'admin.nav.flow', desc: 'admin.nav.flowDesc', icon: 'flow', group: 'applications', permissions: ['org.admin.flow.manage', 'org.admin.type.manage'] },
  { link: 'forced-status', title: 'admin.nav.forced', desc: 'admin.nav.forcedDesc', icon: 'bolt', group: 'applications', permissions: ['org.audit.view'] },
  { link: 'order-statuses', title: 'admin.nav.orderStatuses', desc: 'admin.nav.orderStatusesDesc', icon: 'package', group: 'applications', permissions: ['org.admin.status.manage'], feature: 'orders' },
  { link: 'event-statuses', title: 'admin.nav.eventStatuses', desc: 'admin.nav.eventStatusesDesc', icon: 'tag', group: 'applications', permissions: ['org.admin.status.manage'], feature: 'events' },
  { link: 'documents', title: 'admin.nav.documents', desc: 'admin.nav.documentsDesc', icon: 'template', group: 'applications', permissions: ['org.admin.doc_template.manage'], feature: 'documents' },
  { link: 'deadlines', title: 'admin.nav.deadlines', desc: 'admin.nav.deadlinesDesc', icon: 'clock', group: 'applications', permissions: ['org.admin.deadline.manage'] },
  { link: 'budgets', title: 'admin.nav.budgets', desc: 'admin.nav.budgetsDesc', icon: 'euro', group: 'finance', permissions: ['org.finance.budget.configure'], feature: 'budget' },
  { link: 'branding', title: 'admin.nav.branding', desc: 'admin.nav.brandingDesc', icon: 'palette', group: 'appearance', permissions: ['org.admin.site.manage'] },
  { link: 'texts', title: 'admin.nav.texts', desc: 'admin.nav.textsDesc', icon: 'heading', group: 'appearance', permissions: ['org.admin.site.manage'] },
  { link: 'translations', title: 'admin.nav.translations', desc: 'admin.nav.translationsDesc', icon: 'globe', group: 'appearance', permissions: ['org.admin.translation.manage'] },
  { link: 'features', title: 'admin.nav.features', desc: 'admin.nav.featuresDesc', icon: 'power', group: 'appearance', permissions: ['org.admin.feature.manage'] },
  { link: 'link-hosts', title: 'admin.nav.linkHosts', desc: 'admin.nav.linkHostsDesc', icon: 'ext', group: 'appearance', permissions: ['org.admin.integration.manage'] },
  { link: 'cd-variants', title: 'admin.nav.cdVariants', desc: 'admin.nav.cdVariantsDesc', icon: 'file', group: 'appearance', permissions: ['org.admin.cd_variant.manage'] },
  { link: 'notifications', title: 'admin.nav.notifications', desc: 'admin.nav.notificationsDesc', icon: 'bell', group: 'communication', permissions: ['org.admin.notification.manage'] },
  { link: 'mail-templates', title: 'admin.nav.mailTemplates', desc: 'admin.nav.mailTemplatesDesc', icon: 'mail', group: 'communication', permissions: ['org.admin.notification.manage'] },
  { link: 'webhooks', title: 'admin.nav.webhooks', desc: 'admin.nav.webhooksDesc', icon: 'webhook', group: 'communication', permissions: ['org.admin.webhook.manage'] },
  { link: 'paperless', title: 'admin.nav.paperless', desc: 'admin.nav.paperlessDesc', icon: 'archive', group: 'communication', permissions: ['org.admin.integration.manage'], feature: 'paperless' },
  { link: 'pretix', title: 'admin.nav.pretix', desc: 'admin.nav.pretixDesc', icon: 'ticket', group: 'communication', permissions: ['org.admin.integration.manage'], feature: 'pretix' },
  { link: 'mollie', title: 'admin.nav.mollie', desc: 'admin.nav.mollieDesc', icon: 'receipt', group: 'communication', permissions: ['org.admin.integration.manage'], feature: 'mollie' },
  { link: 'help', title: 'admin.nav.help', desc: 'admin.nav.helpDesc', icon: 'help', group: 'communication', permissions: ['org.admin.site.manage'] },
  { link: 'audit', title: 'admin.nav.audit', desc: 'admin.nav.auditDesc', icon: 'shieldok', group: 'security', permissions: ['org.audit.view'] },
  { link: 'login-settings', title: 'admin.nav.loginSettings', desc: 'admin.nav.loginSettingsDesc', icon: 'key', group: 'security', permissions: ['org.admin.user.manage'] },
  { link: 'privacy', title: 'admin.nav.privacy', desc: 'admin.nav.privacyDesc', icon: 'lock', group: 'security', permissions: ['org.privacy.erase', 'org.privacy.export', 'org.admin.privacy.manage'] },
  { link: 'backups', title: 'admin.nav.backups', desc: 'admin.nav.backupsDesc', icon: 'db', group: 'security', permissions: ['org.backup.manage'] },
];
