import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { StaffApiService, type StaffEffect, type StaffKind } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { type Action, type ListRow, type LoadState } from '@stupa-makers/ui-kit';
import { RecordsScreenComponent, ScreenRecordDirective } from '@stupa-makers/ui-kit/screens';
import { NotFoundComponent } from '../../not-found.component';
import { StaffFormDialogComponent } from '../../staff/staff-form-dialog.component';
import { reads } from '../../staff/staff-resource';
import { StaffUiService } from '../../staff/staff-ui.service';
import { StaffAdminRowComponent } from './staff-admin-row.component';
import { STAFF_SETTINGS_KEY, readRows } from './staff-admin.util';

const EFFECTS: readonly StaffEffect[] = ['vacation', 'time_off', 'ist_equals_soll', 'none'];

const EFFECT_KEY: Readonly<Record<StaffEffect, TranslationKey>> = {
  vacation: 'admin.staff.effect.vacation',
  time_off: 'admin.staff.effect.time_off',
  ist_equals_soll: 'admin.staff.effect.ist_equals_soll',
  none: 'admin.staff.effect.none',
};

/**
 * "Abwesenheitsarten" of the administration (`/admin/absence-kinds`, permission
 * `org.admin.staff.manage`, spec 003906): the list of the absence kinds (spec 003610) and
 * nothing else. An add and a change open as a dialog and save at once.
 */
@Component({
  selector: 'app-staff-kinds',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffUiService],
  imports: [
    TranslatePipe,
    NotFoundComponent,
    RecordsScreenComponent,
    ScreenRecordDirective,
    StaffAdminRowComponent,
    StaffFormDialogComponent,
  ],
  template: `
    @if (allowed()) {
      <app-records-screen
        [head]="{ title: 'admin.staff.group.kinds' | t }"
        [rows]="rows()"
        [actions]="actions()"
        [skeleton]="4"
        (action)="edit(null)"
      >
        <ng-template screenRecord let-row>
          <li>
            <app-staff-admin-row [row]="row" (edit)="act(row.id, 'edit')" (remove)="act(row.id, 'remove')" />
          </li>
        </ng-template>
      </app-records-screen>
      <app-staff-form-dialog
        [dialog]="ui.dialog()"
        [busy]="ui.busy()"
        [errors]="ui.errors()"
        [facts]="ui.facts()"
        [marks]="ui.marks()"
        [cancelLabel]="'action.cancel' | t"
        [saveLabel]="'action.save' | t"
        (closed)="ui.close()"
      />
    } @else {
      <app-not-found />
    }
  `,
})
export class StaffKindsComponent {
  private readonly api = inject(StaffApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  protected readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly allowed = (): boolean => this.auth.can(STAFF_SETTINGS_KEY);

  private readonly source = reads({
    params: () => ({ version: this.ui.version(), allowed: this.allowed() }),
    stream: () => this.api.adminKinds(),
  });

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() =>
    readRows(
      this.source,
      (k) => ({
        id: k.id,
        title: k.name,
        meta: [
          this.t(EFFECT_KEY[k.effect]),
          k.needsDecision ? this.t('admin.staff.kind.needsDecision') : '',
        ].filter(Boolean),
        ...(k.active ? {} : { status: { label: this.t('admin.staff.kind.inactive'), kind: 'muted' as const } }),
      }),
      { icon: 'list', heading: this.t('admin.staff.kind.none') },
      this.t('staff.error.load'),
    ),
  );

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('admin.staff.kind.add'), icon: 'plus', priority: 'fab' },
  ]);

  protected act(id: string, key: 'edit' | 'remove'): void {
    const kind = this.source.value()?.find((k) => k.id === id);
    if (!kind) return;
    if (key === 'edit') {
      this.edit(kind);
      return;
    }
    this.ui.confirm(
      this.t('admin.staff.kind.delete'),
      kind.name,
      () => this.ui.run(this.api.removeKind(kind.id)),
      true,
    );
  }

  protected edit(kind: StaffKind | null): void {
    this.ui.open({
      heading: this.t(kind ? 'admin.staff.kind.edit' : 'admin.staff.kind.add'),
      form: {
        sections: [
          {
            key: 'kind',
            fields: [
              { key: 'name', kind: 'text', label: this.t('admin.staff.kind.name'), required: true, maxLength: 100 },
              {
                key: 'effect',
                kind: 'select',
                label: this.t('admin.staff.kind.effect'),
                required: true,
                options: EFFECTS.map((e) => ({ value: e, label: this.t(EFFECT_KEY[e]) })),
              },
              { key: 'needsDecision', kind: 'switch', label: this.t('admin.staff.kind.needsDecision') },
              { key: 'active', kind: 'switch', label: this.t('admin.staff.kind.active') },
            ],
          },
        ],
      },
      value: {
        name: kind?.name ?? '',
        effect: kind?.effect ?? 'none',
        needsDecision: kind?.needsDecision ?? false,
        active: kind?.active ?? true,
      },
      save: (value) => {
        const body = {
          name: String(value['name']).trim(),
          effect: value['effect'] as StaffEffect,
          needsDecision: value['needsDecision'] === true,
          active: value['active'] === true,
        };
        this.ui.run(kind ? this.api.updateKind(kind.id, body) : this.api.addKind(body));
      },
    });
  }
}
