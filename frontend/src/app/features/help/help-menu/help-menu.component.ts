import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  computed,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { BrandingService } from '@core/branding/branding.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { resolveI18n } from '@shared/forms/i18n-text';
import type { TranslationKey } from '@core/i18n/translations';
import {
  DisplaySettingsService,
  IconComponent,
  MEDIA,
  LayerSheetComponent,
  SwitchComponent,
  ThemeService,
  mediaQuery,
  type DisplayChoice,
  type IconName,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';

/**
 * `rail`: an entry at the foot of the navigation rail; the menu opens beside it.
 * `header`: a button of the public header; the menu opens below it, and on a
 *   phone as the shared bottom sheet, because a popover under a button near the left edge
 *   does not fit beside it. The host is a segment of the button group of the header
 *   (`btn-grp__seg`, spec 001356), and the trigger is a `.btn`, so the group draws it as
 *   one of its buttons; on a phone it is an icon button (`btn--icon`).
 * `sheet`: the entries only, inline in the "Mehr" sheet of the phone bar. In "Barrierefreiheit"
 *   the caption of "Darstellung" says "Barrierefreiheit", so the sheet shows one caption,
 *   not two stacked ones, and the reset stays on the caption row.
 */
export type HelpMenuVariant = 'rail' | 'header' | 'sheet';

/**
 * `help`: "Hilfe" with the handbook and "Problem melden".
 * `a11y`: "Barrierefreiheit" with the group "Darstellung" and the statement (spec github.com/STUPA-MAKERS/ui-kit:000647).
 * `info`: "Info" with the copyright line and the legal links of the branding (spec 003496).
 */
export type HelpMenuKind = 'help' | 'a11y' | 'info';

const MENU_TITLE: Readonly<Record<HelpMenuKind, TranslationKey>> = {
  help: 'help.title',
  a11y: 'help.a11y',
  info: 'help.info',
};
const MENU_ICON: Readonly<Record<HelpMenuKind, IconName>> = { help: 'help', a11y: 'eye', info: 'info' };

/** A switch of the group "Darstellung": `dark` is the theme, the rest are display settings. */
export type DisplayKey = 'dark' | DisplayChoice;

/** The switches of the group "Darstellung", in their order (app spec 000593). */
const DISPLAY_ROWS: readonly {
  readonly key: DisplayKey;
  readonly icon: IconName;
  readonly label: TranslationKey;
}[] = [
  { key: 'dark', icon: 'moon', label: 'help.display.dark' },
  { key: 'motion', icon: 'play', label: 'help.display.motion' },
  { key: 'transparency', icon: 'square', label: 'help.display.transparency' },
  { key: 'contrast', icon: 'half', label: 'help.display.contrast' },
  { key: 'veryHigh', icon: 'eye', label: 'help.display.veryHigh' },
];

/** Space between the trigger and the popover, and the least distance to the viewport edge. */
const GAP = 8;

let nextId = 0;

/**
 * One of the menus beside each other: "Barrierefreiheit", "Hilfe" and "Info" (spec github.com/STUPA-MAKERS/ui-kit:000647, github.com/STUPA-MAKERS/ui-kit:003491). They
 * share the trigger, the popover and the sheets, so they look and behave the same.
 *
 * "Hilfe" holds "Handbuch im Wiki" (the configured `help.wikiUrl`, a real link in a new tab)
 * and, while the admin sets an address, "Problem melden": a link to `help.reportUrl`, with
 * and without a session (spec 003280). An http(s) address opens in a new tab, a `mailto:`
 * address in the mail program.
 *
 * "Info" holds the copyright line and the legal links of the branding, which the footer held
 * before (spec 003496).
 *
 * "Barrierefreiheit" has the eye icon. It holds the group "Darstellung" and the link to the
 * accessibility statement, which no other place links to (spec 000496). "Darstellung"
 * (spec github.com/STUPA-MAKERS/ui-kit:000593, github.com/STUPA-MAKERS/ui-kit:000594) has one switch per display setting: the dark theme, less motion,
 * less transparency, more contrast and, last, very high contrast, which also highlights the
 * fields (spec github.com/STUPA-MAKERS/ui-kit:000598). A switch shows the state in effect, which is the system setting until
 * the person sets it. The choice holds in this browser only. "Systemeinstellungen verwenden"
 * removes every choice, the theme included, and shows only while a choice exists. Very high
 * contrast turns every other setting on: their switches show on and are disabled (spec
 * 000606). The menu stays open on a switch, so the person sees the change and can set the
 * next one.
 *
 * Like the account menu, the popover is a disclosure, not an ARIA menu. Escape closes it
 * and gives the focus back to the trigger. A press outside, a focus that leaves it and a
 * resize close it too.
 */
@Component({
  selector: 'app-help-menu',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SheetBodyDirective,
    NgTemplateOutlet,
    RouterLink,
    TranslatePipe,
    IconComponent,
    LayerSheetComponent,
    SwitchComponent,
  ],
  templateUrl: './help-menu.component.html',
  styleUrl: './help-menu.component.scss',
  host: { '[class.btn-grp__seg]': "variant() === 'header'" },
})
export class HelpMenuComponent {
  readonly branding = inject(BrandingService);
  private readonly i18n = inject(I18nService);
  private readonly theme = inject(ThemeService);
  private readonly display = inject(DisplaySettingsService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  readonly variant = input<HelpMenuVariant>('rail');
  readonly menu = input<HelpMenuKind>('help');

  /** The name on the trigger, the popover, the sheet and the caption in "Mehr". */
  readonly title = computed<TranslationKey>(() => MENU_TITLE[this.menu()]);
  readonly icon = computed<IconName>(() => MENU_ICON[this.menu()]);

  /** The legal links of the branding in the active language; a link without a label or an address goes. */
  readonly legalLinks = computed(() =>
    this.branding
      .legalLinks()
      .map((l) => ({ url: l.url.trim(), label: resolveI18n(l.label, this.i18n.uiLocale()).trim() }))
      .filter((l) => l.url && l.label),
  );

  /** The copyright line of the branding in the active language; blank is the built-in line. */
  readonly copyright = computed(() => resolveI18n(this.branding.copyright(), this.i18n.uiLocale()).trim());

  /** An entry was used: the sheet that holds the inline menu closes. */
  readonly navigated = output<void>();

  readonly open = signal(false);
  /** The phone sheet of the `header` variant is open. */
  readonly sheetOpen = signal(false);
  protected readonly phone = mediaQuery(MEDIA.phone);
  /** Fixed position of the popover. */
  readonly position = signal<{ left: number | null; right: number | null; top: number | null; bottom: number | null }>({
    left: null,
    right: null,
    top: null,
    bottom: null,
  });

  /** An http(s) report address opens in a new tab; a `mailto:` address stays in this one. */
  readonly reportInNewTab = computed(() => /^https?:/i.test(this.branding.reportUrl()));

  /** The link without the scheme, as the second line: it wraps, it is never cut. */
  readonly wikiLabel = computed(() => this.branding.wikiUrl().replace(/^https?:\/\//, ''));

  /**
   * The rows of the group "Darstellung", each with the state in effect. While very high
   * contrast is on, every other row is on and disabled (spec github.com/STUPA-MAKERS/ui-kit:000606).
   */
  readonly displayRows = computed(() => {
    const effective = this.display.effective();
    const dark = this.theme.resolved() === 'dark';
    const locked = effective.veryHigh;
    return DISPLAY_ROWS.map((row) => ({
      ...row,
      on: row.key === 'dark' ? dark : effective[row.key],
      locked: locked && row.key !== 'veryHigh',
    }));
  });

  /** A switch of the group overrides the system, so "Systemeinstellungen verwenden" shows. */
  readonly hasDisplayChoice = computed(
    () => this.display.hasChoice() || this.theme.preference() !== 'system',
  );

  protected readonly panelId = `help-menu-${nextId++}`;
  private readonly trigger = viewChild<ElementRef<HTMLButtonElement>>('trigger');
  private readonly panel = viewChild<ElementRef<HTMLElement>>('panel');

  toggle(): void {
    if (this.open()) this.close();
    else this.show();
  }

  /**
   * The panel renders in this change detection, so its first control gets the focus right after.
   */
  show(): void {
    if (this.variant() === 'header' && this.phone()) {
      this.sheetOpen.set(true);
      return;
    }
    const trigger = this.trigger()!.nativeElement;
    const rect = trigger.getBoundingClientRect();
    if (this.variant() === 'header') {
      this.position.set({
        left: null,
        right: Math.max(GAP, window.innerWidth - rect.right),
        top: rect.bottom + GAP,
        bottom: null,
      });
    } else {
      const edge = trigger.closest('nav')?.getBoundingClientRect().right ?? rect.right;
      this.position.set({
        left: edge + GAP,
        right: null,
        top: null,
        bottom: Math.max(GAP, window.innerHeight - rect.bottom),
      });
    }
    this.open.set(true);
    setTimeout(() => this.panel()?.nativeElement.querySelector<HTMLElement>('a, button')?.focus());
  }

  /** Close the popover. `restoreFocus` puts the focus back on the trigger. */
  close(restoreFocus = false): void {
    if (!this.open()) return;
    this.open.set(false);
    if (restoreFocus) this.trigger()?.nativeElement.focus();
  }

  /** Set one switch of the group "Darstellung" for this browser. */
  setDisplay(key: DisplayKey, on: boolean): void {
    if (key === 'dark') this.theme.setPreference(on ? 'dark' : 'light');
    else this.display.set(key, on);
  }

  /** Every switch of the group follows the system again. */
  resetDisplay(): void {
    this.theme.setPreference('system');
    this.display.reset();
  }

  /** The handbook or the report link was followed. */
  onLink(): void {
    this.close();
    this.sheetOpen.set(false);
    this.navigated.emit();
  }

  /** The statement link was followed: the menu closes. */
  onStatement(): void {
    this.close();
    this.sheetOpen.set(false);
    this.navigated.emit();
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.close(true);
  }

  @HostListener('document:pointerdown', ['$event'])
  onPointerDown(event: Event): void {
    if (!this.open()) return;
    if (!this.host.nativeElement.contains(event.target as Node)) this.close();
  }

  @HostListener('document:focusin', ['$event'])
  onFocusIn(event: FocusEvent): void {
    if (!this.open()) return;
    if (!this.host.nativeElement.contains(event.target as Node)) this.close();
  }

  @HostListener('window:resize')
  onResize(): void {
    this.close();
  }
}
