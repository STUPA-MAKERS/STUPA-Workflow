import { ChangeDetectionStrategy, Component, computed, effect, inject, input, output, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { catchError, map, type Observable, of } from 'rxjs';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { dayMonthYear, localToday } from '@shared/date-format';
import { LoadStateComponent, loadStateOf } from '@shared/ui/load-state/load-state.component';
import {
  ButtonComponent,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  DatepickerComponent,
  DialogBodyDirective,
  DialogComponent,
  FieldGroupComponent,
  FieldRowComponent,
  IconComponent,
  type LookupOption,
  LookupComponent,
  type LookupSearch,
  NoteComponent,
  SectionComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { AdminApiService } from '../admin-api.service';
import { NO_ROLE_TERMS, type RoleMembership, type RoleTerms } from '../admin.models';
import { defaultTermEnd, holderLists, roleError, termKey } from './role-terms';

/** The form of a new membership (`id` null) or of the term of a membership. */
interface TermForm {
  readonly id: string | null;
  readonly name: string;
  readonly person: LookupOption | null;
  readonly from: string;
  readonly until: string;
}

const SEARCH_MIN = 2;

/**
 * The dialog "Inhaber" of a role (spec 003549): the memberships that are valid today or
 * start later, then the ended ones. A person who can assign the role adds a membership,
 * changes its term and removes it; a role with the source `oidc` is read-only.
 */
@Component({
  selector: 'app-role-holders',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    ConfirmDialogComponent,
    DatepickerComponent,
    DialogBodyDirective,
    DialogComponent,
    FieldGroupComponent,
    FieldRowComponent,
    IconComponent,
    LoadStateComponent,
    LookupComponent,
    NoteComponent,
    SectionComponent,
  ],
  templateUrl: './role-holders.component.html',
})
export class RoleHoldersComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  /** The role of the dialog; `null` closes it. */
  readonly roleId = input<string | null>(null);
  readonly roleName = input('');
  readonly terms = input<RoleTerms>(NO_ROLE_TERMS);
  /** The person can assign the role (spec 003506, 003547). */
  readonly canAssign = input(false);
  readonly closed = output<void>();

  private readonly memberships = signal<readonly RoleMembership[]>([]);
  private readonly loading = signal(false);
  private readonly failed = signal(false);
  protected readonly loadState = loadStateOf(this.loading, this.failed);
  private readonly today = localToday();
  protected readonly lists = computed(() => holderLists(this.memberships(), this.today));
  protected readonly manual = computed(() => this.terms().source === 'manual');
  protected readonly editable = computed(() => this.manual() && this.canAssign());

  protected readonly form = signal<TermForm | null>(null);
  protected readonly saving = signal(false);
  protected readonly removing = signal<RoleMembership | null>(null);
  protected readonly datesValid = computed(() => {
    const f = this.form();
    return !!f && !!f.from && (!f.until || f.until >= f.from);
  });
  protected readonly formValid = computed(
    () => this.datesValid() && (this.form()?.id !== null || !!this.form()?.person),
  );

  /** The active accounts by name or e-mail, from two characters on. */
  protected readonly persons: LookupSearch = (q) =>
    q.trim().length < SEARCH_MIN
      ? (of([]) as Observable<readonly LookupOption[]>)
      : this.api.listPrincipals(q).pipe(
          map((hits) =>
            hits
              .filter((p) => p.active !== false && !p.mergedIntoId)
              .map((p) => ({
                value: p.id,
                label: p.displayName || p.email || p.sub,
                detail: p.displayName ? (p.email ?? undefined) : undefined,
              })),
          ),
          catchError(() => of([] as readonly LookupOption[])),
        );

  constructor() {
    effect(() => {
      const id = this.roleId();
      untracked(() => {
        this.form.set(null);
        this.removing.set(null);
        this.memberships.set([]);
        if (id) this.load();
      });
    });
  }

  protected load(): void {
    const id = this.roleId();
    if (!id) return;
    this.loading.set(true);
    this.failed.set(false);
    this.api.listRoleMemberships(id).subscribe({
      next: (list) => {
        this.memberships.set(list);
        this.loading.set(false);
      },
      error: () => {
        this.failed.set(true);
        this.loading.set(false);
      },
    });
  }

  protected name(m: RoleMembership): string {
    return m.displayName || this.i18n.translate('admin.holders.noName');
  }

  protected term(m: RoleMembership): string {
    const day = (value: string | null): string => dayMonthYear(value, this.i18n.formatLocale());
    return this.i18n.translate(termKey(m, this.today), { from: day(m.validFrom), until: day(m.validUntil) });
  }

  /** A membership by hand that the person can change; an ended one stays as history. */
  protected changeable(m: RoleMembership): boolean {
    return this.editable() && m.source === 'manual';
  }

  /** A new membership starts today and ends on the default end of the role (spec 003512). */
  protected openAdd(): void {
    this.form.set({
      id: null,
      name: '',
      person: null,
      from: this.today,
      until: defaultTermEnd(this.today, this.terms()) ?? '',
    });
  }

  protected openEdit(m: RoleMembership): void {
    this.form.set({ id: m.id, name: this.name(m), person: null, from: m.validFrom, until: m.validUntil ?? '' });
  }

  protected patch(change: Partial<TermForm>): void {
    this.form.update((f) => (f ? { ...f, ...change } : f));
  }

  /** A new start date moves the end date that still is the default of the old start. */
  protected setFrom(from: string | null): void {
    const f = this.form();
    if (!f) return;
    const follows = f.id === null && f.until === (defaultTermEnd(f.from, this.terms()) ?? '');
    this.patch({
      from: from ?? '',
      ...(follows ? { until: defaultTermEnd(from ?? '', this.terms()) ?? '' } : {}),
    });
  }

  protected save(): void {
    const f = this.form();
    const roleId = this.roleId();
    if (!f || !roleId || !this.formValid() || this.saving()) return;
    const until = f.until || null;
    const request = f.id
      ? this.api.updateMembership(f.id, { validFrom: f.from, validUntil: until })
      : this.api.addMembership(roleId, f.person!.value, f.from, until);
    this.saving.set(true);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.form.set(null);
        this.toast.show(this.i18n.translate('admin.common.saved'), 'success');
        this.load();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate(roleError(err)), 'error');
      },
    });
  }

  protected remove(): void {
    const m = this.removing();
    if (!m || this.saving()) return;
    this.saving.set(true);
    this.api.removeMembership(m.id).subscribe({
      next: () => {
        this.saving.set(false);
        this.removing.set(null);
        this.toast.show(this.i18n.translate('admin.holders.removed'), 'success');
        this.load();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        this.removing.set(null);
        this.toast.show(this.i18n.translate(roleError(err)), 'error');
      },
    });
  }
}
