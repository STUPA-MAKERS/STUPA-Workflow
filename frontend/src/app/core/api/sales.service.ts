/**
 * API of the pretix and Mollie integrations (spec 003080, 003081, 003082, 003083, 003084, 003085, 003086, 003088, 003089, 003090, 003091, 003092, 003093, 003094, 003095, 003096, 003097, 003098, 003099, 003100, 003101, 003102, 003103, 003104, 003243).
 *
 * - `/admin/pretix` and `/admin/mollie`: the connections, the tests and the bookings that
 *   failed (permissions `org.admin.integration.manage`, `org.admin.integration.manage`).
 * - `/pretix/events` and `/pretix/links/{eventId}`: the picker and the link of an Event to a
 *   pretix event (`org.integration.pretix.use`), and its field "Einnahmen-Kostenstelle" (`org.finance.booking.manage`).
 * - `/events/{id}/sales`: the section "Verkauf" of an Event and its action "Aktualisieren".
 * - `/sales-sync`: which integrations the action "Daten abrufen" reads, and the run itself.
 *
 * The server never returns a token. The client only binds the data; the server stays
 * authoritative for every right.
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { IsoDateTime, Uuid } from '@core/api/models';
import { skipLoading } from '@stupa-makers/ui-kit';

/** The pretix connection without its token. */
export interface PretixConnection {
  readonly baseUrl: string | null;
  readonly organizer: string | null;
  readonly tokenSet: boolean;
  readonly showSales: boolean;
  readonly bookIncome: boolean;
  /** The texts of the bookings with their placeholders (spec 003243); null: the code alone. */
  readonly textIncome: string | null;
  readonly textRefund: string | null;
  /** The hosts of the deploy setting `PRETIX_HOST_ALLOWLIST`. */
  readonly allowedHosts: readonly string[];
}

/** The body of `PUT /admin/pretix`. Without `token` the stored token stays. */
export interface PretixConnectionIn {
  readonly baseUrl: string | null;
  readonly organizer: string | null;
  readonly token?: string;
  readonly showSales: boolean;
  readonly bookIncome: boolean;
  readonly textIncome: string | null;
  readonly textRefund: string | null;
}

/** One part of the read of Mollie that failed, with its cause code (spec 003094). */
export interface MollieReadError {
  readonly part: string;
  readonly cause: string;
}

/** The Mollie connection without its token. */
export interface MollieConnection {
  readonly tokenSet: boolean;
  readonly organization: string | null;
  readonly feeBudgetId: Uuid | null;
  readonly unassignedBudgetId: Uuid | null;
  /** The names of the cost centres, for a reader without `org.finance.booking.manage` (spec 003251). */
  readonly feeBudgetName?: string | null;
  readonly unassignedBudgetName?: string | null;
  readonly readOkAt: IsoDateTime | null;
  readonly readErrors: readonly MollieReadError[];
  /** The texts of the bookings with their placeholders (spec 003243); null: the id alone. */
  readonly textFees: string | null;
  readonly textUnassigned: string | null;
  readonly textRefund: string | null;
  readonly textChargeback: string | null;
}

/** The body of `PUT /admin/mollie`. Without `token` the stored token stays. */
export interface MollieConnectionIn {
  readonly token?: string;
  readonly feeBudgetId: Uuid | null;
  readonly unassignedBudgetId: Uuid | null;
  readonly textFees: string | null;
  readonly textUnassigned: string | null;
  readonly textRefund: string | null;
  readonly textChargeback: string | null;
}

/** The result of a connection test. `error` is the cause code of a failure. */
export interface ConnectionTest {
  readonly ok: boolean;
  readonly error: string | null;
  readonly name: string | null;
}

/** A booking that the platform could not make, with its cause. */
export interface FailedBooking {
  readonly source: string;
  readonly key: string;
  readonly error: string;
  readonly at: IsoDateTime;
}

/** One event of the pretix organizer; `taken`: an Event links it as a whole; `series`: it has dates. */
export interface PretixEventOption {
  readonly slug: string;
  readonly name: string;
  readonly dateFrom: string | null;
  readonly taken: boolean;
  readonly series: boolean;
}

/** One date of a pretix series; `taken`: an Event links it (spec 003083). */
export interface PretixDateOption {
  readonly id: number;
  readonly name: string;
  readonly dateFrom: string | null;
  readonly taken: boolean;
}

/** The pretix event of an Event, its date and its field "Einnahmen-Kostenstelle". */
export interface PretixLink {
  readonly slug: string;
  readonly name: string;
  readonly dateFrom: string | null;
  readonly subeventId: number | null;
  readonly subeventName: string | null;
  readonly subeventDate: string | null;
  readonly incomeBudgetId: Uuid | null;
  readonly incomeBudgetName: string | null;
}

export interface ProductSales {
  readonly name: string;
  readonly paid: number;
  readonly pending: number;
  readonly cancelled: number;
}

export interface QuotaFree {
  readonly name: string;
  readonly available: number | null;
}

/** The sales of the linked pretix event (spec 003084). Amounts are decimal strings. */
export interface PretixSales {
  readonly products: readonly ProductSales[];
  readonly paidSum: string;
  readonly refundSum: string;
  readonly quotas: readonly QuotaFree[];
  readonly readAt: IsoDateTime | null;
}

