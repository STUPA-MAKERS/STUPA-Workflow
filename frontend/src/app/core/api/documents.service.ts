/**
 * The documents of the document service (spec 003305, 003306, 003307, 003309, 003310,
 * 003311, 003313): the list of the tab Dokumente, one document with its versions, the
 * catalog of the types, the make, the upload, and the mappings of the admin page.
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { IsoDateTime, Uuid } from '@core/api/models';
import { skipLoading } from '@stupa-makers/ui-kit';
import { httpParams } from './http-params';

/** A segment of the tab: every document, or those without a source (spec 003308). */
export type DocumentSegment = 'all' | 'unassigned';
export const DOCUMENT_SEGMENTS: readonly DocumentSegment[] = ['all', 'unassigned'];

/** The state of the signature of a version (rule 000041 of templates). */
export type DocumentSignature = 'valid' | 'invalid' | 'unknown_key' | 'absent';
/** How a version came: made by the service, or uploaded. */
export type DocumentOrigin = 'generated' | 'uploaded';

/** The source of a document: a link kind and the id of the element (spec 003303). */
export interface DocumentSource {
  readonly kind: string;
  readonly id: Uuid;
}

/** One document. */
export interface DocumentItem {
  readonly id: Uuid;
  readonly number: string;
  readonly type: string | null;
  readonly edition: string | null;
  readonly title: string | null;
  readonly correspondent: string | null;
  readonly from: DocumentSource | null;
  readonly variant: string | null;
  readonly current: number;
  readonly origin: DocumentOrigin;
  readonly signature: DocumentSignature;
  readonly createdAt: IsoDateTime;
  readonly updatedAt: IsoDateTime;
  readonly canManage: boolean;
}

/** One page of the list. */
export interface DocumentPage {
  readonly items: readonly DocumentItem[];
  readonly total: number;
}

/** One version of a document (spec 003309). */
export interface DocumentVersion {
  readonly number: number;
  readonly origin: DocumentOrigin;
  readonly size: number;
  readonly signature: DocumentSignature;
  readonly readSource: 'attachment' | 'markers' | 'none' | null;
  readonly readDate: string | null;
  readonly createdAt: IsoDateTime;
  readonly current: boolean;
}

/** A JSON schema of the service, as it sends it. */
export type JsonSchema = Readonly<Record<string, unknown>>;

/** One edition of a type of the catalog. */
export interface CatalogEdition {
  readonly version: string;
  readonly schema: JsonSchema;
  /** The recommended content of the edition, read by the server; null without one. */
  readonly form?: RecommendedForm | null;
}

/** The kind of a value of a data field (rule 000058, 000060 of STUPA-MAKERS/templates). */
export type ValueKind = 'text' | 'date' | 'iban' | 'bic' | 'student-id' | 'amount';

/** One section of the recommended content of a type (spec 003310, 003313). */
export interface RecommendedSection {
  readonly kind: 'fields' | 'table' | 'sums' | 'text';
  readonly title: string | null;
  readonly fields: readonly { readonly label: string; readonly kind: ValueKind }[];
  readonly columns: readonly {
    readonly key: string;
    readonly label: string;
    readonly align?: string;
    readonly width?: number;
  }[];
  readonly total: string | null;
  readonly rows: readonly { readonly label: string; readonly style: string | null }[];
}

/** The recommended content of an edition: its sections, signatures and slots. */
export interface RecommendedForm {
  readonly sections: readonly RecommendedSection[];
  readonly signatures: readonly { readonly role: string; readonly statement: string | null }[];
  readonly slots: readonly string[];
}

/** One type of the catalog (spec 003305). */
export interface CatalogType {
  readonly type: string;
  readonly title: string;
  readonly newest: string;
  readonly editions: readonly CatalogEdition[];
}

/** The catalog of the service. */
export interface DocumentCatalog {
  readonly types: readonly CatalogType[];
  readonly fallbackSchema: JsonSchema | null;
}

/** The fields of a new document. */
export interface DocumentCreate {
  readonly type: string;
  readonly edition: string;
  /** The values of the slots of the recommended content; the server builds `data`. */
  readonly values?: Readonly<Record<string, unknown>>;
  readonly data?: Readonly<Record<string, unknown>>;
  readonly title?: string | null;
  readonly from?: DocumentSource | null;
}

/** The answer of an upload: the document and whether the upload made it. */
export interface DocumentUpload {
  readonly document: DocumentItem;
  readonly created: boolean;
}

/** The `data` that the mappings read from an Antrag (spec 003312). */
export interface DocumentPrefill {
  readonly type: string;
  readonly edition: string;
  readonly values: Readonly<Record<string, unknown>>;
  readonly data: Readonly<Record<string, unknown>>;
}

/** The kind of source element of a mapping; the Antrag first (spec 003312). */
export type MappingSource = 'application';

