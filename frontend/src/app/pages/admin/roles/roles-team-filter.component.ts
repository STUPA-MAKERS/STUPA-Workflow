import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { FilterSelectComponent, type FilterSelectOption } from '@stupa-makers/ui-kit';
import type { Team } from '../admin.models';

/**
 * The filter by team of the tab "Rollen" (spec 003528): a chip with each team, the root team
 * first. The choice is the query parameter `team`; the root team has no parameter.
 */
@Component({
  selector: 'app-roles-team-filter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FilterSelectComponent, TranslatePipe],
  template: `
    <app-filter-select
      icon="users"
      [label]="'admin.roles.filter.team' | t"
      [text]="chosen()?.label ?? null"
      [active]="!!teamId()"
      [options]="options()"
      [value]="chosen()?.value ?? ''"
      (valueChange)="open($event)"
    />
  `,
})
export class RolesTeamFilterComponent {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly i18n = inject(I18nService);

  /** Each team that is not archived. */
  readonly teams = input.required<readonly Team[]>();
  /** The id of the chosen team; empty for the root team. */
  readonly teamId = input('');

  /** The root team first, with the empty value, then each other team by its name. */
  protected readonly options = computed<readonly FilterSelectOption[]>(() => [
    {
      value: '',
      label: this.teams().find((t) => t.isRoot)?.name || this.i18n.translate('admin.roles.filter.root'),
    },
    ...this.teams()
      .filter((t) => !t.isRoot)
      .map((t) => ({ value: t.id, label: t.name }))
      .sort((a, b) => a.label.localeCompare(b.label)),
  ]);

  protected readonly chosen = computed(
    () => this.options().find((o) => o.value === this.teamId()) ?? this.options()[0],
  );

  protected open(id: string): void {
    void this.router.navigate([], { relativeTo: this.route, queryParams: id ? { team: id } : {} });
  }
}
