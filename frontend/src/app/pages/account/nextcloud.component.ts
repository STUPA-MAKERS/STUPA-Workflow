import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { type NextcloudAccount, NextcloudService } from '@core/api/nextcloud.service';
import { LOCATION } from '@core/browser/location.token';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ButtonGroupComponent,
  FieldGroupComponent,
  IconComponent,
  ListItemComponent,
  StatusTextComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsNotice,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';

/**
 * Account page "Nextcloud" (spec 003254): each allowed cloud with `Verbinden`, or with the
 * Nextcloud user and `Trennen`. A cloud that refused the stored tokens shows `Neu verbinden`.
 * The name of a cloud opens the cloud in a new tab.
 *
 * `Verbinden` goes to the consent page of the cloud. The callback comes back here with
 * `?linked=<key>` or `?error=state|refused&cloud=<key>`; the page shows the outcome once and
 * takes the query off the address.
 */
@Component({
  selector: 'app-account-nextcloud',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonComponent,
    ButtonGroupComponent,
    FieldGroupComponent,
    IconComponent,
    ListItemComponent,
    ScreenGroupDirective,
    SettingsScreenComponent,
    StatusTextComponent,
    TranslatePipe,
  ],
  templateUrl: './nextcloud.component.html',
})
export class AccountNextcloudComponent {
  private readonly api = inject(NextcloudService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(LOCATION);

  readonly accounts = signal<readonly NextcloudAccount[]>([]);
  readonly loading = signal(true);
  readonly loadError = signal(false);
  /** The text of a failed callback, connect or disconnect. */
  readonly actionError = signal<string | null>(null);
  /** The key of the cloud whose button runs. */
  readonly busy = signal<string | null>(null);

  /** One group without a head; no group while no cloud is allowed, so the screen shows its empty state. */
  readonly groups = computed<SettingsGroup[]>(() =>
    this.accounts().length ? [{ key: 'clouds', rows: [] }] : [],
  );

  readonly screenState = computed<SettingsState>(() =>
    this.loadError()
      ? { state: 'error', message: this.i18n.translate('account.nextcloud.error.load'), retry: () => this.reload() }
      : this.loading()
        ? { state: 'loading', skeleton: { variant: 'rows', count: 2 } }
        : { state: 'ready' },
  );

  readonly notice = computed<SettingsNotice | null>(() => {
    const text = this.actionError();
    return text ? { kind: 'error', text } : null;
  });

  constructor() {
    this.reload(() => this.readCallback());
  }

  /** Load the clouds; `then` runs after the load, so a callback names the cloud. */
  reload(then: () => void = () => undefined): void {
    this.loading.set(true);
    this.api.load().subscribe({
      next: (rows) => {
        this.accounts.set(rows);
        this.loadError.set(false);
        this.loading.set(false);
        then();
      },
      error: () => {
        this.loadError.set(true);
        this.loading.set(false);
        then();
      },
    });
  }

  /** The line under the name of a cloud. */
  state(account: NextcloudAccount): string {
    if (account.reconnect) return this.i18n.translate('account.nextcloud.expired');
    return account.linked
      ? this.i18n.translate('account.nextcloud.linkedAs', { name: account.displayName ?? account.userId ?? '' })
      : this.i18n.translate('account.nextcloud.notLinked');
  }

  /** The button of a cloud without a usable account. */
  connectLabel(account: NextcloudAccount): TranslationKey {
    return account.reconnect ? 'account.nextcloud.reconnect' : 'account.nextcloud.connect';
  }

  connect(account: NextcloudAccount): void {
    if (this.busy()) return;
    this.busy.set(account.cloudKey);
    this.actionError.set(null);
    this.api.connect(account.cloudKey).subscribe({
      next: (url) => this.location.assign(url),
      error: () => {
        this.busy.set(null);
        this.actionError.set(this.i18n.translate('account.nextcloud.error.connect'));
      },
    });
  }

  disconnect(account: NextcloudAccount): void {
    if (this.busy()) return;
    this.busy.set(account.cloudKey);
    this.actionError.set(null);
    this.api.unlink(account.cloudKey).subscribe({
      next: () => {
        this.busy.set(null);
        this.reload();
      },
      error: () => {
        this.busy.set(null);
        this.actionError.set(this.i18n.translate('account.nextcloud.error.disconnect'));
      },
    });
  }

  /** The outcome of the consent page, shown once; the query leaves the address. */
  private readCallback(): void {
    const query = this.route.snapshot.queryParamMap;
    const linked = query.get('linked');
    const error = query.get('error');
    if (!linked && !error) return;
    const cloud = this.cloudName(linked ?? query.get('cloud') ?? '');
    if (linked) this.toast.show(this.i18n.translate('account.nextcloud.linked', { cloud }), 'success');
    else if (error === 'refused') this.actionError.set(this.i18n.translate('account.nextcloud.error.refused', { cloud }));
    else this.actionError.set(this.i18n.translate('account.nextcloud.error.state'));
    void this.router.navigate([], { relativeTo: this.route, queryParams: {}, replaceUrl: true });
  }

  /** The name of a cloud by its key, else the key. */
  private cloudName(key: string): string {
    return this.accounts().find((a) => a.cloudKey === key)?.cloudName ?? key;
  }
}
