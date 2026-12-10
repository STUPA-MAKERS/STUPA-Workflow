import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import { InputComponent, ToastService } from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { type Observable, tap } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { PaperlessConnection, PaperlessConnectionIn } from '../admin.models';

/**
 * What the form edits: the address, the address for links, a new token and the switch of
 * the insert.
 */
export interface PaperlessDraft {
  readonly baseUrl: string;
  /** Empty: the links use the address (spec 002844). */
  readonly publicUrl: string;
  /** Empty: the stored token stays. */
  readonly token: string;
  readonly insertEnabled: boolean;
}

/** The sentence of each cause code of a failed call. */
const ERROR_TEXT: Readonly<Record<string, TranslationKey>> = {
  not_configured: 'admin.paperless.error.notConfigured',
  blocked: 'admin.paperless.error.blocked',
  timeout: 'admin.paperless.error.timeout',
  unreachable: 'admin.paperless.error.unreachable',
  redirect: 'admin.paperless.error.redirect',
  unauthorized: 'admin.paperless.error.unauthorized',
  status: 'admin.paperless.error.status',
  format: 'admin.paperless.error.format',
};

/** An absolute http(s) URL, as the address for links needs (spec 002844). */
export function isWebUrl(text: string): boolean {
  try {
    const url = new URL(text.trim());
    return (url.protocol === 'http:' || url.protocol === 'https:') && !!url.hostname;
  } catch {
    return false;
  }
}

/** An absolute http(s) URL without a user part. */
export function isPaperlessUrl(text: string): boolean {
  try {
    const url = new URL(text.trim());
    return (
      (url.protocol === 'http:' || url.protocol === 'https:') && !!url.hostname && !url.username
    );
  } catch {
    return false;
  }
}

/**
 * "Paperless" (permission `admin.paperless`): the connection to one Paperless-ngx instance
 * and the switch of the insert ((spec 002511), 002512). The links with a Paperless end have
 * no switch of their own (spec 002762).
 *
 * `GET/PUT /admin/paperless` reads and saves the address, the token and the switch. The
 * server never returns the token: an empty token field keeps the stored one. The server
 * refuses an address whose host is not in the deploy setting `PAPERLESS_HOST_ALLOWLIST`
 * (422 `paperless_host_not_allowed`); the address field then shows the error. A new
 * address needs the token again while a token is stored (spec 002813).
 * The address for links is what each browser link to Paperless names; the server never calls
 * it, so it needs neither an allowed host nor the token (spec 002844).
 *
 * "Verbindung testen" calls Paperless with the stored connection and shows the result as a
 * toast.
 *
 * The page has no style of its own (spec github.com/STUPA-MAKERS/ui-kit:002213): the settings
 * screen of the kit draws every row.
 */
