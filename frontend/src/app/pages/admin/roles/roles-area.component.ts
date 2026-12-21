import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { forkJoin, map, type Observable } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { RoleTeam } from '../admin.models';
import { GroupMappingsComponent } from '../group-mappings/group-mappings.component';
import { RolesListComponent } from './roles-list.component';

/**
 * The admin area "Rollen" (`/admin/roles`, spec 003528): the tabs "Rollen" and "Zuordnungen".
 *
 * The tab "Rollen" lists the roles of the team of the filter (spec 003902); `?team=<id>`
 * chooses the team, and without it the list shows the roles of the root team. With
 * `org.admin.role.manage` the filter lists each team that is not archived. A person who only
 * gives offices finds the teams that have a role with the source `manual` (spec 003549).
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

  protected readonly teams = signal<readonly RoleTeam[]>([]);
  /** The person gives offices and does not change roles. */
  protected readonly office = !this.auth.can('org.admin.role.manage');

  /** The tab "Zuordnungen" is open and the person may read the mappings. */
  protected readonly mappings = computed(() => this.query()?.get('tab') === 'mappings' && !this.office);

  /** The chosen team other than the root team; `null` for the roles of the root team. */
  protected readonly team = computed<RoleTeam | null>(() => {
    const id = (this.query()?.get('team') ?? '') as Uuid;
    return this.teams().find((t) => t.id === id && !t.isRoot) ?? null;
  });

  constructor() {
    const teams = this.office ? this.officeTeams() : this.api.listRoleTeams();
    teams.subscribe({ next: (list) => this.teams.set(list), error: () => this.teams.set([]) });
  }

  /** The teams of the roles with the source `manual` that the person reads. */
  private officeTeams(): Observable<RoleTeam[]> {
    return forkJoin({ roles: this.api.listAllRoles(), rootId: this.api.rootTeamId() }).pipe(
      map(({ roles, rootId }) => {
        const names = new Map(roles.filter((r) => r.source === 'manual').map((r) => [r.teamId, r.teamName]));
        return [...names].map(([id, name]) => ({ id, name, isRoot: id === rootId }));
      }),
    );
  }
}
