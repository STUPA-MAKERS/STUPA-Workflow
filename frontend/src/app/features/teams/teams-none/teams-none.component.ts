import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { DetailNoneComponent, type DetailNoneState } from '@stupa-makers/ui-kit';
import { TeamsStore } from '../teams.store';

/**
 * The detail pane of `/teams` before a team is open. Only the side-by-side layout
 * shows it, and only for a moment: the page opens the first team by itself. Without
 * a team it shows the empty state; while the list loads or after an error the empty
 * sheet only, because the list pane says what happens.
 */
@Component({
  selector: 'app-teams-none',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, DetailNoneComponent],
  templateUrl: './teams-none.component.html',
  styles: `
    @use 'detail-none-host' as dnh;
    :host {
      @include dnh.host;
    }
  `,
})
export class TeamsNoneComponent {
  private readonly store = inject(TeamsStore, { optional: true });

  protected readonly state = computed<DetailNoneState>(() => {
    const store = this.store;
    if (!store || store.loading() || store.error()) return 'busy';
    return store.items().length ? 'pick' : 'empty';
  });
}