@Component({
  selector: 'app-admin-paperless',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    TranslatePipe,
    SettingsScreenComponent,
    ScreenGroupDirective,
    InputComponent,
  ],
  templateUrl: './paperless.component.html',
})
export class PaperlessComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  /** The server refused the host of this address at the last save. */
  private readonly refusedUrl = signal<string | null>(null);

  protected readonly form: SettingsForm<PaperlessConnection, PaperlessDraft> = settingsForm<
    PaperlessConnection,
    PaperlessDraft,
    PaperlessConnectionIn
  >({
    allowed: () => this.auth.can('admin.paperless'),
    load: () => this.api.getPaperless(),
    put: (body) => this.put(body),
    draftOf: (s) => ({
      baseUrl: s.baseUrl ?? '',
      publicUrl: s.publicUrl ?? '',
      token: '',
      insertEnabled: s.insertEnabled,
    }),
    initial: {
      baseUrl: '',
      publicUrl: '',
      token: '',
      insertEnabled: false,
    },
    body: () => {
      const d = this.draft();
      if (this.urlError() || this.publicUrlError() || this.tokenError()) return null;
      return {
        baseUrl: d.baseUrl.trim() || null,
        publicUrl: d.publicUrl.trim() || null,
        ...(d.token ? { token: d.token } : {}),
        insertEnabled: d.insertEnabled,
      };
    },
    dirty: (s) => {
      const d = this.draft();
      return (
        d.baseUrl.trim() !== (s.baseUrl ?? '') ||
        d.publicUrl.trim() !== (s.publicUrl ?? '') ||
        d.token !== '' ||
        d.insertEnabled !== s.insertEnabled
      );
    },
  });
  protected readonly draft = this.form.draft;
  protected readonly saving = this.form.saving;
  protected readonly dirty = this.form.dirty;

  /** The stored connection has an address and a token, so the actions can call Paperless. */
  protected readonly connected = computed(() => {
    const s = this.form.saved();
    return !!s?.baseUrl && s.tokenSet;
  });

  protected readonly tokenLabel = computed(() =>
    this.i18n.translate(
      this.form.saved()?.tokenSet ? 'admin.paperless.tokenNew' : 'admin.paperless.token',
    ),
  );

  protected readonly urlError = computed(() => {
    const url = this.draft().baseUrl.trim();
    if (url && !isPaperlessUrl(url)) return this.i18n.translate('admin.paperless.urlInvalid');
    if (url && url === this.refusedUrl()) {
      return this.i18n.translate('admin.paperless.hostNotAllowed', {
        hosts: (this.form.saved()?.allowedHosts ?? []).join(', ') || '–',
      });
    }
    return '';
  });

  /**
   * The address for links is only for the browser, so it needs only the form of a web
   * address: no allowlist, no token (spec 002844).
   */
  protected readonly publicUrlError = computed(() => {
    const url = this.draft().publicUrl.trim();
    return url && !isWebUrl(url) ? this.i18n.translate('admin.paperless.urlInvalid') : '';
  });

  /**
   * A new address with a stored token needs the token again, because the stored token
   * must not follow a new address (spec 002813).
   */
  protected readonly tokenError = computed(() => {
    const saved = this.form.saved();
    const d = this.draft();
    const url = d.baseUrl.trim();
    const moved = !!url && url.replace(/\/+$/, '') !== (saved?.baseUrl ?? '');
    return saved?.tokenSet && moved && !d.token
      ? this.i18n.translate('admin.paperless.tokenAgain')
      : '';
  });

  protected readonly testing = signal(false);

  protected readonly screenState = computed<SettingsState>(() => {
    switch (this.form.state()) {
      case 'loading':
        return { state: 'loading' };
      case 'forbidden':
        return { state: 'forbidden', message: this.i18n.translate('admin.paperless.forbidden') };
      case 'error':
        return {
          state: 'error',
          message: this.i18n.translate('admin.paperless.loadError'),
          retry: () => this.form.reload(),
        };
      default:
        return { state: 'ready' };
    }
  });

  protected readonly groups = computed<SettingsGroup[]>(() => [
    { key: 'connection', label: this.i18n.translate('admin.paperless.connection'), rows: [] },
    { key: 'token', rows: [] },
    {
      key: 'insert',
      label: this.i18n.translate('admin.paperless.insert'),
      rows: [
        {
          key: 'insertEnabled',
          label: this.i18n.translate('admin.paperless.insertEnabled'),
          control: 'switch' as const,
          value: this.draft().insertEnabled,
        },
      ],
    },
    {
      key: 'actions',
      rows: [
        {
          key: 'test',
          label: this.i18n.translate('admin.paperless.test'),
          control: 'action' as const,
          disabled: !this.connected() || this.dirty() || this.testing(),
          action: { key: 'test', label: this.i18n.translate('admin.paperless.test') },
        },
      ],
    },
  ]);

  /** Save, and keep the address that the server refused, so its field shows the cause. */
  private put(body: PaperlessConnectionIn): Observable<PaperlessConnection> {
    return this.api.putPaperless(body).pipe(
      tap({
        next: () => this.refusedUrl.set(null),
        error: (err: { error?: { code?: string } } | null) => {
          if (err?.error?.code === 'paperless_host_not_allowed') this.refusedUrl.set(body.baseUrl);
        },
      }),
    );
  }

  protected errorText(code: string | null): string {
    return this.i18n.translate(ERROR_TEXT[code ?? ''] ?? 'admin.paperless.error.unknown');
  }

  protected patch(change: Partial<PaperlessDraft>): void {
    this.form.patch(change);
  }

  protected set(key: string, value: boolean): void {
    if (key === 'insertEnabled') this.patch({ insertEnabled: value });
  }

  protected act(key: string): void {
    if (key === 'test') this.test();
  }

  private test(): void {
    if (this.testing()) return;
    this.testing.set(true);
    this.api.testPaperless().subscribe({
      next: (result) => {
        this.testing.set(false);
        if (result.ok) this.toast.show(this.i18n.translate('admin.paperless.testOk'), 'success');
        else this.toast.show(this.errorText(result.error), 'error');
      },
      error: () => {
        this.testing.set(false);
        this.toast.show(this.i18n.translate('admin.paperless.error.unknown'), 'error');
      },
    });
  }

  protected discard(): void {
    this.refusedUrl.set(null);
    this.form.reset();
  }

  protected save(): void {
    this.form.save();
  }
}
