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
  template: `
    <app-section [heading]="heading()" [level]="3" [meta]="'admin.groupMappings.groupsHint' | t">
      @if (groups().length) {
        <app-field-group [surface]="3">
          @for (group of groups(); track group) {
            <app-field-row [label]="'admin.groupMappings.group' | t" [value]="group" [mono]="true">
              <app-button-group trail>
                <app-button
                  variant="text"
                  size="sm"
                  [iconOnly]="true"
                  [ariaLabel]="('admin.common.remove' | t) + ': ' + group"
                  (click)="remove(group)"
                ><app-icon name="trash" /></app-button>
              </app-button-group>
            </app-field-row>
          }
        </app-field-group>
      }
      <app-input
        [name]="name()"
        [label]="'admin.groupMappings.group' | t"
        [ngModel]="entry()"
        (ngModelChange)="entry.set($event)"
        (keydown.enter)="$event.preventDefault(); add()"
        (focusout)="add()"
      />
      <app-button-group>
        <app-button variant="secondary" [disabled]="!fresh()" (click)="add()">
          <app-icon name="plus" /> {{ 'admin.groupMappings.addGroup' | t }}
        </app-button>
      </app-button-group>
    </app-section>
  `,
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
