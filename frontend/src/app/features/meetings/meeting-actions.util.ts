import type { Meeting } from '@core/api/models';
import type { TranslationKey } from '@core/i18n/translations';
import type { RowMenuItem } from '@stupa-makers/ui-kit';

/** The rights that the actions of a meeting depend on: a `Meeting` or a row of the tab Sitzungen of a team. */
export type MeetingRights = Partial<Pick<Meeting, 'canEdit' | 'canManage' | 'canDelete'>>;

export interface MeetingActions {
  readonly settings: RowMenuItem | null;
  readonly delete: RowMenuItem | null;
}

/**
 * The actions of a meeting that act on the whole meeting: the meeting page and the rows of
 * the list take them from here (spec 003417, github.com/STUPA-MAKERS/ui-kit:003405).
 */
export function meetingActions(m: MeetingRights, t: (key: TranslationKey) => string): MeetingActions {
  return {
    settings: m.canEdit ?? m.canManage
      ? { id: 'settings', label: t('meetings.settings.title'), icon: 'edit' }
      : null,
    delete: m.canDelete
      ? { id: 'delete', label: t('meetings.delete.title'), icon: 'trash', danger: true }
      : null,
  };
}

/** The entries of the ⋮ of a row: Einstellungen and Löschen (specs 003417, 003419). */
export function meetingRowItems(m: MeetingRights, t: (key: TranslationKey) => string): readonly RowMenuItem[] {
  const a = meetingActions(m, t);
  return [a.settings, a.delete].filter((i): i is RowMenuItem => i !== null);
}
