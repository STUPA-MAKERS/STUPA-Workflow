/**
 * API of the feature Personal (`/api/staff` and `/api/admin/staff`, spec 003632, 003636).
 *
 * The server decides what a person reads: a field that the reader must not see is `null`
 * (spec 003602). The client only binds the data. A time is a number of minutes, a day is
 * `YYYY-MM-DD`, a number of days is a decimal string with one place.
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { IsoDateTime, Uuid } from '@core/api/models';
import { httpParams } from './http-params';

/** What an absence kind does to the balances (spec 003610). */
export type StaffEffect = 'vacation' | 'time_off' | 'ist_equals_soll' | 'none';
/** The state of a month (spec 003619, 003620). */
export type StaffMonthState = 'open' | 'closed' | 'signed_off';
/** The state of an absence or a request (spec 003612, 003613). */
export type StaffAbsenceState = 'requested' | 'approved' | 'rejected' | 'withdrawn' | 'cancelled';
/** A case that marks a day, a request or a balance (spec 003609). */
export type StaffHintCase =
  | 'missing_break'
  | 'long_day'
  | 'auto_end'
  | 'no_approver'
  | 'over_balance'
  | 'proposal';

/** An employment in a list. */
export interface StaffEmployment {
  readonly id: Uuid;
  readonly principalId: Uuid;
  readonly name: string;
  readonly active: boolean;
  readonly startsOn: string;
  readonly endsOn: string | null;
}

/** A value set: the SOLL of each weekday (Monday first) and the vacation days of a year. */
export interface StaffValueSet {
  readonly id: Uuid;
  readonly validFrom: string;
  readonly sollMinutes: readonly number[];
  readonly vacationDays: string;
}

/** The body of a value set. */
export type StaffValueSetIn = Omit<StaffValueSet, 'id'>;

/** Start values of an employment (spec 003618). */
export interface StaffStartValue {
  readonly id: Uuid;
  readonly onDate: string;
  readonly creditMinutes: number;
  readonly vacationDays: string;
}

/** A correction of a balance (spec 003616). */
export interface StaffCorrection extends StaffStartValue {
  readonly reason: string;
}

/** The vacation of one calendar year. */
export interface StaffVacation {
  readonly year: number;
  readonly carryOver: string;
  readonly carryOverLeft: string;
  readonly entitlement: string;
  readonly used: string;
  readonly corrections: string;
  readonly remaining: string;
  /** The entitlement of a partial year is a proposal until a manager confirms it (spec 003617). */
  readonly proposal: boolean;
}

/** The balances of an employment at a day. */
export interface StaffBalances {
  readonly onDate: string;
  readonly creditMinutes: number;
  readonly vacation: StaffVacation;
}

/** The entitlement of one calendar year; a proposal waits for a manager (spec 003617). */
export interface StaffEntitlement {
  readonly year: number;
  readonly days: string;
  readonly proposal: boolean;
}

/** An employment with all its values. */
export interface StaffEmploymentDetail extends StaffEmployment {
  readonly valueSets: readonly StaffValueSet[];
  readonly startValues: readonly StaffStartValue[];
  readonly corrections: readonly StaffCorrection[];
  readonly entitlements: readonly StaffEntitlement[];
  readonly balances: StaffBalances;
}

/** What the caller is in the feature. */
export interface StaffMe {
  readonly employment: StaffEmployment | null;
  readonly approves: boolean;
  readonly manages: boolean;
  readonly views: boolean;
  readonly clockedInSince: IsoDateTime | null;
}

/** A time entry (spec 003605). */
export interface StaffEntry {
  readonly id: Uuid;
  readonly day: string;
  readonly beginsAt: IsoDateTime;
  readonly endsAt: IsoDateTime | null;
  readonly breakMinutes: number;
  readonly remark: string | null;
  readonly autoEnd: boolean;
}

/** The body of a time entry. `reason` is for a closed month (spec 003621). */
export interface StaffEntryIn {
  readonly beginsAt: IsoDateTime;
  readonly endsAt: IsoDateTime | null;
  readonly breakMinutes: number;
  readonly remark: string | null;
  readonly reason?: string | null;
}

/** An absence on a day; `kind` is null where the reader must not see it. */
export interface StaffDayAbsence {
  readonly id: Uuid;
  readonly kind: string | null;
  readonly part: string;
}

