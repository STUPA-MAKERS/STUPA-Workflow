import { ChangeDetectionStrategy, Component, computed, inject, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import {
  DOCUMENT_SEGMENTS,
  type DocumentItem,
  type DocumentSegment,
  DocumentsApiService,
  type FileCheck,
} from '@core/api/documents.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  type Action,
  type FilterDef,
  type ListQuery,
  type ListRow,
  type LoadState,
  ToastService,
  downloadBlob,
} from '@stupa-makers/ui-kit';
import { ListDetailScreenComponent, type ScreenAction, type ScreenSelection } from '@stupa-makers/ui-kit/screens';
import { type BulkCalls, BulkActionsComponent } from '@shared/ui/bulk-actions/bulk-actions.component';
import { DocumentsRefresh } from './documents-refresh';
import { DocumentCheckDialogComponent } from './document-check-dialog.component';
import { DocumentDeleteDialogComponent } from './document-delete-dialog.component';
import { documentRow, documentRowActions, documentTitle } from './documents.util';

/** How many rows one read of the list brings. */
export const DOCUMENTS_PAGE_SIZE = 50;

const SEGMENT_LABEL: Readonly<Record<DocumentSegment, TranslationKey>> = {
  all: 'documents.segment.all',
  forms: 'documents.segment.forms',
  elements: 'documents.segment.elements',
};

const isSegment = (value: unknown): value is DocumentSegment =>
  DOCUMENT_SEGMENTS.includes(value as DocumentSegment);

/** The refusals of an upload that have words of their own. */
const UPLOAD_ERROR: Readonly<Record<string, TranslationKey>> = {
  document_not_recognized: 'documents.error.unreadable',
  document_signature_invalid: 'documents.error.signature',
  document_scan_mixed: 'documents.error.mixed',
  document_scan_too_long: 'documents.error.tooLong',
  document_scan_incomplete: 'documents.error.incomplete',
  payload_too_large: 'documents.error.tooLarge',
  documents_service_unavailable: 'documents.error.service',
};

/** The body of a refused upload. */
interface UploadProblem {
  readonly code?: string;
  readonly errors?: readonly { readonly field?: string }[];
}

/** The page numbers that a refused scan does not show, as a list (spec 003389). */
const absentPages = (problem: UploadProblem | null | undefined): string =>
  (problem?.errors ?? [])
    .map((e) => e.field?.replace(/^pages\./u, '') ?? '')
    .filter(Boolean)
    .join(', ');

/**
 * The tab "Dokumente" (spec 003313): the documents that the person reads, the newest
 * first, as a list with the detail beside it, with a search on the server (spec 003320).
 * The first chip picks the filter: every document, the documents of document forms or the
 * documents of elements. A person with `org.document.manage` makes a document from a document
 * form in the pane (spec 003343) and uploads a PDF: it becomes a version of its document or
 * a new document, and the pane then shows it (spec 003307, 003366). The picked files go to
 * the check first, and the upload is the main action of its dialog (spec 003479). Several selected
 * documents download as one ZIP file or are deleted (spec 003284, 003402). The ⋮ of a row
 * downloads or deletes its document (spec 003404).
 */
