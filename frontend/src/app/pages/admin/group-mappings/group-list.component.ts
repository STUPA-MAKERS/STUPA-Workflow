import { ChangeDetectionStrategy, Component, computed, input, model, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  FieldGroupComponent,
  FieldRowComponent,
  IconComponent,
  InputComponent,
  SectionComponent,
} from '@stupa-makers/ui-kit';

/**
 * A list of OIDC groups of a mapping (spec 003710): one row for each group with a button that
 * removes it, and below them a field and a button that add one more. The list holds no group
 * twice and no empty name. Text that stands in the field when the focus leaves it is added,
 * so a save of the dialog never drops a typed group.
 */
@Component({
  selector: 'app-group-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonComponent,
    ButtonGroupComponent,
    FieldGroupComponent,
    FieldRowComponent,
    FormsModule,
    IconComponent,
    InputComponent,
    SectionComponent,
    TranslatePipe,
  ],
  templateUrl: './group-list.component.html',
})
export class GroupListComponent {
  /** The heading above the list. */
  readonly heading = input.required<string>();
  /** The name of the field in the form of the dialog. */
  readonly name = input.required<string>();
  /** The groups of the list. */
  readonly groups = model<readonly string[]>([]);

  protected readonly entry = signal('');
  /** The typed name is not empty and not in the list. */
  protected readonly fresh = computed(() => {
    const group = this.entry().trim();
    return !!group && !this.groups().includes(group);
  });

  protected add(): void {
    if (this.fresh()) this.groups.update((all) => [...all, this.entry().trim()]);
    if (this.fresh() || this.groups().includes(this.entry().trim())) this.entry.set('');
  }

  protected remove(group: string): void {
    this.groups.update((all) => all.filter((g) => g !== group));
  }
}
