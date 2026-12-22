import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import {
  ButtonGroupComponent,
  ListItemComponent,
  type ListRow,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  StatusTextComponent,
} from '@stupa-makers/ui-kit';

/**
 * One row of a list page of the feature Personal in the administration: the title, the line
 * below it, the state and the ⋮ menu with "Bearbeiten" and "Löschen", as a row of the page Teams.
 */
@Component({
  selector: 'app-staff-admin-row',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ButtonGroupComponent, ListItemComponent, RowMenuComponent, StatusTextComponent],
  template: `
    <app-list-item [title]="row().title" [subWrap]="true" [sub]="row().meta?.join(' · ') ?? null">
      @if (row().status; as s) {
        <app-status-text status [kind]="s.kind">{{ s.label }}</app-status-text>
      }
      <app-button-group ngProjectAs="[trail]">
        <app-row-menu trail [sections]="menu()" [label]="label()" (selected)="pick($event)" />
      </app-button-group>
    </app-list-item>
  `,
})
export class StaffAdminRowComponent {
  private readonly i18n = inject(I18nService);

  readonly row = input.required<ListRow>();
  readonly edit = output<void>();
  readonly remove = output<void>();

  protected readonly menu = computed<readonly RowMenuSection[]>(() => [
    { items: [{ id: 'edit', label: this.i18n.translate('action.edit'), icon: 'edit' }] },
    { items: [{ id: 'remove', label: this.i18n.translate('action.delete'), icon: 'trash', danger: true }] },
  ]);

  protected readonly label = computed(
    () => `${this.i18n.translate('ui.rowMenu.trigger')}: ${this.row().title}`,
  );

  protected pick(item: RowMenuItem): void {
    if (item.id === 'edit') this.edit.emit();
    else this.remove.emit();
  }
}
