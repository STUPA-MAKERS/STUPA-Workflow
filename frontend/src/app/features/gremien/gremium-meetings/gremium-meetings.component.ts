import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import type { Subscription } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import type { Meeting, Uuid } from '@core/api/models';
import {
  TeamTabsApiService,
  type GremiumMeeting,
} from '@core/api/team-tabs.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { meetingStatus, type StatusView } from '@shared/status-kind.util';
import {
  DateBlockComponent,
  EmptyStateComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  ButtonGroupComponent,
  ButtonLinkComponent,
  ListItemComponent,
  MEDIA,
  mediaQuery,
  RowMenuComponent,
  type RowMenuItem,
  SkeletonComponent,
  StatusTextComponent,
  SectionComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { topsLabel } from '../../meetings/meetings-overview.util';
import { meetingRowItems } from '../../meetings/meeting-actions.util';
import { MeetingSettingsDialogComponent } from '../../meetings/meeting-settings-dialog/meeting-settings-dialog.component';
import { DeleteMeetingDialogComponent } from '../../meetings/delete-meeting-dialog/delete-meeting-dialog.component';
import { GREMIEN_NOW } from '../gremien.store';
import { groupInOrder, monthKey, shiftMonth } from '../gremien.util';
import { isoDay, monthYear, shortTime, weekdayDate } from '@shared/date-format';
import { RowChevronComponent } from '@shared/ui/row-chevron/row-chevron.component';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';

export type MeetingsRange = '' | 'upcoming' | 'past6' | 'past12';
export type MeetingsProtocol = '' | 'final' | 'draft' | 'none';

export interface MeetingRow {
  readonly meeting: GremiumMeeting;
  readonly sub: string;
  readonly status: StatusView;
  /** "x/y" for a closed meeting. */
  readonly attendance: string | null;
  readonly attendanceLabel: string | null;
}

export interface MeetingGroup {
  readonly key: string;
  readonly label: string;
  readonly upcoming: boolean;
  readonly rows: readonly MeetingRow[];
}

const PROTOCOL_STATUS: Record<string, StatusView> = {
  final: { kind: 'accent', key: 'gremien.meetings.protocolFinal' },
  draft: { kind: 'warn', key: 'gremien.meetings.protocolDraft' },
  rendering: { kind: 'neutral', key: 'gremien.meetings.protocolRendering' },
};
/** A final protocol with the mark of the meeting that approved it (spec 000924). */
const APPROVED: StatusView = { kind: 'accent', key: 'gremien.meetings.protocolApproved' };
const NO_PROTOCOL: StatusView = { kind: 'muted', key: 'gremien.meetings.protocolMissing' };

/**
 * The sub-tab "Sitzungen" of a gremium: the coming meetings first, then the closed ones
 * by month, the newest first. A row shows the date, the title, the time, the agenda
 * items, the protocol state and "x/y anwesend", and opens the meeting in `/meetings/:id`.
 * The chips "Zeitraum" and "Protokoll" filter in the browser. The ⋮ of a row opens the
 * settings or the delete dialog of the meeting page (spec 003419).
 */
@Component({
  selector: 'app-gremium-meetings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SectionComponent,
    RowChevronComponent,
    LoadErrorComponent,
    RouterLink,
    TranslatePipe,
    ButtonGroupComponent,
    ButtonLinkComponent,
    DateBlockComponent,
    EmptyStateComponent,
    FilterSelectComponent,
    ListItemComponent,
    SkeletonComponent,
    StatusTextComponent,
    RowMenuComponent,
    MeetingSettingsDialogComponent,
    DeleteMeetingDialogComponent,
  ],
  templateUrl: './gremium-meetings.component.html',
  styleUrl: './gremium-meetings.component.scss',
})
export class GremiumMeetingsComponent {
  private readonly api = inject(TeamTabsApiService);
  private readonly meetingsApi = inject(ApiClient);
  private readonly toast = inject(ToastService);
  private readonly i18n = inject(I18nService);
  private readonly now = inject(GREMIEN_NOW);

  readonly gremiumId = input.required<string>();

  readonly phone = mediaQuery(MEDIA.phone);

  readonly loading = signal(true);
  readonly error = signal(false);
  readonly items = signal<readonly GremiumMeeting[]>([]);
  readonly range = signal<MeetingsRange>('');
  readonly protocol = signal<MeetingsProtocol>('');
  private sub: Subscription | null = null;
  /** The meeting of the open settings dialog. */
  readonly settingsMeeting = signal<Meeting | null>(null);
  /** The meeting of the open delete dialog. */
  readonly deleteMeeting = signal<Meeting | null>(null);

  readonly rangeOptions = computed<FilterSelectOption[]>(() =>
    (
      [
        ['', 'gremien.meetings.rangeAll'],
        ['upcoming', 'gremien.meetings.rangeUpcoming'],
        ['past6', 'gremien.meetings.range6'],
        ['past12', 'gremien.meetings.range12'],
      ] as const
    ).map(([value, key]) => ({ value, label: this.i18n.translate(key) })),
  );
  readonly protocolOptions = computed<FilterSelectOption[]>(() =>
    (
      [
        ['', 'gremien.meetings.protocolAll'],
        ['final', 'gremien.meetings.protocolFinal'],
        ['draft', 'gremien.meetings.protocolDraft'],
        ['none', 'gremien.meetings.protocolMissing'],
      ] as const
    ).map(([value, key]) => ({ value, label: this.i18n.translate(key) })),
  );
  readonly rangeText = computed(() => this.chipText('gremien.meetings.range', this.rangeOptions(), this.range()));
  readonly protocolText = computed(() =>
    this.protocol() ? this.chipText('gremien.meetings.protocol', this.protocolOptions(), this.protocol()) : null,
  );