/** One day of a month. */
export interface StaffDay {
  readonly day: string;
  readonly soll: number;
  readonly ist: number;
  readonly difference: number;
  readonly free: boolean;
  /** The name of the free day of the list (spec 003608), else null. */
  readonly freeName: string | null;
  readonly marks: readonly string[];
  readonly entries: readonly StaffEntry[];
  readonly absences: readonly StaffDayAbsence[];
}

/** One month in a list. */
export interface StaffMonthRow {
  readonly employmentId: Uuid;
  readonly name: string;
  readonly year: number;
  readonly month: number;
  readonly state: StaffMonthState;
  readonly soll: number;
  readonly ist: number;
  readonly difference: number;
}

/** One month of an employment with its days. */
export interface StaffMonth {
  readonly employmentId: Uuid;
  readonly year: number;
  readonly month: number;
  readonly state: StaffMonthState;
  readonly closedBy: string | null;
  readonly closedAt: IsoDateTime | null;
  readonly signedBy: string | null;
  readonly signedAt: IsoDateTime | null;
  readonly reason: string | null;
  readonly noApprover: boolean;
  readonly soll: number;
  readonly ist: number;
  readonly difference: number;
  readonly balances: StaffBalances;
  readonly days: readonly StaffDay[];
  readonly documentId: Uuid | null;
}

/** An absence kind (spec 003610). */
export interface StaffKind {
  readonly id: Uuid;
  readonly name: string;
  readonly effect: StaffEffect;
  readonly needsDecision: boolean;
  readonly active: boolean;
}

/** The body of an absence kind. */
export type StaffKindIn = Omit<StaffKind, 'id'>;

/** The body of an absence or a request. `reason` is for a closed month. */
export interface StaffAbsenceIn {
  readonly kindId: Uuid;
  readonly firstDay: string;
  readonly lastDay: string;
  readonly firstHalf: boolean;
  readonly lastHalf: boolean;
  readonly remark: string | null;
  readonly certificate: boolean;
  readonly reason?: string | null;
}

/** What a request does before its send (spec 003612, 003614). */
export interface StaffPreview {
  readonly workDays: string;
  readonly effect: StaffEffect;
  readonly vacationAfter: string | null;
  readonly creditAfter: number | null;
  readonly overBalance: boolean;
}

/** An absence or a request. */
export interface StaffAbsence {
  readonly id: Uuid;
  readonly employmentId: Uuid;
  readonly name: string;
  readonly kindId: Uuid | null;
  readonly kind: string | null;
  readonly firstDay: string;
  readonly lastDay: string;
  readonly firstHalf: boolean;
  readonly lastHalf: boolean;
  readonly remark: string | null;
  readonly certificate: boolean | null;
  readonly state: StaffAbsenceState;
  readonly workDays: string;
  readonly returnedDays: string;
  readonly overBalance: boolean;
  readonly noApprover: boolean;
  readonly decidedBy: string | null;
  readonly decidedAt: IsoDateTime | null;
  readonly reason: string | null;
  readonly sender: string | null;
  readonly documentId: Uuid | null;
  /** The remaining vacation or the time credit after an open request, else null (spec 003614). */
  readonly vacationAfter: string | null;
  readonly creditAfter: number | null;
}

/** What waits for an approver. */
export interface StaffApprovals {
  readonly requests: readonly StaffAbsence[];
  readonly months: readonly StaffMonthRow[];
}

/** The settings of the feature (spec 003636). Limits and breaks are minutes. */
export interface StaffSettings {
  readonly region: string | null;
  readonly firstWork: number;
  readonly firstBreak: number;
  readonly secondWork: number;
  readonly secondBreak: number;
  readonly dayWork: number;
  readonly retentionYears: number;
  readonly hints: Readonly<Partial<Record<StaffHintCase, string>>>;
}

/** The stored settings with the regions of the preset. */
export interface StaffSettingsOut extends StaffSettings {
  readonly regions: readonly string[];
}

/** An entry of the list of free days (spec 003608). */
export interface StaffFreeDay {
  readonly id: Uuid;
  readonly date: string;
  readonly name: string;
  readonly half: boolean;
}

/** The body of a free day. */
export type StaffFreeDayIn = Omit<StaffFreeDay, 'id'>;

/** The body of a correction. */
export type StaffCorrectionIn = Omit<StaffCorrection, 'id'>;
/** The body of start values. */
export type StaffStartValueIn = Omit<StaffStartValue, 'id'>;

@Injectable({ providedIn: 'root' })
export class StaffApiService {
  private readonly http = inject(HttpClient);
  private readonly base = `${inject(API_BASE_URL)}/staff`;
  private readonly admin = `${inject(API_BASE_URL)}/admin/staff`;

