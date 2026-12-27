import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { AdminApiService } from '../admin-api.service';
import type { RoleTeam } from '../admin.models';
import { GroupMappingsComponent } from '../group-mappings/group-mappings.component';
import { RolesListComponent } from './roles-list.component';

/**
 * The admin area "Rollen" (`/admin/roles`, spec 003528): the tabs "Rollen" and "Zuordnungen".
 *
 * The tab "Rollen" lists the roles of the team of the filter (spec 003902); `?team=<id>`
 * chooses the team, and without it the list shows the roles of the first team of the filter,
 * the root team for a person who changes the roles of the organisation or gives offices. A
 * person with only `team.role.manage` finds the teams whose roles the person can change.
 * `?tab=mappings` opens the OIDC mappings, only with `org.admin.role.manage`.
 */
@Component({
  selector: 'app-roles-area',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [GroupMappingsComponent, RolesListComponent],
  templateUrl: './roles-area.component.html',
})
export class RolesAreaComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly query = toSignal(inject(ActivatedRoute).queryParamMap);

  /** The teams of the filter, the root team first; `null` until they load. */
  protected readonly teams = signal<readonly RoleTeam[] | null>(null);
  private readonly admin = this.auth.can('org.admin.role.manage');

  /** The tab "Zuordnungen" is open and the person may read the mappings. */
  protected readonly mappings = computed(() => this.query()?.get('tab') === 'mappings' && this.admin);

  /** The chosen team; empty for the root team, `null` until the teams load. */
  protected readonly teamId = computed<Uuid | null>(() => {
    const teams = this.teams();
    if (!teams) return null;
    const team = teams.find((t) => t.id === this.query()?.get('team')) ?? teams[0];
    return !team || team.isRoot ? '' : team.id;
  });

  /** The person gives offices and does not change the roles of the chosen team. */
  protected readonly office = computed(() => {
    const id = this.teamId();
    return !this.admin && !(id && this.auth.canInTeam(id, 'team.role.manage'));
  });

  constructor() {
    this.api.listRoleTeams().subscribe({ next: (list) => this.teams.set(list), error: () => this.teams.set([]) });
  }
}
