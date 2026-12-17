import { ChangeDetectionStrategy, Component, computed, viewChild } from '@angular/core';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { ButtonComponent, FabComponent, PageHeaderComponent } from '@stupa-makers/ui-kit';
import { BreadcrumbsComponent } from '../../../layout/breadcrumbs.component';
import { GuestSettingsComponent } from './guest-settings/guest-settings.component';
import { MeetingPeriodsSettingsComponent } from './meeting-periods/meeting-periods.component';
import { MeetingWindowSettingsComponent } from './meeting-window/meeting-window.component';

/**
 * The admin page "Fristen & Fenster" (`org.admin.deadline.manage`).
 *
 * `app-meeting-window-settings` holds the open window of meetings (the earliest open and
 * the early open that asks first). `app-guest-settings` holds the settings for
 * applications without an account: the discard window and the lifetime of the
 * personal link. While one of the sections has changes, the floating button
 * "Speichern" saves them.
 */
@Component({
  selector: 'app-admin-deadlines',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonComponent,
    FabComponent,
    TranslatePipe,
    PageHeaderComponent,
    BreadcrumbsComponent,
    GuestSettingsComponent,
    MeetingPeriodsSettingsComponent,
    MeetingWindowSettingsComponent,
  ],
  templateUrl: './deadlines.component.html',
  styleUrl: './deadlines.component.scss',
})
export class AdminDeadlinesComponent {
  private readonly meetingWindow = viewChild(MeetingWindowSettingsComponent);
  private readonly meetingPeriods = viewChild(MeetingPeriodsSettingsComponent);
  private readonly guestSettings = viewChild(GuestSettingsComponent);
  /** The settings sections that have changes that are not saved. */
  private readonly dirtySections = computed(() =>
    [this.meetingWindow(), this.meetingPeriods(), this.guestSettings()].filter((s) => !!s && s.dirty()),
  );
  protected readonly settingsDirty = computed(() => this.dirtySections().length > 0);
  protected readonly settingsSaving = computed(() => this.dirtySections().some((s) => s?.saving()));
  protected readonly settingsValid = computed(() => this.dirtySections().every((s) => s?.valid()));

  /** "Verwerfen": every settings section goes back to its stored values (spec github.com/STUPA-MAKERS/ui-kit:000635). */
  protected discardSettings(): void {
    this.dirtySections().forEach((s) => s?.discard());
  }

  /** "Speichern": send every settings section that has changes. */
  protected saveSettings(): void {
    for (const s of this.dirtySections()) s?.save();
  }
}
