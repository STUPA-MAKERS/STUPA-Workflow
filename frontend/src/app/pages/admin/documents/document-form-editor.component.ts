import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
  viewChildren,
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import {
  type DocumentForm,
  type DocumentRefusal,
  DocumentsApiService,
} from '@core/api/documents.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  AddRowComponent,
  ButtonComponent,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  IconComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  FormComponent,
  FormSlotDirective,
  type FormValue,
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { editorForm } from './documents-admin.form';
import {
  MAX_SIGNATURES,
  contentOf,
  formChange,
  formErrorField,
  formValue,
  headOf,
  moved,
  without,
} from './documents-admin.util';


const EMPTY: FormValue = { key: '', edition: '', title: '', active: true };

/**
 * The editor of one document form (`/admin/documents/forms/:id`, `new` makes one; right
 * `admin.documents`, spec 003338, 003339): the ID, the edition, the title and the switch
 * "Aktiv", then each section with its kind and its rows, columns, sums or text, then the
 * signature fields. Each save is a new revision of the form (spec 003369); "Löschen" keeps
 * the documents made from it (spec 003372).
 */
@Component({
  selector: 'app-document-form-editor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    AddRowComponent,
    ButtonComponent,
    ButtonGroupComponent,
    ConfirmDialogComponent,
    FormComponent,
    FormSlotDirective,
    IconComponent,
    ScreenGroupDirective,
    SettingsScreenComponent,
  ],
  templateUrl: './document-form-editor.component.html',
})
export class DocumentFormEditorComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly id = inject(ActivatedRoute).snapshot.paramMap.get('id') ?? 'new';

  protected readonly maxSignatures = MAX_SIGNATURES;
  protected readonly original = signal<DocumentForm | null>(null);
  private readonly start = signal<FormValue>(EMPTY);
  protected readonly value = signal<FormValue>(EMPTY);
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);
  protected readonly confirming = signal(false);
  private readonly loaded = signal(this.id === 'new');
  private readonly failed = signal(false);

  private readonly slotTemplates = viewChildren(FormSlotDirective);
  protected readonly slots = computed(() => [...this.slotTemplates()]);

  protected readonly heading = computed(
    () => this.original()?.title || this.i18n.translate('admin.documents.newForm'),
  );

  protected readonly state = computed<SettingsState>(() => {
    if (this.failed()) {
      return {
        state: 'error',
        message: this.i18n.translate('admin.documents.error'),
        retry: () => this.load(),
      };
    }
    return this.loaded() ? { state: 'ready' } : { state: 'loading' };
  });

  protected readonly groups = computed<readonly SettingsGroup[]>(() => [
    { key: 'form', rows: [] },
    ...(this.original()
      ? [
          {
            key: 'danger',
            rows: [
              {
                key: 'delete',
                label: this.i18n.translate('admin.documents.deleteTitle'),
                control: 'action' as const,
                action: {
                  key: 'delete',
                  label: this.i18n.translate('action.delete'),
                  kind: 'danger' as const,
                },
              },
            ],
          },
        ]
      : []),
  ]);

  protected readonly form = computed(() =>
    editorForm(this.value(), (key, params) =>
      this.i18n.translate(key as TranslationKey, params ? { ...params } : undefined),
    ),
  );

  private readonly content = computed(() => contentOf(this.value()));
  protected readonly sectionIndexes = computed(() => this.content().sections.map((_, i) => i));
  protected readonly signatureIndexes = computed(() => this.content().signatures.map((_, k) => k));

  protected readonly dirty = computed(
    () =>
      JSON.stringify(formChange(this.value())) !== JSON.stringify(formChange(this.start())) ||
      this.value()['active'] !== this.start()['active'],
  );

  constructor() {
    if (this.id !== 'new') this.load();
  }

  protected act(key: string): void {
    if (key === 'delete') this.confirming.set(true);
  }

  protected load(): void {
    this.failed.set(false);
    this.api.adminForm(this.id).subscribe({
      next: (form) => this.reset(form),
      error: () => this.failed.set(true),
    });
  }

  private reset(form: DocumentForm): void {
    const value = formValue(
      { key: form.key, edition: form.edition, title: form.title, active: form.active },
      form.content,
    );
    this.original.set(form);
    this.start.set(value);
    this.value.set(value);
    this.errors.set({});
    this.loaded.set(true);
  }

  protected onValue(value: FormValue): void {
    this.value.set(value);
  }

  private rewrite(content: ReturnType<typeof contentOf>): void {
    this.value.set(formValue(headOf(this.value()), content));
  }

  protected addSection(): void {
    const content = this.content();
    this.rewrite({
      ...content,
      sections: [...content.sections, { kind: 'fields', title: null, rows: [] }],
    });
  }

  protected moveSection(from: number, to: number): void {
    const content = this.content();
    this.rewrite({ ...content, sections: moved(content.sections, from, to) });
  }

  protected removeSection(index: number): void {
    const content = this.content();
    this.rewrite({ ...content, sections: without(content.sections, index) });
  }

  protected addSignature(): void {
    const content = this.content();
    this.rewrite({
      ...content,
      signatures: [...content.signatures, { role: '', statement: null }],
    });
  }

  protected moveSignature(from: number, to: number): void {
    const content = this.content();
    this.rewrite({ ...content, signatures: moved(content.signatures, from, to) });
  }

  protected removeSignature(index: number): void {
    const content = this.content();
    this.rewrite({ ...content, signatures: without(content.signatures, index) });
  }

  protected discard(): void {
    this.value.set(this.start());
    this.errors.set({});
  }

  protected save(): void {
    if (this.saving()) return;
    const original = this.original();
    const change = formChange(this.value());
    const active = this.value()['active'] !== false;
    this.saving.set(true);
    const request = original ? this.api.saveForm(original.id, change) : this.api.createForm(change);
    request.subscribe({
      next: (form) => {
        if (form.active === active) {
          this.saved(form, !original);
          return;
        }
        this.api.setFormActive(form.id, active).subscribe({
          next: (switched) => this.saved(switched, !original),
          error: () => this.refused({}),
        });
      },
      error: (err: DocumentRefusal) => this.refused(err),
    });
  }

  private saved(form: DocumentForm, created: boolean): void {
    this.saving.set(false);
    this.toast.show(this.i18n.translate('admin.documents.saved'), 'success');
    this.reset(form);
    if (created)
      void this.router.navigate(['/admin/documents/forms', form.id], { replaceUrl: true });
  }

  private refused(err: DocumentRefusal): void {
    this.saving.set(false);
    const problems = err.error?.errors ?? [];
    if (problems.length) {
      this.errors.set(Object.fromEntries(problems.map((p) => [formErrorField(p.field), p.msg])));
      return;
    }
    this.toast.show(this.i18n.translate('admin.documents.saveError'), 'error');
  }

  protected remove(): void {
    const original = this.original();
    if (!original || this.saving()) return;
    this.saving.set(true);
    this.api.deleteForm(original.id).subscribe({
      next: () => {
        this.saving.set(false);
        this.confirming.set(false);
        void this.router.navigate(['/admin/documents']);
      },
      error: () => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('admin.documents.deleteError'), 'error');
      },
    });
  }
}
