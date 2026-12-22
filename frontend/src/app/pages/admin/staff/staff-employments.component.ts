import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { Router } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { dayMonthYear } from '@shared/date-format';
import {
  type Action,
  type ListRow,
  type LoadState,
  type LookupOption,
  SearchPillComponent,
} from '@stupa-makers/ui-kit';
import { RecordsScreenComponent, ScreenSearchDirective } from '@stupa-makers/ui-kit/screens';
import { map } from 'rxjs';
import { NotFoundComponent } from '../../not-found.component';
import { StaffFormDialogComponent } from '../../staff/staff-form-dialog.component';
import { reads } from '../../staff/staff-resource';
import { StaffUiService } from '../../staff/staff-ui.service';
import { hitCount, listSearch, searchedRows } from '../list-search';

/** The key of the permission of the page (spec 003601). */
export const STAFF_MANAGE_KEY = 'org.staff.manage';

/**
 * "Beschäftigte" of the administration (`/admin/employments`, permission `org.staff.manage`,
 * spec 003646): one row per employment with the name and the start, the employments that
 * ended at the end of the list with their end. A row opens the sub page of the employment.
 * The action makes an employment in a dialog and opens its sub page.
 */
@Component({
  selector: 'app-staff-employments',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffUiService],
  imports: [
    TranslatePipe,
    NotFoundComponent,
    RecordsScreenComponent,
    ScreenSearchDirective,
    SearchPillComponent,
    StaffFormDialogComponent,
  ],
  template: `
    @if (allowed()) {
      <app-records-screen
        [head]="{ title: 'admin.nav.staffEmployments' | t }"
        [rows]="rows()"
        [actions]="actions()"
        [skeleton]="4"
        (action)="create()"
      >
        <ng-template screenSearch>
          <div role="search">
            <app-search-pill
              size="md"
              [clearable]="true"
              [placeholder]="'admin.staff.employments.search' | t"
              [label]="'admin.staff.employments.search' | t"
              [results]="hits()"
              [value]="search.text()"
              (valueChange)="search.set($event)"
            />
          </div>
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
export default class StaffEmploymentsComponent {
  private readonly api = inject(StaffApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  protected readonly ui = inject(StaffUiService);
  private readonly router = inject(Router);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly allowed = (): boolean => this.auth.can(STAFF_MANAGE_KEY);
  protected readonly search = listSearch();

  private readonly source = reads({
    params: () => ({ version: this.ui.version(), allowed: this.allowed() }),
    stream: () => this.api.employments(),
  });

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const list = this.source.value();
    if (!list) {
      return this.source.error() === undefined
        ? { state: 'loading' }
        : { state: 'error', message: this.t('staff.error.load'), retry: () => this.source.reload() };
    }
    const locale = this.i18n.formatLocale();
    const rows = [...list]
      .sort((a, b) => Number(b.active) - Number(a.active) || a.name.localeCompare(b.name, locale))
      .filter((e) => this.search.matches([e.name]))
      .map(
        (e): ListRow => ({
          id: e.id,
          title: e.name || this.t('staff.employee.erased'),
          meta: [
            this.t('staff.employee.since', { date: dayMonthYear(e.startsOn, locale) }),
            ...(e.endsOn ? [this.t('admin.staff.employments.until', { date: dayMonthYear(e.endsOn, locale) })] : []),
          ],
          link: { commands: ['/admin/employments', e.id] },
        }),
      );
    return searchedRows(
      rows.length
        ? { state: 'ready', data: rows }
        : { state: 'empty', icon: 'user', heading: this.t('admin.staff.employments.none') },
      this.search,
      this.t('admin.list.noHits'),
    );
  });

  protected readonly hits = computed(() => hitCount(this.rows(), this.search));

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'create', label: this.t('staff.employee.add'), icon: 'plus', priority: 'fab' },
  ]);

  /**
   * A new employment (spec 003646): the account and the start, then the sub page. The first
   * value set starts at the start with no SOLL and no vacation; the sub page sets the values.
   */
  protected create(): void {
    this.ui.open({
      heading: this.t('staff.employee.add'),
      errorField: 'person',
      fields: { principalId: 'person' },
      form: {
        sections: [
          {
            key: 'employment',
            fields: [
              {
                key: 'person',
                kind: 'lookup',
                label: this.t('staff.field.person'),
                required: true,
                search: (q) =>
                  this.api
                    .people(q)
                    .pipe(map((list): LookupOption[] => list.map((p) => ({ value: p.id, label: p.name })))),
                emptyLabel: this.t('staff.field.personNone'),
                clearLabel: this.t('staff.field.personClear'),
                icon: 'user',
              },
              { key: 'startsOn', kind: 'date', label: this.t('staff.field.startsOn'), required: true },
            ],
          },
        ],
      },
      value: { person: null, startsOn: '' },
      save: (value) => {
        const person = value['person'] as LookupOption | null;
        const startsOn = String(value['startsOn'] ?? '');
        this.ui.run(
          this.api.createEmployment({
            principalId: person?.value ?? '',
            startsOn,
            endsOn: null,
            values: { validFrom: startsOn, sollMinutes: [0, 0, 0, 0, 0, 0, 0], vacationDays: '0.0' },
          }),
          (made) => void this.router.navigate(['/admin/employments', made.id]),
        );
      },
    });
  }
}
