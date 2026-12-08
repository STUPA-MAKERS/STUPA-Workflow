import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiClient } from '@core/api/api-client.service';
import { problemCode } from '@core/api/problem';
import type {
  GuestsMode,
  Meeting,
  MeetingDefaults,
  MeetingForm,
  MeetingKind,
  MeetingMember,
} from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  DatepickerComponent,
  DialogComponent,
  InputComponent,
  NoteComponent,
  SegBarComponent,
  SelectFieldComponent,
  type SelectFieldOption,
  type SelectOption,
  TimeInputComponent,
  ToastService,
  DialogBodyDirective,
} from '@stupa-makers/ui-kit';
import { AdminOptionsService } from '../../../pages/admin/admin-options.service';
import {
  firstMeetingOptions,
  lateInviteDays,
  locationError,
  locationTooLong,
  meetingFormOptions,
  meetingKindOptions,
} from '../meeting-kind.util';
import { PublicJoinSettingsComponent } from '../public-join/public-join-settings.component';
import { longDate } from '@shared/date-format';
import { personLabel } from '@shared/person-label.util';

/**
 * "Sitzung anlegen" in two steps.
 *
 * Step 1 asks for the Gremium, the kind, the date, the start, an optional end, the
 * place and the form. A Wiederholungssitzung also asks for its first meeting (spec 000940).
 * Step 2 asks
 * for the title (prefilled from step 1) and the minute-taker. Only members with
 * `protocol.write` in the Gremium can keep the minutes, so the list offers only
 * them. The dialog creates the meeting and opens its page.
 *
 * The Gremium list holds every Gremium for an admin and the Gremien with
 * `session.manage` for everybody else. The server refuses every other Gremium.
 *
 * The time fields are always 24 h, because the native type="time" follows the browser locale
 * (AM/PM). One pair of buttons serves both steps, because a slot projects only direct children.
 */

@Component({
  selector: 'app-create-meeting-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DialogBodyDirective,
    PublicJoinSettingsComponent,
    FormsModule,
    TranslatePipe,
    DialogComponent,
    ButtonComponent,
    SelectFieldComponent,
    DatepickerComponent,
    TimeInputComponent,
    InputComponent,
    NoteComponent,
    SegBarComponent,
  ],
  templateUrl: './create-meeting-dialog.component.html',
  styleUrl: './create-meeting-dialog.component.scss',
})
export class CreateMeetingDialogComponent {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly options = inject(AdminOptionsService);

  readonly open = input(false);
  /** The Gremium to preselect, for example the active list filter. */
  readonly gremiumId = input('');
  /** The dialog closed, with or without a new meeting. */
  readonly closed = output<void>();

  readonly step = signal<1 | 2>(1);
  readonly creating = signal(false);
  readonly gremium = signal('');
  readonly date = signal('');
  readonly time = signal('');
  /** Optional end. It must be after the start. */
  readonly endTime = signal('');
  readonly title = signal('');
  /** Optional at create time. The meeting needs a minute-taker before it starts. */
  readonly keeper = signal('');
  /** Public participation over a QR code, with the guest mode. */
  readonly publicJoin = signal(false);
  readonly guestsMode = signal<GuestsMode>('watch');
  /** A new meeting is an ordinary one in presence (spec 000903, 000907). */
  readonly kind = signal<MeetingKind>('ordinary');
  /** The first meeting of a Wiederholungssitzung (spec 000940). */
  readonly repeatOf = signal('');
  /** The meetings of the chosen Gremium. */
  readonly meetings = signal<Meeting[]>([]);
  readonly repeatOfOptions = computed(() =>
    firstMeetingOptions(this.meetings(), this.i18n.formatLocale(), this.date()),
  );
  /** A Wiederholungssitzung names a first meeting that the list still holds. */
  readonly repeatOfMissing = computed(
    () => this.kind() === 'repeat' && !this.repeatOfOptions().some((o) => o.value === this.repeatOf()),
  );
  readonly location = signal('');
  readonly form = signal<MeetingForm>('presence');
  readonly kindOptions = computed(() => meetingKindOptions(this.i18n));
  readonly formOptions = computed(() => meetingFormOptions(this.i18n));
  /** The place is too long for the server. */
  readonly locationTooLong = computed(() => locationTooLong(this.location()));
  readonly locationError = computed(() => locationError(this.i18n, this.location()));
  /** What the chosen Gremium allows: a guest ballot only with its switch and no quorum. */
  readonly defaults = signal<MeetingDefaults | null>(null);
  /** The invitation period that the date misses, else `null`. It never blocks the save (spec 000918). */
  readonly lateInvite = computed(() => lateInviteDays(this.date(), this.kind(), this.defaults()));
  readonly members = signal<MeetingMember[]>([]);
  readonly gremiumOptions = signal<SelectOption[]>([]);
  /** The Gremium list arrived. Before that an empty list is no "no Gremium" case. */
  readonly optionsLoaded = signal(false);
  /** The last prefilled title. A title that the user changed stays. */
  private lastPrefill = '';

  /** Only a member with `protocol.write` can keep the minutes (422 otherwise). */
  readonly keeperOptions = computed<SelectFieldOption[]>(() => {
    const none = this.i18n.translate('meetings.protokollant.none');
    return [
      { value: '', label: none, person: { name: none, icon: 'user' } },
      ...this.members()
        .filter((m) => m.canKeepProtocol)
        .map((m) => {
          const label = personLabel(m, this.i18n);
          return { value: m.principalId, label, person: { name: label, principalId: m.principalId } };
        }),
    ];
  });

