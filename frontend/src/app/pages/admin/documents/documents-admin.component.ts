import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { ApiClient } from '@core/api/api-client.service';
import {
  type CatalogType,
  type DocumentMapping,
  DocumentsApiService,
} from '@core/api/documents.service';
import type { ApplicationType } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  type FieldDef,
  type FormDef,
  IconComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { FormScreenComponent, type FormValue } from '@stupa-makers/ui-kit/screens';
import { mappingPaths } from '../../documents/documents.schema';
import { expressionOf, expressionText } from './documents-admin.util';

/** The key of the field that picks what the page maps. */
const TARGET = '__target';
/** The key of the field of the type of a form. */
const TYPE = '__type';
/** A target: a type of the catalog (`type:<type>`) or the form of an Antragsart (`form:<id>`). */
const TYPE_TARGET = 'type:';
const FORM_TARGET = 'form:';
/** The prefix of the field of a path of `data`. */
const PATH = 'f:';

/**
 * The page "Dokumentvorlagen" (`/admin/documents`, right `admin.documents`): the mapping
 * of the fields of a document type to the data of the platform (spec 003310), and for each
 * form of an Antragsart its own type and mapping (spec 003311).
 *
 * The first field picks a type of the catalog or the form of an Antragsart. A form then
 * picks its type; without one, its Anträge make the fallback document. Each field of the
 * `schema.json` of the newest edition gets a text: a plain path of the view of the Antrag
 * (`answers.title`) or a JsonLogic expression in JSON (spec 003312). An empty text leaves
 * the field empty for the person who fills the form.
 */
