import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { ApiClient } from '@core/api/api-client.service';
import type { ApplicationListItem, Transition } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import {
  applicationActions,
  applicationRowSections,
  mayFireTransitions,
  type ApplicationActionFacts,
} from '../application-actions.util';
import { RowMenuComponent, type RowMenuItem, type RowMenuSection, ButtonGroupComponent } from '@stupa-makers/ui-kit';

/** The facts of the actions of a list row (spec 003433). */
export function rowFacts(auth: AuthService, item: ApplicationListItem): ApplicationActionFacts {
  return {
    can: (permission) => auth.can(permission),
    observed: item.observed === true,
    state: item.state,
    archived: item.archivedAt !== null,
  };
}

/** What the reader chose in the row menu. The list page carries it out. */
export type RowAction =
  | { readonly kind: 'newVersion' }
  | { readonly kind: 'outside' }
  | { readonly kind: 'force' }
  | { readonly kind: 'archive' }
  | { readonly kind: 'pdf' }
  | { readonly kind: 'delete' }
  | { readonly kind: 'transition'; readonly transition: Transition };

/**
 * The "more" menu of one row of the applications list.
 *
 * "Übergänge" load only when the menu opens (`GET /applications/{id}/transitions`), so a
 * list of fifty rows makes no fifty requests. Then: Archivieren or Aus Archiv holen, Status
 * setzen, and Löschen in red. Each item shows only with its permission; the server checks
 * again. The menu has no "Öffnen", because a press on the row opens it (spec github.com/STUPA-MAKERS/ui-kit:001981).
 */
@Component({
  selector: 'app-row-transitions-menu',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ButtonGroupComponent, RowMenuComponent],
  templateUrl: './row-transitions-menu.component.html',
  styleUrl: './row-transitions-menu.component.scss',
})
export class RowTransitionsMenuComponent {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);

  readonly item = input.required<ApplicationListItem>();
  /** The title of the row, for the name of the button. */
  readonly title = input.required<string>();

  readonly action = output<RowAction>();

  /** The transitions are on their way; the menu draws its placeholder. */
  protected readonly pending = signal(false);
  private readonly transitions = signal<Transition[]>([]);
  private seq = 0;

  private readonly facts = computed(() => rowFacts(this.auth, this.item()));

  protected readonly label = computed(() =>
    this.i18n.translate('applications.row.menu', { title: this.title() }),
  );

  protected readonly sections = computed<readonly RowMenuSection[]>(() => {
    const t = (key: Parameters<I18nService['translate']>[0]): string => this.i18n.translate(key);
    return applicationRowSections(applicationActions(this.facts(), this.transitions(), t), t);
  });

  /** The menu opened: load the transitions of this row afresh. */
  protected onOpened(): void {
    this.transitions.set([]);
    if (!mayFireTransitions(this.facts())) return;
    this.seq = this.seq + 1;
    const seq = this.seq;
    this.pending.set(true);
    this.api.transitions(this.item().id).subscribe({
      next: (list) => {
        if (seq !== this.seq) return;
        this.transitions.set(list);
        this.pending.set(false);
      },
      error: () => {
        if (seq !== this.seq) return;
        this.transitions.set([]);
        this.pending.set(false);
      },
    });
  }

  protected onSelected(item: RowMenuItem): void {
    if (item.id.startsWith('t:')) {
      const transition = this.transitions().find((tr) => `t:${tr.id}` === item.id);
      if (transition) this.action.emit({ kind: 'transition', transition });
      return;
    }
    this.action.emit({ kind: item.id as Exclude<RowAction['kind'], 'transition'> } as RowAction);
  }
}
