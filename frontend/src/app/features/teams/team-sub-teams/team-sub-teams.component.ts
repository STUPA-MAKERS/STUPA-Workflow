import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import type { Uuid } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import type { ListRow, LoadState } from '@stupa-makers/ui-kit';
import { RecordSectionComponent } from '@stupa-makers/ui-kit/screens';
import { TeamsStore } from '../teams.store';

/**
 * The tab "Sub-Teams" of a team (spec 003530): its sub-teams by name, each a link to its
 * page. The list comes from the store of the tab, so it needs no request of its own. A
 * sub-team is created only in the administration (spec 003527). The kit record section
 * draws the heading, the rows and the empty face.
 */
@Component({
  selector: 'app-team-sub-teams',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RecordSectionComponent],
  template: `
    <app-record-section [level]="3" [heading]="i18n.translate('teams.tab.subTeams')" [rows]="rows()" />
  `,
})
export class TeamSubTeamsComponent {
  private readonly store = inject(TeamsStore);
  protected readonly i18n = inject(I18nService);

  readonly teamId = input.required<Uuid>();

  readonly subTeams = computed(() => this.store.subTeams(this.teamId()));

  readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const subs = this.subTeams();
    if (!subs.length) return { state: 'empty', icon: 'users', heading: this.i18n.translate('teams.subTeams.empty') };
    return {
      state: 'ready',
      data: subs.map((sub) => ({
        id: sub.id,
        title: sub.name,
        link: { commands: ['/teams', sub.id] },
      })),
    };
  });
}
