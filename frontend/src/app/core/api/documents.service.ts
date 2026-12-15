/**
 * The documents of the platform (spec 003302, 003309, 003313, 003320, 003343, 003345,
 * 003359, 003365, 003366) and the page /admin/documents (spec 003311, 003338, 003348,
 * 003354): the list of the tab Dokumente, one document with its versions, the document
 * forms, the make, the empty print, the upload and the assignments.
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { IsoDateTime, Uuid } from '@core/api/models';
import { skipLoading } from '@stupa-makers/ui-kit';
import { httpParams } from './http-params';

/** The filter of the tab: every document, the documents of forms, of elements (spec 003313). */
export type DocumentSegment = 'all' | 'forms' | 'elements';
export const DOCUMENT_SEGMENTS: readonly DocumentSegment[] = ['all', 'forms', 'elements'];

/** The state of the signature of a version (rule 000041 of STUPA-MAKERS/templates). */
export type DocumentSignature = 'signed' | 'valid' | 'invalid' | 'unknown_key' | 'absent';
/** How a version came: made by the platform, or uploaded. */
export type DocumentOrigin = 'generated' | 'uploaded' | 'paperless';

/** The element of a document: a link kind and the id of the element (spec 003303). */
export interface DocumentSource {
  readonly kind: string;
  readonly id: Uuid;
}

/** The ID of the type of a document with the title of the type, as `<title> (<ID>)` (spec 003420). */
export const typeLabel = (title: string | null, key: string | null): string =>
  key ? (title ? `${title} (${key})` : key) : '';

/** One document (spec 003302, 003345). */
export interface DocumentItem {
  readonly id: Uuid;
  readonly number: string;
  readonly format: 'form' | 'minutes';
  readonly type: string | null;
  /** The title that the type of the document has now (spec 003420); else null. */
  readonly typeTitle: string | null;
  readonly edition: string | null;
  readonly title: string | null;
  readonly correspondent: string | null;
  readonly from: DocumentSource | null;
  /** The name of the element, for a person who reads it; else null. */
  readonly fromTitle: string | null;
  readonly variant: string | null;
  readonly current: number;
  readonly origin: DocumentOrigin;
  readonly signature: DocumentSignature;
  /** The Base64 public key that signed the dataset, else null (spec 003474). */
  readonly signerKey?: string | null;
  /** Whether that key is the key of this platform (spec 003475). */
  readonly signerOwn?: boolean;
  readonly date: string;
  readonly createdAt: IsoDateTime;
  readonly updatedAt: IsoDateTime;
  readonly canManage: boolean;
  readonly canDelete: boolean;
}

/** One page of the list. */
export interface DocumentPage {
  readonly items: readonly DocumentItem[];
  readonly total: number;
}

/** One text or choice field of an upload that has a value; no signature field (spec 003332). */
export interface DocumentField {
  readonly label: string;
  readonly kind: 'text' | 'choice';
  readonly value: string | readonly string[];
}

/**
 * One field of a scan that shows handwriting (spec 003388). `index` names its image; a
 * signature field is in the list too.
 */
export interface DocumentScanField {
  readonly index: number;
  readonly label: string;
  readonly kind: 'text' | 'choice' | 'signature';
  readonly page: number;
  readonly value: string | readonly string[] | null;
  readonly image: boolean;
}

/** The state of the examination of a scan (spec 003384). */
export type DocumentScanState = 'pending' | 'done' | 'failed' | 'unreadable';

/** One page of a scan: its page number in the document and its alignment (spec 003383). */
export interface DocumentPage {
  readonly page: number | null;
  readonly aligned: boolean;
}

/** One version of a document (spec 003309, 003345). */
export interface DocumentVersion {
  readonly number: number;
  readonly origin: DocumentOrigin;
  readonly size: number;
  readonly signature: DocumentSignature;
  /** The Base64 public key that signed the dataset, else null (spec 003474). */
  readonly signerKey?: string | null;
  /** Whether that key is the key of this platform (spec 003475). */
  readonly signerOwn?: boolean;
  readonly edition: string | null;
  readonly readSource: 'attachment' | 'markers' | 'none' | null;
  readonly readDate: string | null;
  readonly fields: readonly DocumentField[];
  /** The version that the printed copy of an upload shows (spec 003307). */
  readonly printedVersion: number | null;
  /** The page number and the alignment of each page of a scan (spec 003383). */
  readonly pages: readonly DocumentPage[];
  /** The state of the examination of a scan, else null (spec 003384). */
  readonly scanState: DocumentScanState | null;
  /** The fields of a scan that show handwriting (spec 003388). */
  readonly scanFields: readonly DocumentScanField[];
  readonly createdBy: string | null;
  readonly createdAt: IsoDateTime;
  readonly current: boolean;
  /** The Paperless document of a version from the scan import, else null (spec 003469). */
  readonly paperlessId?: number | null;
  /** Its address in Paperless, with the address for links (spec 002844); else null. */
  readonly paperlessUrl?: string | null;
}