@Component({
  selector: 'app-documents-admin',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, ButtonComponent, ButtonGroupComponent, FormScreenComponent, IconComponent],
  templateUrl: './documents-admin.component.html',
})
export class DocumentsAdminComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly client = inject(ApiClient);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);

  private readonly types = signal<readonly CatalogType[]>([]);
  private readonly forms = signal<readonly ApplicationType[]>([]);
  private readonly mappings = signal<readonly DocumentMapping[]>([]);
  protected readonly value = signal<FormValue>({ [TARGET]: '' });
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);

  private readonly target = computed(() => String(this.value()[TARGET] ?? ''));
  private readonly formId = computed(() =>
    this.target().startsWith(FORM_TARGET) ? this.target().slice(FORM_TARGET.length) : null,
  );

  /** The type whose fields the page maps: the picked type, or the type of the picked form. */
  private readonly type = computed(() => {
    const key = this.formId() !== null
      ? String(this.value()[TYPE] ?? '')
      : this.target().startsWith(TYPE_TARGET)
        ? this.target().slice(TYPE_TARGET.length)
        : '';
    return this.types().find((t) => t.type === key) ?? null;
  });

  private readonly paths = computed(() => {
    const type = this.type();
    const schema = type?.editions.find((e) => e.version === type.newest)?.schema;
    return schema ? mappingPaths(schema) : [];
  });

  /** The stored mapping of the target. */
  protected readonly current = computed(() => {
    const formId = this.formId();
    const type = this.type();
    return (
      this.mappings().find((m) =>
        formId !== null
          ? m.applicationTypeId === formId
          : !!type && m.applicationTypeId === null && m.type === type.type && m.edition === type.newest,
      ) ?? null
    );
  });

  protected readonly form = computed<FormDef>(() => {
    const t = (key: Parameters<I18nService['translate']>[0]): string => this.i18n.translate(key);
    const targets = [
      ...this.types().map((type) => ({
        value: `${TYPE_TARGET}${type.type}`,
        label: this.i18n.translate('admin.documents.typeTarget', { name: `${type.title} (${type.type})` }),
      })),
      ...this.forms().map((form) => ({
        value: `${FORM_TARGET}${form.id}`,
        label: this.i18n.translate('admin.documents.formTarget', { name: form.name }),
      })),
    ];
    const pick: readonly FieldDef[] = [
      { key: TARGET, kind: 'select', label: t('admin.documents.target'), required: true, search: true, options: targets },
      ...(this.formId() !== null
        ? [
            {
              key: TYPE,
              kind: 'select' as const,
              label: t('admin.documents.formType'),
              search: true,
              options: this.types().map((type) => ({ value: type.type, label: `${type.title} (${type.type})` })),
            },
          ]
        : []),
    ];
    const fields: readonly FieldDef[] = this.paths().map((path) => ({
      key: `${PATH}${path}`,
      kind: 'text',
      label: path,
    }));
    return {
      sections: [
        { key: 'target', fields: pick },
        ...(fields.length ? [{ key: 'fields', label: t('admin.documents.fields'), fields }] : []),
      ],
    };
  });

  constructor() {
    this.api.catalog().subscribe({
      next: (catalog) => this.types.set(catalog.types),
      error: () => this.toast.show(this.i18n.translate('documents.error.catalog'), 'error'),
    });
    this.client.applicationTypes({ quiet: true }).subscribe({
      next: (types) => this.forms.set(types),
      error: () => undefined,
    });
    this.loadMappings();
  }

  protected onValue(value: FormValue): void {
    const before = this.value();
    this.value.set(value);
    if (value[TARGET] !== before[TARGET] || value[TYPE] !== before[TYPE]) this.fill(value);
  }

  /** Put the stored expressions of the target into the fields. */
  private fill(value: FormValue): void {
    this.errors.set({});
    const formId = this.formId();
    const stored = formId !== null ? this.mappings().find((m) => m.applicationTypeId === formId) : undefined;
    const typed = value[TYPE] !== undefined && value[TYPE] !== '' ? value[TYPE] : (stored?.type ?? '');
    const keep: FormValue = { [TARGET]: value[TARGET] ?? '', ...(formId !== null ? { [TYPE]: typed } : {}) };
    this.value.set(keep);
    const mapping = this.current();
    this.value.set({
      ...keep,
      ...Object.fromEntries(
        this.paths().map((path) => [`${PATH}${path}`, expressionText(mapping?.fields[path])]),
      ),
    });
  }

  protected save(value: FormValue): void {
    const type = this.type();
    if (!type || this.saving()) return;
    const read = this.paths().map((path) => ({
      path,
      expr: expressionOf(String(value[`${PATH}${path}`] ?? '')),
    }));
    const fields = Object.fromEntries(
      read.filter((r) => r.expr !== null && r.expr !== undefined).map((r) => [r.path, r.expr]),
    );
    const wrong = Object.fromEntries(
      read
        .filter((r) => r.expr === null)
        .map((r) => [`${PATH}${r.path}`, this.i18n.translate('admin.documents.invalid')]),
    );
    if (Object.keys(wrong).length) {
      this.errors.set(wrong);
      return;
    }
    const change = { type: type.type, edition: type.newest, fields };
    const formId = this.formId();
    this.saving.set(true);
    (formId !== null ? this.api.putFormMapping(formId, change) : this.api.putTypeMapping(change)).subscribe({
      next: () => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('admin.documents.saved'), 'success');
        this.loadMappings();
      },
      error: (err: { error?: { code?: string; errors?: readonly { field: string }[] } | null }) => {
        this.saving.set(false);
        const problems = err.error?.code === 'document_mapping_invalid' ? (err.error.errors ?? []) : [];
        if (problems.length) {
          this.errors.set(
            Object.fromEntries(
              problems.map((p) => [
                `${PATH}${p.field.replace(/^fields\./, '')}`,
                this.i18n.translate('admin.documents.invalid'),
              ]),
            ),
          );
          return;
        }
        this.toast.show(this.i18n.translate('documents.error.save'), 'error');
      },
    });
  }

  /** Delete the mapping of the target; a form then makes the fallback document again. */
  protected remove(id: string): void {
    if (this.saving()) return;
    this.saving.set(true);
    this.api.removeMapping(id).subscribe({
      next: () => {
        this.saving.set(false);
        this.mappings.update((all) => all.filter((m) => m.id !== id));
        this.fill({ [TARGET]: this.value()[TARGET] ?? '' });
        this.toast.show(this.i18n.translate('admin.documents.removed'), 'success');
      },
      error: () => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('documents.error.delete'), 'error');
      },
    });
  }

  protected close(): void {
    void this.router.navigate(['/admin']);
  }

  private loadMappings(): void {
    this.api.mappings().subscribe({
      next: (mappings) => this.mappings.set(mappings),
      error: () => undefined,
    });
  }
}
