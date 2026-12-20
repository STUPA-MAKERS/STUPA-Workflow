import { ChangeDetectionStrategy, Component, computed, inject, input, linkedSignal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { FilterSelectComponent, type FilterSelectOption, UnsavedChanges } from '@stupa-makers/ui-kit';
import type { RoleTeam } from '../admin.models';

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
      [value]="picked()"
      (valueChange)="open($event)"
    />
  `,
})
export class RolesTeamFilterComponent {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly i18n = inject(I18nService);
  private readonly unsaved = inject(UnsavedChanges);

  /** Each team that is not archived. */
  readonly teams = input.required<readonly RoleTeam[]>();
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

  /** The team that the control marks: the chosen one, or the picked one while the page asks. */
  protected readonly picked = linkedSignal(() => this.chosen()?.value ?? '');

  /** Open the roles of a team; with changes that are not saved the page asks first. */
  protected async open(id: string): Promise<void> {
    this.picked.set(id);
    if (!(await this.unsaved.confirmLeave())) return this.picked.set(this.chosen()?.value ?? '');
    void this.router.navigate([], { relativeTo: this.route, queryParams: id ? { team: id } : {} });
  }
}