  /** The optional text of each mark (spec 003609). */
  hints(): Observable<{ readonly hints: Readonly<Record<string, string>> }> {
    return this.http.get<{ readonly hints: Readonly<Record<string, string>> }>(`${this.base}/hints`);
  }

  clockIn(): Observable<StaffEntry> {
    return this.http.post<StaffEntry>(`${this.base}/clock/in`, {});
  }

  clockOut(): Observable<StaffEntry> {
    return this.http.post<StaffEntry>(`${this.base}/clock/out`, {});
  }

  /** The accounts without an employment whose name holds `q` (spec 003604). */
  people(q: string): Observable<readonly { readonly id: Uuid; readonly name: string }[]> {
    return this.http.get<readonly { readonly id: Uuid; readonly name: string }[]>(
      `${this.base}/people`,
      { params: httpParams({ q }) },
    );
  }

  employments(): Observable<readonly StaffEmployment[]> {
    return this.http.get<readonly StaffEmployment[]>(`${this.base}/employments`);
  }

  employment(id: Uuid): Observable<StaffEmploymentDetail> {
    return this.http.get<StaffEmploymentDetail>(this.one(id));
  }

  createEmployment(body: {
    readonly principalId: Uuid;
    readonly startsOn: string;
    readonly endsOn: string | null;
    readonly values: StaffValueSetIn;
  }): Observable<StaffEmploymentDetail> {
    return this.http.post<StaffEmploymentDetail>(`${this.base}/employments`, body);
  }

  updateEmployment(
    id: Uuid,
    body: { readonly startsOn: string; readonly endsOn: string | null },
  ): Observable<StaffEmploymentDetail> {
    return this.http.patch<StaffEmploymentDetail>(this.one(id), body);
  }

  removeEmployment(id: Uuid): Observable<void> {
    return this.http.delete<void>(this.one(id));
  }

  putValueSet(id: Uuid, body: StaffValueSetIn): Observable<StaffEmploymentDetail> {
    return this.http.put<StaffEmploymentDetail>(`${this.one(id)}/value-sets`, body);
  }

  removeValueSet(id: Uuid, valueSetId: Uuid): Observable<StaffEmploymentDetail> {
    return this.http.delete<StaffEmploymentDetail>(`${this.one(id)}/value-sets/${valueSetId}`);
  }

  putStartValue(id: Uuid, body: StaffStartValueIn): Observable<StaffEmploymentDetail> {
    return this.http.put<StaffEmploymentDetail>(`${this.one(id)}/start-values`, body);
  }

  removeStartValue(id: Uuid, startId: Uuid): Observable<StaffEmploymentDetail> {
    return this.http.delete<StaffEmploymentDetail>(`${this.one(id)}/start-values/${startId}`);
  }

  addCorrection(id: Uuid, body: StaffCorrectionIn): Observable<StaffEmploymentDetail> {
    return this.http.post<StaffEmploymentDetail>(`${this.one(id)}/corrections`, body);
  }

  /** Confirm the entitlement of a partial year (spec 003617). */
  putEntitlement(id: Uuid, year: number, days: string): Observable<StaffEmploymentDetail> {
    return this.http.put<StaffEmploymentDetail>(`${this.one(id)}/entitlements/${year}`, { days });
  }

  addEntry(id: Uuid, body: StaffEntryIn): Observable<StaffEntry> {
    return this.http.post<StaffEntry>(`${this.one(id)}/entries`, body);
  }

  updateEntry(entryId: Uuid, body: StaffEntryIn): Observable<StaffEntry> {
    return this.http.patch<StaffEntry>(`${this.base}/entries/${entryId}`, body);
  }

  removeEntry(entryId: Uuid, reason: string | null): Observable<void> {
    return this.http.post<void>(`${this.base}/entries/${entryId}/delete`, { reason });
  }

  months(id: Uuid, year: number): Observable<readonly StaffMonthRow[]> {
    return this.http.get<readonly StaffMonthRow[]>(`${this.one(id)}/months`, {
      params: httpParams({ year }),
    });
  }

  month(id: Uuid, year: number, month: number): Observable<StaffMonth> {
    return this.http.get<StaffMonth>(this.monthUrl(id, year, month));
  }

  closeMonth(id: Uuid, year: number, month: number): Observable<StaffMonth> {
    return this.http.post<StaffMonth>(`${this.monthUrl(id, year, month)}/close`, {});
  }

