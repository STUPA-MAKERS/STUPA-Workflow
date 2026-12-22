import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { StaffApiService, type StaffFreeDay } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { dayMonthYear } from '@shared/date-format';
import {
  type Action,
  ButtonComponent,
  ButtonGroupComponent,
  FilterSelectComponent,
  filterChipText,
  type ListRow,
  type LoadState,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenHeadToolsDirective,
  ScreenRecordDirective,
} from '@stupa-makers/ui-kit/screens';
import { CALENDAR_NOW } from '@stupa-makers/ui-kit/views/calendar';
import { NotFoundComponent } from '../../not-found.component';
import { StaffFormDialogComponent } from '../../staff/staff-form-dialog.component';
import { reads } from '../../staff/staff-resource';
import { StaffUiService } from '../../staff/staff-ui.service';
import { StaffAdminRowComponent } from './staff-admin-row.component';
import { STAFF_SETTINGS_KEY, readRows } from './staff-admin.util';

/** The years of the choice: two before this year and two after it. */
const SPAN = 2;

/**
 * "Freie Tage" of the administration (`/admin/free-days`, permission `org.admin.staff.manage`,
 * spec 003907): the choice of the year, the region that fills the list and the free days of
 * the year (spec 003608), and nothing else. An add and a change open as a dialog and save at
 * once. The region is a value of the settings and saves at once, too.
 */
@Component({
  selector: 'app-staff-free-days',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffUiService],
  imports: [
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    FilterSelectComponent,
    NotFoundComponent,
    RecordsScreenComponent,
    ScreenFiltersDirective,
    ScreenHeadToolsDirective,
    ScreenRecordDirective,
    StaffAdminRowComponent,
    StaffFormDialogComponent,
  ],
  template: `
    @if (allowed()) {
      <app-records-screen
        [head]="{ title: 'admin.staff.group.freeDays' | t }"
        [rows]="rows()"
        [actions]="actions()"
        [filtersLabel]="'admin.staff.freeDay.filters' | t"
        [skeleton]="4"
        (action)="edit(null)"
      >
        <ng-template screenHeadTools>
          @if (regionLabel(); as label) {
            <app-button-group>
              <app-button variant="text" (click)="region()">{{ label }}</app-button>
            </app-button-group>
          }
        </ng-template>
        <ng-template screenFilters>
          <app-filter-select
            [label]="'staff.field.year' | t"
            [options]="years"
            [value]="yearText()"
            [text]="yearChip()"
            filled
            (valueChange)="year.set(+$event)"
          />
        </ng-template>
        <ng-template screenRecord let-row>
          <li>
            <app-staff-admin-row [row]="row" (edit)="act(row.id, 'edit')" (remove)="act(row.id, 'remove')" />
          </li>
        </ng-template>
      </app-records-screen>
      <app-staff-form-dialog
        [dialog]="ui.dialog()"
        [busy]="ui.busy()"
        [errors]="ui.errors()"
        [facts]="ui.facts()"
        [marks]="ui.marks()"
        [cancelLabel]="'action.cancel' | t"
        [saveLabel]="'action.save' | t"
        (closed)="ui.close()"
      />
    } @else {
      <app-not-found />
    }
  `,
})
export class StaffFreeDaysComponent {
  private readonly api = inject(StaffApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  protected readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly allowed = (): boolean => this.auth.can(STAFF_SETTINGS_KEY);

  private readonly thisYear = inject(CALENDAR_NOW)().getFullYear();
  protected readonly year = signal(this.thisYear);
  protected readonly yearText = computed(() => String(this.year()));
  protected readonly yearChip = computed(() => filterChipText(this.t('staff.field.year'), this.yearText()));
  protected readonly years = Array.from({ length: 2 * SPAN + 1 }, (_, i) => {
    const year = String(this.thisYear - SPAN + i);
    return { value: year, label: year };
  });

  private readonly source = reads({
    params: () => ({ year: this.year(), version: this.ui.version(), allowed: this.allowed() }),
    stream: ({ params }) => this.api.freeDays(params.year),
  });
  private readonly settings = reads({
    params: () => ({ version: this.ui.version(), allowed: this.allowed() }),
    stream: () => this.api.settings(),
  });

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() =>
    readRows(
      this.source,
      (d) => ({
        id: d.id,
        title: dayMonthYear(d.date, this.i18n.formatLocale()),
        meta: [d.name, d.half ? this.t('admin.staff.freeDay.half') : ''].filter(Boolean),
      }),
      { icon: 'cal', heading: this.t('admin.staff.freeDay.none') },
      this.t('staff.error.load'),
    ),
  );

  /** The region with its value, the action of the head; empty until the settings are read. */
  protected readonly regionLabel = computed(() => {
    const saved = this.settings.value();
    return saved
      ? this.t('admin.staff.regionIs', { region: saved.region ?? this.t('admin.staff.regionNone') })
      : '';
  });

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('admin.staff.freeDay.add'), icon: 'plus', priority: 'fab' },
  ]);

  /** The region that fills the list (spec 003608): a dialog, saved with the other settings unchanged. */
  protected region(): void {
    const saved = this.settings.value();
    if (!saved) return;
    const { regions, ...values } = saved;
    this.ui.open({
      heading: this.t('admin.staff.region'),
      form: {
        sections: [
          {
            key: 'region',
            fields: [
              {
                key: 'region',
                kind: 'select',
                label: this.t('admin.staff.region'),
                options: [
                  { value: '', label: this.t('admin.staff.regionNone') },
                  ...regions.map((r) => ({ value: r, label: r })),
                ],
              },
            ],
          },
        ],
      },
      value: { region: saved.region ?? '' },
      save: (value) =>
        this.ui.run(this.api.putSettings({ ...values, region: String(value['region'] ?? '') || null })),
    });
  }

  protected act(id: string, key: 'edit' | 'remove'): void {
    const day = this.source.value()?.find((d) => d.id === id);
    if (!day) return;
    if (key === 'edit') {
      this.edit(day);
      return;
    }
    this.ui.confirm(
      this.t('admin.staff.freeDay.delete'),
      dayMonthYear(day.date, this.i18n.formatLocale()),
      () => this.ui.run(this.api.removeFreeDay(day.id)),
      true,
    );
  }

  protected edit(day: StaffFreeDay | null): void {
    this.ui.open({
      heading: this.t(day ? 'admin.staff.freeDay.edit' : 'admin.staff.freeDay.add'),
      form: {
        sections: [
          {
            key: 'day',
            fields: [
              { key: 'date', kind: 'date', label: this.t('admin.staff.freeDay.date'), required: true },
              { key: 'name', kind: 'text', label: this.t('admin.staff.freeDay.name'), maxLength: 100 },
              { key: 'half', kind: 'switch', label: this.t('admin.staff.freeDay.half') },
            ],
          },
        ],
      },
      value: { date: day?.date ?? '', name: day?.name ?? '', half: day?.half ?? false },
      save: (value) => {
        const body = {
          date: String(value['date']),
          name: String(value['name'] ?? '').trim(),
          half: value['half'] === true,
        };
        this.ui.run(day ? this.api.updateFreeDay(day.id, body) : this.api.addFreeDay(body));
      },
    });
  }
}
