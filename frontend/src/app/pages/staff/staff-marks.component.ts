import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { NoteComponent } from '@stupa-makers/ui-kit';
import type { StaffMark } from './staff.util';

/**
 * The marks of a day, a month, a request or a balance (spec 003609): the icon of each mark with
 * its text from the settings, or with its name while the settings have no text for it.
 */
@Component({
  selector: 'app-staff-marks',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [NoteComponent],
  template: `
    @for (mark of marks(); track mark.label) {
      <app-note kind="warn" [icon]="mark.icon">{{ mark.text || mark.label }}</app-note>
    }
  `,
})
export class StaffMarksComponent {
  readonly marks = input.required<readonly StaffMark[]>();
}
