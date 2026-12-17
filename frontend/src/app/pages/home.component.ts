import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FeatureService } from '@core/features/feature.service';
import { BrandingService } from '@core/branding/branding.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { resolveI18n } from '@shared/forms/i18n-text';
import {
  DateBlockComponent,
  IconComponent,
  type IconName,
  NoteComponent,
} from '@stupa-makers/ui-kit';
import type { TranslationKey } from '@core/i18n/translations';
import type { PublicProtocolSummary } from '../features/public-protocols/public-protocols.models';
import { PublicProtocolsService } from '../features/public-protocols/public-protocols.service';
import { parseDay } from '@shared/date-format';

/** The number of protocols in the strip "Zuletzt veröffentlicht". */
export const LATEST_COUNT = 3;

/** One tile of the start page. */
interface Choice {
  readonly key: string;
  readonly link: string;
  readonly icon: IconName;
  readonly title: TranslationKey;
  readonly desc: TranslationKey;
}

const APPLY: Choice = {
  key: 'apply',
  link: '/apply',
  icon: 'form',
  title: 'home.choice.apply.title',
  desc: 'home.choice.apply.desc',
};
const PROTOCOLS: Choice = {
  key: 'protocols',
  link: '/protocols',
  icon: 'archive',
  title: 'home.choice.protocols.title',
  desc: 'home.choice.protocols.desc',
};
const DECISIONS: Choice = {
  key: 'decisions',
  link: '/decisions',
  icon: 'vote',
  title: 'home.choice.decisions.title',
  desc: 'home.choice.decisions.desc',
};
const CALENDAR: Choice = {
  key: 'calendar',
  link: '/public-calendar',
  icon: 'cal',
  title: 'home.choice.calendar.title',
  desc: 'home.choice.calendar.desc',
};
const LOGIN: Choice = {
  key: 'login',
  link: '/login',
  icon: 'user',
  title: 'home.choice.login.title',
  desc: 'home.choice.login.desc',
};

/**
 * Public home page.
 *
 * The body is equal choices: submit an application, read the public protocols or the
 * public decisions (spec 003521), or sign in as a team member. The page cannot tell which kind
 * of visitor it has, so it
 * weights all of them the same instead of guessing. Above them the heading and, when the
 * admin set one, the welcome text of the branding (Freitext "welcome"); below them the
 * hint about the status link and the strip "Zuletzt veröffentlicht" with the newest
 * public protocols.
 *
 * Without a public protocol (or when the list cannot load) the protocol card, the
 * decisions card and the strip stay away, and the page looks as before: two choices.
 *
 * The ways in stand side by side and weigh the same, because the page cannot tell which kind of
 * visitor it has and must not guess with a primary action.
 */
@Component({
  selector: 'app-home',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe, IconComponent, NoteComponent, DateBlockComponent],
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss',
})
export class HomeComponent {
  private readonly branding = inject(BrandingService);
  private readonly i18n = inject(I18nService);
  private readonly protocols = inject(PublicProtocolsService);
  private readonly features = inject(FeatureService);

  /**
   * The card "Kalender" shows only while `Kalender` and `Öffentliche Seiten` are on (spec
   * 000758).
   */
  protected readonly calendarOn = computed(() => this.features.isOn('calendar', 'public'));

  /** The newest public protocols. */
  protected readonly latest = signal<readonly PublicProtocolSummary[]>([]);
  /** The number of all public protocols; 0 hides the card and the strip. */
  protected readonly protocolTotal = signal(0);

  private readonly route = inject(ActivatedRoute, { optional: true });

  /**
   * The reason why a login was refused, from `?loginError=` of the OIDC callback. Only
   * a known reason shows: `account_merged` (the sub of an account that an admin merged
   * into another one).
   */
  protected readonly loginError = computed(() =>
    this.route?.snapshot.queryParamMap.get('loginError') === 'account_merged'
      ? ('home.loginError.account_merged' as const)
      : null,
  );

  /**
   * The tiles in their order. "Protokolle" and "Beschlüsse" (spec 003521) show only with a
   * public protocol, "Kalender" only while the feature is on.
   */
  protected readonly choices = computed<readonly Choice[]>(() => [
    APPLY,
    ...(this.protocolTotal() > 0 ? [PROTOCOLS, DECISIONS] : []),
    ...(this.calendarOn() ? [CALENDAR] : []),
    LOGIN,
  ]);

  /** The configured welcome text in the active language, or empty. */
  protected readonly welcome = computed(() =>
    resolveI18n(this.branding.freetexts().welcome ?? null, this.i18n.uiLocale()).trim(),
  );

  constructor() {
    if (!this.features.isOn('meetings', 'public')) return;
    this.protocols.list({ limit: LATEST_COUNT }).subscribe({
      next: (page) => {
        this.latest.set(page.items);
        this.protocolTotal.set(page.total);
      },
      error: () => this.protocolTotal.set(0),
    });
  }

  protected dateOf(p: PublicProtocolSummary): Date | null {
    return parseDay(p.date);
  }

  /** The number of public agenda items of a protocol. */
  protected publicTops(p: PublicProtocolSummary): number {
    return p.tops.filter((t) => !t.nonPublic).length;
  }
}
