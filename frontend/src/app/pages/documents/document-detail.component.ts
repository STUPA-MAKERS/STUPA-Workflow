import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  type DocumentField,
  type DocumentItem,
  DocumentsApiService,
  type DocumentScanField,
  type DocumentVersion,
  typeLabel,
} from '@core/api/documents.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { dayMonthYear, weekdayDate } from '@shared/date-format';
import { FileOpenService } from '@shared/viewer/file-open.service';
import {
  type Action,
  ButtonGroupComponent,
  FieldGroupComponent,
  FieldRowComponent,
  ButtonComponent,
  IconComponent,
  InlineEditComponent,
  ListItemComponent,
  type LoadState,
  type RowMenuSection,
  type ScreenHead,
  RowMenuComponent,
  SectionComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { DetailScreenComponent, ScreenBodyDirective } from '@stupa-makers/ui-kit/screens';
import { TodoLinkedListComponent } from '../../features/todos/linked-list/todo-linked-list.component';
import { pageItemTitle } from '../../layout/page-title.service';
import { DocumentDeleteDialogComponent } from './document-delete-dialog.component';
import { DocumentsRefresh } from './documents-refresh';
import {
  ORIGIN_LABEL,
  READ_SOURCE_LABEL,
  documentActions,
  documentTitle,
  sourceLabel,
  signatureStatus,
  sourcePage,
} from './documents.util';

/** One line of the facts of a document. */
interface Fact {
  readonly key: string;
  readonly label: string;
  readonly value: string;
  readonly mono?: boolean;
  readonly link?: readonly string[];
}

/**
 * One document in the pane of the tab "Dokumente" (spec 003345): its facts, the element of
 * a document of an element as a link, its versions with their PDFs in the file viewer of
 * the kit (spec 003309) and its links (spec 003360). Each version shows the edition of its
 * revision (spec 003373), an upload also the source of the read. The fields of the current
 * version show in a section of their own (spec 003332, 003345, 003388). A person with `org.document.manage` changes the title (spec 003324), makes
 * an earlier version current again and deletes a document without an element
 * (spec 003359).
 */
@Component({
  selector: 'app-document-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DocumentDeleteDialogComponent,
    TranslatePipe,
    RouterLink,
    ButtonGroupComponent,
    DetailScreenComponent,
    FieldGroupComponent,
    FieldRowComponent,
    ButtonComponent,
    IconComponent,
    InlineEditComponent,
    ListItemComponent,
    RowMenuComponent,
    ScreenBodyDirective,
    SectionComponent,
    TodoLinkedListComponent,
  ],
  templateUrl: './document-detail.component.html',
})
export class DocumentDetailComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly refresh = inject(DocumentsRefresh);
  private readonly files = inject(FileOpenService);

  protected readonly doc = signal<DocumentItem | null>(null);
  protected readonly versions = signal<readonly DocumentVersion[]>([]);
  private readonly failed = signal(false);
  protected readonly busy = signal(false);
  protected readonly renaming = signal(false);
  protected readonly deleting = signal(false);
  protected readonly draft = signal('');
  private id = '';

  private readonly t = (key: TranslationKey, params?: Record<string, string | number>): string =>
    this.i18n.translate(key, params);

  /** The current version when it has fields: they show in a section of their own (spec 003345). */
  protected readonly shownFields = computed(() => {
    const version = this.versions().find((v) => v.current);
    return version && version.fields.length + version.scanFields.length > 0 ? { version } : null;
  });

  protected readonly title = computed(() => {
    const doc = this.doc();
    return doc ? documentTitle(doc) : '';
  });

  protected readonly state = computed<LoadState<DocumentItem>>(() => {
    const doc = this.doc();
    if (doc) return { state: 'ready', data: doc };
    return this.failed()
      ? { state: 'error', message: this.t('documents.error.load'), retry: () => this.load() }
      : { state: 'loading' };
  });

  protected readonly head = computed<ScreenHead>(() => {
    const doc = this.doc();
    if (!doc) return { title: this.t('nav.documents'), back: null };
    return {
      title: documentTitle(doc),
      kicker: doc.number,
      status: signatureStatus(doc.signature, doc.signerKey, doc.signerOwn, this.t),
      back: null,
    };
  });

  protected readonly actions = computed<readonly Action[]>(() => {
    const doc = this.doc();
    return doc ? documentActions(doc, this.t, this.api.pdfUrl(doc.id)) : [];
  });

  protected readonly facts = computed<readonly Fact[]>(() => {
    const doc = this.doc();
    if (!doc) return [];
    const locale = this.i18n.formatLocale();
    const page = sourcePage(doc);
    // A document of an element has the name of its element as title (spec 003324); a migrated
    // one gets it only at its next render, so the name of the element stands in until then.
    const title = doc.title || (doc.from ? doc.fromTitle : '') || '';
    const rows: readonly (Fact | null)[] = [
      { key: 'number', label: this.t('documents.field.number'), value: doc.number, mono: true },
      title ? { key: 'title', label: this.t('documents.field.title'), value: title } : null,
      doc.type
        ? { key: 'type', label: this.t('documents.field.type'), value: typeLabel(doc.typeTitle, doc.type) }
        : null,
      doc.edition
        ? { key: 'edition', label: this.t('documents.field.edition'), value: doc.edition }
        : null,
      doc.correspondent
        ? {
            key: 'correspondent',
            label: this.t('documents.field.correspondent'),
            value: doc.correspondent,
          }
        : null,
      { key: 'date', label: this.t('documents.field.date'), value: dayMonthYear(doc.date, locale) },
      doc.from
        ? {
            key: 'from',
            label: this.t('documents.field.source'),
            value: doc.fromTitle ?? sourceLabel(doc, this.t),
            link: doc.fromTitle ? page : undefined,
          }
        : null,
    ];
    return rows.filter((row): row is Fact => row !== null);
  });

  constructor() {
    pageItemTitle(() => this.doc()?.number);
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      this.id = params.get('id') ?? '';
      this.doc.set(null);
      this.versions.set([]);
      this.renaming.set(false);
      this.load();
    });
  }

  protected versionTitle(version: DocumentVersion): string {
    return this.t(version.current ? 'documents.version.current' : 'documents.version.title', {
      n: version.number,
    });
  }

  protected versionSub(version: DocumentVersion): string {
    const locale = this.i18n.formatLocale();
    return [
      this.t(ORIGIN_LABEL[version.origin]),
      version.createdBy ?? '',
      weekdayDate(version.createdAt, locale, { time: true }),
      signatureStatus(version.signature, version.signerKey, version.signerOwn, this.t).label,
      version.edition ? this.t('documents.version.edition', { edition: version.edition }) : '',
      version.readSource ? this.t(READ_SOURCE_LABEL[version.readSource]) : '',
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected fieldValue(field: DocumentField | DocumentScanField): string {
    return typeof field.value === 'string' ? field.value : (field.value ?? []).join(', ');
  }

  /** The image of a filled field of a scan opens in the file viewer of the kit (spec 003388). */
  protected openFieldImage(version: number, field: DocumentScanField): void {
    this.files.open({
      name: field.label,
      url: this.api.fieldImageUrl(this.id, version, field.index),
      mime: 'image/png',
      kind: 'image',
    });
  }

  protected pdfHref(version: number): string {
    return this.api.pdfUrl(this.id, version);
  }

  /** A click on a version opens its PDF in the file viewer of the kit. */
  protected openVersion(event: MouseEvent, version: number): void {
    if ((event.target as Element | null)?.closest('app-row-menu')) return;
    this.files.click(event, this.file(version));
  }

  protected versionMenu(version: DocumentVersion): readonly RowMenuSection[] {
    const canRestore = !!this.doc()?.canManage && !version.current;
    return [
      {
        items: [
          { id: 'open', label: this.t('documents.detail.open'), icon: 'ext' },
          ...(canRestore
            ? [{ id: 'restore', label: this.t('documents.version.restore'), icon: 'history' as const }]
            : []),
          ...(version.paperlessUrl
            ? [{ id: 'paperless', label: this.t('documents.version.paperless'), icon: 'ext' as const }]
            : []),
        ],
      },
    ];
  }

  protected onVersion(version: DocumentVersion, key: string): void {
    switch (key) {
      case 'open':
        return this.files.open(this.file(version.number));
      case 'restore':
        return this.write(() => this.api.restore(this.id, version.number));
      case 'paperless':
        if (version.paperlessUrl) window.open(version.paperlessUrl, '_blank', 'noopener');
        return;
    }
  }

  protected onAction(key: string): void {
    switch (key) {
      case 'open':
        return this.files.open(this.file());
      case 'rename':
        this.draft.set(this.doc()?.title ?? '');
        return this.renaming.set(true);
      case 'delete':
        return this.deleting.set(true);
    }
  }

  /** Store the typed title; an empty or unchanged title changes nothing. */
  protected rename(): void {
    if (!this.renaming()) return;
    this.renaming.set(false);
    const title = this.draft().trim();
    if (!title || title === this.doc()?.title) return;
    this.write(() => this.api.rename(this.id, title));
  }

  private file(version?: number): { readonly name: string; readonly url: string; readonly mime: string } {
    const doc = this.doc();
    const name = `${doc?.number ?? 'document'}${version ? `_v${version}` : ''}.pdf`;
    return { name, url: this.api.pdfUrl(this.id, version), mime: 'application/pdf' };
  }

  private write(call: () => ReturnType<DocumentsApiService['rename']>): void {
    if (this.busy()) return;
    this.busy.set(true);
    call().subscribe({
      next: (doc) => {
        this.busy.set(false);
        this.doc.set(doc);
        this.loadVersions();
        this.refresh.touch();
      },
      error: () => {
        this.busy.set(false);
        this.toast.show(this.t('documents.error.save'), 'error');
      },
    });
  }

  protected remove(): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.api.remove(this.id).subscribe({
      next: () => {
        this.busy.set(false);
        this.deleting.set(false);
        this.refresh.touch();
        void this.router.navigate(['/documents'], { queryParamsHandling: 'preserve' });
      },
      error: () => {
        this.busy.set(false);
        this.toast.show(this.t('documents.error.delete'), 'error');
      },
    });
  }

  private load(): void {
    const id = this.id;
    this.failed.set(false);
    this.api.get(id).subscribe({
      next: (doc) => {
        if (id !== this.id) return;
        this.doc.set(doc);
        this.loadVersions();
      },
      error: () => {
        if (id === this.id) this.failed.set(true);
      },
    });
  }

  private loadVersions(): void {
    const id = this.id;
    this.api.versions(id).subscribe({
      next: (versions) => id === this.id && this.versions.set(versions),
      error: () => undefined,
    });
  }
}
