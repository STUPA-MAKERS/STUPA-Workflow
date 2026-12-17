import { NEXTCLOUD_CONFIGURED } from '@core/api/nextcloud.service';
import type { FrameGroup, FramePage } from '../admin/admin-list/frame-modes';

/** The one group of the account navigation. It has no heading: the frame title says "Konto". */
export const ACCOUNT_GROUPS: readonly FrameGroup[] = [{ key: 'account', title: null }];

/**
 * Every page of the account area (`/account/*`), in navigation order. The account frame
 * and the account menu of the rail follow the same rules.
 *
 * - An empty `permissions` list: every signed-in person sees the entry.
 * - "Nextcloud" shows while the feature is on and at least one cloud is allowed (spec 003254).
 * - "API-Zugang" needs `org.integration.mcp.use`, the same as its entry in the account menu. The route
 *   itself has no gate, so a person who lost the permission can still revoke old grants
 *   through a direct link.
 *
 * The calendar subscription is not an account page. It is a popover of the Kalender page,
 * and `/account/calendar` redirects there.
 */
export const ACCOUNT_PAGES: readonly FramePage[] = [
  {
    link: 'profile',
    title: 'account.menu.profile',
    desc: 'account.nav.profileDesc',
    icon: 'user',
    group: 'account',
    permissions: [],
  },
  {
    link: 'notifications',
    title: 'account.menu.notifications',
    desc: 'account.nav.notificationsDesc',
    featureDesc: { feature: 'push', desc: 'account.nav.notificationsPushDesc' },
    icon: 'bell',
    group: 'account',
    permissions: [],
  },
  {
    link: 'grants',
    title: 'account.menu.apiAccess',
    desc: 'account.nav.grantsDesc',
    icon: 'webhook',
    group: 'account',
    permissions: ['org.integration.mcp.use'],
  },
  {
    link: 'nextcloud',
    title: 'account.menu.nextcloud',
    desc: 'account.nav.nextcloudDesc',
    icon: 'cloud',
    group: 'account',
    permissions: [],
    feature: 'nextcloud',
    gate: NEXTCLOUD_CONFIGURED,
  },
];
