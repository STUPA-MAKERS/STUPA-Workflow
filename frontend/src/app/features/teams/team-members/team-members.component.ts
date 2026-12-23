import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import type { Subscription } from 'rxjs';
import { TeamTabsApiService, type TeamMember } from '@core/api/team-tabs.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  AvatarComponent,
  ButtonComponent,
  ButtonGroupComponent,
  downloadBlob,
  EmptyStateComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  IconComponent,
  MEDIA,
  mediaQuery,
  SearchPillComponent,
  SkeletonComponent,
  SectionComponent,
} from '@stupa-makers/ui-kit';
import { fileSlug, groupInOrder, localized, readsRoleHistory, roleRank, toCsv } from '../teams.util';
import { personLabel } from '@shared/person-label.util';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';

export interface MemberGroup {
  readonly key: string;
  readonly label: string;
  readonly rows: readonly MemberRow[];
}

export interface MemberRow {
  readonly member: TeamMember;
  readonly name: string;
}

/**
 * The sub-tab "Mitglieder" of a team: the members grouped by role (Vorstand, Manager,
 * the own roles of the team, Mitglied), each with the term of the membership and the
 * e-mail address. The address is never cut: it wraps.
 *
 * The search and the chip "Rolle" filter in the browser. The chip "Ehemalige" reads the
 * memberships whose term has ended. "Als CSV exportieren" saves what the list shows.
 * The attendance is in the tab "Anwesenheit" only.
 */
@Component({
  selector: 'app-team-members',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SectionComponent,
    LoadErrorComponent,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    AvatarComponent,
    EmptyStateComponent,
    FilterSelectComponent,
    SearchPillComponent,
    SkeletonComponent,
  ],
  templateUrl: './team-members.component.html',
  styleUrl: './team-members.component.scss',
})
export class TeamMembersComponent {
  private readonly api = inject(TeamTabsApiService);
  private readonly i18n = inject(I18nService);
  private readonly auth = inject(AuthService);

  readonly teamId = input.required<string>();
  /** The name of the team, for the file name of the export. */
  readonly teamName = input('');

  readonly phone = mediaQuery(MEDIA.phone);

  readonly loading = signal(true);
  readonly error = signal(false);
  readonly members = signal<readonly TeamMember[]>([]);
  readonly former = signal(false);
  /** Only a person who manages the roles reads the former members (spec 003572). */
  readonly canReadFormer = computed(() => readsRoleHistory(this.auth, this.teamId()));
  readonly role = signal('');
  readonly query = signal('');
  private sub: Subscription | null = null;

  readonly formerOptions = computed<FilterSelectOption[]>(() => [
    { value: '', label: this.i18n.translate('teams.members.currentOption') },
    { value: 'former', label: this.i18n.translate('teams.members.formerOption') },
  ]);

  /** The roles of the loaded members, in role order. */
  readonly roleOptions = computed<FilterSelectOption[]>(() => {
    const locale = this.i18n.uiLocale();
    const roles = groupInOrder(this.sorted(), (m) => m.member.roleKey);
    return [
      { value: '', label: this.i18n.translate('teams.members.roleAll') },
      ...roles.map(({ key, first }) => ({
        value: key,
        label: localized(first.member.roleName, locale, key),
      })),
    ];
  });
  readonly roleText = computed(() => {
    const role = this.role();
    if (!role) return null;
    const label = this.roleOptions().find((o) => o.value === role)?.label ?? role;
    return `${this.i18n.translate('teams.members.role')}: ${label}`;
  });

  readonly searchPlaceholder = computed(() =>
    this.i18n.translate('teams.members.search', { n: this.members().length }),
  );

  /** Every member in role order, then by name. */
  private readonly sorted = computed<readonly MemberRow[]>(() => {
    const locale = this.i18n.locale();
    return this.members()
      .map((member) => ({ member, name: personLabel(member, this.i18n, { fallbackText: '—' }) }))
      .sort(
        (a, b) =>
          roleRank(a.member.roleKey) - roleRank(b.member.roleKey) ||
          a.member.roleKey.localeCompare(b.member.roleKey) ||
          a.name.localeCompare(b.name, locale),
      );
  });

  private readonly visible = computed<readonly MemberRow[]>(() => {
    const role = this.role();
    const q = this.query().trim().toLocaleLowerCase(this.i18n.locale());
    return this.sorted().filter(
      (r) =>
        (!role || r.member.roleKey === role) &&
        (!q ||
          r.name.toLocaleLowerCase(this.i18n.locale()).includes(q) ||
          (r.member.email ?? '').toLocaleLowerCase().includes(q)),
    );
  });

  readonly groups = computed<readonly MemberGroup[]>(() => {
    const locale = this.i18n.uiLocale();
    const byRole = groupInOrder(this.visible(), (row) => row.member.roleKey);
    return byRole.map(({ key, first, items }) => ({
      key,
      label: localized(first.member.roleName, locale, key),
      rows: items,
    }));
  });

  readonly filterActive = computed(() => !!this.role() || !!this.query().trim());

  constructor() {
    effect(() => {
      const id = this.teamId();
      const former = this.former();
      untracked(() => this.load(id, former));
    });
  }

  load(id = this.teamId(), former = this.former()): void {
    this.sub?.unsubscribe();
    this.loading.set(true);
    this.error.set(false);
    this.sub = this.api.members(id, former).subscribe({
      next: (rows) => {
        this.members.set(rows);
        this.loading.set(false);
      },
      error: () => {
        this.members.set([]);
        this.error.set(true);
        this.loading.set(false);
      },
    });
  }

  setFormer(value: string): void {
    this.role.set('');
    this.former.set(value === 'former');
  }

  /** "Als CSV exportieren": the rows that the list shows. */
  exportCsv(): void {
    const t = (k: Parameters<I18nService['translate']>[0]) => this.i18n.translate(k);
    const locale = this.i18n.uiLocale();
    const rows = this.visible().map((r) => [
      r.name,
      r.member.email ?? '',
      localized(r.member.roleName, locale, r.member.roleKey),
    ]);
    const csv = toCsv([
      [t('teams.members.colName'), t('teams.members.colEmail'), t('teams.members.colRole')],
      ...rows,
    ]);
    const suffix = this.former() ? '-ehemalige' : '';
    downloadBlob(new Blob([csv], { type: 'text/csv;charset=utf-8' }), `${fileSlug(this.teamName())}-mitglieder${suffix}.csv`);
  }
}
