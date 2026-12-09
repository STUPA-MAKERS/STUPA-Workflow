import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import {
  type AssignmentChange,
  type DocumentAssignment,
  type DocumentRefusal,
  DocumentsApiService,
} from '@core/api/documents.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import { ToastService } from '@stupa-makers/ui-kit';
import {
  FormComponent,
  type FormValue,
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { assignmentForm } from './documents-admin.form';
import { assignmentChange, assignmentValue, missingHead } from './documents-admin.util';


/**
 * The assignment of an Antragsart, of the protocol or of the Haushaltsplan
 * (`/admin/documents/assignments/:typeId`, right `admin.documents`, spec 003311): the ID,
 * the edition and the title of the type that the platform gives the document service, all
 * three or none; the protocol also has its first page and its signature fields (spec 003349,
 * 003350). Each save is a new revision (spec 003369).
 */
@Component({
  selector: 'app-document-assignment',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormComponent, ScreenGroupDirective, SettingsScreenComponent],
  templateUrl: './document-assignment.component.html',
})
export class DocumentAssignmentComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly typeId = inject(ActivatedRoute).snapshot.paramMap.get('typeId') ?? '';

  private readonly row = signal<DocumentAssignment | null>(null);
  private readonly start = signal<FormValue>({});
  protected readonly value = signal<FormValue>({});
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);
  private readonly failed = signal(false);

  protected readonly groups: readonly SettingsGroup[] = [{ key: 'form', rows: [] }];

  protected readonly heading = computed(() => {
    const row = this.row();
    switch (row?.kind) {
      case 'protocol':
        return this.i18n.translate('admin.documents.protocol');
      case 'plan':
        return this.i18n.translate('admin.documents.plan');
      default:
        return row?.name ?? '';
    }
  });

  protected readonly state = computed<SettingsState>(() => {
    if (this.failed()) {
      return {
        state: 'error',
        message: this.i18n.translate('admin.documents.error'),
        retry: () => this.load(),
      };
    }
    return this.row() ? { state: 'ready' } : { state: 'loading' };
  });

  protected readonly form = computed(() =>
    assignmentForm(
      this.row()?.kind === 'protocol',
      (key, params) => this.i18n.translate(key as TranslationKey, { ...params }),
      this.row()?.roleKeys,
    ),
  );

  private readonly protocol = computed(() => this.row()?.kind === 'protocol');

  protected readonly dirty = computed(
    () =>
      JSON.stringify(assignmentChange(this.value(), this.protocol())) !==
      JSON.stringify(assignmentChange(this.start(), this.protocol())),
  );

  constructor() {
    this.load();
  }

  protected load(): void {
    this.failed.set(false);
    this.api.assignments().subscribe({
      next: (rows) => {
        const row = rows.find((r) => r.typeId === this.typeId);
        if (row) this.reset(row);
        else this.failed.set(true);
      },
      error: () => this.failed.set(true),
    });
  }

  private reset(row: DocumentAssignment): void {
    const value = assignmentValue(row);
    this.row.set(row);
    this.start.set(value);
    this.value.set(value);
    this.errors.set({});
  }

  protected discard(): void {
    this.value.set(this.start());
    this.errors.set({});
  }

  protected save(): void {
    if (this.saving()) return;
    const missing = missingHead(this.value());
    if (missing.length) {
      const message = this.i18n.translate('admin.documents.allOrNone');
      this.errors.set(Object.fromEntries(missing.map((key) => [key, message])));
      return;
    }
    const change: AssignmentChange = assignmentChange(this.value(), this.protocol());
    this.saving.set(true);
    this.api.saveAssignment(this.typeId, change).subscribe({
      next: (row) => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('admin.documents.saved'), 'success');
        this.reset(row);
      },
      error: (err: DocumentRefusal) => {
        this.saving.set(false);
        const problems = err.error?.errors ?? [];
        if (problems.length) {
          this.errors.set(
            Object.fromEntries(problems.map((p) => [p.field.replace(/\..*$/su, ''), p.msg])),
          );
          return;
        }
        this.toast.show(this.i18n.translate('admin.documents.saveError'), 'error');
      },
    });
  }
}
