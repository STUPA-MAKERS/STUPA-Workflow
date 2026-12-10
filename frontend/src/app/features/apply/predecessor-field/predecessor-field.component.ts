import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { type Observable, map, of, tap } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import type { ApplicationListItem, Uuid } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { LookupComponent, type LookupOption, type LookupSearch } from '@stupa-makers/ui-kit';

/** The hits of one search: the newest matches of the type, archived ones included. */
export const PREDECESSOR_HITS = 20;

/**
 * "Vorgänger": search an earlier Antrag of the same type to link as the Vorgänger of a
 * Folgeantrag, with the lookup field of the kit (spec 003429). The server lists only what
 * the person may open (the Anträge list with its read scope); archived Anträge count too,
 * because last year's Antrag is often archived. `excludeId` keeps the Antrag itself out
 * of the hits.
 *
 * `picked` is the title of the chosen Vorgänger, or null; the field then shows it with
 * an × that emits `cleared`. A new type makes a new field, so the hits of the old type go.
 */
@Component({
  selector: 'app-predecessor-field',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [LookupComponent, TranslatePipe],
  templateUrl: './predecessor-field.component.html',
})
export class PredecessorFieldComponent {
  private readonly api = inject(ApiClient);
  private readonly i18n = inject(I18nService);

  readonly typeId = input.required<Uuid>();
  readonly excludeId = input<Uuid | null>(null);
  readonly picked = input<string | null>(null);
  readonly inputId = input('predecessor');

  readonly choose = output<ApplicationListItem>();
  readonly cleared = output<void>();

  /** The type as a list of one, so that a new type makes a new field. */
  protected readonly types = computed(() => [this.typeId()]);

  /** The Anträge of the last search, to emit the whole chosen one. */
  private readonly hits = signal<readonly ApplicationListItem[]>([]);

  protected readonly value = computed<LookupOption | null>(() => {
    const title = this.picked();
    return title === null ? null : { value: '', label: title };
  });

  readonly search: LookupSearch = (q) =>
    q.trim()
      ? this.api
          .listApplications({ type: this.typeId(), q, archived: 'all', limit: PREDECESSOR_HITS })
          .pipe(
            map((page) => page.items.filter((item) => item.id !== this.excludeId())),
            tap((items) => this.hits.set(items)),
            map((items) => items.map((item) => this.option(item))),
          )
      : (of([]) as Observable<readonly LookupOption[]>);

  private option(item: ApplicationListItem): LookupOption {
    return {
      value: item.id,
      label: item.title || this.i18n.translate('applications.predecessor.untitled'),
      detail: [formatMoment(item.createdAt, this.i18n.formatLocale(), 'mediumDate'), item.state?.label]
        .filter(Boolean)
        .join(' · '),
    };
  }

  protected onValue(option: LookupOption | null): void {
    const item = option ? this.hits().find((hit) => hit.id === option.value) : undefined;
    if (item) this.choose.emit(item);
    if (!option) this.cleared.emit();
  }
}
