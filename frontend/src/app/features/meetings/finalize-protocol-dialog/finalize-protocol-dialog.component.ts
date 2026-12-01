import {
  ChangeDetectionStrategy,
  Component,
  effect,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  DialogComponent,
  NoteComponent,
  SwitchComponent,
  DialogBodyDirective,
} from '@stupa-makers/ui-kit';

/**
 * "Protokoll finalisieren?": the question before each finalize (spec 000952).
 *
 * For a gremium that publishes its protocols the finalize puts the public version on the
 * public protocol page. The dialog then says so, reminds the reader that the free text
 * must not name third persons, and offers to hold this one protocol back ("Nicht
 * veröffentlichen"). A protocol manager can publish it later from the protocol bar. The
 * page runs the finalize with the choice.
 */
@Component({
  selector: 'app-finalize-protocol-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DialogBodyDirective,
    TranslatePipe,
    ButtonComponent,
    DialogComponent,
    NoteComponent,
    SwitchComponent,
  ],
  templateUrl: './finalize-protocol-dialog.component.html',
  styleUrl: './finalize-protocol-dialog.component.scss',
})
export class FinalizeProtocolDialogComponent {
  readonly open = input(false);
  /** The title of the meeting, as the subtitle of the dialog. */
  readonly meetingTitle = input('');
  readonly finalizing = input(false);
  /** The gremium publishes its protocols: the dialog shows the notice and the hold-back. */
  readonly publicGremium = input(false);
  /** The stored hold-back of the protocol: the switch starts from it. */
  readonly initialWithheld = input(false);

  readonly closed = output<void>();
  readonly confirmed = output<{ publicWithheld: boolean }>();

  /** "Nicht veröffentlichen". */
  protected readonly withheld = signal(false);

  constructor() {
    effect(() => {
      if (this.open()) untracked(() => this.withheld.set(this.initialWithheld()));
    });
  }

  protected cancel(): void {
    this.closed.emit();
  }

  protected confirm(): void {
    this.confirmed.emit({ publicWithheld: this.withheld() });
  }
}