/** The kind of a value of a row of `fields` (rules 000058 to 000070 of templates). */
export type ValueKindName =
  | 'text'
  | 'boxes'
  | 'date'
  | 'iban'
  | 'bic'
  | 'student-id'
  | 'amount'
  | 'choice'
  | 'markdown'
  | 'element';
export const VALUE_KINDS: readonly ValueKindName[] = [
  'text',
  'boxes',
  'date',
  'iban',
  'bic',
  'student-id',
  'amount',
  'choice',
  'markdown',
  'element',
];

/**
 * The kinds of elements that a row `element` can name: the link kinds of the platform
 * without the outside systems and the web addresses (spec 003425).
 */
export type ElementKind =
  | 'application'
  | 'meeting'
  | 'agenda_item'
  | 'protocol'
  | 'vote'
  | 'appointment'
  | 'gremium'
  | 'invoice'
  | 'expense'
  | 'order'
  | 'event'
  | 'budget'
  | 'plan_version'
  | 'todo'
  | 'document';
export const ELEMENT_KINDS: readonly ElementKind[] = [
  'application',
  'meeting',
  'agenda_item',
  'protocol',
  'vote',
  'appointment',
  'gremium',
  'invoice',
  'expense',
  'order',
  'event',
  'budget',
  'plan_version',
  'todo',
  'document',
];

/** The format of a text value (spec 003423). */
export type FormatKind = 'email' | 'url' | 'number' | 'phone' | 'pattern';
export const FORMAT_KINDS: readonly FormatKind[] = ['email', 'url', 'number', 'phone', 'pattern'];

/** A format with the regular expression and the error text of the kind `pattern`. */
export interface ValueFormat {
  readonly kind: FormatKind;
  readonly pattern?: string | null;
  readonly error?: string | null;
}

/** The value kind of a row with its settings (spec 003340). */
export interface ValueKind {
  readonly kind: ValueKindName;
  readonly groups?: readonly number[] | null;
  readonly between?: string | null;
  readonly after?: string | null;
  readonly options?: readonly string[] | null;
  /** The kinds of elements of the kind `element` (spec 003425). */
  readonly kinds?: readonly ElementKind[] | null;
}

/** One row of a section `fields` (spec 003340, 003423, 003424). */
export interface FieldRowDef {
  readonly label: string;
  readonly value?: ValueKind;
  readonly required?: boolean;
  readonly format?: ValueFormat | null;
}

/** The kind of a section of the form language (rules 000054 to 000057). */
export type SectionKind = 'fields' | 'table' | 'sums' | 'text';
export const SECTION_KINDS: readonly SectionKind[] = ['fields', 'table', 'sums', 'text'];

/** One section of a document form (spec 003340). */
export interface FormSectionDef {
  readonly kind: SectionKind;
  readonly title?: string | null;
  readonly rows?: readonly FieldRowDef[] | null;
  readonly columns?:
    | readonly {
        readonly label: string;
        readonly align?: 'left' | 'right' | null;
        readonly width?: number | null;
        readonly format?: ValueFormat | null;
      }[]
    | null;
  readonly total?: string | null;
  readonly emptyRows?: number;
  readonly sums?:
    | readonly {
        readonly label: string;
        readonly style?: 'row' | 'result' | 'total' | null;
        readonly format?: ValueFormat | null;
      }[]
    | null;
  readonly body?: string | null;
}

/** A signature field of a document form (spec 003341). */
export interface SignatureDef {
  readonly role: string;
  readonly statement?: string | null;
}

/** The content of a document form: its sections and signature fields. */
export interface FormContent {
  readonly sections: readonly FormSectionDef[];
  readonly signatures: readonly SignatureDef[];
}

/** One document form (spec 003338, 003339). */
export interface DocumentForm {
  readonly id: Uuid;
  readonly key: string;
  readonly edition: string;
  readonly title: string;
  readonly content: FormContent;
  readonly active: boolean;
  readonly revision: number;
  readonly updatedAt: IsoDateTime;
}

/** The values of a document form that an admin saves. */
export interface DocumentFormChange {
  readonly key: string;
  readonly edition: string;
  readonly title: string;
  readonly content: FormContent;
}

