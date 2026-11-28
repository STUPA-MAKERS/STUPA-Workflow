import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { ButtonComponent, ButtonGroupComponent, FilterSelectComponent, ListToolbarComponent } from '@stupa-makers/ui-kit';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { PublicList } from './public-list';

/**
 * The toolbar of a public list ("Protokolle", "Beschlüsse", specs 002400, 002401): the search,
 * the Semester chip with "Alle zurücksetzen", and the count of the list once it is loaded.
 */
@Component({
  selector: 'app-public-list-toolbar',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ListToolbarComponent, FilterSelectComponent, ButtonGroupComponent, ButtonComponent, TranslatePipe],
  templateUrl: './public-list-toolbar.component.html',
})
export class PublicListToolbarComponent {
  readonly list = input.required<PublicList<unknown>>();
  readonly placeholder = input.required<string>();
  readonly count = input.required<string>();

  /** The hits that the field shows, once the list is loaded. */
  protected readonly results = computed(() => (this.list().loading() ? null : this.list().total()));
  /** The count at the end of the chips row, once the list is loaded. */
  protected readonly shownCount = computed(() => (this.list().loading() ? null : this.count()));
}
