import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { BrandingService } from '@core/branding/branding.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { ButtonGroupComponent, ButtonLinkComponent, IconComponent, type LoadState } from '@stupa-makers/ui-kit';
import { PublicScreenComponent, ScreenBodyDirective } from '@stupa-makers/ui-kit/screens';
import { resolveI18n } from '@shared/forms/i18n-text';
import { MarkdownViewComponent } from '@shared/markdown/markdown-view.component';

/**
 * The accessibility statement (`/accessibility`, no login; specs 000495 and 003281), in the
 * kit public screen.
 *
 * The text is the free text `freetexts.accessibilityStatement` of the site config, Markdown
 * per language, which the admin edits on `/admin/texts`. The server answers a config
 * without it with its built-in draft. Its `##` headings render as `h2` below the `h1` of
 * the page.
 *
 * Below the text, "Barriere melden" links to the address of "Problem melden" (`help.reportUrl`,
 * spec 003280) for every visitor. While the address is empty the section does not show.
 */
@Component({
  selector: 'app-accessibility-statement',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ButtonGroupComponent,
    ButtonLinkComponent,
    IconComponent,
    MarkdownViewComponent,
    PublicScreenComponent,
    ScreenBodyDirective,
  ],
  templateUrl: './accessibility-statement.component.html',
  styleUrl: './accessibility-statement.component.scss',
})
export class AccessibilityStatementComponent {
  private readonly branding = inject(BrandingService);
  private readonly i18n = inject(I18nService);

  /** The public config loaded: before, the text is not known. */
  protected readonly loaded = this.branding.loaded;
  /** The kit public screen draws the title and the skeleton, and scrolls the text (spec github.com/STUPA-MAKERS/ui-kit:003492). */
  protected readonly state = computed<LoadState<unknown>>(() =>
    this.loaded() ? { state: 'ready', data: null } : { state: 'loading' },
  );

  /** The statement in the language of the page, or the nearest language that has one. */
  protected readonly markdown = computed(() =>
    resolveI18n(this.branding.freetexts().accessibilityStatement, this.i18n.uiLocale()).trim(),
  );

  /** The address of "Barriere melden"; empty hides the section. */
  protected readonly reportUrl = this.branding.reportUrl;
  /** An http(s) address opens in a new tab; a `mailto:` address stays in this one. */
  protected readonly reportInNewTab = computed(() => /^https?:/i.test(this.reportUrl()));
}
