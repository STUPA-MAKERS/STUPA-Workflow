import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

/**
 * Tells the list of the page "Bestellungen" that the pane created, changed or deleted a
 * Bestellung, so the list reads its rows again, and the detail that a row changed a
 * Bestellung (spec 003406).
 */
@Injectable({ providedIn: 'root' })
export class OrdersRefresh {
  private readonly source = new Subject<void>();
  readonly changed = this.source.asObservable();

  touch(): void {
    this.source.next();
  }

  private readonly items = new Subject<string>();
  /** The ID of a Bestellung that a row of the list changed, so its open detail reads it again. */
  readonly itemChanged = this.items.asObservable();

  touchItem(id: string): void {
    this.items.next(id);
  }
}