/**
 * The typed values of a dialog (spec 003344): one entry for each section, in the sequence
 * of the form, and the names of the signature fields.
 */
export interface DocumentValues {
  readonly sections: readonly (
    | { readonly values: readonly unknown[] }
    | { readonly rows: readonly (readonly (string | null)[])[]; readonly total?: string | null }
    | Readonly<Record<string, never>>
  )[];
  readonly signatures: readonly (string | null)[];
}

/** A document that the check of a file found; the facts are null without the read right (spec 003476). */
export interface FileCheckHit {
  readonly id: Uuid | null;
  readonly number: string | null;
  readonly title: string | null;
  /** The version with the same bytes, else null. */
  readonly version: number | null;
}

/** What the platform knows about a file; nothing is stored (spec 003476). */
export interface FileCheck {
  readonly signature: Exclude<DocumentSignature, 'signed'>;
  readonly signer: { readonly name: string; readonly key: string | null; readonly own: boolean } | null;
  readonly sameFile: FileCheckHit | null;
  readonly document: FileCheckHit | null;
  readonly type: { readonly key: string | null; readonly title: string | null; readonly edition: string | null } | null;
  readonly possible: boolean;
  readonly refusal: string | null;
}

/** The answer of an upload: the document and whether the upload made it. */
export interface DocumentUpload {
  readonly document: DocumentItem;
  readonly created: boolean;
}

/** A fact of the first page of a protocol (spec 003349). */
export type ProtocolFact =
  | 'gremium'
  | 'date'
  | 'time'
  | 'duration'
  | 'kind'
  | 'form'
  | 'place'
  | 'keepers'
  | 'quorum'
  | 'present'
  | 'excused'
  | 'absent'
  | 'guests';
export const PROTOCOL_FACTS: readonly ProtocolFact[] = [
  'gremium',
  'date',
  'time',
  'duration',
  'kind',
  'form',
  'place',
  'keepers',
  'quorum',
  'present',
  'excused',
  'absent',
  'guests',
];

/** The first page and the signature fields of the protocol (spec 003349, 003350). */
export interface ProtocolContent {
  readonly sections: readonly {
    readonly title?: string | null;
    readonly rows: readonly { readonly label: string; readonly fact: ProtocolFact }[];
  }[];
  readonly signatures: readonly {
    readonly role: string;
    readonly statement?: string | null;
    readonly signer: 'keepers' | 'chair' | 'none';
  }[];
}

/** The assignment of an Antragsart, of the protocol or of the plan (spec 003311). */
export interface DocumentAssignment {
  readonly typeId: Uuid;
  readonly kind: 'application' | 'protocol' | 'plan';
  readonly applicationTypeId: Uuid | null;
  readonly name: string | null;
  readonly key: string | null;
  readonly edition: string | null;
  readonly title: string | null;
  readonly protocol: ProtocolContent | null;
  readonly revision: number;
}

/** The values of an assignment; three nulls remove it. */
export interface AssignmentChange {
  readonly key: string | null;
  readonly edition: string | null;
  readonly title: string | null;
  readonly protocol?: ProtocolContent | null;
}

/** A refusal of the server on a document call: its code and the errors of its fields. */
export interface DocumentRefusal {
  readonly error?: {
    readonly code?: string;
    readonly errors?: readonly { readonly field: string; readonly msg: string }[];
  } | null;
}

