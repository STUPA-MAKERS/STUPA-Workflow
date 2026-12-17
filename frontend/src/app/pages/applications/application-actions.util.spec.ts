import type { Transition } from '@core/api/models';
import {
  applicationActions,
  applicationPdfFile,
  applicationRowSections,
  type ApplicationActionFacts,
} from './application-actions.util';

const t = (key: string): string => key;
const ALL = [
  'org.application.status.change',
  'org.application.edit',
  'org.application.decision.record',
  'org.application.status.force',
  'org.application.archive',
  'org.application.delete',
];
const facts = (over: Partial<ApplicationActionFacts> = {}, perms: string[] = ALL): ApplicationActionFacts => ({
  can: (p) => perms.includes(p),
  observed: false,
  state: { kind: 'vote', isInitial: false, isDenied: false, editAllowed: true },
  archived: false,
  ...over,
});
const TRANSITIONS = [
  { id: 'go', label: 'Weiter', color: null, addsToAgenda: false },
  { id: 'agenda', label: '', color: null, addsToAgenda: true },
  { id: 'no', label: 'Ablehnen', color: '#c0392b', addsToAgenda: false },
] as unknown as Transition[];
const ids = (items: readonly { readonly id: string }[]): string[] => items.map((i) => i.id);

/** One function gives the row and the detail of an Antrag their actions (spec 003433). */
describe('applicationActions', () => {
  it('lists every action in the order of the spec', () => {
    const actions = applicationActions(facts(), TRANSITIONS, t);
    expect(actions.transitions).toEqual([
      { id: 't:go', label: 'Weiter', icon: 'play', danger: false },
      { id: 't:agenda', label: 'applications.transitions.fallback', icon: 'cal', danger: false },
      { id: 't:no', label: 'Ablehnen', icon: 'x', danger: true },
    ]);
    expect(ids(actions.main)).toEqual(['outside', 'force', 'archive', 'pdf']);
    expect(ids(actions.danger)).toEqual(['delete']);
    expect(actions.main[2].label).toBe('applications.row.archive');
  });

  it('gives an observer no transition, no new version and no decision', () => {
    const actions = applicationActions(facts({ observed: true }), TRANSITIONS, t);
    expect(actions.transitions).toEqual([]);
    expect(ids(actions.main)).toEqual(['force', 'archive', 'pdf']);
  });

  it('offers "Erneut beantragen" first, and only in a terminal state (spec 001720)', () => {
    const closed = facts({ state: { kind: 'normal', isTerminal: true, editAllowed: false } });
    expect(ids(applicationActions(closed, [], t).main)).toEqual(['newVersion', 'force', 'archive', 'pdf']);
    expect(ids(applicationActions(closed, [], t, ['newVersion']).main)).not.toContain('newVersion');
    const deniedOpen = facts({ state: { kind: 'normal', isDenied: true, editAllowed: false } });
    expect(ids(applicationActions(deniedOpen, [], t).main)).not.toContain('newVersion');
    const returned = facts({ state: { kind: 'normal', isInitial: false, editAllowed: true } });
    expect(ids(applicationActions(returned, [], t).main)).not.toContain('newVersion');
    expect(ids(applicationActions(facts({ state: null }), [], t).main)).toEqual(['force', 'archive', 'pdf']);
    const reader = facts({ state: { kind: 'normal', isTerminal: true, editAllowed: false } }, ['org.application.view']);
    expect(ids(applicationActions(reader, [], t).main)).toEqual(['pdf']);
  });

  it('leaves out the omitted ids and names the way back from the archive', () => {
    const actions = applicationActions(facts({ archived: true }), [], t, ['newVersion', 'pdf']);
    expect(ids(actions.main)).toEqual(['outside', 'force', 'archive']);
    expect(actions.main[2].label).toBe('applications.row.unarchive');
  });

  it('gives a reader without rights only the PDF', () => {
    const actions = applicationActions(facts({}, []), TRANSITIONS, t);
    expect(actions.transitions).toEqual([]);
    expect(ids(actions.main)).toEqual(['pdf']);
    expect(actions.danger).toEqual([]);
  });
});

describe('applicationRowSections', () => {
  it('puts the transitions under their heading and drops empty groups', () => {
    const sections = applicationRowSections(applicationActions(facts(), TRANSITIONS, t), t);
    expect(sections.map((s) => s.label)).toEqual(['applications.transitions.title', undefined, undefined]);
    const bare = applicationRowSections(applicationActions(facts({}, []), [], t), t);
    expect(bare).toEqual([{ items: [{ id: 'pdf', label: 'applications.detail.openPdf', icon: 'file' }] }]);
  });
});

describe('applicationPdfFile', () => {
  it('names the PDF after the title', () => {
    expect(applicationPdfFile('/api', 'a1', 'Flyer')).toEqual({ name: 'Flyer.pdf', url: '/api/applications/a1/pdf', kind: 'pdf' });
  });
});
