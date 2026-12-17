import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiClient } from '@core/api/api-client.service';
import type { ConsentRequest } from '@core/api/models';
import { LOCATION } from '@core/browser/location.token';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ButtonGroupComponent,
  CheckboxComponent,
  ChipGroupComponent,
  IconComponent,
  NoteComponent,
  SkeletonComponent,
} from '@stupa-makers/ui-kit';
import { scopeDesc, scopeLabel } from './scope-labels';

/**
 * OAuth consent page, step two of the MCP login.
 *
 * The page names the client (`clientId`) and lists EVERY scope that the client asks for, with its
 * label and description. A scope the person holds starts ticked. A scope the person does not hold
 * starts unticked and says so: the agent does not get it. An opt-in scope (`optIn`, the scope
 * `paperless:use` of spec 002920) starts unticked even when held, so the person gives it on purpose. A ticked box thus never promises a right
 * the agent does not get. The lifetimes come from the server, "never" included (a token that only a
 * revoke ends), the default one starts chosen.
 *
 * Without `org.integration.mcp.use` (`canUseMcp` false) the page shows the error line instead of the
 * choices, and "Erlauben" stays disabled; "Ablehnen" still reports the denial to the
 * client.
 *
 * The form post is the same as before: `POST /oauth/consent` with `approve`, the chosen
 * `scopes` and the `lifetime`. The answer is a loopback redirect URL to follow.
 */
@Component({
  selector: 'app-oauth-consent',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ChipGroupComponent,
    ButtonComponent,
    ButtonGroupComponent,
    CheckboxComponent,
    FormsModule,
    IconComponent,
    NoteComponent,
    SkeletonComponent,
    TranslatePipe,
  ],
  templateUrl: './consent.component.html',
  styleUrl: './consent.component.scss',
})
export class OAuthConsentComponent {
  private readonly api = inject(ApiClient);
  private readonly i18n = inject(I18nService);
  private readonly location = inject(LOCATION);

  readonly req = signal<ConsentRequest | null>(null);
  readonly loading = signal(true);
  readonly error = signal<string | null>(null);
  readonly submitting = signal(false);

  /** Selected scopes, keyed by scope key. A held scope starts on, an unheld or opt-in one off. */
  readonly selected = signal<Record<string, boolean>>({});
  readonly lifetime = signal<string>('30d');

  readonly anySelected = computed(() => Object.values(this.selected()).some(Boolean));

  protected readonly pageState = computed<'loading' | 'error' | 'ready' | null>(() =>
    this.loading()
      ? 'loading'
      : this.error() && !this.req()
      ? 'error'
      : this.req()
      ? 'ready'
      : null,
  );

  constructor() {
    this.api.consentRequest().subscribe({
      next: (r) => {
        this.req.set(r);
        this.selected.set(
          Object.fromEntries(r.requestedScopes.map((s) => [s.key, s.held && !s.optIn])),
        );
        this.lifetime.set(r.defaultLifetime);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('account.consent.error');
        this.loading.set(false);
      },
    });
  }

  /** The label of a scope; an unknown scope shows its key. */
  scopeLabel(key: string): string {
    return scopeLabel(this.i18n, key);
  }

  /** The description of a scope, or '' for an unknown scope. */
  scopeDesc(key: string): string {
    return scopeDesc(this.i18n, key);
  }

  /** The lifetimes of the request as chips. */
  readonly lifetimeOptions = computed(() =>
    (this.req()?.lifetimes ?? []).map((value) => ({ value, label: this.lifetimeLabel(value) })),
  );

  /** The label of a lifetime key; an unknown key shows itself. */
  lifetimeLabel(value: string): string {
    const key = `account.lifetime.${value}`;
    const text = this.i18n.translate(key as TranslationKey);
    return text === key ? value : text;
  }

  setScope(key: string, on: boolean): void {
    this.selected.update((s) => ({ ...s, [key]: on }));
  }

  setLifetime(value: string): void {
    this.lifetime.set(value);
  }

  approve(): void {
    const scopes = Object.entries(this.selected())
      .filter(([, on]) => on)
      .map(([k]) => k);
    this.submit(true, scopes);
  }

  deny(): void {
    this.submit(false, []);
  }

  /** It goes back to the local loopback callback of the MCP client; the URL can carry error=…. */
  private submit(approve: boolean, scopes: string[]): void {
    this.submitting.set(true);
    this.error.set(null);
    this.api.submitConsent({ approve, scopes, lifetime: this.lifetime() }).subscribe({
      next: (r) => {
        this.location.assign(r.redirect);
      },
      error: () => {
        this.error.set('account.consent.error');
        this.submitting.set(false);
      },
    });
  }
}
