import { ChangeDetectionStrategy, Component, computed, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  ButtonComponent,
  ButtonGroupComponent,
  DatepickerComponent,
  DialogBodyDirective,
  DialogComponent,
  FieldGroupComponent,
  FieldRowComponent,
  IconComponent,
  InputComponent,
  NoteComponent,
  SectionComponent,
  SelectFieldComponent,
} from '@stupa-makers/ui-kit';

interface Holder {
  readonly name: string;
  readonly term: string;
}

const MONTHS = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];

/** MOCKUP of the holders section of a role (spec 003549): fixed data, no API. */
@Component({
  selector: 'app-role-holders',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    ButtonComponent,
    ButtonGroupComponent,
    DatepickerComponent,
    DialogBodyDirective,
    DialogComponent,
    FieldGroupComponent,
    FieldRowComponent,
    IconComponent,
    InputComponent,
    NoteComponent,
    SectionComponent,
    SelectFieldComponent,
  ],
  templateUrl: './role-holders.component.html',
  styleUrl: './role-holders.component.scss',
})
export class RoleHoldersComponent {
  readonly manual = input(true);
  readonly gridClass = input('');
  protected readonly addOpen = signal(false);
  protected readonly months = MONTHS.map((label, i) => ({ value: String(i + 1), label }));
  protected readonly persons = [
    { value: 'p-1', label: 'Alex Beispiel', person: { name: 'Alex Beispiel' } },
    { value: 'p-2', label: 'Kim Muster', person: { name: 'Kim Muster' } },
  ];
  protected readonly current = computed<readonly Holder[]>(() =>
    this.manual()
      ? [
          { name: 'Alex Beispiel', term: '01.04.2026 – 31.03.2027' },
          { name: 'Kim Muster', term: 'ab 01.04.2027 – 31.03.2028' },
        ]
      : [
          { name: 'Alex Beispiel', term: 'seit 12.10.2025' },
          { name: 'Robin Vogel', term: 'seit 03.02.2026' },
        ],
  );
  protected readonly former: readonly Holder[] = [
    { name: 'Sam Winter', term: '01.04.2025 – 31.03.2026' },
    { name: 'Robin Vogel', term: '01.04.2024 – 31.03.2025' },
  ];
}
