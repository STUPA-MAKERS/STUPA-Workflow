import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import type { TeamInfo } from '@core/api/team-tabs.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { dayMonthYear } from '@shared/date-format';
import { MarkdownViewComponent } from '@shared/markdown/markdown-view.component';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';
import {
  ButtonComponent,
  ButtonGroupComponent,
  EmptyStateComponent,
  IconComponent,
  SectionComponent,
  SkeletonComponent,
} from '@stupa-makers/ui-kit';
import { TeamInfoDialogComponent } from '../team-info-dialog/team-info-dialog.component';
import { infoEmpty, infoUrlShown } from '../teams.util';

/**
 * The sub-tab "Info" of a team (spec 001010, 001011, 001012, 001013, 001014, 001015): the Markdown text and the
 * labelled links (wikis, chat groups), for everyone who sees the team.
 *
 * A holder of `team.info.edit` gets "Info bearbeiten", which opens the editor. An empty Info
 * shows the empty state with that action; a reader never reaches an empty tab, because
 * the detail hides it (`infoTabShown`). The detail loads the Info, because the tab list
 * depends on it, and gets each saved Info back through `changed`.
 */
@Component({
  selector: 'app-team-info',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    EmptyStateComponent,
    IconComponent,
    SectionComponent,
    SkeletonComponent,
    LoadErrorComponent,
    MarkdownViewComponent,
    TeamInfoDialogComponent,
  ],
  templateUrl: './team-info.component.html',
  styleUrl: './team-info.component.scss',
})
export class TeamInfoComponent {
  private readonly i18n = inject(I18nService);

  readonly teamId = input.required<string>();
  readonly teamName = input('');
  /** `undefined` while it loads, `null` after a load error. */
  readonly info = input<TeamInfo | null | undefined>(undefined);
  readonly changed = output<TeamInfo>();
  /** Load the Info again: after a load error or a 409 of the editor. */
  readonly reload = output<void>();

  readonly editOpen = signal(false);

  readonly empty = computed(() => {
    const info = this.info();
    return !!info && infoEmpty(info);
  });
  /** "Zuletzt geändert von Mara Keller am 15.11.2026", without a name after an erasure. */
  readonly changedLine = computed(() => {
    const info = this.info();
    if (!info?.updatedAt) return '';
    const date = dayMonthYear(info.updatedAt, this.i18n.formatLocale());
    return info.updatedByName
      ? this.i18n.translate('teams.info.changedBy', { name: info.updatedByName, date })
      : this.i18n.translate('teams.info.changedAt', { date });
  });

  shownUrl(url: string): string {
    return infoUrlShown(url);
  }

  mail(url: string): boolean {
    return url.toLowerCase().startsWith('mailto:');
  }
}
