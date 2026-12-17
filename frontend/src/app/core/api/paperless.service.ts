/**
 * API of the Paperless integration for a person with `org.integration.paperless.use` (`/api/paperless`):
 * whether the links (spec 002762) and the insert (spec 002512) are on, and the search and
 * the copy of a picked document into a protocol text (spec 002527, 002528, 002529).
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { type Observable, catchError, map, of, shareReplay } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { Uuid } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { FeatureService } from '@core/features/feature.service';
import { skipLoading } from '@stupa-makers/ui-kit';

/** One hit of the Paperless search (spec 002534). */
export interface PaperlessHit {
  readonly documentId: number;
  readonly title: string;
  readonly documentType: string | null;
  /** The date of the document, `YYYY-MM-DD`. */
  readonly created: string | null;
}

/** The copy of a Paperless document: an embedded PDF of the Sitzung. */
export interface PaperlessCopy {
  readonly name: string;
  readonly url: string;
}

/** The parts of the integration that a person with `org.integration.paperless.use` uses. */
interface PartState {
  readonly enabled: boolean;
  readonly linkEnabled?: boolean;
}

const PARTS_OFF: PartState = { enabled: false, linkEnabled: false };

@Injectable({ providedIn: 'root' })
export class PaperlessService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);
  private readonly auth = inject(AuthService);
  private readonly features = inject(FeatureService);

  /** The answer of `GET /paperless/insert`, read once per session. */
  private partState: Observable<PartState> | null = null;

  /**
   * The right to use the integration while the feature `paperless` is on
   * (spec 002762). The server checks both again.
   */
  canUse(): boolean {
    return this.features.isOn('paperless') && this.auth.can('org.integration.paperless.use');
  }

  /**
   * Whether the part `Aus Paperless einfügen` is on (spec 002512).
   * `false` without the right and after an error. The answer is read once.
   */
  insertOn(): Observable<boolean> {
    return this.parts().pipe(map((state) => state.enabled));
  }

  /**
   * Whether the links with a Paperless end are on: the connection has an address and a
   * token (spec 002762). `false` without the right and after an error. Read once.
   */
  linksOn(): Observable<boolean> {
    return this.parts().pipe(map((state) => state.linkEnabled === true));
  }

  private parts(): Observable<PartState> {
    if (!this.canUse()) return of(PARTS_OFF);
    this.partState ??= this.http
      .get<PartState>(`${this.base}/paperless/insert`, { context: skipLoading() })
      .pipe(
        catchError(() => of(PARTS_OFF)),
        shareReplay(1),
      );
    return this.partState;
  }

  /**
   * GET /paperless/search — at most 20 documents by title and content; without a query the
   * documents that Paperless added last. 503 `paperless_unavailable` when Paperless fails.
   */
  search(query: string): Observable<PaperlessHit[]> {
    return this.http.get<PaperlessHit[]>(`${this.base}/paperless/search`, {
      params: { q: query },
      context: skipLoading(),
    });
  }

  /**
   * POST /meetings/{id}/documents/paperless — copy the PDF version of a document into the
   * protocol of the Sitzung (spec 002528).
   */
  insert(meetingId: Uuid, documentId: number): Observable<PaperlessCopy> {
    return this.http.post<PaperlessCopy>(`${this.base}/meetings/${meetingId}/documents/paperless`, {
      documentId,
    });
  }
}
