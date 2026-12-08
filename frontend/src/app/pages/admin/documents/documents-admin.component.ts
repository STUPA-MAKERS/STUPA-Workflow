import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiClient } from '@core/api/api-client.service';
import {
  type CatalogType,
  type DocumentMapping,
  DocumentsApiService,
} from '@core/api/documents.service';
import type { ApplicationType, EffectiveForm } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { i18nLabel } from '@shared/forms/i18n-text';
import { InputComponent, SelectFieldComponent, type SelectFieldOption, ToastService } from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import {
  APPLICATION_SOURCES,
  EXPRESSION,
  type FieldSource,
  type MappingSlot,
  expressionOf,
  expressionOfSource,
  expressionText,
  mappingSlots,
  sourceOf,
} from './documents-admin.util';

/** A target: a type of the catalog (`type:<type>`) or the form of an Antragsart (`form:<id>`). */
const TYPE_TARGET = 'type:';
const FORM_TARGET = 'form:';
const EMPTY: FieldSource = { source: '', expr: '' };

type Draft = Readonly<Record<string, FieldSource>>;

/**
 * The page "Dokumentvorlagen" (`/admin/documents`, right `admin.documents`): the mapping
 * of the fields of a document type to the data of the platform (spec 003310), and for each
 * form of an Antragsart its own type and mapping (spec 003311).
 *
 * The first group picks a type of the catalog or the form of an Antragsart; a form then
 * picks its type. Each value of the recommended content of the newest edition (spec
 * 003310), shown with the title of its section and its label, picks a field of the Antrag,
 * an answer of the form, or an expression in JsonLogic (spec 003312). The rows of a table
 * pick a list, and each column names the field of one entry. A value without a source
 * keeps the recommended content. Only a type with a recommended content can be mapped.
 */
