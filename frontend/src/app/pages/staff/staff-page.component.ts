import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { StaffAccessService } from '@core/staff/staff-access.service';
import { type Action, type LoadState, type ScreenTab } from '@stupa-makers/ui-kit';
import { DetailScreenComponent, ScreenTabDirective } from '@stupa-makers/ui-kit/screens';
import { StaffAbsencesComponent } from './staff-absences.component';
import { StaffApproveComponent } from './staff-approve.component';
import { StaffEmployeesComponent } from './staff-employees.component';
import { StaffFormDialogComponent } from './staff-form-dialog.component';
import { StaffMonthComponent } from './staff-month.component';
import { StaffMonthsComponent } from './staff-months.component';
import { StaffUiService } from './staff-ui.service';
import { parseMonth, type YearMonth } from './staff.util';

/**
 * The page "Personal" (`/staff`, spec 003632): the views that the person can use. A person
 * with an employment gets Times, Absences and Months, a holder of `org.staff.approve` the
 * view to approve and a holder of `org.staff.manage` the employees. The clock of the own
 * time is in the head (spec 003606).
 */
@Component({
  selector: 'app-staff-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffUiService],
  imports: [
    TranslatePipe,
    DetailScreenComponent,
    ScreenTabDirective,
    StaffMonthComponent,
    StaffAbsencesComponent,
    StaffMonthsComponent,
    StaffApproveComponent,
    StaffEmployeesComponent,
    StaffFormDialogComponent,
  ],
  templateUrl: './staff-page.component.html',
})
export class StaffPageComponent {
  private readonly api = inject(StaffApiService);
  private readonly access = inject(StaffAccessService);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  protected readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly me = this.access.me;
  protected readonly employment = computed(() => this.me()?.employment ?? null);

  /** The month of the view Times, from the address (`?month=2026-03`) or from the list. */
  protected readonly month = signal<YearMonth | null>(
    parseMonth(this.route.snapshot.queryParamMap.get('month')),
  );

  protected readonly state = computed<LoadState<unknown>>(() =>
    this.access.hasPage()
      ? { state: 'ready', data: true }
      : { state: 'empty', heading: this.t('staff.page.none'), icon: 'users' },
  );

  protected readonly tabs = computed<readonly ScreenTab[]>(() => {
    const me = this.me();
    const own = !me?.employment;
    return [
      { key: 'times', label: this.t('staff.view.times'), hidden: own },
      { key: 'absences', label: this.t('staff.view.absences'), hidden: own },
      { key: 'months', label: this.t('staff.view.months'), hidden: own },
      { key: 'approve', label: this.t('staff.view.approve'), hidden: !me?.approves },
      { key: 'employees', label: this.t('staff.view.employees'), hidden: !me?.manages },
    ];
  });

  /** The clock: "Kommen" starts an entry now, "Gehen" ends the open one (spec 003606). */
  protected readonly actions = computed<readonly Action[]>(() => {
    const me = this.me();
    if (!me?.employment?.active) return [];
    return me.clockedInSince
      ? [{ key: 'clockOut', label: this.t('staff.clock.out'), icon: 'square', overflow: 'never' }]
      : [{ key: 'clockIn', label: this.t('staff.clock.in'), icon: 'play', overflow: 'never' }];
  });

  constructor() {
    this.ui.load();
  }

  protected act(key: string): void {
    this.ui.run(key === 'clockOut' ? this.api.clockOut() : this.api.clockIn(), () => this.access.reload());
  }

  /** A month of the list opens in the view Times. */
  protected openMonth(at: YearMonth): void {
    this.month.set(at);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab: 'times' },
      queryParamsHandling: 'merge',
    });
  }
}