@Injectable({ providedIn: 'root' })
export class DocumentsApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  /** The documents that the person reads, the newest first (spec 003313, 003320). */
  page(segment: DocumentSegment, offset = 0, limit = 50, q = ''): Observable<DocumentPage> {
    return this.http.get<DocumentPage>(`${this.base}/documents`, {
      params: httpParams({ segment, offset, limit, q: q.trim() || undefined }),
      context: skipLoading(),
    });
  }

  /** One document. */
  get(id: Uuid): Observable<DocumentItem> {
    return this.http.get<DocumentItem>(`${this.base}/documents/${id}`, { context: skipLoading() });
  }

  /** The versions of a document, the newest first (spec 003309). */
  versions(id: Uuid): Observable<readonly DocumentVersion[]> {
    return this.http.get<readonly DocumentVersion[]>(`${this.base}/documents/${id}/versions`, {
      context: skipLoading(),
    });
  }

  /** The address of the image of a field of a scan (spec 003388). */
  fieldImageUrl(id: Uuid, version: number, index: number): string {
    return `${this.base}/documents/${id}/versions/${version}/fields/${index}/image`;
  }

  /** The address of the PDF of a version; the current one without `version`. */
  pdfUrl(id: Uuid, version?: number, inline = false): string {
    const query = [
      version === undefined ? '' : `version=${version}`,
      inline ? 'inline=true' : '',
    ].filter(Boolean);
    return `${this.base}/documents/${id}/pdf${query.length ? `?${query.join('&')}` : ''}`;
  }

  /** The active document forms that the tab offers (spec 003343). */
  forms(): Observable<readonly DocumentForm[]> {
    return this.http.get<readonly DocumentForm[]>(`${this.base}/documents/forms`, {
      context: skipLoading(),
    });
  }

  /** Make a document from a document form (spec 003343). */
  create(formId: Uuid, values: DocumentValues): Observable<DocumentItem> {
    return this.http.post<DocumentItem>(`${this.base}/documents`, { formId, values });
  }

  /** Print a document form with the typed values for filling by hand; nothing is stored (spec 003365). */
  printForHand(formId: Uuid, values: DocumentValues): Observable<Blob> {
    return this.http.post(
      `${this.base}/documents/forms/${formId}/print`,
      { values },
      { responseType: 'blob' },
    );
  }

  /**
   * Upload one PDF or 1 to 20 images of one printed copy: a version of its document or a new
   * document (spec 003307, 003366, 003382).
   */
  upload(files: readonly File[]): Observable<DocumentUpload> {
    const body = new FormData();
    files.forEach((file) => body.append('file', file, file.name));
    return this.http.post<DocumentUpload>(`${this.base}/documents/upload`, body);
  }

  /** Check one PDF or 1 to 20 images without storing them (spec 003476). */
  check(files: readonly File[]): Observable<FileCheck> {
    const body = new FormData();
    files.forEach((file) => body.append('file', file, file.name));
    return this.http.post<FileCheck>(`${this.base}/documents/check`, body);
  }

  /** Make an earlier version the current one again (spec 003309). */
  restore(id: Uuid, version: number): Observable<DocumentItem> {
    return this.http.post<DocumentItem>(
      `${this.base}/documents/${id}/versions/${version}/restore`,
      {},
    );
  }

  /** Change the title of a document (spec 003324). */
  rename(id: Uuid, title: string): Observable<DocumentItem> {
    return this.http.patch<DocumentItem>(`${this.base}/documents/${id}`, { title });
  }

  /** The current PDFs of 1 to 50 documents as one ZIP file (spec 003402). */
  downloadMany(ids: readonly Uuid[]): Observable<Blob> {
    return this.http.post(`${this.base}/documents/download`, { ids }, { responseType: 'blob' });
  }

  /** Delete a document without an element (spec 003359). */
  remove(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/documents/${id}`);
  }

  /** Each document form that is not deleted (spec 003338). */
  adminForms(): Observable<readonly DocumentForm[]> {
    return this.http.get<readonly DocumentForm[]>(`${this.base}/admin/documents/forms`, {
      context: skipLoading(),
    });
  }

  /** One document form. */
  adminForm(id: Uuid): Observable<DocumentForm> {
    return this.http.get<DocumentForm>(`${this.base}/admin/documents/forms/${id}`, {
      context: skipLoading(),
    });
  }

  /** Make a document form (spec 003338, 003368). */
  createForm(change: DocumentFormChange): Observable<DocumentForm> {
    return this.http.post<DocumentForm>(`${this.base}/admin/documents/forms`, change);
  }

  /** Save a document form; only a change makes a revision (spec 003369). */
  saveForm(id: Uuid, change: DocumentFormChange): Observable<DocumentForm> {
    return this.http.put<DocumentForm>(`${this.base}/admin/documents/forms/${id}`, change);
  }

  /** Switch a document form active or not active (spec 003338). */
  setFormActive(id: Uuid, active: boolean): Observable<DocumentForm> {
    return this.http.put<DocumentForm>(`${this.base}/admin/documents/forms/${id}/active`, {
      active,
    });
  }

  /** Delete a document form; its documents stay (spec 003372). */
  deleteForm(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/admin/documents/forms/${id}`);
  }

  /** The assignments of the Antragsarten, of the protocol and of the plan (spec 003311). */
  assignments(): Observable<readonly DocumentAssignment[]> {
    return this.http.get<readonly DocumentAssignment[]>(
      `${this.base}/admin/documents/assignments`,
      { context: skipLoading() },
    );
  }

  /** Save one assignment (spec 003311, 003348, 003354). */
  saveAssignment(typeId: Uuid, change: AssignmentChange): Observable<DocumentAssignment> {
    return this.http.put<DocumentAssignment>(
      `${this.base}/admin/documents/assignments/${typeId}`,
      change,
    );
  }
}
