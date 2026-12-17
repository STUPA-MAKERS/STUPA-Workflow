import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { type FileCheck, type FileCheckHit, typeLabel } from '@core/api/documents.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  type Action,
  DialogBodyDirective,
  DialogComponent,
  FieldGroupComponent,
  FieldRowComponent,
  SectionComponent,
  StatusTextComponent,
} from '@stupa-makers/ui-kit';
import { SIGNATURE_LABEL, signatureStatus } from './documents.util';

/** One row of the check: a text, a link or the key as a status chip. */
interface CheckRow {
  readonly key: string;
  readonly label: string;
  readonly value: string;
  readonly link?: readonly string[];
  readonly status?: ReturnType<typeof signatureStatus>;
  readonly mono?: boolean;
}

/**
 * The dialog "Datei prüfen" (spec 003479): what the platform knows about the picked files
 * (spec 003476), and for a person with `org.document.manage` the upload as its main action.
 */
@Component({
  selector: 'app-document-check-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    RouterLink,
    DialogComponent,
    DialogBodyDirective,
    SectionComponent,
    FieldGroupComponent,
    FieldRowComponent,
    StatusTextComponent,
  ],
  templateUrl: './document-check-dialog.component.html',
})
export class DocumentCheckDialogComponent {
  private readonly i18n = inject(I18nService);

  readonly check = input<FileCheck | null>(null);
  readonly canUpload = input(false);
  readonly busy = input(false);
  readonly closed = output<void>();
  readonly upload = output<void>();

  private readonly t = (key: TranslationKey): string => this.i18n.translate(key);

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'cancel', label: this.t('action.cancel') },
    ...(this.canUpload()
      ? [
          {
            key: 'upload',
            label: this.t('documents.check.upload'),
            kind: 'main' as const,
            disabled: !this.check()?.possible,
            busy: this.busy(),
          },
        ]
      : []),
  ]);

  protected readonly signature = computed<readonly CheckRow[]>(() => {
    const check = this.check();
    if (!check) return [];
    const signer = check.signer;
    const state = check.signature;
    const rows: readonly (CheckRow | null)[] = [
      { key: 'state', label: this.t('documents.check.state'), value: this.t(SIGNATURE_LABEL[state]) },
      signer
        ? {
            key: 'signer',
            label: this.t('documents.check.signer'),
            value: signer.own ? this.t('documents.check.own') : signer.name,
            ...(state === 'unknown_key' ? { status: { label: signer.name, kind: 'warn' as const } } : {}),
          }
        : null,
      signer?.key && state !== 'unknown_key'
        ? {
            key: 'key',
            label: this.t('documents.check.key'),
            value: '',
            // The state row holds the words; an invalid signature never shows the own tone.
            status: signatureStatus('valid', signer.key, state === 'valid' && signer.own, this.t),
          }
        : null,
      signer?.key && state !== 'unknown_key'
        ? { key: 'fullKey', label: this.t('documents.check.fullKey'), value: signer.key, mono: true }
        : null,
    ];
    return rows.filter((row): row is CheckRow => row !== null);
  });

  protected readonly workflow = computed<readonly CheckRow[]>(() => {
    const check = this.check();
    if (!check) return [];
    const type = check.type;
    return [
      { key: 'same', label: this.t('documents.check.sameFile'), ...this.hit(check.sameFile, true) },
      { key: 'document', label: this.t('documents.check.document'), ...this.hit(check.document, false) },
      {
        key: 'type',
        label: this.t('documents.check.type'),
        value: (type && (typeLabel(type.title, type.key) || type.title)) || this.t('documents.check.unknown'),
      },
      {
        key: 'edition',
        label: this.t('documents.check.edition'),
        value: type?.edition ?? this.t('documents.check.unknown'),
      },
    ];
  });

  private hit(hit: FileCheckHit | null, version: boolean): Pick<CheckRow, 'value' | 'link'> {
    if (!hit) return { value: this.t('documents.check.none') };
    if (!hit.id) return { value: this.t('documents.check.exists') };
    const name = [hit.number, hit.title].filter(Boolean).join(' · ');
    const suffix = version && hit.version ? ` · v${hit.version}` : '';
    return { value: name + suffix, link: ['/documents', hit.id] };
  }

  protected onAction(key: string): void {
    if (key === 'upload') this.upload.emit();
    else this.closed.emit();
  }
}