/** One mapping of a type, or of the form of an Antragsart (spec 003310, 003311). */
export interface DocumentMapping {
  readonly id: Uuid;
  readonly type: string;
  readonly edition: string;
  readonly sourceKind: MappingSource;
  readonly applicationTypeId: Uuid | null;
  /** The JsonLogic expression of each field, by the dot path of the field. */
  readonly fields: Readonly<Record<string, unknown>>;
  readonly updatedAt: IsoDateTime;
}

/** The fields of a stored mapping. */
export interface MappingChange {
  readonly type: string;
  readonly edition: string;
  readonly fields: Readonly<Record<string, unknown>>;
}

@Injectable({ providedIn: 'root' })
export class DocumentsApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  /** The documents that the person reads, the newest first (spec 003313). */
  page(segment: DocumentSegment, offset = 0, limit = 50, q = ''): Observable<DocumentPage> {
    return this.http.get<DocumentPage>(`${this.base}/documents`, {
      params: httpParams({ segment, offset, limit, q: q.trim() || undefined }),
      context: skipLoading(),
    });
  }

  /** One document by its id or its number. */
  get(ref: string): Observable<DocumentItem> {
    return this.http.get<DocumentItem>(`${this.base}/documents/${ref}`, { context: skipLoading() });
  }

  /** The versions of a document, the newest first (spec 003309). */
  versions(id: Uuid): Observable<readonly DocumentVersion[]> {
    return this.http.get<readonly DocumentVersion[]>(`${this.base}/documents/${id}/versions`, {
      context: skipLoading(),
    });
  }

  /** The address of the PDF of a version; the current one without `version`. */
  pdfUrl(id: Uuid, version?: number, inline = false): string {
    const query = [
      version === undefined ? '' : `version=${version}`,
      inline ? 'inline=true' : '',
    ].filter(Boolean);
    return `${this.base}/documents/${id}/pdf${query.length ? `?${query.join('&')}` : ''}`;
  }

  /** The PDF of a version as a file. */
  pdf(id: Uuid, version?: number): Observable<Blob> {
    return this.http.get(`${this.base}/documents/${id}/pdf`, {
      params: httpParams({ version }),
      responseType: 'blob',
    });
  }

  /** The types of the service with their schemas (spec 003305). */
  catalog(): Observable<DocumentCatalog> {
    return this.http.get<DocumentCatalog>(`${this.base}/documents/catalog`, {
      context: skipLoading(),
    });
  }

  /** Make a document through the service (spec 003306). */
  create(body: DocumentCreate): Observable<DocumentItem> {
    return this.http.post<DocumentItem>(`${this.base}/documents`, body);
  }

  /** Upload a PDF: it replaces its document or becomes a new one (spec 003307, 003308). */
  upload(file: File): Observable<DocumentUpload> {
    const body = new FormData();
    body.append('file', file, file.name);
    return this.http.post<DocumentUpload>(`${this.base}/documents/upload`, body);
  }

  /** Make an earlier version the current one again (spec 003309). */
  restore(id: Uuid, version: number): Observable<DocumentItem> {
    return this.http.post<DocumentItem>(
      `${this.base}/documents/${id}/versions/${version}/restore`,
      {},
    );
  }

  /** Set the title or the source of a document. */
  update(
    id: Uuid,
    body: { readonly title?: string | null; readonly from?: DocumentSource | null },
  ): Observable<DocumentItem> {
    return this.http.patch<DocumentItem>(`${this.base}/documents/${id}`, body);
  }

  /** Delete a document with its versions. */
  remove(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/documents/${id}`);
  }

  /** The `data` of a type that the mappings read from an Antrag (spec 003312). */
  prefill(applicationId: Uuid, type: string, edition: string): Observable<DocumentPrefill> {
    return this.http.get<DocumentPrefill>(
      `${this.base}/applications/${applicationId}/documents/prefill`,
      { params: httpParams({ type, edition }), context: skipLoading() },
    );
  }

  /** Each mapping of the admin page (spec 003310). */
  mappings(): Observable<readonly DocumentMapping[]> {
    return this.http.get<readonly DocumentMapping[]>(`${this.base}/admin/documents/mappings`, {
      context: skipLoading(),
    });
  }

  /** Store the mapping of a type and edition (spec 003310). */
  putTypeMapping(change: MappingChange): Observable<DocumentMapping> {
    return this.http.put<DocumentMapping>(`${this.base}/admin/documents/mappings/types`, {
      ...change,
      sourceKind: 'application',
    });
  }

  /** Store the document type of the form of an Antragsart and its mapping (spec 003311). */
  putFormMapping(applicationTypeId: Uuid, change: MappingChange): Observable<DocumentMapping> {
    return this.http.put<DocumentMapping>(
      `${this.base}/admin/documents/mappings/forms/${applicationTypeId}`,
      change,
    );
  }

  /** Delete a mapping; a form without one makes the fallback document again. */
  removeMapping(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/admin/documents/mappings/${id}`);
  }
}
