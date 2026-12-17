import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { StaffApiService } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { toLoadState, type ListRow } from '@stupa-makers/ui-kit';
import { RecordSectionComponent } from '@stupa-makers/ui-kit/screens';
import { StaffMonthComponent } from './staff-month.component';
import { kept } from './staff-resource';
import { StaffUiService } from './staff-ui.service';
import { absenceRows, monthRows, parseMonthRowId, type YearMonth } from './staff.util';

/**
 * The view to approve (spec 003632): the open requests and the closed months of the other
 * persons. The server leaves out the own ones (spec 003603).
 */
@Component({
  selector: 'app-staff-approve',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, RecordSectionComponent, StaffMonthComponent],
  templateUrl: './staff-approve.component.html',
})
export class StaffApproveComponent {
  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  private readonly approvalsSource = rxResource({
    params: () => ({ version: this.ui.version() }),
    stream: () => this.api.approvals(),
  });
  private readonly approvals = kept(this.approvalsSource);

  /** The month that the approver looks at before the sign-off. */
  protected readonly shown = signal<(YearMonth & { employmentId: string; name: string }) | null>(null);

  private readonly source = {
    isLoading: this.approvalsSource.isLoading,
    error: this.approvalsSource.error,
    reload: () => this.approvalsSource.reload(),
  };

  protected readonly requests = toLoadState<readonly ListRow[]>(
    {
      ...this.source,
      value: computed(() => {
        const data = this.approvals();
        return data
          ? absenceRows(
              data.requests,
              { own: false, manages: false, approves: true, named: true },
              this.ui.hints(),
              this.i18n.formatLocale(),
              this.t,
            )
          : undefined;
      }),
    },
    {
      empty: { heading: this.t('staff.approve.noRequests'), icon: 'check' },
      error: this.t('staff.error.load'),
    },
  );

  protected readonly months = toLoadState<readonly ListRow[]>(
    {
      ...this.source,
      value: computed(() => {
        const data = this.approvals();
        return data
          ? monthRows(
              data.months,
              { own: false, approves: true, named: true },
              this.i18n.formatLocale(),
              this.t,
            )
          : undefined;
      }),
    },
    {
      empty: { heading: this.t('staff.approve.noMonths'), icon: 'check' },
      error: this.t('staff.error.load'),
    },
  );

  protected requestAct(id: string, key: string): void {
    const request = this.approvals()?.requests.find((r) => r.id === id);
    if (request) this.ui.absenceAction(key, request);
  }

  protected monthAct(id: string, key: string): void {
    const at = parseMonthRowId(id);
    const row = this.approvals()
      ?.months.find((m) => m.employmentId === at?.employmentId && m.year === at.year && m.month === at.month);
    if (!at || !row) return;
    if (key === 'open') this.shown.set({ ...at, name: row.name });
    else this.ui.monthAction(key, at.employmentId, row.name, at);
  }
}
