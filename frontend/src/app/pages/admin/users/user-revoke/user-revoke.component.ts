import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import type { Subscription } from 'rxjs';
import type { I18nMap } from '@core/api/models';
import { problemCode } from '@core/api/problem';
import { I18nService } from '@core/i18n/i18n.service';
import { i18nLabel } from '@shared/forms/i18n-text';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  AvatarComponent,
  DialogComponent,
  EmptyStateComponent,
  NoteComponent,
  SkeletonComponent,
  SwitchComponent,
  ToastService,
  SectionComponent,
  DialogBodyDirective,
} from '@stupa-makers/ui-kit';
import { AdminApiService } from '../../admin-api.service';
import type { AdminPrincipal, RevokePreview, RevokeResult } from '../../admin.models';
import { LoadStateComponent, loadStateOf } from '@shared/ui/load-state/load-state.component';
import { personLabel } from '@shared/person-label.util';

const DAY_MS = 24 * 60 * 60 * 1000;

const ERRORS: Readonly<Record<string, TranslationKey>> = {
  revoke_own_account: 'admin.users.revoke.error.revoke_own_account',
  principal_merged: 'admin.users.revoke.error.principal_merged',
  last_role_admin: 'admin.roles.lastAdmin',
};

/**
 * "Rechte entziehen" (Verwaltung → Benutzer): clear the OIDC groups of a person who no longer
 * logs in (spec 000158). The dialog lists the memberships that end with the groups; a
 * membership given by hand stays. The switch deactivates the account too.
 *
 * `revoked` fires after a successful revoke, `closed` when the dialog closes.
 */
@Component({
  selector: 'app-user-revoke',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DialogBodyDirective,
    LoadStateComponent,
    SectionComponent,
    EmptyStateComponent,
    TranslatePipe,
    LocalizedDatePipe,
    AvatarComponent,
    NoteComponent,
    SkeletonComponent,
    DialogComponent,
    SwitchComponent,
  ],
  templateUrl: './user-revoke.component.html',
  styleUrl: './user-revoke.component.scss',
})
export class UserRevokeComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  /** The person. The dialog is open while it is set. */
  readonly source = input<AdminPrincipal | null>(null);
  readonly closed = output<void>();
  readonly revoked = output<RevokeResult>();

  protected readonly preview = signal<RevokePreview | null>(null);
  protected readonly loading = signal(false);
  protected readonly failed = signal(false);
  protected readonly loadState = loadStateOf(this.loading, this.failed);
  protected readonly deactivate = signal(false);
  protected readonly submitting = signal(false);

  /** The person has something to take away. */
  protected readonly hasRights = computed(() => {
    const p = this.preview();
    return !!p && (p.groups.length > 0 || p.memberships.length > 0);
  });
  protected readonly canSubmit = computed(() => {
    const p = this.preview();
    if (!p || p.isSelf || this.submitting()) return false;
    return this.hasRights() || this.deactivate();
  });

  private sub?: Subscription;

  constructor() {
    effect(() => {
      const src = this.source();
      untracked(() => this.reset(src));
    });
  }

  private reset(src: AdminPrincipal | null): void {
    this.sub?.unsubscribe();
    this.preview.set(null);
    this.deactivate.set(false);
    this.submitting.set(false);
    this.failed.set(false);
    if (src) this.load(src.id);
  }

  private load(id: string): void {
    this.sub?.unsubscribe();
    this.loading.set(true);
    this.failed.set(false);
    this.sub = this.api.previewPrincipalRevoke(id).subscribe({
      next: (p) => {
        this.preview.set(p);
        this.loading.set(false);
      },
      error: () => {
        this.failed.set(true);
        this.loading.set(false);
      },
    });
  }

  protected retry(): void {
    const src = this.source();
    if (src) this.load(src.id);
  }

  protected name(p: { displayName?: string | null; email?: string | null } | null): string {
    return personLabel(p, this.i18n, { fallback: 'admin.users.merge.unnamed' });
  }

  /** "vor 8 Monaten", "vor 12 Tagen", "heute". */
  protected age(iso: string, now = Date.now()): string {
    const days = Math.max(0, Math.floor((now - new Date(iso).getTime()) / DAY_MS));
    if (days === 0) return this.i18n.translate('admin.users.revoke.age.today');
    if (days < 60) {
      return days === 1
        ? this.i18n.translate('admin.users.revoke.age.day')
        : this.i18n.translate('admin.users.revoke.age.days', { n: days });
    }
    return this.i18n.translate('admin.users.revoke.age.months', { n: Math.floor(days / 30.44) });
  }

  protected label(map: I18nMap): string {
    return i18nLabel(map, this.i18n.uiLocale(), '');
  }

  protected submit(): void {
    const p = this.preview();
    if (!p || !this.canSubmit()) return;
    this.submitting.set(true);
    this.api.revokePrincipal(p.principal.id, { deactivate: this.deactivate() }).subscribe({
      next: (res) => {
        this.submitting.set(false);
        this.toast.show(this.i18n.translate('admin.users.revoke.done'), 'success');
        this.revoked.emit(res);
        this.close();
      },
      error: (err: unknown) => {
        this.submitting.set(false);
        const text = this.i18n.translate(ERRORS[problemCode(err)] ?? 'admin.users.revoke.failed');
        this.toast.show(text, 'error');
      },
    });
  }

  protected close(): void {
    this.sub?.unsubscribe();
    this.closed.emit();
  }
}
