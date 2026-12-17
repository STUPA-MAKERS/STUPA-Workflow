import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import {
  FieldGroupComponent,
  InputComponent,
  ListItemComponent,
  SelectFieldComponent,
  type SelectFieldOption,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { type Observable, catchError, map, of, tap } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type {
  PaperlessConnection,
  PaperlessConnectionIn,
  PaperlessImportState,
  PaperlessTag,
} from '../admin.models';

/**
 * What the form edits: the address, the address for links, a new token, the switch of the
 * insert and the settings of the scan import (specs 003460-003462). A tag field holds the
 * tag ID as text, `''` for no tag; a number field holds `NaN` while it is empty.
 */
export interface PaperlessDraft {
  readonly baseUrl: string;
  /** Empty: the links use the address (spec 002844). */
  readonly publicUrl: string;
  /** Empty: the stored token stays. */
  readonly token: string;
  readonly insertEnabled: boolean;
  readonly importEnabled: boolean;
  readonly importTagInbox: string;
  readonly importTagDone: string;
  readonly importTagRefused: string;
  readonly importInterval: number;
  readonly importBatch: number;
}

/** The three tag fields of the import (spec 003461). */
export type ImportTagField = 'importTagInbox' | 'importTagDone' | 'importTagRefused';

const TAG_FIELDS: readonly ImportTagField[] = ['importTagInbox', 'importTagDone', 'importTagRefused'];

/** The range of each number field of the import (spec 003462). */
const RANGES = {
  importInterval: { min: 1, max: 1440 },
  importBatch: { min: 1, max: 500 },
} as const;

/** The tags as Paperless answered them; `null` while they load, `'error'` when it failed. */
type TagList = readonly PaperlessTag[] | null | 'error';

const idText = (id: number | null): string => (id === null ? '' : String(id));
const idOf = (text: string): number | null => (text === '' ? null : Number(text));

/** The number of a number field: `NaN` for an empty field. */
export function toNumber(value: string | number): number {
  return String(value).trim() === '' ? Number.NaN : Number(value);
}

/** A whole number in the range of its field. */
export function inRange(value: number, range: { readonly min: number; readonly max: number }): boolean {
  return Number.isInteger(value) && value >= range.min && value <= range.max;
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
 * "Paperless" (permission `org.admin.integration.manage`): the connection to one Paperless-ngx instance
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
    SelectFieldComponent,
    FieldGroupComponent,
    ListItemComponent,
  ],
  templateUrl: './paperless.component.html',
})
export class PaperlessComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  private readonly allowed = (): boolean => this.auth.can('org.admin.integration.manage');

  /** The server refused the host of this address at the last save. */
  private readonly refusedUrl = signal<string | null>(null);

  protected readonly form: SettingsForm<PaperlessConnection, PaperlessDraft> = settingsForm<
    PaperlessConnection,
    PaperlessDraft,
    PaperlessConnectionIn
  >({
    allowed: this.allowed,
    load: () => this.api.getPaperless(),
    put: (body) => this.put(body),
    draftOf: (s) => ({
      baseUrl: s.baseUrl ?? '',
      publicUrl: s.publicUrl ?? '',
      token: '',
      insertEnabled: s.insertEnabled,
      importEnabled: s.importEnabled,
      importTagInbox: idText(s.importTagInbox),
      importTagDone: idText(s.importTagDone),
      importTagRefused: idText(s.importTagRefused),
      importInterval: s.importInterval,
      importBatch: s.importBatch,
    }),
    initial: {
      baseUrl: '',
      publicUrl: '',
      token: '',
      insertEnabled: false,
      importEnabled: false,
      importTagInbox: '',
      importTagDone: '',
      importTagRefused: '',
      importInterval: 5,
      importBatch: 20,
    },
    body: () => {
      const d = this.draft();
      if (this.invalid()) return null;
      return {
        baseUrl: d.baseUrl.trim() || null,
        publicUrl: d.publicUrl.trim() || null,
        ...(d.token ? { token: d.token } : {}),
        insertEnabled: d.insertEnabled,
        importEnabled: d.importEnabled,
        importTagInbox: idOf(d.importTagInbox),
        importTagDone: idOf(d.importTagDone),
        importTagRefused: idOf(d.importTagRefused),
        importInterval: d.importInterval,
        importBatch: d.importBatch,
      };
    },
    dirty: (s) => {
      const d = this.draft();
      return (
        d.baseUrl.trim() !== (s.baseUrl ?? '') ||
        d.publicUrl.trim() !== (s.publicUrl ?? '') ||
        d.token !== '' ||
        d.insertEnabled !== s.insertEnabled ||
        d.importEnabled !== s.importEnabled ||
        TAG_FIELDS.some((f) => d[f] !== idText(s[f])) ||
        !Object.is(d.importInterval, s.importInterval) ||
        !Object.is(d.importBatch, s.importBatch)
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

  /**
   * The tags of Paperless for the three tag fields (spec 003461). Without a stored
   * connection the server answers 503, and the fields stay empty without an error.
   */
  protected readonly tags = toSignal<TagList, null>(
    this.allowed()
      ? this.api.getPaperlessTags().pipe(
          map((list): TagList => list),
          catchError(() => of<TagList>('error')),
        )
      : of(null),
    { initialValue: null },
  );

  /** The last run of the import and its refused scans (spec 003473); `null`: not loaded. */
  protected readonly importState = toSignal<PaperlessImportState | null, null>(
    this.allowed() ? this.api.getPaperlessImport().pipe(catchError(() => of(null))) : of(null),
    { initialValue: null },
  );

  /**
   * The options of a tag field: the tags of Paperless, and a stored tag that Paperless no
   * longer has, so the field does not look empty.
   */
  protected readonly tagOptions = computed<readonly SelectFieldOption[]>(() => {
    const list = this.tags();
    const known = Array.isArray(list) ? (list as readonly PaperlessTag[]) : [];
    const ids = new Set(known.map((t) => String(t.id)));
    const d = this.draft();
    const missing = [...new Set(TAG_FIELDS.map((f) => d[f]))].filter((id) => id && !ids.has(id));
    return [
      ...known.map((t) => ({ value: String(t.id), label: t.name })),
      ...missing.map((id) => ({
        value: id,
        label: this.i18n.translate('admin.paperless.tagMissing', { id }),
      })),
    ];
  });

  /** The error under the first tag field: no tag list, or two fields with the same tag. */
  protected readonly tagsError = computed(() => {
    if (this.tags() === 'error') {
      return this.connected() ? this.i18n.translate('admin.paperless.tagsUnavailable') : '';
    }
    const set = TAG_FIELDS.map((f) => this.draft()[f]).filter((id) => id !== '');
    return new Set(set).size !== set.length
      ? this.i18n.translate('admin.paperless.tagsNotDistinct')
      : '';
  });

  protected readonly intervalError = computed(() =>
    inRange(this.draft().importInterval, RANGES.importInterval)
      ? ''
      : this.i18n.translate('admin.paperless.range', RANGES.importInterval),
  );

  protected readonly batchError = computed(() =>
    inRange(this.draft().importBatch, RANGES.importBatch)
      ? ''
      : this.i18n.translate('admin.paperless.range', RANGES.importBatch),
  );

  /** A field shows an error, so the page cannot save. */
  protected readonly invalid = computed(
    () =>
      !!this.urlError() ||
      !!this.publicUrlError() ||
      !!this.tokenError() ||
      (!!this.tagsError() && this.tags() !== 'error') ||
      !!this.intervalError() ||
      !!this.batchError(),
  );

  protected readonly testing = signal(false);

  /** The value rows of the last run: time, counts and the code of its error (spec 003473). */
  private readonly runRows = computed(() => {
    const run = this.importState();
    const none = this.i18n.translate('admin.paperless.none');
    return [
      {
        key: 'runStarted',
        label: this.i18n.translate('admin.paperless.runStarted'),
        control: 'value' as const,
        value: formatMoment(run?.startedAt, this.i18n.formatLocale()) || none,
      },
      {
        key: 'runAccepted',
        label: this.i18n.translate('admin.paperless.runAccepted'),
        control: 'value' as const,
        value: String(run?.accepted ?? 0),
      },
      {
        key: 'runRefused',
        label: this.i18n.translate('admin.paperless.runRefused'),
        control: 'value' as const,
        value: String(run?.refused ?? 0),
      },
      {
        key: 'runError',
        label: this.i18n.translate('admin.paperless.runError'),
        control: 'value' as const,
        value: run?.error ?? none,
      },
    ];
  });

  /** The last refused scans, newest first, as the server sends them (spec 003473). */
  protected readonly refusals = computed(() => this.importState()?.refusals ?? []);

  protected refusalSub(code: string | null, at: string): string {
    return [code, formatMoment(at, this.i18n.formatLocale())].filter(Boolean).join(' · ');
  }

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
      key: 'import',
      label: this.i18n.translate('admin.paperless.import'),
      rows: [
        {
          key: 'importEnabled',
          label: this.i18n.translate('admin.paperless.importEnabled'),
          control: 'switch' as const,
          value: this.draft().importEnabled,
        },
      ],
    },
    { key: 'importFields', label: this.i18n.translate('admin.paperless.importSettings'), rows: [] },
    ...(this.importState()
      ? [{ key: 'run', label: this.i18n.translate('admin.paperless.run'), rows: this.runRows() }]
      : []),
    ...(this.refusals().length
      ? [{ key: 'refusals', label: this.i18n.translate('admin.paperless.refusals'), rows: [] }]
      : []),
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
    if (key === 'importEnabled') this.patch({ importEnabled: value });
  }

  protected setTag(field: ImportTagField, id: string | null): void {
    this.patch({ [field]: id ?? '' });
  }

  protected readonly toNumber = toNumber;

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
