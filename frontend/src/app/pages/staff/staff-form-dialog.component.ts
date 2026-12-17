import { ChangeDetectionStrategy, Component, computed, input, linkedSignal, output, viewChild } from '@angular/core';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { DialogBodyDirective, DialogComponent, NoteComponent, type FormDef } from '@stupa-makers/ui-kit';
import { FormComponent, type FormValue } from '@stupa-makers/ui-kit/screens';

/** One form in a dialog: what the dialog shows and what the save does with the value. */
export interface StaffDialog {
  readonly heading: string;
  readonly subtitle?: string;
  /** The form, or the form for the current value where a field depends on a different field. */
  readonly form: FormDef | ((value: FormValue) => FormDef);
  readonly value: FormValue;
  /** The label of the main button; without it "Speichern". */
  readonly submitLabel?: string;
  readonly danger?: boolean;
  readonly save: (value: FormValue) => void;
  /** A change of the value, for a preview that the page reads from the server. */
  readonly changed?: (value: FormValue) => void;
}

/**
 * The dialog of each form of the feature Personal (spec 003632): the dialog and the form of
 * the kit, filled by a {@link StaffDialog}. The page gives `null` for no dialog. `notes`
 * are the lines below the form (the preview of a request, the text of a mark).
 */
@Component({
  selector: 'app-staff-form-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, DialogComponent, DialogBodyDirective, FormComponent, NoteComponent],
  templateUrl: './staff-form-dialog.component.html',
})
export class StaffFormDialogComponent {
  readonly dialog = input.required<StaffDialog | null>();
  readonly busy = input(false);
  readonly errors = input<Readonly<Record<string, string>>>({});
  readonly notes = input<readonly string[]>([]);

  readonly closed = output<void>();

  private readonly formRef = viewChild(FormComponent);
  /** The value of the open dialog; a new dialog starts with its own value. */
  protected readonly value = linkedSignal<FormValue>(() => this.dialog()?.value ?? {});
  protected readonly form = computed<FormDef>(() => {
    const form = this.dialog()?.form ?? { sections: [] };
    return typeof form === 'function' ? form(this.value()) : form;
  });
  protected readonly empty = computed(() => this.form().sections.every((s) => !s.fields.length));

  protected change(value: FormValue): void {
    this.value.set(value);
    this.dialog()?.changed?.(value);
  }

  protected act(key: string): void {
    if (key === 'cancel') {
      this.closed.emit();
      return;
    }
    this.submit();
  }

  protected submit(): void {
    const form = this.formRef();
    if (form && !form.showErrors()) return;
    this.dialog()?.save(this.value());
  }
}