@Component({
  selector: 'app-documents-admin',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, FormsModule, InputComponent, SelectFieldComponent, ScreenGroupDirective, SettingsScreenComponent],
  templateUrl: './documents-admin.component.html',
})
export class DocumentsAdminComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly client = inject(ApiClient);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  private readonly all = signal<readonly CatalogType[] | null>(null);
  /** The types of the catalog with a recommended content in their newest edition. */
  private readonly types = computed(() =>
    this.all()?.filter((t) => t.editions.find((e) => e.version === t.newest)?.form) ?? null,
  );
  private readonly failed = signal(false);
  private readonly forms = signal<readonly ApplicationType[]>([]);
  private readonly mappings = signal<readonly DocumentMapping[]>([]);
  private readonly formDef = signal<EffectiveForm | null>(null);
  protected readonly target = signal('');
  protected readonly formType = signal('');
  protected readonly draft = signal<Draft>({});
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);

  private readonly formId = computed(() =>
    this.target().startsWith(FORM_TARGET) ? this.target().slice(FORM_TARGET.length) : null,
  );
  protected readonly isForm = computed(() => this.formId() !== null);

  /** The type whose fields the page maps: the picked type, or the type of the picked form. */
  private readonly type = computed(() => {
    const key =
      this.formId() !== null
        ? this.formType()
        : this.target().startsWith(TYPE_TARGET)
          ? this.target().slice(TYPE_TARGET.length)
          : '';
    return (this.types() ?? []).find((t) => t.type === key) ?? null;
  });

  protected readonly slots = computed<readonly MappingSlot[]>(() => {
    const type = this.type();
    const form = type?.editions.find((e) => e.version === type.newest)?.form;
    const t = (key: Parameters<I18nService['translate']>[0], params?: Record<string, string>): string =>
      this.i18n.translate(key, params);
    return form
      ? mappingSlots(form, {
          date: t('documents.form.date'),
          rows: t('admin.documents.rows'),
          column: (label) => t('admin.documents.column', { name: label }),
          total: t('admin.documents.total'),
          text: t('documents.form.text'),
          signature: (role) => t('admin.documents.signature', { name: role }),
        })
      : [];
  });

  private readonly paths = computed(() => this.slots().map((slot) => slot.key));
  private readonly columns = computed(
    () => new Set(this.slots().filter((slot) => slot.kind === 'column').map((slot) => slot.key)),
  );

  /** The stored mapping of the target. */
  private readonly current = computed(() => {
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

  protected readonly targetOptions = computed<readonly SelectFieldOption[]>(() => [
    ...(this.types() ?? []).map((type) => ({
      value: `${TYPE_TARGET}${type.type}`,
      label: this.i18n.translate('admin.documents.typeTarget', { name: `${type.title} (${type.type})` }),
    })),
    ...this.forms().map((form) => ({
      value: `${FORM_TARGET}${form.id}`,
      label: this.i18n.translate('admin.documents.formTarget', { name: form.name }),
    })),
  ]);

  protected readonly typeOptions = computed<readonly SelectFieldOption[]>(() =>
    (this.types() ?? []).map((type) => ({ value: type.type, label: `${type.title} (${type.type})` })),
  );

  /** The answers of the picked form, with their labels. */
  private readonly answerSources = computed(() => {
    const lang = this.i18n.uiLocale();
    return (this.formDef()?.sections ?? []).flatMap((section) =>
      section.fields.map((field) => ({
        value: `answers.${field.key}`,
        label: i18nLabel(field.label, lang, field.key),
        group: this.i18n.translate('admin.documents.group.answers'),
      })),
    );
  });

  protected readonly sourceOptions = computed<readonly SelectFieldOption[]>(() => [
    { value: '', label: this.i18n.translate('admin.documents.source.none') },
    ...APPLICATION_SOURCES.map((name) => ({
      value: `application.${name}`,
      label: this.i18n.translate(`admin.documents.source.${name}` as Parameters<I18nService['translate']>[0]),
      group: this.i18n.translate('admin.documents.group.application'),
    })),
    ...this.answerSources(),
    { value: EXPRESSION, label: this.i18n.translate('admin.documents.source.expression') },
  ]);

  private readonly known = computed(
    () => new Set(this.sourceOptions().map((o) => String(o.value)).filter((v) => v !== '' && v !== EXPRESSION)),
  );

  /** The draft as the stored mapping shows it. */
  private readonly stored = computed<Draft>(() => {
    const mapping = this.current();
    const known = this.known();
    const columns = this.columns();
    return Object.fromEntries(
      this.paths().map((path) => [
        path,
        columns.has(path)
          ? { source: EXPRESSION, expr: expressionText(mapping?.fields[path]) }
          : sourceOf(mapping?.fields[path], known),
      ]),
    );
  });

  protected readonly dirty = computed(() => {
    const stored = this.stored();
    const draft = this.draft();
    const typeChanged = this.isForm() && (this.current()?.type ?? '') !== this.formType();
    return (
      typeChanged ||
      this.paths().some((path) => {
        const a = draft[path] ?? EMPTY;
        const b = stored[path] ?? EMPTY;
        return a.source !== b.source || (a.source === EXPRESSION && a.expr !== b.expr);
      })
    );
  });

  protected readonly state = computed<SettingsState>(() =>
    this.failed()
      ? { state: 'error', message: this.i18n.translate('documents.error.catalog'), retry: () => this.load() }
      : this.types() === null
        ? { state: 'loading', skeleton: { variant: 'rows', count: 4 } }
        : { state: 'ready' },
  );

  protected readonly groups = computed<readonly SettingsGroup[]>(() => [
    { key: 'target', rows: [] },
    ...(this.slots().length ? [{ key: 'fields', label: this.i18n.translate('admin.documents.fields'), rows: [] }] : []),
    ...(this.current()
      ? [
          {
            key: 'remove',
            rows: [
              {
                key: 'remove',
                label: this.i18n.translate('admin.documents.remove'),
                control: 'action' as const,
                disabled: this.saving(),
                action: {
                  key: 'remove',
                  label: this.i18n.translate('admin.documents.remove'),
                  icon: 'trash' as const,
                  kind: 'danger' as const,
                  confirm: {
                    title: this.i18n.translate('admin.documents.remove'),
                    text: this.i18n.translate('admin.documents.removeBody'),
                    confirmLabel: this.i18n.translate('action.delete'),
                  },
                },
              },
            ],
          },
        ]
      : []),
  ]);

  constructor() {
    this.load();
    this.client.applicationTypes({ quiet: true }).subscribe({
      next: (types) => this.forms.set(types),
      error: () => undefined,
    });
  }

  protected field(path: string): FieldSource {
    return this.draft()[path] ?? EMPTY;
  }

  protected pickTarget(value: string | null): void {
    this.target.set(value ?? '');
    this.formDef.set(null);
    const formId = this.formId();
    this.formType.set(
      formId !== null ? (this.mappings().find((m) => m.applicationTypeId === formId)?.type ?? '') : '',
    );
    if (formId !== null) {
      this.client.effectiveForm(formId).subscribe({
        next: (form) => {
          this.formDef.set(form);
          this.reset();
        },
        error: () => undefined,
      });
    }
    this.reset();
  }

  protected pickType(value: string | null): void {
    this.formType.set(value ?? '');
    this.reset();
  }

  protected pickSource(path: string, source: string | null): void {
    this.draft.update((d) => ({ ...d, [path]: { source: source ?? '', expr: d[path]?.expr ?? '' } }));
    this.errors.update((e) => Object.fromEntries(Object.entries(e).filter(([key]) => key !== path)));
  }

  protected setExpression(path: string, expr: string): void {
    this.draft.update((d) => ({ ...d, [path]: { source: EXPRESSION, expr } }));
  }

  protected discard(): void {
    this.formType.set(this.current()?.type ?? this.formType());
    this.reset();
  }

  protected act(key: string): void {
    const mapping = this.current();
    if (key === 'remove' && mapping) this.remove(mapping.id);
  }

  protected save(): void {
    const type = this.type();
    if (!type || this.saving()) return;
    const columns = this.columns();
    const read = this.paths().map((path) => ({
      path,
      expr: columns.has(path) ? expressionOf(this.field(path).expr) : expressionOfSource(this.field(path)),
    }));
    const wrong = Object.fromEntries(
      read.filter((r) => r.expr === null).map((r) => [r.path, this.i18n.translate('admin.documents.invalid')]),
    );
    if (Object.keys(wrong).length) {
      this.errors.set(wrong);
      return;
    }
    const fields = Object.fromEntries(read.filter((r) => r.expr !== undefined).map((r) => [r.path, r.expr]));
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
              problems.map((p) => [p.field.replace(/^fields\./, ''), this.i18n.translate('admin.documents.invalid')]),
            ),
          );
          return;
        }
        this.toast.show(this.i18n.translate('documents.error.save'), 'error');
      },
    });
  }

  /** Delete the mapping of the target; a form then makes the fallback document again. */
  private remove(id: string): void {
    if (this.saving()) return;
    this.saving.set(true);
    this.api.removeMapping(id).subscribe({
      next: () => {
        this.saving.set(false);
        this.mappings.update((all) => all.filter((m) => m.id !== id));
        this.reset();
        this.toast.show(this.i18n.translate('admin.documents.removed'), 'success');
      },
      error: () => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('documents.error.delete'), 'error');
      },
    });
  }

  /** Put the stored sources of the target into the draft. */
  private reset(): void {
    this.errors.set({});
    this.draft.set(this.stored());
  }

  private load(): void {
    this.failed.set(false);
    this.api.catalog().subscribe({
      next: (catalog) => this.all.set(catalog.types),
      error: () => this.failed.set(true),
    });
    this.loadMappings();
  }

  private loadMappings(): void {
    this.api.mappings().subscribe({
      next: (mappings) => {
        this.mappings.set(mappings);
        this.reset();
      },
      error: () => undefined,
    });
  }
}