@Component({
  selector: 'app-documents-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ListDetailScreenComponent,
    BulkActionsComponent,
    DocumentDeleteDialogComponent,
    DocumentCheckDialogComponent,
  ],
  templateUrl: './documents-page.component.html',
})
export class DocumentsPageComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly refresh = inject(DocumentsRefresh);

  protected readonly canManage = computed(() => this.auth.can('org.document.manage'));

  private readonly documents = signal<readonly DocumentItem[]>([]);
  private readonly total = signal(0);
  private readonly phase = signal<'loading' | 'ready' | 'error'>('loading');
  private readonly segment = signal<DocumentSegment>('all');
  private readonly search = signal('');
  private readonly uploading = signal(false);
  /** The files of the open check and its answer (spec 003479). */
  private checked: readonly File[] = [];
  protected readonly check = signal<FileCheck | null>(null);
  protected readonly upload = signal(false);
  private readonly downloading = signal(false);
  /** The document whose row asks for its delete (spec 003404). */
  protected readonly removing = signal<DocumentItem | null>(null);
  protected readonly removeBusy = signal(false);
  protected readonly removingTitle = computed(() => {
    const doc = this.removing();
    return doc ? documentTitle(doc) : '';
  });
  /** Counts the reads, so an answer of an older segment is dropped. */
  private seq = 0;

  protected readonly filters = computed<readonly FilterDef[]>(() => [
    {
      key: 'segment',
      label: this.i18n.translate('documents.filter.segment'),
      kind: 'single',
      options: DOCUMENT_SEGMENTS.map((value) => ({
        value,
        label: this.i18n.translate(SEGMENT_LABEL[value]),
      })),
      value: 'all',
    },
  ]);

  protected readonly actions = computed<readonly Action[]>(() =>
    this.canManage()
      ? [
          {
            key: 'new',
            label: this.i18n.translate('documents.page.new'),
            icon: 'plus',
            priority: 'fab',
            route: { commands: ['/documents', 'new'] },
          },
          {
            key: 'upload',
            label: this.i18n.translate('documents.page.upload'),
            icon: 'upload',
            priority: 'head',
            busy: this.uploading(),
          },
        ]
      : [
          {
            key: 'upload',
            label: this.i18n.translate('documents.page.check'),
            icon: 'upload',
            priority: 'head',
            busy: this.uploading(),
          },
        ],
  );

  /** The multiple selection: download as one ZIP file, and delete for `org.document.manage` (spec 003284). */
  protected readonly selection = computed<ScreenSelection>(() => ({
    actions: [
      {
        key: 'bulkDownload',
        label: this.i18n.translate('documents.page.download'),
        icon: 'download',
        busy: this.downloading(),
      },
      ...(this.canManage() ? [this.deleteAction()] : []),
    ],
  }));
  private deleteAction(): Action {
    return { key: 'bulkDelete', label: this.i18n.translate('action.delete'), icon: 'trash', kind: 'danger' };
  }
  private readonly bulk = viewChild.required(BulkActionsComponent);
  protected readonly bulkCalls: BulkCalls = { remove: (id) => this.api.remove(id) };

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const t = (key: TranslationKey): string => this.i18n.translate(key);
    const locale = this.i18n.formatLocale();
    const rows = this.documents().map((doc) => ({
      ...documentRow(doc, locale, t),
      actions: documentRowActions(doc, t, this.api.pdfUrl(doc.id)),
      ...(doc.canDelete ? {} : { blocks: ['bulkDelete'] }),
    }));
    switch (this.phase()) {
      case 'loading':
        return rows.length ? { state: 'loading', previous: rows } : { state: 'loading' };
      case 'error':
        return { state: 'error', message: t('documents.page.error'), retry: () => this.load() };
      case 'ready':
        return rows.length
          ? { state: 'ready', data: rows, more: rows.length < this.total() }
          : { state: 'empty', heading: t('documents.page.empty'), icon: 'file' };
    }
  });

  constructor() {
    this.refresh.changed.pipe(takeUntilDestroyed()).subscribe(() => this.load());
  }

  protected onQuery(query: ListQuery): void {
    const wanted = query.filters['segment'];
    this.segment.set(isSegment(wanted) ? wanted : 'all');
    this.search.set(query.search);
    this.load();
  }

  protected onAction({ key, ids }: ScreenAction): void {
    if (key === 'delete') this.removing.set(this.documents().find((d) => d.id === ids?.[0]) ?? null);
    else if (key === 'bulkDownload' && ids?.length) this.downloadMany(ids);
    else if (this.bulk().open(key, ids, this.documents().length)) return;
    else if (key === 'upload') document.querySelector<HTMLInputElement>('[data-testid="documents-upload"]')?.click();
  }

  /** Delete the document of a row; an open detail of it closes (spec 003404). */
  protected remove(): void {
    const doc = this.removing();
    if (!doc || this.removeBusy()) return;
    this.removeBusy.set(true);
    this.api.remove(doc.id).subscribe({
      next: () => {
        this.removeBusy.set(false);
        this.removing.set(null);
        if (this.router.url.split('?')[0] === `/documents/${doc.id}`) {
          void this.router.navigate(['/documents'], { queryParamsHandling: 'preserve' });
        }
        this.refresh.touch();
      },
      error: () => {
        this.removeBusy.set(false);
        this.toast.show(this.i18n.translate('documents.error.delete'), 'error');
      },
    });
  }

  /** Download the current PDFs of the selected documents as one ZIP file (spec 003402). */
  private downloadMany(ids: readonly string[]): void {
    if (this.downloading()) return;
    this.downloading.set(true);
    this.api.downloadMany(ids).subscribe({
      next: (blob) => {
        this.downloading.set(false);
        downloadBlob(blob, 'Dokumente.zip');
      },
      error: () => {
        this.downloading.set(false);
        this.toast.show(this.i18n.translate('documents.error.download'), 'error');
      },
    });
  }

  /** Check the picked PDF or images and show the dialog "Datei prüfen" (spec 003476, 003479). */
  protected pick(input: HTMLInputElement): void {
    const files = Array.from(input.files ?? []);
    if (!files.length || this.uploading()) return;
    this.uploading.set(true);
    this.api.check(files).subscribe({
      next: (check) => {
        this.uploading.set(false);
        this.checked = files;
        this.check.set(check);
      },
      error: (err: { error?: UploadProblem | null }) => this.refused(err),
    });
  }

  /** Close the dialog "Datei prüfen". */
  protected closeCheck(): void {
    this.check.set(null);
    this.checked = [];
  }

  /**
   * Upload the checked files again and open their document (spec 003307, 003382, 003479).
   * The upload reads the files again; a file with the bytes of a version opens its document
   * without a new version (spec 003477).
   */
  protected send(): void {
    const files = this.checked;
    const same = this.check()?.sameFile;
    if (!files.length || this.upload()) return;
    this.upload.set(true);
    this.api.upload(files).subscribe({
      next: ({ document: doc, created }) => {
        this.upload.set(false);
        this.closeCheck();
        if (!same) {
          this.toast.show(
            this.i18n.translate(created ? 'documents.upload.created' : 'documents.upload.replaced'),
            'success',
          );
        }
        this.load();
        void this.router.navigate(['/documents', doc.id]);
      },
      error: (err: { error?: UploadProblem | null }) => {
        this.upload.set(false);
        this.refused(err);
      },
    });
  }

  private refused(err: { error?: UploadProblem | null }): void {
    this.uploading.set(false);
    const key = UPLOAD_ERROR[err.error?.code ?? ''] ?? 'documents.error.upload';
    this.toast.show(this.i18n.translate(key, { pages: absentPages(err.error) }), 'error');
  }

  /** Read the next rows of the segment. */
  protected more(): void {
    this.load(this.documents().length);
  }

  /** Read the segment; `offset` above 0 adds the next rows. */
  protected load(offset = 0): void {
    this.seq += 1;
    const seq = this.seq;
    this.phase.set('loading');
    this.api.page(this.segment(), offset, DOCUMENTS_PAGE_SIZE, this.search()).subscribe({
      next: (page) => {
        if (seq !== this.seq) return;
        this.documents.update((old) => (offset ? [...old, ...page.items] : page.items));
        this.total.set(page.total);
        this.phase.set('ready');
      },
      error: () => {
        if (seq === this.seq) this.phase.set('error');
      },
    });
  }
}
