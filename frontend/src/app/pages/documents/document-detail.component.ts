import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  type DocumentItem,
  type DocumentVersion,
  DocumentsApiService,
} from '@core/api/documents.service';
import type { TodoLinkTarget } from '@core/api/todos.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { dayMonthYear, weekdayDate } from '@shared/date-format';
import {
  type Action,
  ButtonGroupComponent,
  FieldGroupComponent,
  FieldRowComponent,
  ListItemComponent,
  type LoadState,
  type RowMenuSection,
  type ScreenHead,
  RowMenuComponent,
  SectionComponent,
  ToastService,
  downloadBlob,
} from '@stupa-makers/ui-kit';
import { DetailScreenComponent, ScreenBodyDirective } from '@stupa-makers/ui-kit/screens';
import { TodoLinkPickerComponent } from '../../features/todos/link-picker/todo-link-picker.component';
import { TodoLinkedListComponent } from '../../features/todos/linked-list/todo-linked-list.component';
import { pageItemTitle } from '../../layout/page-title.service';
import { DocumentsRefresh } from './documents-refresh';
import {
  ORIGIN_LABEL,
  SIGNATURE_LABEL,
  SIGNATURE_TONE,
  documentTitle,
  sourceLabel,
} from './documents.util';

/** One line of the facts of a document. */
interface Fact {
  readonly label: string;
  readonly value: string;
  readonly mono?: boolean;
  readonly link?: readonly string[];
}

/** The pages of the elements that a source can link to; a kind without a page shows as text. */
const SOURCE_PAGE: Readonly<Record<string, string>> = {
  application: '/applications',
  order: '/orders',
  event: '/events',
};

/**
 * One document in the pane of the tab "Dokumente" (spec 003313): its facts, its versions
 * with their PDFs (spec 003309) and its links. A person with `document.manage` sets the
 * source, makes an earlier version current again and deletes the document.
 */
@Component({
  selector: 'app-document-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    RouterLink,
    ButtonGroupComponent,
    DetailScreenComponent,
    FieldGroupComponent,
    FieldRowComponent,
    ListItemComponent,
    RowMenuComponent,
    ScreenBodyDirective,
    SectionComponent,
    TodoLinkPickerComponent,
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

  protected readonly doc = signal<DocumentItem | null>(null);
  protected readonly versions = signal<readonly DocumentVersion[]>([]);
  private readonly failed = signal(false);
  private readonly busy = signal(false);
  protected readonly picking = signal(false);
  private id = '';

  private readonly t = (key: TranslationKey, params?: Record<string, string | number>): string =>
    this.i18n.translate(key, params);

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
      status: { label: this.t(SIGNATURE_LABEL[doc.signature]), kind: SIGNATURE_TONE[doc.signature] },
      meta: doc.variant ? [{ label: doc.variant }] : [],
      back: null,
    };
  });

  protected readonly actions = computed<readonly Action[]>(() => {
    const doc = this.doc();
    if (!doc) return [];
    const open: Action = {
      key: 'open',
      label: this.t('documents.detail.open'),
      icon: 'ext',
      priority: 'head',
      href: this.api.pdfUrl(doc.id, undefined, true),
    };
    const download: Action = {
      key: 'download',
      label: this.t('documents.detail.download'),
      icon: 'download',
      priority: 'menu',
    };
    if (!doc.canManage) return [open, download];
    return [
      open,
      download,
      { key: 'source', label: this.t('documents.detail.setSource'), icon: 'link', priority: 'menu' },
      {
        key: 'delete',
        label: this.t('action.delete'),
        icon: 'trash',
        kind: 'danger',
        priority: 'menu',
        confirm: {
          title: this.t('documents.delete.title'),
          text: this.t('documents.delete.body', { title: documentTitle(doc) }),
          confirmLabel: this.t('action.delete'),
        },
      },
    ];
  });

  protected readonly facts = computed<readonly Fact[]>(() => {
    const doc = this.doc();
    if (!doc) return [];
    const locale = this.i18n.formatLocale();
    const page = doc.from ? SOURCE_PAGE[doc.from.kind] : undefined;
    const rows: (Fact | null)[] = [
      { label: this.t('documents.field.number'), value: doc.number, mono: true },
      doc.type
        ? { label: this.t('documents.field.type'), value: [doc.type, doc.edition].filter(Boolean).join(' ') }
        : null,
      doc.correspondent ? { label: this.t('documents.field.correspondent'), value: doc.correspondent } : null,
      {
        label: this.t('documents.field.source'),
        value: sourceLabel(doc, this.t) || this.t('documents.page.unassigned'),
        link: page && doc.from ? [page, doc.from.id] : undefined,
      },
      { label: this.t('documents.field.origin'), value: this.t(ORIGIN_LABEL[doc.origin]) },
      { label: this.t('documents.field.updated'), value: weekdayDate(doc.updatedAt, locale, { time: true }) },
    ];
    return rows.filter((row): row is Fact => row !== null);
  });

  constructor() {
    pageItemTitle(() => this.doc()?.number);
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      this.id = params.get('id') ?? '';
      this.doc.set(null);
      this.versions.set([]);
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
      dayMonthYear(version.createdAt, locale),
      this.t(SIGNATURE_LABEL[version.signature]),
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected pdfHref(version: number): string {
    return this.api.pdfUrl(this.id, version, true);
  }

  protected versionMenu(version: DocumentVersion): readonly RowMenuSection[] {
    const canRestore = !!this.doc()?.canManage && !version.current;
    return [
      {
        items: [
          { id: 'download', label: this.t('documents.detail.download'), icon: 'download' },
          ...(canRestore
            ? [{ id: 'restore', label: this.t('documents.version.restore'), icon: 'history' as const }]
            : []),
        ],
      },
    ];
  }

  protected onVersion(version: DocumentVersion, key: string): void {
    if (key === 'download') this.download(version.number);
    else if (key === 'restore') this.restore(version.number);
  }

  protected onAction(key: string): void {
    switch (key) {
      case 'download':
        return this.download();
      case 'source':
        return this.picking.set(true);
      case 'delete':
        return this.remove();
    }
  }

  /** Set the picked element as the source of the document. */
  protected setSource(target: TodoLinkTarget): void {
    this.picking.set(false);
    this.write(() => this.api.update(this.id, { from: { kind: target.kind, id: target.targetId } }));
  }

  private download(version?: number): void {
    const doc = this.doc();
    if (!doc) return;
    const name = `${doc.number}${version ? `_v${version}` : ''}.pdf`;
    this.api.pdf(doc.id, version).subscribe({
      next: (blob) => downloadBlob(blob, name),
      error: () => this.toast.show(this.t('documents.error.download'), 'error'),
    });
  }

  private restore(version: number): void {
    this.write(() => this.api.restore(this.id, version));
  }

  private write(call: () => ReturnType<DocumentsApiService['update']>): void {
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

  private remove(): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.api.remove(this.id).subscribe({
      next: () => {
        this.busy.set(false);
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
