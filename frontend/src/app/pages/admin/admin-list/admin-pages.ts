import type { FeatureKey } from '@core/features/feature.service';
import type { TranslationKey } from '@core/i18n/translations';
import type { IconName } from '@stupa-makers/ui-kit';

/** A group of the admin navigation, in navigation order. */
export type AdminGroupKey =
  | 'people'
  | 'gremien'
  | 'applications'
  | 'documents'
  | 'finance'
  | 'appearance'
  | 'translations'
  | 'communication'
  | 'paperless'
  | 'pretix'
  | 'mollie'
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
  { key: 'gremien', title: 'admin.nav.group.gremien' },
  { key: 'applications', title: 'admin.nav.group.applications' },
  { key: 'documents', title: 'admin.nav.group.documents' },
  { key: 'finance', title: 'admin.nav.group.finance' },
  { key: 'appearance', title: 'admin.nav.group.appearance' },
  { key: 'translations', title: 'admin.nav.translations' },
  { key: 'communication', title: 'admin.nav.group.communication' },
  { key: 'paperless', title: 'admin.nav.paperless' },
  { key: 'pretix', title: 'admin.nav.pretix' },
  { key: 'mollie', title: 'admin.nav.mollie' },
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
  { link: 'group-mappings', title: 'admin.nav.groupMappings', desc: 'admin.nav.groupMappingsDesc', icon: 'link', group: 'people', permissions: ['admin.group_mappings'] },
  { link: 'oauth-grants', title: 'admin.nav.oauthGrants', desc: 'admin.nav.oauthGrantsDesc', icon: 'handshake', group: 'people', permissions: ['admin.users'] },
  { link: 'committees', title: 'admin.nav.gremien', desc: 'admin.nav.gremienDesc', icon: 'landmark', group: 'gremien', permissions: ['admin.gremien'] },
  { link: 'delegations', title: 'admin.nav.delegations', desc: 'admin.nav.delegationsDesc', icon: 'repeat', group: 'gremien', permissions: ['admin.delegations'], feature: 'meetings' },
  { link: 'calendars', title: 'admin.nav.calendars', desc: 'admin.nav.calendarsDesc', icon: 'cal', group: 'gremien', permissions: ['admin.calendars'], feature: 'calendar' },
  { link: 'forms', title: 'admin.nav.forms', desc: 'admin.nav.formsDesc', icon: 'form', group: 'applications', permissions: ['form.configure'] },
  { link: 'flow', title: 'admin.nav.flow', desc: 'admin.nav.flowDesc', icon: 'flow', group: 'applications', permissions: ['flow.configure', 'admin.types'] },
  { link: 'forced-status', title: 'admin.nav.forced', desc: 'admin.nav.forcedDesc', icon: 'bolt', group: 'applications', permissions: ['audit.read'] },
  { link: 'order-statuses', title: 'admin.nav.orderStatuses', desc: 'admin.nav.orderStatusesDesc', icon: 'package', group: 'applications', permissions: ['admin.order_statuses'], feature: 'orders' },
  { link: 'event-statuses', title: 'admin.nav.eventStatuses', desc: 'admin.nav.eventStatusesDesc', icon: 'tag', group: 'applications', permissions: ['admin.event_statuses'], feature: 'events' },
  { link: 'deadlines', title: 'admin.nav.deadlines', desc: 'admin.nav.deadlinesDesc', icon: 'clock', group: 'applications', permissions: ['admin.deadlines'] },
  { link: 'documents/forms', title: 'admin.documents.forms', desc: 'admin.nav.documentFormsDesc', icon: 'template', group: 'documents', permissions: ['admin.documents'], feature: 'documents' },
  { link: 'documents', title: 'admin.documents.assignments', desc: 'admin.nav.documentAssignmentsDesc', icon: 'swap', group: 'documents', permissions: ['admin.documents'], feature: 'documents' },
  { link: 'budgets', title: 'admin.nav.budgets', desc: 'admin.nav.budgetsDesc', icon: 'euro', group: 'finance', permissions: ['budget.structure'], feature: 'budget' },
  { link: 'branding', title: 'admin.nav.branding', desc: 'admin.nav.brandingDesc', icon: 'palette', group: 'appearance', permissions: ['admin.site'] },
  { link: 'texts', title: 'admin.nav.texts', desc: 'admin.nav.textsDesc', icon: 'heading', group: 'appearance', permissions: ['admin.site'] },
  { link: 'features', title: 'admin.nav.features', desc: 'admin.nav.featuresDesc', icon: 'power', group: 'appearance', permissions: ['admin.features'] },
  { link: 'link-hosts', title: 'admin.nav.linkHosts', desc: 'admin.nav.linkHostsDesc', icon: 'ext', group: 'appearance', permissions: ['admin.link_hosts'] },
  { link: 'cd-variants', title: 'admin.nav.cdVariants', desc: 'admin.nav.cdVariantsDesc', icon: 'file', group: 'appearance', permissions: ['admin.cd_variants'] },
  { link: 'translations/languages', title: 'admin.translations.languages', desc: 'admin.nav.languagesDesc', icon: 'globe', group: 'translations', permissions: ['admin.translations'] },
  { link: 'translations', title: 'admin.translations.texts', desc: 'admin.nav.translationTextsDesc', icon: 'letters', group: 'translations', permissions: ['admin.translations'] },
  { link: 'notifications', title: 'admin.nav.notifications', desc: 'admin.nav.notificationsDesc', icon: 'bell', group: 'communication', permissions: ['admin.notifications'] },
  { link: 'mail-templates', title: 'admin.nav.mailTemplates', desc: 'admin.nav.mailTemplatesDesc', icon: 'mail', group: 'communication', permissions: ['admin.notifications'] },
  { link: 'webhooks', title: 'admin.nav.webhooks', desc: 'admin.nav.webhooksDesc', icon: 'webhook', group: 'communication', permissions: ['webhook.manage'] },
  { link: 'help', title: 'admin.nav.help', desc: 'admin.nav.helpDesc', icon: 'help', group: 'communication', permissions: ['admin.site'] },
  { link: 'paperless', title: 'admin.nav.integrationSettings', desc: 'admin.nav.paperlessDesc', icon: 'archive', group: 'paperless', permissions: ['admin.paperless'], feature: 'paperless' },
  { link: 'paperless/refused', title: 'admin.paperless.refusals', desc: 'admin.nav.paperlessRefusedDesc', icon: 'alert', group: 'paperless', permissions: ['admin.paperless'], feature: 'paperless' },
  { link: 'pretix', title: 'admin.nav.integrationSettings', desc: 'admin.nav.pretixDesc', icon: 'ticket', group: 'pretix', permissions: ['admin.pretix'], feature: 'pretix' },
  { link: 'pretix/failed', title: 'admin.pretix.failed', desc: 'admin.nav.pretixFailedDesc', icon: 'alert', group: 'pretix', permissions: ['admin.pretix'], feature: 'pretix' },
  { link: 'mollie', title: 'admin.nav.integrationSettings', desc: 'admin.nav.mollieDesc', icon: 'receipt', group: 'mollie', permissions: ['admin.mollie'], feature: 'mollie' },
  { link: 'mollie/failed', title: 'admin.mollie.failed', desc: 'admin.nav.mollieFailedDesc', icon: 'alert', group: 'mollie', permissions: ['admin.mollie'], feature: 'mollie' },
  { link: 'audit', title: 'admin.nav.audit', desc: 'admin.nav.auditDesc', icon: 'shieldok', group: 'security', permissions: ['audit.read'] },
  { link: 'login-settings', title: 'admin.nav.loginSettings', desc: 'admin.nav.loginSettingsDesc', icon: 'key', group: 'security', permissions: ['admin.users'] },
  { link: 'privacy', title: 'admin.nav.privacy', desc: 'admin.nav.privacyDesc', icon: 'lock', group: 'security', permissions: ['privacy.manage'] },
  { link: 'backups', title: 'admin.nav.backups', desc: 'admin.nav.backupsDesc', icon: 'db', group: 'security', permissions: ['backup.manage'] },
];