  returnMonth(id: Uuid, year: number, month: number, reason: string): Observable<StaffMonth> {
    return this.http.post<StaffMonth>(`${this.monthUrl(id, year, month)}/return`, { reason });
  }

  signOffMonth(id: Uuid, year: number, month: number): Observable<StaffMonth> {
    return this.http.post<StaffMonth>(`${this.monthUrl(id, year, month)}/sign-off`, {});
  }

  /** The address of the export of a year (spec 003630); the browser downloads it. */
  exportUrl(id: Uuid, year: number, locale: string): string {
    return `${this.one(id)}/export/${year}.xlsx?locale=${encodeURIComponent(locale)}`;
  }

  kinds(): Observable<readonly StaffKind[]> {
    return this.http.get<readonly StaffKind[]>(`${this.base}/kinds`);
  }

  approvals(): Observable<StaffApprovals> {
    return this.http.get<StaffApprovals>(`${this.base}/approvals`);
  }

  absences(id: Uuid, year: number): Observable<readonly StaffAbsence[]> {
    return this.http.get<readonly StaffAbsence[]>(`${this.one(id)}/absences`, {
      params: httpParams({ year }),
    });
  }

  previewAbsence(id: Uuid, body: StaffAbsenceIn): Observable<StaffPreview> {
    return this.http.post<StaffPreview>(`${this.one(id)}/absences/preview`, body);
  }

  addAbsence(id: Uuid, body: StaffAbsenceIn): Observable<StaffAbsence> {
    return this.http.post<StaffAbsence>(`${this.one(id)}/absences`, body);
  }

  updateAbsence(absenceId: Uuid, body: StaffAbsenceIn): Observable<StaffAbsence> {
    return this.http.patch<StaffAbsence>(this.absence(absenceId), body);
  }

  removeAbsence(absenceId: Uuid, reason: string | null): Observable<void> {
    return this.http.post<void>(`${this.absence(absenceId)}/delete`, { reason });
  }

  approveAbsence(absenceId: Uuid): Observable<StaffAbsence> {
    return this.http.post<StaffAbsence>(`${this.absence(absenceId)}/approve`, {});
  }

  rejectAbsence(absenceId: Uuid, reason: string): Observable<StaffAbsence> {
    return this.http.post<StaffAbsence>(`${this.absence(absenceId)}/reject`, { reason });
  }

  withdrawAbsence(absenceId: Uuid): Observable<StaffAbsence> {
    return this.http.post<StaffAbsence>(`${this.absence(absenceId)}/withdraw`, {});
  }

  cancelAbsence(absenceId: Uuid, reason: string | null): Observable<StaffAbsence> {
    return this.http.post<StaffAbsence>(`${this.absence(absenceId)}/cancel`, { reason });
  }

  settings(): Observable<StaffSettingsOut> {
    return this.http.get<StaffSettingsOut>(`${this.admin}/settings`);
  }

  putSettings(body: StaffSettings): Observable<StaffSettingsOut> {
    return this.http.put<StaffSettingsOut>(`${this.admin}/settings`, body);
  }

  adminKinds(): Observable<readonly StaffKind[]> {
    return this.http.get<readonly StaffKind[]>(`${this.admin}/kinds`);
  }

  addKind(body: StaffKindIn): Observable<StaffKind> {
    return this.http.post<StaffKind>(`${this.admin}/kinds`, body);
  }

  updateKind(id: Uuid, body: StaffKindIn): Observable<StaffKind> {
    return this.http.put<StaffKind>(`${this.admin}/kinds/${id}`, body);
  }

  removeKind(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.admin}/kinds/${id}`);
  }

  freeDays(year: number): Observable<readonly StaffFreeDay[]> {
    return this.http.get<readonly StaffFreeDay[]>(`${this.admin}/free-days`, {
      params: httpParams({ year }),
    });
  }

  addFreeDay(body: StaffFreeDayIn): Observable<StaffFreeDay> {
    return this.http.post<StaffFreeDay>(`${this.admin}/free-days`, body);
  }

  updateFreeDay(id: Uuid, body: StaffFreeDayIn): Observable<StaffFreeDay> {
    return this.http.put<StaffFreeDay>(`${this.admin}/free-days/${id}`, body);
  }

  removeFreeDay(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.admin}/free-days/${id}`);
  }

  private one(id: Uuid): string {
    return `${this.base}/employments/${id}`;
  }

  private monthUrl(id: Uuid, year: number, month: number): string {
    return `${this.one(id)}/months/${year}/${month}`;
  }

  private absence(id: Uuid): string {
    return `${this.base}/absences/${id}`;
  }
}
