import { ChangeDetectionStrategy, Component, computed, effect, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { errorStatus, problemCode } from '@core/api/problem';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { i18nLabel, sameI18n } from '@shared/forms/i18n-text';
import { monthOptions } from '@shared/month-options';
import { ConfirmDialogComponent, ToastService, UnsavedChanges } from '@stupa-makers/ui-kit';
import {
  FormComponent,
  type FormValue,
  ScreenGroupDirective,
  type SettingsGroup,
  type SettingsNotice,
  SettingsScreenComponent,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { forkJoin, map, of, switchMap } from 'rxjs';
import { BreadcrumbsComponent } from '../../../layout/breadcrumbs.component';
import { AdminApiService } from '../admin-api.service';
import type { TeamRole } from '../admin.models';
import {
  keyOfValue,
  keyValid,
  nameOfValue,
  permissionGroups,
  roleForm,
  roleValue,
  termsOfValue,
} from './role-page.form';
import { roleError, sameTerms, termsComplete } from './role-terms';

/** What the page read from the API. */
interface Loaded {
  /** `null` for a new role. */
  readonly role: TeamRole | null;
  readonly teamId: Uuid;
  readonly root: boolean;
  readonly catalogue: readonly string[];
}

const FORM: SettingsGroup = { key: 'form', rows: [] };

/**
 * The page of a role in the Verwaltung (`/admin/roles/<id>`) and the page of a new role
 * (`/admin/roles/new?team=<id>`, spec 003903). It is the same page for a role of the root
 * team and for a role of a different team: the fields of the role, then its permissions as
 * switches. A refused save names its cause and keeps the typed values. While the page holds
 * changes that are not saved, it asks before the person leaves it.
 */
@Component({
  selector: 'app-role-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    BreadcrumbsComponent,
    ConfirmDialogComponent,
    FormComponent,
    ScreenGroupDirective,
    SettingsScreenComponent,
    TranslatePipe,
  ],
  templateUrl: './role-page.component.html',
})
export class RolePageComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly unsaved = inject(UnsavedChanges);
  private readonly route = inject(ActivatedRoute).snapshot;
  /** `null` on `/admin/roles/new`. */
  private readonly id: Uuid | null = this.route.paramMap.get('id');

  private readonly loaded = signal<Loaded | null>(null);
  private readonly failure = signal<'notFound' | 'failed' | null>(null);
  private readonly start = signal<FormValue>({});
  protected readonly value = signal<FormValue>({});
  private readonly held = signal<ReadonlySet<string>>(new Set());
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);
  private readonly cause = signal<string | null>(null);
  /** The answer of the open question "Änderungen verwerfen?"; `null` while nobody asks. */
  protected readonly leaveAnswer = signal<((leave: boolean) => void) | null>(null);

  private readonly translate = (key: TranslationKey, params?: Record<string, string | number>): string =>
    this.i18n.translate(key, params);

  private readonly langs = computed(() => this.i18n.locales());

  /** The role `admin` of the root team holds each permission and does not change them. */
  private readonly all = computed(() => {
    const l = this.loaded();
    return !!l?.root && l.role?.key === 'admin';
  });

  protected readonly heading = computed(() => {
    const role = this.loaded()?.role;
    if (role) return i18nLabel(role.name, this.i18n.uiLocale(), role.key);
    return this.translate(this.id ? 'admin.roles.edit' : 'admin.roles.new');
  });

  protected readonly state = computed<SettingsState>(() => {
    switch (this.failure()) {
      case 'notFound':
        return { state: 'error', message: this.translate('admin.roles.notFound'), retry: () => this.load() };
      case 'failed':
        return { state: 'error', message: this.translate('admin.roles.error'), retry: () => this.load() };
      default:
        return this.loaded() ? { state: 'ready' } : { state: 'loading', skeleton: { variant: 'rows', count: 6 } };
    }
  });

  protected readonly notice = computed<SettingsNotice | null>(() => {
    const cause = this.cause();
    if (cause) return { kind: 'error', text: cause };
    return this.all() ? { kind: 'neutral', text: this.translate('admin.roles.adminLocked') } : null;
  });

  protected readonly form = computed(() =>
    roleForm(
      this.value(),
      {
        isNew: this.id === null,
        sourceFixed: !!this.loaded()?.role?.forced,
        langs: this.langs(),
        months: monthOptions(this.i18n.formatLocale()),
      },
      false,
      this.translate,
    ),
  );

  protected readonly groups = computed<readonly SettingsGroup[]>(() => [
    FORM,
    ...permissionGroups(this.loaded()?.catalogue ?? [], this.held(), false, this.all(), this.translate),
  ]);

  private readonly permsChanged = computed(() => {
    const before = new Set(this.loaded()?.role?.permissions ?? []);
    const now = this.held();
    return !this.all() && (now.size !== before.size || [...now].some((p) => !before.has(p)));
  });

  private readonly nameChanged = computed(
    () => !sameI18n(nameOfValue(this.value(), this.langs()), nameOfValue(this.start(), this.langs())),
  );

  private readonly termsChanged = computed(
    () => !sameTerms(termsOfValue(this.value()), termsOfValue(this.start())),
  );

  private readonly changed = computed(
    () =>
      this.permsChanged() ||
      this.nameChanged() ||
      this.termsChanged() ||
      keyOfValue(this.value()) !== keyOfValue(this.start()),
  );

  protected readonly dirty = computed(() => this.id === null || this.changed());

  protected readonly valid = computed(
    () => (this.id !== null || keyValid(this.value())) && termsComplete(termsOfValue(this.value())),
  );

  constructor() {
    effect((onCleanup) => {
      if (!this.changed()) return;
      onCleanup(this.unsaved.hold(() => new Promise<boolean>((resolve) => this.leaveAnswer.set(resolve))));
    });
    this.load();
  }

  protected answerLeave(leave: boolean): void {
    const answer = this.leaveAnswer();
    this.leaveAnswer.set(null);
    if (leave) this.discard();
    answer?.(leave);
  }

  protected load(): void {
    this.failure.set(null);
    this.loaded.set(null);
    forkJoin({ role: this.id ? this.api.getRole(this.id) : of(null), rootId: this.api.rootTeamId() })
      .pipe(
        switchMap(({ role, rootId }) => {
          const teamId = role?.teamId ?? this.route.queryParamMap.get('team') ?? rootId;
          const root = teamId === rootId;
          const catalogue = root ? this.api.listPermissions() : this.api.listTeamPermissions();
          return catalogue.pipe(map((keys) => ({ role, teamId, root, catalogue: keys })));
        }),
      )
      .subscribe({
        next: (loaded) => this.reset(loaded),
        error: (err: unknown) => this.failure.set(errorStatus(err) === 404 ? 'notFound' : 'failed'),
      });
  }

  private reset(loaded: Loaded): void {
    const value = roleValue(loaded.role, this.langs());
    this.loaded.set(loaded);
    this.start.set(value);
    this.value.set(value);
    this.held.set(new Set(loaded.role?.permissions ?? []));
    this.errors.set({});
    this.cause.set(null);
  }

  /** A change of the form; the values of hidden fields stay, so a switch back keeps them. */
  protected change(next: FormValue): void {
    this.value.update((prev) => ({ ...prev, ...next }));
    this.errors.set(
      keyOfValue(this.value()) && this.id === null && !keyValid(this.value())
        ? { key: this.translate('admin.common.roleKeyInvalid') }
        : {},
    );
  }

  protected toggle(perm: string, on: boolean): void {
    this.held.update((set) => new Set(on ? [...set, perm] : [...set].filter((p) => p !== perm)));
  }

  protected discard(): void {
    const loaded = this.loaded();
    if (loaded) this.reset(loaded);
  }

  /** Only keys of the catalogue go out: a key that the server removed would refuse the save. */
  private permissions(): string[] {
    return (this.loaded()?.catalogue ?? []).filter((p) => this.held().has(p));
  }

  protected save(): void {
    const loaded = this.loaded();
    if (!loaded || this.saving() || !this.valid()) return;
    this.saving.set(true);
    this.cause.set(null);
    const v = this.value();
    const name = nameOfValue(v, this.langs());
    const terms = termsOfValue(v);
    if (!loaded.role) {
      this.api
        .createTeamRole(loaded.teamId, { key: keyOfValue(v), name, permissions: this.permissions(), terms })
        .subscribe({
          next: () => {
            this.saving.set(false);
            this.start.set(v);
            this.held.set(new Set());
            this.toast.show(this.translate('admin.roles.created'), 'success');
            void this.router.navigate(['/admin/roles'], { queryParams: loaded.root ? {} : { team: loaded.teamId } });
          },
          error: (err: unknown) => this.refused(err),
        });
      return;
    }
    this.api
      .updateTeamRole(loaded.role.id, {
        ...(this.nameChanged() ? { name } : {}),
        ...(this.permsChanged() ? { permissions: this.permissions() } : {}),
        ...(this.termsChanged() ? { terms } : {}),
      })
      .subscribe({
        next: (role) => {
          this.saving.set(false);
          this.toast.show(this.translate('admin.common.saved'), 'success');
          this.reset({ ...loaded, role });
        },
        error: (err: unknown) => this.refused(err),
      });
  }

  /** A refused save: a refused key shows at its field, each other cause above the fields. */
  private refused(err: unknown): void {
    this.saving.set(false);
    const status = errorStatus(err);
    if (this.id === null && status === 409 && !problemCode(err).startsWith('role_source'))
      this.errors.set({ key: this.translate('admin.roles.keyTaken') });
    else if (this.id === null && status === 422)
      this.errors.set({ key: this.translate('admin.common.roleKeyInvalid') });
    else this.cause.set(this.translate(roleError(err)));
  }
}
