import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { PageHeaderComponent } from '@stupa-makers/ui-kit';
import { BreadcrumbsComponent } from '../../../layout/breadcrumbs.component';
import { ActivatedRoute } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { AdminApiService } from '../admin-api.service';
import { TeamRoleMatrixComponent } from './team-role-matrix.component';

/**
 * The roles of one team on their own page (`/admin/teams/:id/roles`, permission
 * `teams.team_roles`).
 *
 * The teams page shows the same matrix inside the row of a team. This page serves a
 * principal with `teams.team_roles` but without `org.admin.team.manage`, and the "Rollen"
 * links of the admin home page. The team name comes from `GET /teams`, which every
 * signed-in principal may read.
 */
@Component({
  selector: 'app-team-roles',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, PageHeaderComponent, BreadcrumbsComponent, TeamRoleMatrixComponent],
  templateUrl: './team-roles.component.html',
  styleUrl: './team-roles.component.scss',
})
export class TeamRolesComponent {
  private readonly api = inject(AdminApiService);

  /** The team that owns these roles. Each role belongs to one team. */
  protected readonly teamId = (inject(ActivatedRoute).snapshot.paramMap.get('id') ?? '') as Uuid;
  protected readonly teamName = signal('');
  protected readonly titleSuffix = computed(() =>
    this.teamName() ? `: ${this.teamName()}` : '',
  );

  constructor() {
    this.api.listTeamsOptions().subscribe({
      next: (list) => this.teamName.set(list.find((g) => g.id === this.teamId)?.name ?? ''),
      error: () => this.teamName.set(''),
    });
  }
}
