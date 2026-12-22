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
 * chooses the team, and without it the list shows the roles of the root team. The filter
 * lists each team that is not archived, for each person.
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
    this.api.listRoleTeams().subscribe({ next: (list) => this.teams.set(list), error: () => this.teams.set([]) });
  }
}