  private readonly filtered = computed(() => {
    const range = this.range();
    const protocol = this.protocol();
    const today = isoDay(this.now());
    const since =
      range === 'past6' || range === 'past12'
        ? `${shiftMonth(monthKey(this.now()), range === 'past6' ? -5 : -11)}-01`
        : null;
    return this.items().filter((m) => {
      const upcoming = m.status !== 'closed';
      if (range === 'upcoming' && !upcoming) return false;
      if (since && (upcoming || !m.date || m.date < since || m.date > today)) return false;
      if (protocol === 'none' && m.protocolStatus) return false;
      if (protocol === 'final' && m.protocolStatus !== 'final') return false;
      if (protocol === 'draft' && m.protocolStatus !== 'draft' && m.protocolStatus !== 'rendering') {
        return false;
      }
      return true;
    });
  });

  readonly groups = computed<readonly MeetingGroup[]>(() => {
    const locale = this.i18n.formatLocale();
    const rows = this.filtered();
    const coming = rows
      .filter((m) => m.status !== 'closed')
      .sort((a, b) => (a.date ?? '9999').localeCompare(b.date ?? '9999') || (a.startTime ?? '').localeCompare(b.startTime ?? ''));
    const upcoming: readonly MeetingGroup[] = coming.length
      ? [
          {
            key: 'upcoming',
            label: this.i18n.translate('gremien.meetings.upcoming'),
            upcoming: true,
            rows: coming.map((m) => this.toRow(m)),
          },
        ]
      : [];
    const past = rows
      .filter((m) => m.status === 'closed')
      .sort((a, b) => (b.date ?? '').localeCompare(a.date ?? ''));
    const byMonth = groupInOrder(past, (m) => (m.date ? m.date.slice(0, 7) : 'undated'));
    const months = byMonth.map(({ key, first, items }) => ({
      key,
      label: first.date ? monthYear(key, locale) : this.i18n.translate('gremien.meetings.undated'),
      upcoming: false,
      rows: items.map((m) => this.toRow(m)),
    }));
    return [...upcoming, ...months];
  });

  readonly filterActive = computed(() => this.range() !== '' || this.protocol() !== '');

  constructor() {
    effect(() => {
      const id = this.gremiumId();
      untracked(() => this.load(id));
    });
  }

  load(id = this.gremiumId()): void {
    this.sub?.unsubscribe();
    this.loading.set(true);
    this.error.set(false);
    this.sub = this.api.meetings(id).subscribe({
      next: (rows) => {
        this.items.set(rows);
        this.loading.set(false);
      },
      error: () => {
        this.items.set([]);
        this.error.set(true);
        this.loading.set(false);
      },
    });
  }

  /** The entries of the ⋮ of a row (spec 003419). */
  rowItems(m: GremiumMeeting): readonly RowMenuItem[] {
    return meetingRowItems(m, (key) => this.i18n.translate(key));
  }

  /** A row entry reads the whole meeting, then opens its dialog. */
  onRowMenu(m: GremiumMeeting, item: RowMenuItem): void {
    const target = item.id === 'settings' ? this.settingsMeeting : item.id === 'delete' ? this.deleteMeeting : null;
    if (!target) return;
    this.meetingsApi.getMeeting(m.id).subscribe({
      next: (meeting) => target.set(meeting),
      error: () => this.toast.show(this.i18n.translate('meetings.toast.actionFailed'), 'error'),
    });
  }

  settingsSaved(): void {
    this.settingsMeeting.set(null);
    this.load();
  }

  meetingDeleted(id: Uuid): void {
    this.deleteMeeting.set(null);
    this.items.update((rows) => rows.filter((r) => r.id !== id));
    this.load();
  }

  setRange(value: string): void {
    this.range.set(value as MeetingsRange);
  }

  setProtocol(value: string): void {
    this.protocol.set(value as MeetingsProtocol);
  }

  private chipText(labelKey: TranslationKey, options: FilterSelectOption[], value: string): string {
    const label = options.find((o) => o.value === value)?.label ?? '';
    return `${this.i18n.translate(labelKey)}: ${label}`;
  }

  private toRow(m: GremiumMeeting): MeetingRow {
    const locale = this.i18n.formatLocale();
    const closed = m.status === 'closed';
    const protocol = m.protocolApproved ? APPROVED : (PROTOCOL_STATUS[m.protocolStatus ?? ''] ?? NO_PROTOCOL);
    const status = closed ? protocol : meetingStatus(m.status);
    const parts = this.phone() ? this.phoneParts(m, locale) : this.wideParts(m, locale);
    return {
      meeting: m,
      sub: parts.join(' · '),
      status,
      attendance: closed ? `${m.presentCount}/${m.memberCount}` : null,
      attendanceLabel: closed
        ? this.i18n.translate('gremien.meetings.presentOf', { present: m.presentCount, total: m.memberCount })
        : null,
    };
  }

  /** The sub line on a phone: only the date without the year. */
  private phoneParts(m: GremiumMeeting, locale: string): readonly string[] {
    return m.date ? [weekdayDate(m.date, locale, { year: false })] : [];
  }

  /** The sub line on a wide screen: the date, the time and the number of agenda items. */
  private wideParts(m: GremiumMeeting, locale: string): readonly string[] {
    const date = weekdayDate(m.date, locale);
    const time = [shortTime(m.startTime), shortTime(m.endTime)].filter(Boolean).join('–');
    return [
      ...[date, time].filter(Boolean),
      topsLabel(m.agendaItemCount, (k, p) => this.i18n.translate(k, p)),
    ];
  }
}
