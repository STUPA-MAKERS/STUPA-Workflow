import type { Transition } from '@core/api/models';
import type { TranslationKey } from '@core/i18n/translations';
import type { RowMenuItem, RowMenuSection } from '@stupa-makers/ui-kit';
import { isRejection } from './applications.util';

type Translate = (key: TranslationKey) => string;

/** The state of an Antrag, as far as its actions need it. */
export interface ApplicationActionState {
  readonly kind?: string;
  readonly isInitial?: boolean;
  readonly isDenied?: boolean;
  readonly editAllowed: boolean;
}

/** What decides the actions of an Antrag, for its row and its detail (spec 003433). */
export interface ApplicationActionFacts {
  readonly can: (permission: string) => boolean;
  /** The person only observes the Antrag. */
  readonly observed: boolean;
  readonly state: ApplicationActionState | null | undefined;
  readonly archived: boolean;
}

/** The actions of an Antrag in three groups, in the order of spec 003433. */
export interface ApplicationActions {
  readonly transitions: readonly RowMenuItem[];
  readonly main: readonly RowMenuItem[];
  readonly danger: readonly RowMenuItem[];
}

/** The person may fire transitions: never as an observer (spec 003433). */
export function mayFireTransitions(facts: ApplicationActionFacts): boolean {
  return facts.can('application.transition') && !facts.observed;
}

/** The transitions the person may fire. */
export function visibleTransitions(
  facts: ApplicationActionFacts,
  transitions: readonly Transition[],
): readonly Transition[] {
  return mayFireTransitions(facts) ? transitions : [];
}

/** "Neue Fassung" for a denied Antrag or one sent back for changes (spec 001720). */
export function offersNewVersion(facts: ApplicationActionFacts): boolean {
  const state = facts.state;
  if (!state || !facts.can('application.manage') || facts.observed) return false;
  return Boolean(state.isDenied) || (state.editAllowed && !state.isInitial);
}

/** "Beschluss erfassen" for an Antrag in a vote state (spec 001600). */
export function offersOutsideDecision(facts: ApplicationActionFacts): boolean {
  return !facts.observed && facts.state?.kind === 'vote' && facts.can('application.record_decision');
}

/** The entry of one transition: its label, and its icon from its kind. */
export function transitionItem(tr: Transition, t: Translate): RowMenuItem {
  return {
    id: `t:${tr.id}`,
    label: tr.label || t('applications.transitions.fallback'),
    icon: isRejection(tr) ? 'x' : tr.addsToAgenda ? 'cal' : 'play',
    danger: isRejection(tr),
  };
}

/** "Archivieren" or "Aus Archiv holen", or null without the right. The swipe uses it too. */
export function archiveItem(facts: ApplicationActionFacts, t: Translate): RowMenuItem | null {
  if (!facts.can('application.archive')) return null;
  return {
    id: 'archive',
    label: t(facts.archived ? 'applications.row.unarchive' : 'applications.row.archive'),
    icon: 'archive',
  };
}

/** "Status setzen", or null without the right. The swipe uses it too. */
export function forceItem(facts: ApplicationActionFacts, t: Translate): RowMenuItem | null {
  if (!facts.can('application.force_status')) return null;
  return { id: 'force', label: t('applications.detail.forceStatus'), icon: 'flow' };
}

/**
 * The actions of an Antrag (spec 003433). The row shows them all in its ⋮ menu. The detail
 * shows the transitions and "Neue Fassung" as buttons and leaves out the ids in `omit`.
 */
export function applicationActions(
  facts: ApplicationActionFacts,
  transitions: readonly Transition[],
  t: Translate,
  omit: readonly string[] = [],
): ApplicationActions {
  const keep = (item: RowMenuItem | null): readonly RowMenuItem[] =>
    item && !omit.includes(item.id) ? [item] : [];
  const newVersion: RowMenuItem = { id: 'newVersion', label: t('status.newVersion.action'), icon: 'copy' };
  const outside: RowMenuItem = { id: 'outside', label: t('outsideDecision.title'), icon: 'check' };
  const pdf: RowMenuItem = { id: 'pdf', label: t('applications.detail.openPdf'), icon: 'file' };
  const remove: RowMenuItem = { id: 'delete', label: t('applications.detail.delete'), icon: 'trash', danger: true };
  return {
    transitions: visibleTransitions(facts, transitions).map((tr) => transitionItem(tr, t)),
    main: [
      ...keep(offersNewVersion(facts) ? newVersion : null),
      ...keep(offersOutsideDecision(facts) ? outside : null),
      ...keep(forceItem(facts, t)),
      ...keep(archiveItem(facts, t)),
      ...keep(pdf),
    ],
    danger: keep(facts.can('application.delete') ? remove : null),
  };
}

/** The ⋮ menu of a row: the transitions under their heading, then the rest (spec 003433). */
export function applicationRowSections(actions: ApplicationActions, t: Translate): readonly RowMenuSection[] {
  const sections: readonly RowMenuSection[] = [
    { label: t('applications.transitions.title'), items: [...actions.transitions] },
    { items: [...actions.main] },
    { items: [...actions.danger] },
  ];
  return sections.filter((section) => section.items.length);
}

/** The PDF of an Antrag for the file viewer; the server renders it as the reader sees it. */
export function applicationPdfFile(
  apiBase: string,
  id: string,
  title: string,
): { readonly name: string; readonly url: string; readonly kind: 'pdf' } {
  return { name: `${title}.pdf`, url: `${apiBase}/applications/${id}/pdf`, kind: 'pdf' };
}
