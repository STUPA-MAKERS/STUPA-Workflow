import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterRenderEffect,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { RouterLink } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { BrandingService } from '@core/branding/branding.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  MEDIA,
  mediaQuery,
  ThemeService,
  ButtonComponent,
  ButtonGroupComponent,
  ButtonLinkComponent,
  IconComponent,
  PageFrame,
  type FrameCrumb,
} from '@stupa-makers/ui-kit';
import { foldSegments, shortSegments } from '@stupa-makers/ui-kit/shell';
import { PageTitleService } from '../page-title.service';
import { HelpMenuComponent } from '../../features/help/help-menu/help-menu.component';
import { LanguageSelectComponent } from '../language-select/language-select.component';

/**
 * The top bar of the public frame (landing page, apply wizard, status page, magic link,
 * 404 while signed out): the wordmark, the crumbs as a path (spec 003500), the language, the
 * menus "Barrierefreiheit", "Hilfe" and "Info", and "Anmelden".
 *
 * A signed-out visitor has no account menu, so the language stays in the bar. The dark theme
 * is the switch "Dunkles Design" in "Barrierefreiheit", because one setting has one switch on
 * a screen (spec github.com/STUPA-MAKERS/ui-kit:000593).
 *
 * The bar stays at the top while the page scrolls, like the bar of a detail in the signed-in
 * frame: frosted glass with a light shadow once content runs under it (`pub--under`), the
 * solid page colour at rest, because at rest the glass would blur the page below into it.
 */
@Component({
  selector: 'app-public-header',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    NgTemplateOutlet,
    RouterLink,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    ButtonLinkComponent,
    HelpMenuComponent,
    IconComponent,
    LanguageSelectComponent,
  ],
  templateUrl: './public-header.component.html',
  styleUrl: './public-header.component.scss',
})
export class PublicHeaderComponent {
  readonly auth = inject(AuthService);
  readonly branding = inject(BrandingService);
  readonly theme = inject(ThemeService);
  readonly i18n = inject(I18nService);

  private readonly frame = inject(PageFrame);
  private readonly pageTitle = inject(PageTitleService);
  /** A phone: the language chip drops its globe, so the menu Info still fits in the bar. */
  protected readonly phone = mediaQuery(MEDIA.phone);

  /**
   * The crumbs after the logo (spec 003500): those of the page, else "Start" and the title of
   * the page; the start page shows only "Start". The last one is the current page.
   */
  protected readonly crumbs = computed<readonly FrameCrumb[]>(() => {
    const own = this.frame.crumbs();
    if (own.length) return own;
    const start = this.i18n.translate('publicProtocols.crumbHome');
    const title = this.pageTitle.page();
    if (this.pageTitle.path() === '/' || !title) return [{ label: start }];
    return [{ label: start, link: { commands: ['/'] } }, { label: title }];
  });

  /**
   * How many segments show only "…", so the path fits into the bar at the bottom of a phone
   * (spec github.com/STUPA-MAKERS/ui-kit:003492).
   */
  protected readonly shortCount = signal(0);
  protected readonly short = computed(() =>
    this.phone() ? shortSegments(this.crumbs().length, this.shortCount()) : new Set<number>(),
  );
  /** The shown segments: the hidden ones fold into one "…" (spec github.com/STUPA-MAKERS/ui-kit:003492). */
  protected readonly segments = computed(() => foldSegments(this.crumbs(), this.short()));
  /** Every segment before the current one is short; only now may the current name shrink. */
  protected readonly tight = computed(
    () => this.phone() && this.crumbs().length > 0 && this.short().size >= this.crumbs().length - 1,
  );
  private readonly path = viewChild('path', { read: ElementRef });

  /** The page has scrolled, so content runs under the bar. */
  protected readonly under = signal(false);

  constructor() {
    effect(() => {
      this.crumbs();
      this.phone();
      untracked(() => this.shortCount.set(0));
    });
    // One more short segment per render until the path fits or only the current one is left.
    afterRenderEffect(() => {
      const el = this.path()?.nativeElement as HTMLElement | undefined;
      const count = this.shortCount();
      const most = Math.max(0, this.crumbs().length - 1);
      if (el && this.phone() && count < most && el.scrollWidth > el.clientWidth) {
        this.shortCount.set(count + 1);
      }
    });
    const reset = (): void => this.shortCount.set(0);
    window.addEventListener('resize', reset, { passive: true });
    inject(DestroyRef).onDestroy(() => window.removeEventListener('resize', reset));

    let frame = 0;
    const check = (): void => {
      frame = 0;
      this.under.set((document.scrollingElement?.scrollTop ?? window.scrollY) > 0);
    };
    const onScroll = (): void => {
      if (!frame) frame = requestAnimationFrame(check);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    frame = requestAnimationFrame(check);
    inject(DestroyRef).onDestroy(() => {
      window.removeEventListener('scroll', onScroll);
      if (frame) cancelAnimationFrame(frame);
    });
  }

  /** The wordmark of the branding, or the built-in one in the colours of the theme. */
  readonly logoSrc = this.branding.wordmarkSrc;
  /** The mark alone, for a phone, where the wordmark does not fit beside the controls. */
  readonly markSrc = this.branding.markSrc;

}
