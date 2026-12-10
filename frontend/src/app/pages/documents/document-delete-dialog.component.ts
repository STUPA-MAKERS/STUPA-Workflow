import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { DialogBodyDirective, DialogComponent, NoteComponent } from '@stupa-makers/ui-kit';

/** The confirm question before the delete of a document, for its detail and for its row (spec 003404). */
@Component({
  selector: 'app-document-delete-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, DialogComponent, DialogBodyDirective, NoteComponent],
  templateUrl: './document-delete-dialog.component.html',
})
export class DocumentDeleteDialogComponent {
  readonly open = input(false);
  readonly title = input('');
  readonly busy = input(false);
  readonly closed = output<void>();
  readonly confirmed = output<void>();
}
