import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import {
  type DocumentForm,
  type DocumentRefusal,
  DocumentsApiService,
  typeLabel,
} from '@core/api/documents.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  type FormDef,
  IconComponent,
  ToastService,
  downloadBlob,
} from '@stupa-makers/ui-kit';
import {
  FormScreenComponent,
  FormSlotDirective,
  type FormValue,
} from '@stupa-makers/ui-kit/screens';
import { DocumentsRefresh } from './documents-refresh';
import { documentForm, documentValues, errorField } from './documents.form';

/** The key of the field of the document form in the dialog. */
const FORM = '__form';


/**
 * "Dokument erstellen" in the pane of the tab "Dokumente" (spec 003343). The person picks
 * an active document form (spec 003338) and fills its dialog: each section with its title
 * and one field for each value, with the label of the form, and the signature fields. The
 * dialog has no field for an element and none for a correspondent (spec 003325). The
 * platform makes the PDF; a refusal of the service shows at its field (spec 003306). The
 * picked form also prints empty, for a paper that people fill by hand (spec 003365).
 *
 * The address `/documents/new?form=<id>` picks the form.
 */
@Component({
  selector: 'app-document-form',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    FormScreenComponent,
    FormSlotDirective,
    IconComponent,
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

  private readonly forms = signal<readonly DocumentForm[]>([]);
  protected readonly value = signal<FormValue>({
    [FORM]: this.route.snapshot.queryParamMap.get('form') ?? '',
  });
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);
  protected readonly printing = signal(false);

  private readonly chosen = computed(() => {
    const id = String(this.value()[FORM] ?? '');
    return this.forms().find((f) => f.id === id) ?? null;
  });

  private readonly dialog = computed<FormDef>(() => {
    const form = this.chosen();
    return form
      ? documentForm(form.content, {
          signatures: this.i18n.translate('documents.form.signatures'),
          addRow: this.i18n.translate('documents.form.addEntry'),
          rows: this.i18n.translate('documents.form.rows'),
        })
      : { sections: [] };
  });

  protected readonly form = computed<FormDef>(() => ({
    sections: [
      {
        key: 'form',
        fields: [
          {
            key: FORM,
            kind: 'select',
            label: this.i18n.translate('documents.field.form'),
            required: true,
            search: true,
            options: this.forms().map((f) => ({ value: f.id, label: typeLabel(f.title, f.key) })),
          },
          ...(this.chosen()
            ? [
                {
                  key: '__print',
                  kind: 'slot' as const,
                  label: this.i18n.translate('documents.form.print'),
                },
              ]
            : []),
        ],
      },
      ...this.dialog().sections,
    ],
  }));

  constructor() {
    this.api.forms().subscribe({
      next: (forms) => this.forms.set(forms),
      error: () => this.toast.show(this.i18n.translate('documents.error.forms'), 'error'),
    });
  }

  protected onValue(value: FormValue): void {
    const changed = String(value[FORM] ?? '') !== String(this.value()[FORM] ?? '');
    this.value.set(changed ? { [FORM]: value[FORM] } : value);
    if (changed) this.errors.set({});
  }

  /** Print the picked form with the typed values for filling by hand (spec 003365). */
  protected print(): void {
    const form = this.chosen();
    if (!form || this.printing()) return;
    this.printing.set(true);
    this.api.printForHand(form.id, documentValues(form.content, this.value())).subscribe({
      next: (blob) => {
        this.printing.set(false);
        downloadBlob(blob, `${form.key}.pdf`);
      },
      error: (err: DocumentRefusal) => {
        this.printing.set(false);
        this.toast.show(this.i18n.translate(this.failure(err)), 'error');
      },
    });
  }

  protected save(value: FormValue): void {
    const form = this.chosen();
    if (!form || this.saving()) return;
    this.saving.set(true);
    this.api.create(form.id, documentValues(form.content, value)).subscribe({
      next: (doc) => {
        this.saving.set(false);
        this.refresh.touch();
        void this.router.navigate(['/documents', doc.id]);
      },
      error: (err: DocumentRefusal) => {
        this.saving.set(false);
        const problems =
          err.error?.code === 'document_data_invalid' ? (err.error.errors ?? []) : [];
        if (problems.length) {
          this.errors.set(
            Object.fromEntries(problems.map((p) => [errorField(p.field) ?? FORM, p.msg])),
          );
          return;
        }
        this.toast.show(this.i18n.translate(this.failure(err)), 'error');
      },
    });
  }

  private failure(err: DocumentRefusal): 'documents.error.service' | 'documents.error.save' {
    const code = err.error?.code ?? '';
    return code === 'documents_service_unavailable' || code === 'documents_not_configured'
      ? 'documents.error.service'
      : 'documents.error.save';
  }

  /** "Abbrechen": back to the list. */
  protected close(): void {
    void this.router.navigate(['/documents']);
  }
}
