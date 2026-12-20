import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  CellDirective,
  type ColumnDef,
  DataTableComponent,
  SectionComponent,
  type StatusChip,
  StatusTextComponent,
} from '@stupa-makers/ui-kit';
import { StaffStore } from './staff-store';
import {
  type MonthTableRow,
  addressParams,
  firstDay,
  monthKey,
  monthName,
  monthTable,
  monthTitle,
  statusOf,
} from './staff.util';

/** One cell of the table as the template reads it. */
interface Cell {
  readonly status: StatusChip;
  readonly difference: string;
  /** The address of the month of the employee. */
  readonly params: Readonly<Record<string, string>>;
}

/**
 * The table of the months of the view of all employees (spec 003644): one row per employee
 * and one column per month, three months below the grid and the twelve of the year on the
 * level `Jahr`. A cell shows the state and the difference and opens the month.
 */
@Component({
  selector: 'app-staff-months-table',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    TranslatePipe,
    CellDirective,
    DataTableComponent,
    SectionComponent,
    StatusTextComponent,
  ],
  templateUrl: './staff-months-table.component.html',
})
export class StaffMonthsTableComponent {
  protected readonly store = inject(StaffStore);
  private readonly i18n = inject(I18nService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly keys = computed(() => this.store.tableMonths().map(monthKey));

  protected readonly columns = computed<ColumnDef[]>(() => {
    const locale = this.i18n.formatLocale();
    const year = this.store.view() === 'year';
    return [
      { key: 'name', label: this.t('staff.field.person'), card: 'title' },
      ...this.store.tableMonths().map(
        (at): ColumnDef => ({
          key: monthKey(at),
          label: year ? monthName(at, locale) : monthTitle(at, locale),
        }),
      ),
    ];
  });

  protected readonly rows = computed<readonly MonthTableRow[]>(() =>
    monthTable(this.store.allData()?.employees ?? [], this.store.tableMonths(), this.store.today(), this.t),
  );

  protected readonly rowKey = (row: unknown): string => (row as MonthTableRow).id;

  /** The cell of a row for a month, or null for a month without data. */
  protected cell(row: unknown, key: string): Cell | null {
    const typed = row as MonthTableRow;
    const cell = typed.cells.find((c) => monthKey(c.at) === key);
    if (!cell?.state) return null;
    return {
      status: statusOf(cell.state),
      difference: cell.difference,
      params: addressParams({ view: 'month', day: firstDay(cell.at), person: typed.id }),
    };
  }

  protected name(row: unknown): string {
    return (row as MonthTableRow).name;
  }
}
