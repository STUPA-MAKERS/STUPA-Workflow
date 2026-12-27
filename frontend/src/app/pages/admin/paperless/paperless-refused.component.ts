import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { FieldGroupComponent, ListItemComponent } from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsEmpty,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { PaperlessImportState } from '../admin.models';

/**
 * The page "Abgelehnte Scans" of the section "Paperless" (`/admin/paperless/refused`, right
 * `admin.paperless`, spec 003912): the last refused scans of the import, newest first, each
 * with its Paperless ID, a link to the document in Paperless, the code and the time
 * (spec 003473). Without a refused scan, the page shows the empty state.
 */
@Component({
  selector: 'app-paperless-refused',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    SettingsScreenComponent,
    ScreenGroupDirective,
    FieldGroupComponent,
    ListItemComponent,
  ],
  templateUrl: './paperless-refused.component.html',
})
export class PaperlessRefusedComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);

  private readonly importState = signal<PaperlessImportState | null>(null);
  private readonly failed = signal(false);

  protected readonly refusals = computed(() => this.importState()?.refusals ?? []);

  protected readonly state = computed<SettingsState>(() => {
    if (this.failed()) {
      return {
        state: 'error',
        message: this.i18n.translate('admin.paperless.refusalsLoadError'),
        retry: () => this.load(),
      };
    }
    return this.importState()
      ? { state: 'ready' }
      : { state: 'loading', skeleton: { variant: 'rows', count: 3 } };
  });

  protected readonly groups = computed<readonly SettingsGroup[]>(() =>
    this.refusals().length ? [{ key: 'refusals', rows: [] }] : [],
  );

  protected readonly empty = computed<SettingsEmpty>(() => ({
    icon: 'scan',
    heading: this.i18n.translate('admin.paperless.noRefusals'),
  }));

  constructor() {
    this.load();
  }

  protected refusalSub(code: string | null, at: string): string {
    return [code, formatMoment(at, this.i18n.formatLocale())].filter(Boolean).join(' · ');
  }

  protected load(): void {
    this.failed.set(false);
    this.api.getPaperlessImport().subscribe({
      next: (state) => this.importState.set(state),
      error: () => this.failed.set(true),
    });
  }
}
