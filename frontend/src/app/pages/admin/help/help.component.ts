import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import { InputComponent } from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { HelpSettings } from '../admin.models';

/** An absolute http(s) URL. */
export function isHttpUrl(text: string): boolean {
  try {
    const url = new URL(text.trim());
    return (url.protocol === 'http:' || url.protocol === 'https:') && !!url.hostname;
  } catch {
    return false;
  }
}

/** An address that "Problem melden" may open: empty, http(s) or `mailto:` (spec 003280). */
export function isReportUrl(text: string): boolean {
  const t = text.trim();
  return !t || isHttpUrl(t) || /^mailto:[^\s]+$/i.test(t);
}

/**
 * "Hilfe" (permission `org.admin.site.manage`): where the help menu leads.
 *
 * `GET/PUT /admin/help` saves directly, without the draft of the branding:
 *
 * - `wikiUrl`: the handbook of the help menu, http(s) only.
 * - `reportUrl`: the address of "Problem melden" and "Barriere melden" (spec 003280,
 *   003281). Empty hides both entries.
 */
@Component({
  selector: 'app-help-settings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe, SettingsScreenComponent, ScreenGroupDirective, InputComponent],
  templateUrl: './help.component.html',
})
export class HelpComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);

  protected readonly form: SettingsForm<HelpSettings, HelpSettings> = settingsForm<
    HelpSettings,
    HelpSettings,
    HelpSettings
  >({
    allowed: () => this.auth.can('org.admin.site.manage'),
    load: () => this.api.getHelp(),
    put: (body) => this.api.putHelp(body),
    draftOf: (s) => ({ ...s }),
    initial: { wikiUrl: '', reportUrl: '' },
    body: () => this.body(),
    unchanged: (b, s) => b.wikiUrl === s.wikiUrl && b.reportUrl === s.reportUrl,
  });
  protected readonly saving = this.form.saving;
  protected readonly draft = this.form.draft;
  protected readonly dirty = this.form.dirty;

  protected readonly wikiError = computed(() =>
    isHttpUrl(this.draft().wikiUrl) ? '' : this.i18n.translate('admin.help.wikiInvalid'),
  );
  protected readonly reportError = computed(() =>
    isReportUrl(this.draft().reportUrl) ? '' : this.i18n.translate('admin.help.reportInvalid'),
  );

  /** The body of the PUT, or `null` while a field is invalid. */
  protected readonly body = computed<HelpSettings | null>(() => {
    if (this.wikiError() || this.reportError()) return null;
    const d = this.draft();
    return { wikiUrl: d.wikiUrl.trim(), reportUrl: d.reportUrl.trim() };
  });

  /** One group per address, without a heading: the report address below the handbook. */
  protected readonly groups = computed<SettingsGroup[]>(() => [
    { key: 'wiki', rows: [] },
    { key: 'report', rows: [] },
  ]);

  /** The state of the settings screen (spec github.com/STUPA-MAKERS/ui-kit:002244). */
  protected readonly screenState = computed<SettingsState>(() => {
    switch (this.form.state()) {
      case 'loading':
        return { state: 'loading', skeleton: { variant: 'lines', count: 2 } };
      case 'forbidden':
        return { state: 'forbidden', message: this.i18n.translate('admin.help.forbidden') };
      case 'error':
        return {
          state: 'error',
          message: this.i18n.translate('admin.help.loadError'),
          retry: () => this.form.reload(),
        };
      default:
        return { state: 'ready' };
    }
  });

  protected patch(change: Partial<HelpSettings>): void {
    this.form.patch(change);
  }

  protected discard(): void {
    this.form.reset();
  }

  protected save(): void {
    this.form.save();
  }
}
