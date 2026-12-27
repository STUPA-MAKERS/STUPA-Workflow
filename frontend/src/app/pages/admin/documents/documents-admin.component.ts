import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { Router } from '@angular/router';
import {
  type DocumentAssignment,
  type DocumentForm,
  DocumentsApiService,
  typeLabel,
} from '@core/api/documents.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { FabComponent } from '@stupa-makers/ui-kit';
import {
  SettingsScreenComponent,
  type SettingsEmpty,
  type SettingsGroup,
  type SettingsRow,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';

/** The two pages of the section "Dokumente" (spec 003911). */
export type DocumentsPart = 'forms' | 'assignments';

/**
 * The pages of the section "Dokumente" of the Verwaltung (right `admin.documents`, spec
 * 003911). `forms` (`/admin/documents/forms`): the document forms with their ID, edition and
 * title, each opening its editor, and the FAB that makes a new form (spec 003338, 003918).
 * `assignments` (`/admin/documents`): the assignments of the Antragsarten, of the protocol
 * and, while `Budget` is on, of the Haushaltsplan, each with its ID beside its title
 * (spec 003311, 003348, 003354, 003420). A deleted form is not listed (spec 003372).
 */
@Component({
  selector: 'app-documents-admin',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, FabComponent, SettingsScreenComponent],
  templateUrl: './documents-admin.component.html',
})
export class DocumentsAdminComponent {
  private readonly api = inject(DocumentsApiService);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);

  /** The page of the section; the route sets it. */
  readonly part = input<DocumentsPart>('assignments');

  protected readonly title = computed(() =>
    this.i18n.translate(this.part() === 'forms' ? 'admin.documents.forms' : 'admin.documents.assignments'),
  );

  private readonly forms = signal<readonly DocumentForm[] | null>(null);
  private readonly assignments = signal<readonly DocumentAssignment[] | null>(null);
  private readonly failed = signal(false);

  protected readonly state = computed<SettingsState>(() => {
    if (this.failed()) {
      return {
        state: 'error',
        message: this.i18n.translate('admin.documents.error'),
        retry: () => this.load(),
      };
    }
    return this.forms() && this.assignments() ? { state: 'ready' } : { state: 'loading' };
  });

  /** The forms page: the forms in one list without a heading. */
  private readonly formGroups = computed<readonly SettingsGroup[]>(() => {
    const rows = (this.forms() ?? []).map(
      (form): SettingsRow => ({
        key: form.id,
        label: form.title,
        meta: [form.key, form.edition, form.active ? '' : this.i18n.translate('common.inactive')]
          .filter(Boolean)
          .join(' · '),
        control: 'link',
        link: { commands: ['/admin/documents/forms', form.id] },
      }),
    );
    return rows.length ? [{ key: 'forms', rows }] : [];
  });

  /** The assignments page: one list without a heading. */
  private readonly assignmentGroups = computed<readonly SettingsGroup[]>(() => [
    {
      key: 'assignments',
      rows: (this.assignments() ?? []).map(
        (row): SettingsRow => ({
          key: row.typeId,
          label: this.name(row),
          meta: row.key
            ? [typeLabel(row.title, row.key), row.edition].filter(Boolean).join(' · ')
            : this.i18n.translate('admin.documents.unassigned'),
          control: 'link',
          link: { commands: ['/admin/documents/assignments', row.typeId] },
        }),
      ),
    },
  ]);

  /** The forms page without a form; the assignments page always has its list. */
  protected readonly empty = computed<SettingsEmpty>(() => ({
    icon: 'template',
    heading: this.i18n.translate('admin.documents.noForms'),
  }));

  protected readonly groups = computed(() =>
    this.part() === 'forms' ? this.formGroups() : this.assignmentGroups(),
  );

  constructor() {
    this.load();
  }

  private name(row: DocumentAssignment): string {
    switch (row.kind) {
      case 'protocol':
        return this.i18n.translate('admin.documents.protocol');
      case 'plan':
        return this.i18n.translate('admin.documents.plan');
      case 'application':
        return row.name ?? '';
    }
  }

  protected add(): void {
    void this.router.navigate(['/admin/documents/forms/new']);
  }

  protected load(): void {
    this.failed.set(false);
    this.api.adminForms().subscribe({
      next: (forms) => this.forms.set(forms),
      error: () => this.failed.set(true),
    });
    this.api.assignments().subscribe({
      next: (rows) => this.assignments.set(rows),
      error: () => this.failed.set(true),
    });
  }
}
