import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal } from '@angular/core';
import { Router } from '@angular/router';
import { type EventSales, SalesApiService } from '@core/api/sales.service';
import { I18nService } from '@core/i18n/i18n.service';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { formatMoney } from '@shared/format-money';
import { SalesSyncAction } from '@shared/sales-sync';
import {
  ButtonComponent,
  ButtonGroupComponent,
  FieldGroupComponent,
  FieldPairComponent,
  FieldRowComponent,
  IconComponent,
  SectionComponent,
  ToastService,
} from '@stupa-makers/ui-kit';

/** One field of the section: a label, its value, and whether the value is an amount. */
export interface SalesRow {
  readonly label: string;
  readonly value: string;
  readonly mono?: boolean;
}

/** One line of a section: one field, or two side by side. */
export type SalesLine = readonly SalesRow[];

/** One section: "Verkauf" of pretix or "Zahlungen" of Mollie. */
export interface SalesGroup {
  readonly key: 'pretix' | 'mollie';
  readonly heading: string;
  readonly lines: readonly SalesLine[];
}

/**
 * The sections "Verkauf" and "Zahlungen" of an Event (spec 003084, 003096): the sales of the
 * linked pretix event and the money of its Mollie payments, with the time of the last read.
 *
 * Each person who reads the Event sees the sums. The action "Aktualisieren" sits in the head
 * of the first section and reads them at once (spec 003085), at most once a minute; the server
 * answers 429 `refresh_too_soon` before. While pretix is connected and the Event has no link,
 * a person who may link it gets the action "Pretix-Veranstaltung verknüpfen", which opens the
 * form of the Event (spec 003083). Nothing shows while the integrations are off (spec 003081, 003093).
 */
@Component({
  selector: 'app-event-sales',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    FieldGroupComponent,
    FieldPairComponent,
    FieldRowComponent,
    IconComponent,
    SectionComponent,
  ],
  host: { '[attr.hidden]': 'shown() ? null : ""' },
  templateUrl: './event-sales.component.html',
})
export class EventSalesComponent {
  private readonly api = inject(SalesApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly sync = inject(SalesSyncAction);
  private readonly router = inject(Router);

  readonly eventId = input.required<string>();

  protected readonly sales = signal<EventSales | null>(null);
  protected readonly refreshing = signal(false);

  /** pretix is connected, the Event has no link, and the reader may set it. */
  protected readonly linkOffer = computed(() => {
    const s = this.sales();
    return !!s && s.connected && s.linkable && !s.link;
  });

  protected readonly groups = computed<readonly SalesGroup[]>(() => {
    const pretix = this.pretixLines();
    const mollie = this.mollieLines();
    return [
      ...(pretix.length ? [{ key: 'pretix' as const, heading: this.t('sales.title'), lines: pretix }] : []),
      ...(mollie.length ? [{ key: 'mollie' as const, heading: this.t('sales.mollie.title'), lines: mollie }] : []),
    ];
  });

  protected readonly shown = computed(() => this.groups().length > 0 || this.linkOffer());

  /** The pretix event and its cost centre, the sums, each product and the free places (spec 003084). */
  private readonly pretixLines = computed<readonly SalesLine[]>(() => {
    const s = this.sales();
    const link = s?.link;
    if (!link) return [];
    const head: SalesLine = [
      { label: this.t('sales.field.pretixEvent'), value: link.name || link.slug },
      ...(link.subeventId
        ? [{ label: this.t('sales.field.pretixDate'), value: link.subeventName || String(link.subeventId) }]
        : []),
      ...(link.incomeBudgetName ? [{ label: this.t('sales.field.incomeBudget'), value: link.incomeBudgetName }] : []),
    ];
    const p = s.pretix;
    if (!p) return [head];
    return [
      head,
      [
        { label: this.t('sales.pretix.paidSum'), value: this.money(p.paidSum), mono: true },
        { label: this.t('sales.pretix.refundSum'), value: this.money(p.refundSum), mono: true },
      ],
      ...p.products.map((product) => [
        {
          label: product.name,
          value: this.t('sales.product.counts', {
            paid: product.paid,
            pending: product.pending,
            cancelled: product.cancelled,
          }),
        },
      ]),
      ...p.quotas.map((quota) => [
        {
          label: this.t('sales.pretix.quota', { name: quota.name }),
          value: quota.available === null ? this.t('sales.pretix.unlimited') : String(quota.available),
        },
      ]),
    ];
  });

  /** The Mollie sums in pairs and one line per settlement (spec 003096). */
  private readonly mollieLines = computed<readonly SalesLine[]>(() => {
    const m = this.sales()?.mollie;
    if (!m) return [];
    const row = (key: TranslationKey, amount: string): SalesRow => ({
      label: this.t(key),
      value: this.money(amount),
      mono: true,
    });
    return [
      [row('sales.mollie.paid', m.paid), row('sales.mollie.refunds', m.refunds)],
      [row('sales.mollie.chargebacks', m.chargebacks), row('sales.mollie.fees', m.fees)],
      [row('sales.mollie.paidOut', m.paidOut)],
      ...m.settlements.map((item) => [
        {
          label: this.t('sales.mollie.settlement', {
            reference: item.reference,
            date: item.settledAt ? formatMoment(item.settledAt, this.i18n.formatLocale()) : '–',
          }),
          value: this.money(item.amount),
          mono: true,
        },
      ]),
    ];
  });

  /** "Stand: 28.11.2026, 07:15" of the newest read that worked. */
  protected readonly readAt = computed(() => {
    const s = this.sales();
    const at = s?.pretix?.readAt ?? s?.mollie?.readAt ?? null;
    return at ? this.t('sales.readAt', { at: formatMoment(at, this.i18n.formatLocale()) }) : '';
  });

  constructor() {
    effect(() => this.load(this.eventId()));
  }

  private load(id: string): void {
    this.api.eventSales(id).subscribe({
      next: (sales) => id === this.eventId() && this.sales.set(sales),
      error: () => this.sales.set(null),
    });
  }

  protected openLink(): void {
    void this.router.navigate(['/events', this.eventId(), 'edit'], { queryParamsHandling: 'preserve' });
  }

  protected refresh(): void {
    const id = this.eventId();
    if (this.refreshing()) return;
    this.refreshing.set(true);
    this.api.refreshEvent(id).subscribe({
      next: (result) => {
        this.refreshing.set(false);
        this.sync.report(result);
        this.load(id);
      },
      error: (err: { error?: { code?: string } | null }) => {
        this.refreshing.set(false);
        const code = err.error?.code;
        const key: TranslationKey =
          code === 'refresh_too_soon' ? 'sales.refresh.tooSoon' : code === 'sync_running' ? 'sales.sync.running' : 'sales.sync.failed';
        this.toast.show(this.t(key), 'error');
      },
    });
  }

  private money(value: string): string {
    return formatMoney(value, this.i18n.formatLocale());
  }

  private t(key: TranslationKey, params?: Record<string, string | number>): string {
    return this.i18n.translate(key, params);
  }
}
