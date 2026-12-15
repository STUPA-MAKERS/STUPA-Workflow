import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import { skipLoading } from '@stupa-makers/ui-kit';
import type {
  PublicDecisionPage,
  PublicDecisionRow,
  PublicGremium,
  PublicProtocolDetail,
  PublicProtocolPage,
  PublicProtocolQuery,
  PublicSemester,
} from './public-protocols.models';

/** Build the query of the list and the semester routes. Empty filters stay out. */
export function protocolParams(query: PublicProtocolQuery): HttpParams {
  const q = query.q?.trim();
  const entries: readonly (readonly [string, string])[] = [
    ...(query.gremium ?? []).map((id) => ['gremium', id] as const),
    ...(query.semester ? [['semester', query.semester] as const] : []),
    ...(q ? [['q', q.slice(0, 100)] as const] : []),
    ...(query.limit !== undefined ? [['limit', String(query.limit)] as const] : []),
    ...(query.offset ? [['offset', String(query.offset)] as const] : []),
  ];
  return entries.reduce((params, [key, value]) => params.append(key, value), new HttpParams());
}

/**
 * The public protocol routes (`/api/public/…`, no login). The pages show their own
 * loading state, so no request starts the global loading overlay.
 */
@Injectable({ providedIn: 'root' })
export class PublicProtocolsService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  /** GET /public/committees — the gremien that publish their protocols. */
  gremien(): Observable<PublicGremium[]> {
    return this.http.get<PublicGremium[]>(`${this.base}/public/committees`, {
      context: skipLoading(),
    });
  }

  /** GET /public/protocols — one page of protocols, newest first. */
  list(query: PublicProtocolQuery = {}): Observable<PublicProtocolPage> {
    return this.http.get<PublicProtocolPage>(`${this.base}/public/protocols`, {
      params: protocolParams(query),
      context: skipLoading(),
    });
  }

  /** GET /public/decisions — one page of the public decisions, newest first. */
  decisions(query: PublicProtocolQuery = {}): Observable<PublicDecisionPage> {
    return this.http.get<PublicDecisionPage>(`${this.base}/public/decisions`, {
      params: protocolParams(query),
      context: skipLoading(),
    });
  }

  /** GET /public/protocols/semesters — the semesters with protocols for the filters. */
  semesters(query: PublicProtocolQuery = {}): Observable<PublicSemester[]> {
    return this.http.get<PublicSemester[]>(`${this.base}/public/protocols/semesters`, {
      params: protocolParams({ gremium: query.gremium, q: query.q }),
      context: skipLoading(),
    });
  }

  /** GET /public/decisions/{id} — one public decision (spec 003503). */
  decision(id: string): Observable<PublicDecisionRow> {
    return this.http.get<PublicDecisionRow>(`${this.base}/public/decisions/${encodeURIComponent(id)}`, {
      context: skipLoading(),
    });
  }

  /** GET /public/protocols/{id} — the public version of one protocol. */
  detail(id: string): Observable<PublicProtocolDetail> {
    return this.http.get<PublicProtocolDetail>(
      `${this.base}/public/protocols/${encodeURIComponent(id)}`,
      { context: skipLoading() },
    );
  }

  /** The download link of the public PDF. The API streams it; never a bucket link. */
  pdfUrl(id: string): string {
    return `${this.base}/public/protocols/${encodeURIComponent(id)}/pdf`;
  }

  /** The URL of an image in the public Markdown of a protocol (no login). */
  imageUrl(protocolId: string, imageId: string): string {
    return `${this.base}/public/protocols/${encodeURIComponent(protocolId)}/images/${imageId}`;
  }

  /**
   * The URL of an embedded PDF in the public Markdown of a protocol (no login, spec
   * 000867). Its info route is `<url>/info`.
   */
  documentUrl(protocolId: string, documentId: string): string {
    return `${this.base}/public/protocols/${encodeURIComponent(protocolId)}/documents/${documentId}`;
  }
}
