import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { type MollieConnection, type MollieConnectionIn, SalesApiService } from '@core/api/sales.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import { causeKey } from '@shared/sales-sync';
import { InputComponent } from '@stupa-makers/ui-kit';
import {
  ScreenGroupDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsNotice,
  type SettingsRow,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { BudgetTreeApi, type BudgetTreeNode } from '../../budget/budget-tree.api';
import { CostCentreSelectComponent } from '../../budget/cost-centre-select/cost-centre-select.component';
import { storedCostCentres } from '../../budget/stored-cost-centre/stored-cost-centres';
import { PLACEHOLDER_LIST, textBody, unknownPlaceholders } from '../booking-texts';
import { salesAdmin } from '../sales-admin';

/** What the form edits; an empty token keeps the stored one. */
export interface MollieDraft {
  readonly token: string;
  readonly feeBudgetId: string;
  readonly unassignedBudgetId: string;
  readonly textFees: string;
  readonly textUnassigned: string;
  readonly textRefund: string;
  readonly textChargeback: string;
}

/** The text fields of the bookings (spec 003243). */
const TEXTS = [
  { key: 'textFees', label: 'admin.mollie.textFees' },
  { key: 'textUnassigned', label: 'admin.mollie.textUnassigned' },
  { key: 'textRefund', label: 'admin.mollie.textRefund' },
  { key: 'textChargeback', label: 'admin.mollie.textChargeback' },
] as const satisfies readonly {
  readonly key: keyof MollieDraft & keyof MollieConnection;
  readonly label: TranslationKey;
}[];

/** The name of each part of the read (spec 003094). */
const PARTS: Readonly<Record<string, TranslationKey>> = {
  payments: 'admin.mollie.part.payments',
  refunds: 'admin.mollie.part.refunds',
  chargebacks: 'admin.mollie.part.chargebacks',
  settlements: 'admin.mollie.part.settlements',
  fees: 'admin.mollie.part.fees',
};

const NO_TEXTS = { textFees: '', textUnassigned: '', textRefund: '', textChargeback: '' };

/**
 * "Mollie" (permission `org.admin.integration.manage`, spec 003092): the read-only access token of one
 * Mollie organization, the Kostenstelle of the fees (spec 003097) and the Kostenstelle of the
 * payments without an Event (spec 003103). The server never returns the token. "Verbindung
 * testen" shows the name of the organization. The group "Status" shows the time of the last
 * read that worked and each part of the last read that failed with its cause (spec 003094).
 * The group "Texte" holds the texts of the bookings with their placeholders (spec 003243).
 * "Fehlgeschlagene Buchungen" lists each booking the platform could not make, with its cause.
 */
@Component({
  selector: 'app-admin-mollie',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    TranslatePipe,
    SettingsScreenComponent,
    ScreenGroupDirective,
    InputComponent,
    CostCentreSelectComponent,
  ],
  templateUrl: './mollie.component.html',
})
export class MollieComponent {
  private readonly api = inject(SalesApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly budgets = inject(BudgetTreeApi);
  private readonly shared = salesAdmin({
    forbidden: 'admin.mollie.forbidden',
    loadError: 'admin.mollie.loadError',
    test: 'admin.mollie.test',
    testOk: 'admin.mollie.testOk',
    failed: 'admin.mollie.failed',
  });

  protected readonly tree = signal<readonly BudgetTreeNode[]>([]);

  protected readonly form: SettingsForm<MollieConnection, MollieDraft> = settingsForm<
    MollieConnection,
    MollieDraft,
    MollieConnectionIn
  >({
    allowed: () => this.auth.can('org.admin.integration.manage'),
    load: () => this.api.getMollie(),
    put: (body) => this.api.putMollie(body),
    draftOf: (s) => ({
      token: '',
      feeBudgetId: s.feeBudgetId ?? '',
      unassignedBudgetId: s.unassignedBudgetId ?? '',
      textFees: s.textFees ?? '',
      textUnassigned: s.textUnassigned ?? '',
      textRefund: s.textRefund ?? '',
      textChargeback: s.textChargeback ?? '',
    }),
    initial: { token: '', feeBudgetId: '', unassignedBudgetId: '', ...NO_TEXTS },
    body: () => {
      const d = this.draft();
      if (this.textsInvalid()) return null;
      return {
        ...(d.token ? { token: d.token } : {}),
        feeBudgetId: d.feeBudgetId || null,
        unassignedBudgetId: d.unassignedBudgetId || null,
        textFees: textBody(d.textFees),
        textUnassigned: textBody(d.textUnassigned),
        textRefund: textBody(d.textRefund),
        textChargeback: textBody(d.textChargeback),
      };
    },
    dirty: (s) => {
      const d = this.draft();
      return (
        d.token !== '' ||
        d.feeBudgetId !== (s.feeBudgetId ?? '') ||
        d.unassignedBudgetId !== (s.unassignedBudgetId ?? '') ||
        TEXTS.some(({ key }) => textBody(d[key]) !== (s[key] ?? null))
      );
    },
  });
  protected readonly draft = this.form.draft;
  protected readonly saving = this.form.saving;
  protected readonly dirty = this.form.dirty;
  protected readonly tokenSet = computed(() => !!this.form.saved()?.tokenSet);
  /** Only a holder of `org.finance.booking.manage` changes the cost centres (spec 003251). */
  protected readonly canBook = this.auth.can('org.finance.booking.manage');
  /** How the two cost centres apply in the fiscal year of today (spec 003287). */
  protected readonly stored = storedCostCentres(() =>
    this.canBook ? [this.draft().feeBudgetId, this.draft().unassignedBudgetId] : null,
  );

  protected readonly texts = TEXTS;
  protected readonly placeholders = PLACEHOLDER_LIST;

  /** The error of each text field: a name in `{…}` that is no placeholder. */
  protected readonly textErrors = computed<Readonly<Record<string, string>>>(() => {
    const d = this.draft();
    return Object.fromEntries(
      TEXTS.map(({ key }) => {
        const unknown = unknownPlaceholders(d[key]);
        const names = unknown.map((name) => `{${name}}`).join(', ');
        return [key, unknown.length ? this.i18n.translate('admin.bookingTexts.unknown', { names }) : ''];
      }),
    );
  });
  protected readonly textsInvalid = computed(() => Object.values(this.textErrors()).some(Boolean));

  protected readonly screenState = computed<SettingsState>(() =>
    this.shared.screenState(this.form.state(), () => this.form.reload()),
  );

  protected readonly notice = computed<SettingsNotice | null>(() =>
    this.shared.failedError() ? { kind: 'error', text: this.i18n.translate('admin.mollie.failedLoadError') } : null,
  );

  protected readonly groups = computed<SettingsGroup[]>(() => {
    const s = this.form.saved();
    const t = (key: TranslationKey): string => this.i18n.translate(key);
    return [
      { key: 'connection', label: t('admin.mollie.connection'), rows: [] },
      this.canBook
        ? { key: 'budgets', label: t('admin.mollie.budgets'), rows: [] }
        : { key: 'budgetsRead', label: t('admin.mollie.budgets'), rows: this.budgetRows() },
      {
        key: 'status',
        label: t('admin.mollie.status'),
        rows: [
          { key: 'organization', label: t('admin.mollie.organization'), control: 'value' as const, value: s?.organization ?? '–' },
          {
            key: 'readOk',
            label: t('admin.mollie.readOk'),
            control: 'value' as const,
            value: s?.readOkAt ? formatMoment(s.readOkAt, this.i18n.formatLocale()) : '–',
          },
          ...(s?.readErrors ?? []).map((e) => ({
            key: `readError:${e.part}`,
            label: this.i18n.translate('admin.mollie.readError', { part: PARTS[e.part] ? t(PARTS[e.part]) : e.part }),
            control: 'value' as const,
            value: t(causeKey(e.cause)),
          })),
        ],
      },
      { key: 'texts', label: t('admin.bookingTexts.group'), rows: [] },
      { key: 'actions', rows: [this.shared.testRow(!s?.tokenSet || this.dirty())] },
      ...this.shared.failedGroups(),
    ];
  });

  constructor() {
    if (!this.auth.can('org.admin.integration.manage')) return;
    this.shared.loadFailed(this.api.mollieFailed());
    if (this.canBook) this.budgets.tree().subscribe({ next: (tree) => this.tree.set(tree), error: () => undefined });
  }

  /** The cost centres as read-only rows for a reader without `org.finance.booking.manage` (spec 003251). */
  private budgetRows(): SettingsRow[] {
    const s = this.form.saved();
    const name = (id: string | null | undefined, label: string | null | undefined): string =>
      id ? (label ?? this.i18n.translate('admin.mollie.budgetUnknown')) : this.i18n.translate('admin.mollie.noBudget');
    return [
      {
        key: 'feeBudget',
        label: this.i18n.translate('admin.mollie.feeBudget'),
        control: 'value',
        value: name(s?.feeBudgetId, s?.feeBudgetName),
      },
      {
        key: 'unassignedBudget',
        label: this.i18n.translate('admin.mollie.unassignedBudget'),
        control: 'value',
        value: name(s?.unassignedBudgetId, s?.unassignedBudgetName),
      },
    ];
  }

  protected patch(change: Partial<MollieDraft>): void {
    this.form.patch(change);
  }

  protected setText(key: (typeof TEXTS)[number]['key'], value: string): void {
    this.patch({ [key]: value });
  }

  protected act(key: string): void {
    if (key === 'test') this.shared.test(this.api.testMollie());
  }

  protected discard(): void {
    this.form.reset();
  }

  protected save(): void {
    this.form.save();
  }
}
