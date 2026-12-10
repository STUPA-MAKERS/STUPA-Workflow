import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

/**
 * Tells the list of the tab "Dokumente" that the pane made, changed or deleted a document,
 * so the list reads its rows again.
 */
@Injectable({ providedIn: 'root' })
export class DocumentsRefresh {
  private readonly source = new Subject<void>();
  readonly changed = this.source.asObservable();

  touch(): void {
    this.source.next();
  }
}
