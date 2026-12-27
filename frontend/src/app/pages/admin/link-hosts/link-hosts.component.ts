import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '@core/auth/auth.service';
import { BrandingService } from '@core/branding/branding.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import {
  ButtonComponent,
  ButtonGroupComponent,
  DialogBodyDirective,
  DialogComponent,
  FabComponent,
  FieldGroupComponent,
  FieldRowComponent,
  IconComponent,
  InputComponent,
} from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { tap } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { LinkHostsSettings } from '../admin.models';

const WILDCARD = '*.';
const LABEL = /^(?!-)[a-z0-9-]{1,63}(?<!-)$/;

/** The host in lower case and punycode, without a dot at its end; null if it is none. */
function asciiHost(name: string): string | null {
  try {
    return new URL(`https://${name}`).hostname.replace(/\.$/, '');
  } catch {
    return null;
  }
}

/**
 * The normal form of an entry of the list, or null for an entry that is no host name
 * (spec 003392): a host name or a host name after `*.`, no scheme, path, port or IP
 * address. The server checks the same and answers 422 `link_host_invalid`.
 */
export function hostEntry(raw: string): string | null {
  const text = raw.trim();
  const wildcard = text.startsWith(WILDCARD);
  const name = wildcard ? text.slice(WILDCARD.length) : text;
  if (!name || /[\s/:@?#[\]*\\]/.test(name)) return null;
  const ascii = asciiHost(name);
  if (ascii === null) return null;
  const labels = ascii.split('.');
  const ok =
    ascii.length <= 253 &&
    labels.length >= 2 &&
    labels.every((l) => LABEL.test(l)) &&
    !/^\d+$/.test(labels[labels.length - 1]);
  if (!ok) return null;
  return wildcard ? `${WILDCARD}${ascii}` : ascii;
}

/**
 * "Link-Hosts" (permission `admin.link_hosts`, spec 003394): the hosts that a web link
 * may lead to. `GET/PUT /admin/link-hosts` saves a new active site-config version. While
 * the list is empty, the kind Web-Link does not show in "Verknüpfen" (spec 003395).
 * The FAB opens a dialog for a new host; the add and the remove save at once (spec 003918).
 */
@Component({
  selector: 'app-link-hosts',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    TranslatePipe,
    SettingsScreenComponent,
    ScreenGroupDirective,
    InputComponent,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    FieldGroupComponent,
    FieldRowComponent,
    FabComponent,
    DialogComponent,
    DialogBodyDirective,
  ],
  templateUrl: './link-hosts.component.html',
})
export class LinkHostsComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly branding = inject(BrandingService);

  protected readonly form: SettingsForm<LinkHostsSettings, LinkHostsSettings> = settingsForm<
    LinkHostsSettings,
    LinkHostsSettings,
    LinkHostsSettings
  >({
    allowed: () => this.auth.can('admin.link_hosts'),
    load: () => this.api.getLinkHosts(),
    put: (body) =>
      this.api.putLinkHosts(body).pipe(
        tap({
          next: (s) => this.branding.setWebLinks(s.hosts.length > 0),
          // A failed save sets the list back to the stored one: the page has no save button.
          error: () => this.form.reset(),
        }),
      ),
    draftOf: (s) => ({ hosts: [...s.hosts] }),
    initial: { hosts: [] },
    body: () => this.body(),
    unchanged: (b, s) => b.hosts.join('\n') === s.hosts.join('\n'),
  });
  protected readonly saving = this.form.saving;
  protected readonly draft = this.form.draft;

  /** Whether the dialog for a new host is open. */
  protected readonly dialogOpen = signal(false);

  /** The entry that the person types in the dialog. */
  protected readonly newHost = signal('');

  /** The typed entry in normal form, or null while it is empty, no host name or in the list. */
  protected readonly newEntry = computed(() => {
    const entry = hostEntry(this.newHost());
    return entry !== null && !this.draft().hosts.includes(entry) ? entry : null;
  });

  /** The error of the typed entry: not a host name, or already in the list. */
  protected readonly newError = computed(() => {
    if (!this.newHost().trim()) return '';
    const entry = hostEntry(this.newHost());
    if (entry === null) return this.i18n.translate('admin.linkHosts.invalid');
    return this.draft().hosts.includes(entry) ? this.i18n.translate('admin.linkHosts.twice') : '';
  });

  /** The body of the PUT: the entries are in normal form when they are added. */
  protected readonly body = computed<LinkHostsSettings | null>(() => this.draft());

  /** The list without a heading (spec 003915). */
  protected readonly groups = computed<SettingsGroup[]>(() => [{ key: 'hosts', rows: [] }]);

  /** The state of the settings screen (spec github.com/STUPA-MAKERS/ui-kit:002244). */
  protected readonly screenState = computed<SettingsState>(() => {
    switch (this.form.state()) {
      case 'loading':
        return { state: 'loading', skeleton: { variant: 'lines', count: 2 } };
      case 'forbidden':
        return { state: 'forbidden', message: this.i18n.translate('admin.linkHosts.forbidden') };
      case 'error':
        return {
          state: 'error',
          message: this.i18n.translate('admin.linkHosts.loadError'),
          retry: () => this.form.reload(),
        };
      default:
        return { state: 'ready' };
    }
  });

  protected openDialog(): void {
    this.newHost.set('');
    this.dialogOpen.set(true);
  }

  protected add(): void {
    const entry = this.newEntry();
    if (entry === null) return;
    this.form.patch({ hosts: [...this.draft().hosts, entry] });
    this.form.save();
    this.dialogOpen.set(false);
  }

  protected remove(host: string): void {
    this.form.patch({ hosts: this.draft().hosts.filter((h) => h !== host) });
    this.form.save();
  }
}
