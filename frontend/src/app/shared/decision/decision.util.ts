import type { DecisionProposal } from '@core/api/models';
import type { Translate } from '@core/i18n/translations';
import { formatMoney } from '@shared/format-money';

/** At most this many conditions, each 1 to MAX_CONDITION_LENGTH characters (as the server). */
export const MAX_CONDITIONS = 20;
export const MAX_CONDITION_LENGTH = 1000;

/**
 * The editor state of a decision proposal (approval with deviations).
 *
 * `amount` is the canonical decimal string of the currency input (`"900.00"`, `''` for
 * empty). `conditions` keeps empty rows while the user types; `toProposal` drops them.
 */
export interface DecisionDraft {
  readonly enabled: boolean;
  readonly amount: string;
  readonly conditions: readonly string[];
}

/** The first problem of a draft, or null. The keys are i18n keys. */
export type DecisionDraftError =
  | 'decision.error.amountInvalid'
  | 'decision.error.amountRequired'
  | 'decision.error.amountExceeds'
  | 'decision.error.conditionLength'
  | 'decision.error.conditionCount';

/**
 * A new draft with the amount set to the requested amount. It is switched off, unless
 * the move must name the approved amount (`required`, spec 001610).
 */
export function emptyDraft(requested: string | null | undefined, required = false): DecisionDraft {
  return { enabled: required, amount: requested ?? '', conditions: [] };
}

/**
 * The draft of a stored proposal, for the edit or the repeat of a vote: switched on,
 * the approved amount or the requested one ("as requested"), and the conditions.
 */
export function draftOf(
  proposal: DecisionProposal | null | undefined,
  requested: string | null | undefined,
): DecisionDraft {
  if (!proposal) return emptyDraft(requested);
  return {
    enabled: true,
    amount: proposal.approvedAmount ?? requested ?? '',
    conditions: [...proposal.conditions],
  };
}

function toNumber(value: string | null | undefined): number | null {
  if (value === null || value === undefined || value.trim() === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

/** The conditions that count: trimmed, empty rows dropped. */
export function cleanConditions(conditions: readonly string[]): readonly string[] {
  return conditions.map((c) => c.trim()).filter((c) => c.length > 0);
}

/**
 * Check a draft as the server does: an amount greater than 0 with at most two decimals
 * and not above the requested amount, at most 20 conditions of 1 to 1000 characters.
 * A switched-off draft has no error. A `required` draft must name the amount. A `later`
 * change of an approval (spec 001620) takes 0 € and an amount above the requested one
 * (spec 001622).
 */
export function draftError(
  draft: DecisionDraft,
  requested: string | null | undefined,
  required = false,
  later = false,
): DecisionDraftError | null {
  if (!draft.enabled) return null;
  const req = toNumber(requested);
  if (required && draft.amount.trim() === '') return 'decision.error.amountRequired';
  if (draft.amount.trim() !== '') {
    const amount = toNumber(draft.amount);
    const low = later ? amount !== null && amount < 0 : amount !== null && amount <= 0;
    if (amount === null || low || req === null || !/^\d+(\.\d{1,2})?$/.test(draft.amount)) {
      return 'decision.error.amountInvalid';
    }
    if (amount > req && !later) return 'decision.error.amountExceeds';
  }
  return conditionsError(draft.conditions);
}

/** Check a list of conditions as the server does: at most 20, each at most 1000 characters. */
export function conditionsError(
  list: readonly string[],
): 'decision.error.conditionCount' | 'decision.error.conditionLength' | null {
  const conditions = cleanConditions(list);
  if (conditions.length > MAX_CONDITIONS) return 'decision.error.conditionCount';
  if (conditions.some((c) => c.length > MAX_CONDITION_LENGTH)) {
    return 'decision.error.conditionLength';
  }
  return null;
}

/**
 * The proposal of a draft for the server, or null when the draft is off or changes
 * nothing. An amount equal to the requested one (or empty) goes as `null` ("as
 * requested"). A `required` draft always sends its amount, because the server needs
 * the confirmed amount of every approval (spec 001610).
 */
export function toProposal(
  draft: DecisionDraft,
  requested: string | null | undefined,
  required = false,
): DecisionProposal | null {
  const conditions = cleanConditions(draft.conditions);
  if (required) return { approvedAmount: draft.amount, conditions };
  if (!draft.enabled) return null;
  const amount = toNumber(draft.amount);
  const req = toNumber(requested);
  const approvedAmount = amount !== null && amount !== req ? draft.amount : null;
  if (approvedAmount === null && conditions.length === 0) return null;
  return { approvedAmount, conditions };
}

/** The signed difference `approved − requested` as money ("−350,00 €"), or `''`. */
export function formatDiff(
  requested: string | null | undefined,
  approved: string | null | undefined,
  locale: string,
  currency: string | null = 'EUR',
): string {
  const req = toNumber(requested);
  const appr = toNumber(approved);
  if (req === null || appr === null || req === appr) return '';
  const diff = Math.round((appr - req) * 100) / 100;
  return formatMoney(diff, locale, { currency, signed: true });
}

/** "1 Auflage" / "2 Auflagen". */
export function conditionCount(n: number, t: Translate): string {
  return n === 1 ? t('decision.conditionCount.one') : t('decision.conditionCount.other', { n });
}

/**
 * The prefill of the decision question of an application vote.
 *
 * Without a deviation it is the plain question. With one it names the approved amount
 * (with the requested one) and/or the number of conditions.
 */
export function decisionQuestion(
  name: string,
  proposal: DecisionProposal | null,
  requested: string | null | undefined,
  locale: string,
  t: Translate,
): string {
  if (!proposal) return t('meetings.vote.questionPrefill', { name });
  const n = proposal.conditions.length;
  if (proposal.approvedAmount !== null) {
    const params = {
      name,
      approved: formatMoney(proposal.approvedAmount, locale),
      requested: formatMoney(requested, locale),
    };
    return n
      ? t('meetings.vote.questionPrefillDecision', { ...params, conditions: conditionCount(n, t) })
      : t('meetings.vote.questionPrefillAmount', params);
  }
  return t('meetings.vote.questionPrefillConditions', { name, conditions: conditionCount(n, t) });
}

/** The line of a status change that carried a decision, for the history. */
export function decisionHistoryLine(
  decision: {
    readonly requestedAmount: string | null;
    readonly approvedAmount: string | null;
    readonly amountDeviates: boolean;
    readonly conditionCount: number;
  },
  locale: string,
  currency: string | null,
  t: Translate,
): string | null {
  const n = decision.conditionCount;
  if (decision.amountDeviates) {
    const params = {
      approved: formatMoney(decision.approvedAmount, locale, { currency }),
      requested: formatMoney(decision.requestedAmount, locale, { currency }),
    };
    return n
      ? t('applications.history.decisionAmountConditions', {
          ...params,
          conditions: conditionCount(n, t),
        })
      : t('applications.history.decisionAmount', params);
  }
  return n ? t('applications.history.decisionConditions', { conditions: conditionCount(n, t) }) : null;
}
