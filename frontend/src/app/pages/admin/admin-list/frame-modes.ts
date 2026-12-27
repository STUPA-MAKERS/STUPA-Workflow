import type { InjectionToken, Signal } from '@angular/core';
import type { FeatureKey } from '@core/features/feature.service';
import type { TranslationKey } from '@core/i18n/translations';
import type { IconName } from '@stupa-makers/ui-kit';
import { ACCOUNT_GROUPS, ACCOUNT_PAGES } from '../../account/account-pages';
import { ADMIN_GROUPS, ADMIN_PAGES } from './admin-pages';

/** One entry of a frame navigation: a page below the home path of the frame. */
export interface FramePage {
  /** The path below the home path of the frame. */
  readonly link: string;
  readonly title: TranslationKey;
  /** One functional line under the title (the home page and the search). */
  readonly desc: TranslationKey;
  readonly icon: IconName;
  readonly group: string;
  /**
   * Visible when the principal holds at least ONE of these permissions. An empty list
   * makes the entry visible to every signed-in person. This is UX only; the route gate
   * and the server stay authoritative.
   */
  readonly permissions: readonly string[];
  /** Also visible with one of these permissions in any team. */
  readonly teamPermissions?: readonly string[];
  /** The feature of the page. The entry does not show while the feature is off. */
  readonly feature?: FeatureKey;
  /** The line under the title while `feature` is on, in place of `desc`. */
  readonly featureDesc?: { readonly feature: FeatureKey; readonly desc: TranslationKey };
  /** A further condition of the entry, read from the injector; the entry shows while it is true. */
  readonly gate?: InjectionToken<Signal<boolean>>;
}

/** A group of a frame navigation. A group without a title shows its entries only. */
export interface FrameGroup {
  readonly key: string;
  readonly title: TranslationKey | null;
}

/** The areas that use the frame: the administration and the account. */
export type FrameModeKey = 'admin' | 'account';

/**
 * What differs between the areas of the frame. The layout (navigation column beside a
 * page sheet, one column below wide) is the same for all.
 */
export interface FrameMode {
  /** The home path of the area, for example `/admin`. */
  readonly home: string;
  /** The title above the navigation ("Verwaltung", "Konto"). */
  readonly title: TranslationKey;
  /** The accessible name of the navigation. */
  readonly navLabel: TranslationKey;
  readonly groups: readonly FrameGroup[];
  readonly pages: readonly FramePage[];
  /** Show "Einstellungen durchsuchen" above the entries. */
  readonly search: boolean;
}

/** The modes of the frame. A route picks one with `data: { frame: '<key>' }`. */
export const FRAME_MODES: Readonly<Record<FrameModeKey, FrameMode>> = {
  admin: {
    home: '/admin',
    title: 'admin.home.title',
    navLabel: 'admin.frame.navLabel',
    groups: ADMIN_GROUPS,
    pages: ADMIN_PAGES,
    search: true,
  },
  account: {
    home: '/account',
    title: 'account.frame.title',
    navLabel: 'account.frame.navLabel',
    groups: ACCOUNT_GROUPS,
    pages: ACCOUNT_PAGES,
    search: false,
  },
};
