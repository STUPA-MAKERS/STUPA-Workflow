import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  type Action,
  DialogBodyDirective,
  DialogComponent,
  FieldGroupComponent,
  FieldRowComponent,
  type FormDef,
  SectionComponent,
} from '@stupa-makers/ui-kit';
import { FormComponent, type FormValue } from '@stupa-makers/ui-kit/screens';
import { StaffMarksComponent } from './staff-marks.component';
import type { StaffMark } from './staff.util';

/** One more step of a dialog beside its save, for example the withdraw of a request. */
export interface StaffDialogStep {
  readonly key: string;
  readonly label: string;
  readonly danger?: boolean;
  readonly run: (value: FormValue) => void;
}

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
  /** The save; without it the dialog has no main button. */
  readonly save?: (value: FormValue) => void;
  /** The steps beside the save. */
  readonly steps?: readonly StaffDialogStep[];
  /** A change of the value, for a preview that the page reads from the server. */
  readonly changed?: (value: FormValue) => void;
  /** The field that shows an error of the server that names no field. */
  readonly errorField?: string;
  /** The field of the form for a field of the API, where the two have different names. */
  readonly fields?: Readonly<Record<string, string>>;
}

/** A value below the form: its label and its text. */
export interface StaffFact {
  readonly label: string;
  readonly value: string;
}

/**
 * The dialog of each form of the feature Personal (spec 003645): the dialog and the form of
 * the kit, filled by a {@link StaffDialog}. The page gives `null` for no dialog. `facts` are
 * the values below the form (the preview of a request), `marks` the marks of (spec 003609).
 */
@Component({
  selector: 'app-staff-form-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    DialogComponent,
    DialogBodyDirective,
    FormComponent,
    FieldGroupComponent,
    FieldRowComponent,
    SectionComponent,
    StaffMarksComponent,
  ],
  templateUrl: './staff-form-dialog.component.html',
})
export class StaffFormDialogComponent {
  readonly dialog = input.required<StaffDialog | null>();
  readonly busy = input(false);
  readonly errors = input<Readonly<Record<string, string>>>({});
  readonly facts = input<readonly StaffFact[]>([]);
  readonly marks = input<readonly StaffMark[]>([]);
  /** The labels of the buttons that close and save, from the page. */
  readonly cancelLabel = input.required<string>();
  readonly saveLabel = input.required<string>();

  readonly closed = output<void>();

  private readonly formRef = viewChild(FormComponent);
  /** The value of the open dialog; a new dialog starts with its own value. */
  protected readonly value = linkedSignal<FormValue>(() => this.dialog()?.value ?? {});
  protected readonly form = computed<FormDef>(() => {
    const form = this.dialog()?.form ?? { sections: [] };
    return typeof form === 'function' ? form(this.value()) : form;
  });
  protected readonly empty = computed(() => this.form().sections.every((s) => !s.fields.length));

  protected readonly actions = computed<readonly Action[]>(() => {
    const d = this.dialog();
    if (!d) return [];
    return [
      { key: 'cancel', label: this.cancelLabel() },
      ...(d.steps ?? []).map(
        (s): Action => ({
          key: s.key,
          label: s.label,
          kind: s.danger ? 'danger' : 'normal',
          disabled: this.busy(),
        }),
      ),
      ...(d.save
        ? [
            {
              key: 'submit',
              label: d.submitLabel ?? this.saveLabel(),
              kind: d.danger ? ('danger' as const) : ('main' as const),
              busy: this.busy(),
            },
          ]
        : []),
    ];
  });

  protected change(value: FormValue): void {
    this.value.set(value);
    this.dialog()?.changed?.(value);
  }

  protected act(key: string): void {
    const d = this.dialog();
    if (key === 'cancel' || !d) {
      this.closed.emit();
      return;
    }
    const step = (d.steps ?? []).find((s) => s.key === key);
    if (step) {
      step.run(this.value());
      return;
    }
    this.submit();
  }

  protected submit(): void {
    const form = this.formRef();
    if (form && !form.showErrors()) return;
    this.dialog()?.save?.(this.value());
  }
}