  readonly step1Valid = computed(
    () =>
      !!this.gremium() &&
      !!this.date().trim() &&
      !!this.time().trim() &&
      !this.locationTooLong() &&
      !this.repeatOfMissing(),
  );
  readonly step2Valid = computed(() => this.step1Valid() && !!this.title().trim());

  constructor() {
    effect(() => {
      if (this.open()) untracked(() => this.reset());
    });
  }

  /** Start empty on every opening, with the preselected Gremium. */
  private reset(): void {
    this.step.set(1);
    this.creating.set(false);
    this.date.set('');
    this.time.set('');
    this.endTime.set('');
    this.title.set('');
    this.keeper.set('');
    this.publicJoin.set(false);
    this.guestsMode.set('watch');
    this.kind.set('ordinary');
    this.repeatOf.set('');
    this.meetings.set([]);
    this.location.set('');
    this.form.set('presence');
    this.members.set([]);
    this.lastPrefill = '';
    this.gremium.set(this.gremiumId());
    if (this.optionsLoaded()) this.keepKnownGremium();
    else this.loadOptions();
    if (this.gremium()) this.loadMembers(this.gremium());
  }

  private loadOptions(): void {
    this.options.gremiumOptions().subscribe({
      next: (opts) => {
        const managed = new Set(this.auth.sessionManageGremien());
        this.gremiumOptions.set(
          // `meeting.edit_all` creates a meeting in every Gremium (spec 003318).
          this.auth.isAdmin() || this.auth.can('meeting.edit_all')
            ? opts
            : opts.filter((o) => managed.has(o.value)),
        );
        this.optionsLoaded.set(true);
        this.keepKnownGremium();
      },
      error: () => {
        this.gremiumOptions.set([]);
        this.optionsLoaded.set(true);
        this.keepKnownGremium();
      },
    });
  }

  /** A preselected Gremium that the user cannot manage is no choice. */
  private keepKnownGremium(): void {
    const id = this.gremium();
    if (id && !this.gremiumOptions().some((o) => o.value === id)) {
      this.gremium.set('');
      this.members.set([]);
    }
  }

  onGremiumChange(id: string): void {
    this.gremium.set(id);
    this.keeper.set('');
    this.repeatOf.set('');
    this.members.set([]);
    this.meetings.set([]);
    if (id) this.loadMembers(id);
  }

  private loadDefaults(gremiumId: string): void {
    this.defaults.set(null);
    this.api.meetingDefaults(gremiumId).subscribe({
      next: (d) => {
        if (this.gremium() !== gremiumId) return;
        this.defaults.set(d);
        this.guestsMode.set(d.guestsVoteAllowed ? 'vote' : 'watch');
      },
      error: () => {},
    });
  }

  /** A late answer for a Gremium that the user changed since then is stale. */
  private loadMembers(gremiumId: string): void {
    this.loadDefaults(gremiumId);
    this.api.listMeetings(gremiumId).subscribe({
      next: (rows) => {
        if (this.gremium() === gremiumId) this.meetings.set(rows);
      },
      error: () => this.meetings.set([]),
    });
    this.api.listMeetingMembers(gremiumId).subscribe({
      next: (rows) => {
        if (this.gremium() === gremiumId) this.members.set(rows);
      },
      error: () => this.members.set([]),
    });
  }

  /** Step 1 → 2. Prefill the title, unless the user typed one. */
  next(): void {
    if (!this.step1Valid()) return;
    if (this.endTime().trim() && this.endTime().trim() <= this.time().trim()) {
      this.toast.show(this.i18n.translate('meetings.create.endBeforeStart'), 'error');
      return;
    }
    const committee = this.gremiumOptions().find((o) => o.value === this.gremium())?.label ?? '';
    const suggestion = this.i18n.translate('meetings.create.namePrefill', {
      committee,
      date: longDate(this.date().trim(), this.i18n.formatLocale()) || this.date().trim(),
    });
    if (!this.title().trim() || this.title() === this.lastPrefill) {
      this.title.set(suggestion);
      this.lastPrefill = suggestion;
    }
    this.step.set(2);
  }

  back(): void {
    this.step.set(1);
  }

  cancel(): void {
    this.closed.emit();
  }

  submit(): void {
    if (this.step() === 1) {
      this.next();
      return;
    }
    if (!this.step2Valid() || this.creating()) return;
    this.creating.set(true);
    this.api
      .createMeeting({
        title: this.title().trim(),
        gremiumId: this.gremium(),
        date: this.date().trim(),
        startTime: this.time().trim(),
        endTime: this.endTime().trim() || null,
        protokollantId: this.keeper() || null,
        kind: this.kind(),
        ...(this.kind() === 'repeat' ? { repeatOfId: this.repeatOf() } : {}),
        location: this.location().trim() || null,
        form: this.form(),
        ...(this.publicJoin() ? { publicJoin: true, guestsMode: this.guestsMode() } : {}),
      })
      .subscribe({
        next: (m) => {
          this.creating.set(false);
          this.toast.show(this.i18n.translate('meetings.toast.created'), 'success');
          this.closed.emit();
          void this.router.navigate(['/meetings', m.id]);
        },
        error: (err: unknown) => {
          this.creating.set(false);
          const code = problemCode(err);
          const key =
            code === 'guests_vote_off' || code === 'guests_vote_needs_no_quorum'
              ? 'guests.toast.voteOff'
              : code === 'repeat_first_meeting_invalid' || code === 'repeat_needs_first_meeting'
                ? 'meetings.repeatOf.invalid'
                : 'meetings.toast.createFailed';
          this.toast.show(this.i18n.translate(key), 'error');
        },
      });
  }
}
