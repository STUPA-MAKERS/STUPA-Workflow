import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { ListRow, LoadState } from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenHeadToolsDirective,
  ScreenIntroDirective,
  ScreenListFootDirective,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { RoleTeam } from '../admin.models';
import { GroupMappingsComponent } from '../group-mappings/group-mappings.component';
import { OfficeRolesComponent } from './office-roles.component';
import { TeamRoleMatrixComponent } from '../team-roles/team-role-matrix.component';
import { RolesTabsComponent } from './roles-tabs.component';
import { RolesTeamFilterComponent } from './roles-team-filter.component';
import { AdminRolesComponent } from './roles.component';

/** The list of the team view has no rows of its own: the matrix stands below the filters. */
const NO_ROWS: LoadState<readonly ListRow[]> = { state: 'ready', data: [] };

/**
 * The admin area "Rollen" (`/admin/roles`, spec 003528): the tabs "Rollen" and "Zuordnungen".
 *
 * The tab "Rollen" has a filter by team. Without a choice it shows the roles of the root
 * team, which hold the organisation permissions; `?team=<id>` shows the roles of that team
 * with their permissions. With `org.admin.role.manage` the filter lists each team that is not
 * archived, else the teams that the person reads. `?tab=mappings` opens the OIDC mappings, only with
 * `org.admin.role.manage`. The platform has no other admin page for the roles of a team.
 */
@Component({
  selector: 'app-roles-area',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    AdminRolesComponent,
    GroupMappingsComponent,
    OfficeRolesComponent,
    RecordsScreenComponent,
    RolesTabsComponent,
    RolesTeamFilterComponent,
    ScreenFiltersDirective,
    ScreenHeadToolsDirective,
    ScreenIntroDirective,
    ScreenListFootDirective,
    TeamRoleMatrixComponent,
    TranslatePipe,
  ],
  templateUrl: './roles-area.component.html',
})
export class RolesAreaComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly query = toSignal(inject(ActivatedRoute).queryParamMap);

  protected readonly noRows = NO_ROWS;
  protected readonly teams = signal<readonly RoleTeam[]>([]);

  /** The tab "Zuordnungen" is open and the person may read the mappings. */
  protected readonly mappings = computed(
    () => this.query()?.get('tab') === 'mappings' && this.auth.can('org.admin.role.manage'),
  );

  /** The chosen team other than the root team; `null` for the roles of the root team. */
  protected readonly team = computed<RoleTeam | null>(() => {
    const id = (this.query()?.get('team') ?? '') as Uuid;
    return this.teams().find((t) => t.id === id && !t.isRoot) ?? null;
  });

  /**
   * The one view of the area: the mappings, the roles of a chosen team, or the root roles;
   * without `org.admin.role.manage` the list of the roles with the source `manual` (spec 003549).
   */
  protected readonly view = computed<'offices' | 'mappings' | 'team' | 'root'>(() => {
    if (!this.auth.can('org.admin.role.manage')) return 'offices';
    return this.mappings() ? 'mappings' : this.team() ? 'team' : 'root';
  });

  constructor() {
    if (!this.auth.can('org.admin.role.manage')) return;
    this.api.listRoleTeams().subscribe({
      next: (teams) => this.teams.set(teams),
      error: () => this.teams.set([]),
    });
  }
}
