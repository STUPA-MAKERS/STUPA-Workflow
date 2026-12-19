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
import type { Team } from '../admin.models';
import { GroupMappingsComponent } from '../group-mappings/group-mappings.component';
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
 * with their permissions. `?tab=mappings` opens the OIDC mappings, only with
 * `org.admin.role.manage`. The platform has no other admin page for the roles of a team.
 */
@Component({
  selector: 'app-roles-area',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    AdminRolesComponent,
    GroupMappingsComponent,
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
  template: `
    @switch (view()) {
      @case ('mappings') {
        <app-group-mappings />
      }
      @case ('team') {
        @if (team(); as chosen) {
          <app-records-screen
            [head]="{ title: 'admin.roles.title' | t }"
            [rows]="noRows"
            [filtersLabel]="'admin.roles.filters' | t"
          >
            <ng-template screenIntro><app-roles-tabs place="line" /></ng-template>
            <ng-template screenHeadTools><app-roles-tabs /></ng-template>
            <ng-template screenFilters>
              <app-roles-team-filter [teams]="teams()" [teamId]="chosen.id" />
            </ng-template>
            <ng-template screenListFoot>
              <app-team-role-matrix [teamId]="chosen.id" [teamName]="chosen.name" [heading]="false" [fab]="true" />
            </ng-template>
          </app-records-screen>
        }
      }
      @default {
        <app-admin-roles [teams]="teams()" />
      }
    }
  `,
})
export class RolesAreaComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly query = toSignal(inject(ActivatedRoute).queryParamMap);

  protected readonly noRows = NO_ROWS;
  protected readonly teams = signal<readonly Team[]>([]);

  /** The tab "Zuordnungen" is open and the person may read the mappings. */
  protected readonly mappings = computed(
    () => this.query()?.get('tab') === 'mappings' && this.auth.can('org.admin.role.manage'),
  );

  /** The chosen team other than the root team; `null` for the roles of the root team. */
  protected readonly team = computed<Team | null>(() => {
    const id = (this.query()?.get('team') ?? '') as Uuid;
    return this.teams().find((t) => t.id === id && !t.isRoot) ?? null;
  });

  /** The one view of the area: the mappings, the roles of a chosen team, or the root roles. */
  protected readonly view = computed<'mappings' | 'team' | 'root'>(() =>
    this.mappings() ? 'mappings' : this.team() ? 'team' : 'root',
  );

  constructor() {
    this.api.listTeamsOptions().subscribe({
      next: (teams) => this.teams.set(teams),
      error: () => this.teams.set([]),
    });
  }
}
