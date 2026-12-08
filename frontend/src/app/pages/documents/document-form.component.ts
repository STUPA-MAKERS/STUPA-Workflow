import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import {
  type CatalogType,
  type DocumentSource,
  DocumentsApiService,
} from '@core/api/documents.service';
import type { TodoLinkTarget } from '@core/api/todos.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  ChipComponent,
  FieldRowComponent,
  type FormDef,
  IconComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { FormScreenComponent, FormSlotDirective, type FormValue } from '@stupa-makers/ui-kit/screens';
import { TodoLinkPickerComponent } from '../../features/todos/link-picker/todo-link-picker.component';
import { DocumentsRefresh } from './documents-refresh';
import { errorSlot, formValues, recommendedForm, slotValues } from './documents.form';

/** The key of the field of the type in the form. */
const TYPE = '__type';

/** The source that the form keeps: the element and its name. */
interface Source extends DocumentSource {
  readonly title: string;
}

/**
 * "Dokument erstellen" in the pane of the tab "Dokumente" (spec 003313). The person picks a
 * type of the catalog and, as an option, a source element; the form of the type is its
 * recommended content, with its sections and labels. For an Antrag as the source, the
 * mappings fill the form first (spec 003310, 003311); the person changes what is wrong and
 * makes the PDF. The newest edition of the type is used, and only a type with a
 * recommended content is offered. A refusal of the service shows on its field (spec 003306).
 *
 * The address `/documents/new?from=<kind>&id=<id>` sets the source.
 */
@Component({
  selector: 'app-document-form',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    ChipComponent,
    FieldRowComponent,
    FormScreenComponent,
    FormSlotDirective,
    IconComponent,
    TodoLinkPickerComponent,
  ],
  templateUrl: './document-form.component.html',
})
export class DocumentFormComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly refresh = inject(DocumentsRefresh);

  private readonly types = signal<readonly CatalogType[]>([]);
  protected readonly value = signal<FormValue>({ [TYPE]: '' });
  protected readonly source = signal<Source | null>(null);
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);
  protected readonly picking = signal(false);
  /** Counts the reads of the mappings, so an older answer is dropped. */
  private seq = 0;

  /** The types that the tab can make: each type whose newest edition has a recommended content. */
  private readonly makeable = computed(() =>
    this.types().filter((t) => t.editions.find((e) => e.version === t.newest)?.form),
  );

  private readonly chosen = computed(() => {
    const key = String(this.value()[TYPE] ?? '');
    return this.makeable().find((t) => t.type === key) ?? null;
  });

  private readonly texts = computed(() => ({
    date: this.i18n.translate('documents.form.date'),
    signatures: this.i18n.translate('documents.form.signatures'),
    text: this.i18n.translate('documents.form.text'),
    addRow: this.i18n.translate('documents.form.addEntry'),
    rows: this.i18n.translate('documents.form.rows'),
  }));

  private readonly recommended = computed(() => {
    const type = this.chosen();
    return type?.editions.find((e) => e.version === type.newest)?.form ?? null;
  });

  private readonly typeForm = computed<FormDef>(() => {
    const form = this.recommended();
    return form ? recommendedForm(form, this.texts()) : { sections: [] };
  });

  /** The date of the document stands with the type and the source. */
  private readonly head = computed(
    () => this.typeForm().sections.find((s) => s.key === 'date') ?? { key: 'date', fields: [] },
  );

  protected readonly form = computed<FormDef>(() => ({
    sections: [
      {
        key: 'type',
        fields: [
          {
            key: TYPE,
            kind: 'select',
            label: this.i18n.translate('documents.field.type'),
            required: true,
            search: true,
            options: this.makeable().map((t) => ({ value: t.type, label: `${t.title} (${t.type})` })),
          },
          { key: '__source', kind: 'slot', label: this.i18n.translate('documents.field.source') },
          ...this.head().fields,
        ],
      },
      ...this.typeForm().sections.filter((s) => s.key !== 'date'),
    ],
  }));

  constructor() {
    const query = this.route.snapshot.queryParamMap;
    const kind = query.get('from');
    const id = query.get('id');
    if (kind && id) this.source.set({ kind, id, title: query.get('title') || id });
    this.api.catalog().subscribe({
      next: (catalog) => this.types.set(catalog.types),
      error: () => this.toast.show(this.i18n.translate('documents.error.catalog'), 'error'),
    });
  }

  protected onValue(value: FormValue): void {
    const before = String(this.value()[TYPE] ?? '');
    this.value.set(value);
    if (String(value[TYPE] ?? '') !== before) this.prefill();
  }

  protected setSource(target: TodoLinkTarget | null): void {
    this.picking.set(false);
    this.source.set(target ? { kind: target.kind, id: target.targetId, title: target.title } : null);
    this.prefill();
  }

  /** Fill the form from the mappings of an Antrag as the source (spec 003312). */
  private prefill(): void {
    this.seq += 1;
    const seq = this.seq;
    const type = this.chosen();
    const source = this.source();
    this.errors.set({});
    if (!type) return;
    const keep = { [TYPE]: type.type };
    if (source?.kind !== 'application') {
      this.value.set({ ...keep, ...formValues(this.typeForm(), {}) });
      return;
    }
    this.api.prefill(source.id, type.type, type.newest).subscribe({
      next: (filled) => {
        if (seq === this.seq) this.value.set({ ...keep, ...formValues(this.typeForm(), filled.values) });
      },
      error: () => {
        if (seq === this.seq) this.value.set({ ...keep, ...formValues(this.typeForm(), {}) });
      },
    });
  }

  protected save(value: FormValue): void {
    const type = this.chosen();
    if (!type || this.saving()) return;
    const source = this.source();
    this.saving.set(true);
    this.api
      .create({
        type: type.type,
        edition: type.newest,
        values: slotValues(this.typeForm(), value),
        from: source ? { kind: source.kind, id: source.id } : null,
      })
      .subscribe({
        next: (doc) => {
          this.saving.set(false);
          this.refresh.touch();
          void this.router.navigate(['/documents', doc.id]);
        },
        error: (err: {
          error?: { code?: string; errors?: readonly { field: string; msg: string }[] } | null;
        }) => {
          this.saving.set(false);
          const problems = err.error?.code === 'document_data_invalid' ? (err.error.errors ?? []) : [];
          if (problems.length) {
            this.errors.set(
              Object.fromEntries(problems.map((p) => [errorSlot(p.field) ?? TYPE, p.msg])),
            );
            return;
          }
          const key = err.error?.code === 'documents_service_unavailable' ? 'documents.error.service' : 'documents.error.save';
          this.toast.show(this.i18n.translate(key), 'error');
        },
      });
  }

  /** "Abbrechen": back to the list. */
  protected close(): void {
    void this.router.navigate(['/documents']);
  }
}