export interface SettlementShare {
  readonly reference: string;
  readonly settledAt: IsoDateTime | null;
  readonly amount: string;
}

/** The Mollie money of the payments of an Event (spec 003096). */
export interface MollieMoney {
  readonly paid: string;
  readonly refunds: string;
  readonly chargebacks: string;
  readonly fees: string;
  readonly paidOut: string;
  readonly settlements: readonly SettlementShare[];
  readonly readAt: IsoDateTime | null;
}

/** The section "Verkauf" of an Event and what the reader may do with it. */
export interface EventSales {
  readonly connected: boolean;
  readonly link: PretixLink | null;
  readonly pretix: PretixSales | null;
  readonly mollie: MollieMoney | null;
  readonly linkable: boolean;
  readonly incomeEditable: boolean;
  readonly incomeOn: boolean;
  readonly refreshable: boolean;
}

export interface SyncFailure {
  readonly integration: 'pretix' | 'mollie';
  readonly source: string;
  readonly key: string;
  readonly cause: string;
}

/** The result of a run: the new bookings and each failure (spec 003104). */
export interface SyncResult {
  readonly booked: number;
  readonly failures: readonly SyncFailure[];
}

/** Which integrations the action "Daten abrufen" reads now. */
export interface SyncState {
  readonly pretix: boolean;
  readonly mollie: boolean;
}

@Injectable({ providedIn: 'root' })
export class SalesApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  getPretix(): Observable<PretixConnection> {
    return this.http.get<PretixConnection>(`${this.base}/admin/pretix`, { context: skipLoading() });
  }

  /** 422 `pretix_host_not_allowed` for a host the deploy does not allow. */
  putPretix(body: PretixConnectionIn): Observable<PretixConnection> {
    return this.http.put<PretixConnection>(`${this.base}/admin/pretix`, body);
  }

  testPretix(): Observable<ConnectionTest> {
    return this.http.post<ConnectionTest>(`${this.base}/admin/pretix/test`, {});
  }

  pretixFailed(): Observable<{ readonly items: readonly FailedBooking[] }> {
    return this.http.get<{ readonly items: readonly FailedBooking[] }>(
      `${this.base}/admin/pretix/failed-bookings`,
      { context: skipLoading() },
    );
  }

  getMollie(): Observable<MollieConnection> {
    return this.http.get<MollieConnection>(`${this.base}/admin/mollie`, { context: skipLoading() });
  }

  putMollie(body: MollieConnectionIn): Observable<MollieConnection> {
    return this.http.put<MollieConnection>(`${this.base}/admin/mollie`, body);
  }

  testMollie(): Observable<ConnectionTest> {
    return this.http.post<ConnectionTest>(`${this.base}/admin/mollie/test`, {});
  }

  mollieFailed(): Observable<{ readonly items: readonly FailedBooking[] }> {
    return this.http.get<{ readonly items: readonly FailedBooking[] }>(
      `${this.base}/admin/mollie/failed-bookings`,
      { context: skipLoading() },
    );
  }

  /** The events of the organizer for the picker "Pretix-Veranstaltung"; needs `org.integration.pretix.use`. */
  pretixEvents(): Observable<readonly PretixEventOption[]> {
    return this.http.get<readonly PretixEventOption[]>(`${this.base}/pretix/events`, {
      context: skipLoading(),
    });
  }

  /** The dates of a series for the picker "Pretix-Termin", the newest first; needs `org.integration.pretix.use`. */
  pretixDates(slug: string): Observable<readonly PretixDateOption[]> {
    return this.http.get<readonly PretixDateOption[]>(
      `${this.base}/pretix/events/${encodeURIComponent(slug)}/subevents`,
      { context: skipLoading() },
    );
  }

  /**
   * Links the pretix event, or one of its dates. 409 `pretix_event_taken` when another Event
   * links it, the whole series or the date.
   */
  link(eventId: Uuid, slug: string, subeventId: number | null = null): Observable<PretixLink> {
    return this.http.put<PretixLink>(`${this.base}/pretix/links/${eventId}`, { slug, subeventId });
  }

  unlink(eventId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/pretix/links/${eventId}`);
  }

  setIncomeBudget(eventId: Uuid, budgetId: Uuid | null): Observable<PretixLink> {
    return this.http.put<PretixLink>(`${this.base}/pretix/links/${eventId}/income-budget`, {
      budgetId,
    });
  }

  eventSales(eventId: Uuid): Observable<EventSales> {
    return this.http.get<EventSales>(`${this.base}/events/${eventId}/sales`, {
      context: skipLoading(),
    });
  }

  /** 429 `refresh_too_soon` within a minute of the last read, 409 `sync_running`. */
  refreshEvent(eventId: Uuid): Observable<SyncResult> {
    return this.http.post<SyncResult>(`${this.base}/events/${eventId}/sales/refresh`, {});
  }

  syncState(): Observable<SyncState> {
    return this.http.get<SyncState>(`${this.base}/sales-sync`, { context: skipLoading() });
  }

  /** The action "Daten abrufen" of the page `bookings` or `events`; 409 `sync_running`. */
  sync(page: 'bookings' | 'events'): Observable<SyncResult> {
    return this.http.post<SyncResult>(`${this.base}/sales-sync`, {}, { params: { page } });
  }
}
