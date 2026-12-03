/**
 * API of the Nextcloud accounts (`/api/nextcloud`, spec 003254): the allowed clouds with the
 * account of the person in each, the start of the OAuth2 grant and the unlink.
 *
 * The list is read once per session and again after a change. While the feature `nextcloud`
 * is off nothing is asked (spec 003253).
 */
import { HttpClient } from '@angular/common/http';
import { InjectionToken, Injectable, type Signal, computed, inject, signal } from '@angular/core';
import { type Observable, catchError, map, of, tap } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import { FeatureService } from '@core/features/feature.service';
import { skipLoading } from '@stupa-makers/ui-kit';

/** One allowed cloud with the account of the person in it. */
export interface NextcloudAccount {
  readonly cloudKey: string;
  readonly cloudName: string;
  /** The address of the cloud. */
  readonly cloudUrl: string;
  readonly linked: boolean;
  readonly userId: string | null;
  readonly displayName: string | null;
  /** The cloud refused the stored tokens: the person connects again. */
  readonly reconnect: boolean;
}

interface ConnectOut {
  readonly authorizeUrl: string;
}

@Injectable({ providedIn: 'root' })
export class NextcloudService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);
  private readonly features = inject(FeatureService);

  /** The accounts of the last read; null before the first read. */
  private readonly list = signal<readonly NextcloudAccount[] | null>(null);
  private asked = false;

  /** The allowed clouds with the account of the person, read on the first call. */
  readonly accountList = computed(() => {
    this.ensure();
    return this.list() ?? [];
  });

  /** At least one cloud is allowed. */
  readonly configured = computed(() => this.features.isOn('nextcloud') && this.accountList().length > 0);

  /** The person has at least one linked account (spec 003259). */
  readonly linked = computed(
    () => this.features.isOn('nextcloud') && this.accountList().some((a) => a.linked && !a.reconnect),
  );

  private ensure(): void {
    if (this.asked || !this.features.isOn('nextcloud')) return;
    this.asked = true;
    queueMicrotask(() => this.load().subscribe());
  }

  /** GET /nextcloud/accounts. An error gives no cloud: an outage never breaks a page. */
  load(): Observable<readonly NextcloudAccount[]> {
    this.asked = true;
    return this.http
      .get<NextcloudAccount[]>(`${this.base}/nextcloud/accounts`, { context: skipLoading() })
      .pipe(
        catchError(() => of([] as NextcloudAccount[])),
        tap((rows) => this.list.set(rows)),
      );
  }

  /** POST /nextcloud/accounts/{key}/connect: the address of the consent page of the cloud. */
  connect(cloudKey: string): Observable<string> {
    return this.http
      .post<ConnectOut>(`${this.base}/nextcloud/accounts/${encodeURIComponent(cloudKey)}/connect`, {})
      .pipe(map((out) => out.authorizeUrl));
  }

  /** DELETE /nextcloud/accounts/{key}: the tokens and the account go. The caller loads again. */
  unlink(cloudKey: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/nextcloud/accounts/${encodeURIComponent(cloudKey)}`);
  }
}

/** At least one cloud is allowed: the gate of the account page "Nextcloud" (spec 003254). */
export const NEXTCLOUD_CONFIGURED = new InjectionToken<Signal<boolean>>('NEXTCLOUD_CONFIGURED', {
  providedIn: 'root',
  factory: () => inject(NextcloudService).configured,
});
