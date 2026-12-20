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
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import type { I18nMap, Uuid } from '@core/api/models';
import { trimI18n } from '@shared/forms/i18n-text';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  CheckboxComponent,
  ContentLangState,
  ContentLangSwitchComponent,
  DialogBodyDirective,
  DialogComponent,
  I18nInputComponent,
  InputComponent,
  NoteComponent,
  SectionComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { AdminApiService } from '../admin-api.service';
import { NO_ROLE_TERMS, ROLE_KEY_PATTERN, type RoleTerms, type TeamRole } from '../admin.models';
import { RoleTermsComponent } from '../roles/role-terms.component';
import { roleError, sameTerms, termsComplete } from '../roles/role-terms';

/** The form state of the dialog. */
interface RoleDraft {
  readonly key: string;
  readonly label: I18nMap;
  readonly permissions: readonly string[];
  /** The source, the holder limit and the default end of the term (spec 003528). */
  readonly terms: RoleTerms;
}

/** The rights of a new role: a new role can vote. */
const NEW_ROLE_PERMISSIONS = ['team.vote.cast'];

/**
 * The dialog that creates or edits one team role.
 *
 * The fields are the key (a new role only; it must match `ROLE_KEY_PATTERN`), the
 * German and English name and the rights of the fixed team catalogue. The OIDC
 * groups of the role are read-only here; they come from the group mappings, and the link
 * opens that page. "Rolle löschen" shows for an own role only, never for a forced role.
 * The dialog saves the role itself, so a 409 or 422 of the server shows under the key.
 */
@Component({
  selector: 'app-team-role-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [ContentLangState],
  imports: [
    RoleTermsComponent,
    DialogBodyDirective,
    SectionComponent,
    ContentLangSwitchComponent,
    I18nInputComponent,
    FormsModule,
    RouterLink,
    TranslatePipe,
    ButtonComponent,
    CheckboxComponent,
    DialogComponent,
    InputComponent,
    NoteComponent,
  ],
  templateUrl: './team-role-dialog.component.html',
  styleUrl: './team-role-dialog.component.scss',
})
export class TeamRoleDialogComponent {
  protected readonly contentLang = inject(ContentLangState);
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  readonly open = input(false);
  /** The role to edit. `null` creates a new role. */
  readonly role = input<TeamRole | null>(null);
  readonly teamId = input.required<Uuid>();
  readonly teamName = input('');
  /** The OIDC groups that give the role (for `member`: the membership groups). */
  readonly groups = input<readonly string[]>([]);
  /** The principal may read the group mappings: the dialog shows the groups. */
  readonly showGroups = input(false);

  readonly closed = output<void>();
  readonly saved = output<TeamRole>();
  readonly deleteRequested = output<TeamRole>();

  /** The keys of the scope `team` of the permission catalogue (spec 003537). */
  readonly permissions = input<readonly string[]>([]);
  protected readonly draft = signal<RoleDraft>({
    key: '',
    label: {},
    permissions: [],
    terms: NO_ROLE_TERMS,
  });
  protected readonly saving = signal(false);
  /** The answer of the server to the last save, shown under the key (409, 422). */
  private readonly serverKeyError = signal('');
  /** The last save failed for another reason than the key. */

  protected readonly isNew = computed(() => this.role() === null);
  protected readonly isMemberRole = computed(() => this.role()?.key === 'member');

  /** A new key must match ROLE_KEY_PATTERN; the key of an existing role never changes. */
  protected readonly keyValid = computed(
    () => !this.isNew() || ROLE_KEY_PATTERN.test(this.draft().key.trim()),
  );
  protected readonly keyError = computed(() => {
    if (this.serverKeyError()) return this.serverKeyError();
    return this.isNew() && this.draft().key.trim() && !this.keyValid()
      ? this.i18n.translate('admin.common.roleKeyInvalid')
      : '';
  });

  /** The key is valid and a default end of the term has its day and its month. */
  protected readonly valid = computed(
    () =>
      this.keyValid() &&
      (!this.isNew() || !!this.draft().key.trim()) &&
      termsComplete(this.draft().terms),
  );

  protected readonly title = computed<TranslationKey>(() =>
    this.isNew() ? 'admin.teamRoles.create' : 'admin.teamRoles.edit',
  );

  constructor() {
    effect(() => {
      if (!this.open()) return;
      const role = this.role();
      untracked(() => {
        this.serverKeyError.set('');
        this.saving.set(false);
        this.draft.set(
          role
            ? {
                key: role.key,
                label: { ...role.name },
                permissions: [...(role.permissions ?? [])],
                terms: role.terms ?? NO_ROLE_TERMS,
              }
            : { key: '', label: {}, permissions: [...NEW_ROLE_PERMISSIONS], terms: NO_ROLE_TERMS },
        );
      });
    });
  }

  protected permLabel(p: string): TranslationKey {
    return `admin.perm.${p}` as TranslationKey;
  }

  protected has(p: string): boolean {
    return this.draft().permissions.includes(p);
  }

  protected patch<K extends 'key' | 'label'>(key: K, value: RoleDraft[K]): void {
    if (key === 'key') this.serverKeyError.set('');
    this.draft.update((d) => ({ ...d, [key]: value }));
  }

  protected patchTerms(terms: RoleTerms): void {
    this.draft.update((d) => ({ ...d, terms }));
  }

  protected togglePerm(p: string, on: boolean): void {
    this.draft.update((d) => ({
      ...d,
      permissions: on ? [...d.permissions.filter((x) => x !== p), p] : d.permissions.filter((x) => x !== p),
    }));
  }

  protected close(): void {
    this.closed.emit();
  }

  protected askDelete(): void {
    const role = this.role();
    if (role && !role.forced) this.deleteRequested.emit(role);
  }

  protected save(): void {
    const d = this.draft();
    if (!this.valid() || this.saving()) return;
    const key = d.key.trim();
    const label = trimI18n(d.label);
    const de = label['de'] || key;
    const name = { ...label, de, en: label['en'] || de };
    const permissions = [...d.permissions];
    const role = this.role();
    const terms = role && !sameTerms(d.terms, role.terms ?? NO_ROLE_TERMS) ? { terms: d.terms } : {};
    const req = role
      ? this.api.updateTeamRole(role.id, { name, permissions, ...terms })
      : this.api.createTeamRole(this.teamId(), { key, name, permissions });
    this.saving.set(true);
    req.subscribe({
      next: (saved) => {
        this.saving.set(false);
        this.saved.emit(saved);
      },
      error: (err: { status?: number }) => {
        this.saving.set(false);
        if (!this.isNew()) {
          this.toast.show(this.i18n.translate(roleError(err)), 'error');
        } else if (err.status === 409 || err.status === 422) {
          this.serverKeyError.set(
            this.i18n.translate(
              err.status === 409 ? 'admin.teamRoles.keyTaken' : 'admin.common.roleKeyInvalid',
            ),
          );
        } else {
          this.serverKeyError.set('');
          this.toast.show(this.i18n.translate('admin.common.saveFailed'), 'error');
        }
      },
    });
  }
}
