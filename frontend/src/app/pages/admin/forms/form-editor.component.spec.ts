import { toastWith } from '../../../../testing/load-error';
import { ActivatedRoute, convertToParamMap } from '@angular/router';
import { of, throwError } from 'rxjs';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ToastService } from '@stupa-makers/ui-kit';
import type { FormFieldDef, I18nMap } from '@core/api/models';
import { AdminApiService } from '../admin-api.service';
import type { ApplicationTypeFull, FormDraft } from '../admin.models';
import { FIELD_TYPES, groupsFromFields, groupsToFields } from '../form-field.util';
import { FormEditorComponent } from './form-editor.component';
import { FormEditorViewComponent, type FormFieldDef as KitFormFieldDef } from '@stupa-makers/ui-kit/views/form-editor';
import { By } from '@angular/platform-browser';
import type { ComponentFixture } from '@angular/core/testing';
import { TeamsApiService } from '@core/api/teams.service';

const TYPE: ApplicationTypeFull = {
  id: 'f1',
  name: { de: 'Förderantrag', en: 'Funding' },
  teamId: 'g1',
  hasBudget: false,
  activeFormVersionId: 'fv1',
};

function draft(fields: FormFieldDef[], description?: I18nMap): FormDraft {
  return { applicationTypeId: 'f1', formVersionId: 'fv1', version: 1, active: true, description, fields };
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Api = Record<string, any>;

/** The kit view of the editor body: the edits and the selection live there (kit spec 002278). */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function editorOf(fixture: ComponentFixture<FormEditorComponent>): any {
  return fixture.debugElement.query(By.directive(FormEditorViewComponent)).componentInstance;
}

async function setup(
  d: FormDraft,
  opts: {
    api?: Api;
    type?: ApplicationTypeFull | null;
    paramId?: string | null;
    teams?: () => unknown;
  } = {},
) {
  const createFormVersion = jest.fn(
    (_id: string, _fields: FormFieldDef[], _description: I18nMap, _rules?: unknown) =>
      of({ id: 'fv2' }),
  );
  const updateApplicationType = jest.fn((_id: string, _body: Record<string, unknown>) =>
    of(void 0),
  );
  const setFormActive = jest.fn((_id: string, active: boolean) =>
    of({ ...d, active, formVersionId: 'fv1' }),
  );
  const types = opts.type === undefined ? [TYPE] : opts.type === null ? [] : [opts.type];
  const api: Api = {
    listApplicationTypesFull: jest.fn(() => of(types)),
    getFormDraft: jest.fn(() => of(d)),
    createFormVersion,
    updateApplicationType,
    setFormActive,
    listConfigRevisions: jest.fn(() => of([])),
    ...opts.api,
  };
  const toast = { success: jest.fn(), error: jest.fn() };
  const id = opts.paramId === undefined ? 'f1' : opts.paramId;
  const view = await render(FormEditorComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: TeamsApiService, useValue: { list: opts.teams ?? (() => of([])) } },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      {
        provide: ActivatedRoute,
        useValue: { paramMap: of(convertToParamMap(id === null ? {} : { id })) },
      },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const c = view.fixture.componentInstance as any;
  const v = editorOf(view.fixture);
  return { ...view, c, v, api, createFormVersion, updateApplicationType, setFormActive, toast };
}

/**
 * The suite renders the whole form builder (outline, question cards, ui-kit fields) in jsdom. One
 * test takes 1–3 s alone, and more than the default 5 s while the full run keeps every core busy,
 * so the suite uses the same budget as the other heavy meeting suites.
 */
jest.setTimeout(15_000);

describe('FormEditorComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /** The ui-kit input writes its value once the model settles. */
  it('loads the draft title and questions', async () => {
    await setup(draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' }, required: true }]));
    expect(screen.getByRole('heading', { name: 'Förderantrag' })).toBeInTheDocument();
    expect(await screen.findByDisplayValue('Titel')).toBeInTheDocument();
  });

  it('loads a markerless form as a single untitled group', async () => {
    const { fixture } = await setup(
      draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(c.groups()).toHaveLength(1);
    expect(c.groups()[0].title['de']).toBe('');
    expect(c.groups()[0].fields).toHaveLength(1);
  });

  it('splits a form with section markers into titled groups', async () => {
    const { fixture } = await setup(
      draft([
        { key: 'q1', type: 'text', label: { de: 'A', en: '' } },
        { key: 'section_1', type: 'section', label: { de: 'Zweiter Schritt', en: 'Second' } },
        { key: 'q2', type: 'text', label: { de: 'B', en: '' } },
      ]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(c.groups()).toHaveLength(2);
    expect(c.groups()[0].title['de']).toBe('');
    expect(c.groups()[1].title['de']).toBe('Zweiter Schritt');
    expect(c.groups()[1].fields[0].key).toBe('q2');
  });

  it('adds a question through a group type menu', async () => {
    const { fixture } = await setup(draft([]));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(c.groups()).toHaveLength(1);
    await userEvent.click(screen.getByRole('button', { name: 'Frage hinzufügen' }));
    await userEvent.click(screen.getByRole('menuitem', { name: 'Langtext' }));
    expect(c.groups()[0].fields).toHaveLength(1);
    expect(c.groups()[0].fields[0].type).toBe('textarea');
  });

  it('adds and reorders groups', async () => {
    const { fixture } = await setup(
      draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const v = editorOf(fixture);
    v.addGroup();
    expect(c.groups()).toHaveLength(2);
    v.setGroupTitle(1, { ...c.groups()[1].title, de: 'Schritt 2' });
    v.moveGroup(1, -1);
    expect(c.groups()[0].title['de']).toBe('Schritt 2');
  });

  /**
   * With nothing changed the page shows no "Speichern", but the save itself still works. A
   * markerless single group serializes back to exactly the original flat fields.
   */
  /** (spec github.com/STUPA-MAKERS/ui-kit:000635) */
  it('"Verwerfen" reads the stored form again and hides with "Speichern"', async () => {
    const { c, v, fixture, createFormVersion } = await setup(
      draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }], { de: 'Hallo', en: '' }),
    );
    v.setDescription('de', 'Neu');
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    fixture.detectChanges();
    expect(c.description()).toEqual({ de: 'Hallo', en: '' });
    expect(createFormVersion).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Verwerfen' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('saves a normalized form version with the description', async () => {
    const { c, createFormVersion } = await setup(
      draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }], { de: 'Hallo', en: '' }),
    );
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    c.save();
    expect(createFormVersion).toHaveBeenCalledTimes(1);
    const [typeId, fields, description] = createFormVersion.mock.calls[0];
    expect(typeId).toBe('f1');
    expect(fields).toEqual([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]);
    expect(description).toEqual({ de: 'Hallo', en: '' });
  });

  it('serializes a multi-group form back to section markers', async () => {
    const { fixture, createFormVersion } = await setup(
      draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const v = editorOf(fixture);
    v.addGroup();
    v.setGroupTitle(1, { ...c.groups()[1].title, de: 'Budget' });
    v.addQuestion(1, 'currency');
    c.groups()[1].fields[0].key = 'amount';
    c.groups()[1].fields[0].label.de = 'Betrag';
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    const fields = createFormVersion.mock.calls[0][1];
    expect(fields).toEqual([
      { key: 'title', type: 'text', label: { de: 'Titel', en: '' } },
      { key: 'section_1', type: 'section', label: { de: 'Budget', en: '' } },
      { key: 'amount', type: 'currency', label: { de: 'Betrag', en: '' } },
    ]);
  });

  it('writes the question label back into the model (regression: label stayed empty)', async () => {
    const { fixture } = await setup(draft([{ key: 'sum', type: 'text', label: { de: '', en: '' } }]));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const v = editorOf(fixture);
    expect(v.errorsFor(0, 0)).toContain('label (de) is required');
    await userEvent.type(screen.getByLabelText('Bezeichnung (DE)'), 'Summe');
    expect(c.groups()[0].fields[0].label.de).toBe('Summe');
    expect(v.errorsFor(0, 0)).not.toContain('label (de) is required');
  });

  /** Spec 000761: an Antragsart cannot get a budget while Budget is off. */
  it('has no "Mit Budget" while Budget is off', async () => {
    localStorage.setItem('ap.features.off', JSON.stringify(['budget']));
    const { fixture } = await setup(draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]));
    localStorage.removeItem('ap.features.off');
    fixture.detectChanges();
    expect(screen.queryByText('Mit Budget')).toBeNull();
  });

  /** The saved state is the new baseline, so "Speichern" goes away. */
  it('toggles "Mit Budget" and persists it on the type (budget)', async () => {
    const { fixture, updateApplicationType } = await setup(
      draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(c.hasBudget()).toBe(false);
    c.hasBudget.set(true);
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(updateApplicationType).toHaveBeenCalledTimes(1);
    expect(updateApplicationType.mock.calls[0][1]).toEqual(
      expect.objectContaining({ hasBudget: true }),
    );
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    c.hasBudget.set(false);
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
  });

  it('sets question fields and one option label without touching the others', async () => {
    const { c, v } = await setup(
      draft([
        {
          key: 'pick',
          type: 'select',
          label: { de: 'Wahl', en: '' },
          options: [
            { value: 'a', label: { de: 'A', en: '' } },
            { value: 'b', label: { de: 'B', en: '' } },
          ],
        },
        { key: 'note', type: 'text', label: { de: 'Notiz', en: '' } },
      ]),
    );
    const before = c.groups()[0].fields[1];
    v.setQuestion({ gi: 0, qi: 0 }, { help: { de: 'Hilfe', en: '' } });
    v.setOptionLabel({ gi: 0, qi: 0 }, 1, { de: 'Bé', en: 'B' });
    v.setOptionLabel({ gi: 0, qi: 1 }, 0, { de: 'X', en: '' });
    const [pick, note] = c.groups()[0].fields;
    expect(pick.help).toEqual({ de: 'Hilfe', en: '' });
    expect(pick.options.map((o: { label: I18nMap }) => o.label['de'])).toEqual(['A', 'Bé']);
    expect(note.options).toEqual([]);
    expect(c.groups()[0].fields[1]).not.toBe(before);
  });

  it('defaults the promoted field metric to a valid target (amount)', async () => {
    const { fixture } = await setup(
      draft([{ key: 'sum', type: 'currency', label: { de: 'Summe', en: '' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const v = editorOf(fixture);
    v.onPromotedToggle({ gi: 0, qi: 0 }, true);
    expect(c.groups()[0].fields[0].promoteTarget).toBe('amount');
    v.onPromotedToggle({ gi: 0, qi: 0 }, false);
    expect(c.groups()[0].fields[0].promoteTarget).toBeUndefined();
  });

  it('makes a computed field the amount with its own switch (spec 002843)', async () => {
    const { fixture } = await setup(
      draft([{ key: 'summe', type: 'computed', label: { de: 'Summe', en: '' }, compute: { var: 'km' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const v = editorOf(fixture);
    expect(v.isAmount(c.groups()[0].fields[0])).toBe(false);
    v.onAmountToggle({ gi: 0, qi: 0 }, true);
    expect(c.groups()[0].fields[0]).toMatchObject({ isPromoted: true, promoteTarget: 'amount' });
    expect(v.isAmount(c.groups()[0].fields[0])).toBe(true);
    v.onAmountToggle({ gi: 0, qi: 0 }, false);
    expect(c.groups()[0].fields[0].isPromoted).toBeUndefined();
    expect(c.groups()[0].fields[0].promoteTarget).toBeUndefined();
  });

  it('sets the display format of a computed field and hides it at the amount (spec 002963)', async () => {
    const { fixture } = await setup(
      draft([{ key: 'quote', type: 'computed', label: { de: 'Quote', en: '' }, compute: { var: 'x' } }]),
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const v = editorOf(fixture);
    expect(screen.getByText('Anzeigeformat')).toBeInTheDocument();
    v.setFormat({ gi: 0, qi: 0 }, 'percent');
    expect(c.groups()[0].fields[0].format).toBe('percent');
    v.setFormat({ gi: 0, qi: 0 }, 'number');
    expect(c.groups()[0].fields[0].format).toBeUndefined();
    v.onAmountToggle({ gi: 0, qi: 0 }, true);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(screen.queryByText('Anzeigeformat')).not.toBeInTheDocument();
  });

  it('blocks saving a funding field without cost positions and names the problem', async () => {
    const { c } = await setup(
      draft([{ key: 'foerderung', type: 'funding', label: { de: 'Förderung', en: '' } }]),
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('braucht Kostenpositionen');
    expect(c.formValid()).toBe(false);
  });

  it('switches to preview mode', async () => {
    await setup(draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' }, required: true }]));
    await userEvent.click(screen.getByRole('button', { name: 'Vorschau' }));
    const preview = screen.getByText('Titel', { selector: '.fe__pv-label' });
    expect(within(preview).getByText('*')).toBeInTheDocument();
  });

  it('shows an info text once in the preview, with a bold label only over its own help', async () => {
    const { container } = await setup(
      draft([
        { key: 'i1', type: 'markdown', label: { de: 'Bitte Belege beilegen.', en: '' } },
        { key: 'i2', type: 'markdown', label: { de: 'Gleich', en: '' }, help: { de: 'Gleich', en: '' } },
        { key: 'i3', type: 'markdown', label: { de: 'Hinweis', en: '' }, help: { de: 'Mehr dazu.', en: '' } },
      ]),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Vorschau' }));
    const labels = [...container.querySelectorAll('.fe__pv-label')].map((l) => l.textContent?.trim());
    expect(labels).toEqual(['Hinweis']);
    const texts = [...container.querySelectorAll('.fe__pv-md')].map((p) => p.textContent?.trim());
    expect(texts).toEqual(['Bitte Belege beilegen.', 'Gleich', 'Mehr dazu.']);
    expect(container.querySelectorAll('.fe__pv-help')).toHaveLength(0);
    expect(screen.getAllByText('Gleich')).toHaveLength(1);
  });
});

describe('FormEditorComponent — load branches', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('does not load when the route carries no id', async () => {
    const { api, c } = await setup(draft([]), { paramId: null });
    expect(api['listApplicationTypesFull']).not.toHaveBeenCalled();
    expect(api['getFormDraft']).not.toHaveBeenCalled();
    expect(c.typeId()).toBe('');
  });

  /** Without a matching type the title stays the loaded-draft default (empty). */
  it('ignores a missing type (no matching id) and leaves defaults', async () => {
    const { c } = await setup(draft([{ key: 'title', type: 'text', label: { de: 'T', en: '' } }]), {
      type: null,
    });
    expect(c.title()).toEqual({ de: '', en: '' });
    expect(c.hasBudget()).toBe(false);
  });

  it('loads comparison-offer rule fields from the type and falls back when absent', async () => {
    const withCmp: ApplicationTypeFull = {
      ...TYPE,
      hasBudget: true,
      comparisonOffers: { required: true, minCount: 3, thresholdAmount: '100', as: 'both' },
    };
    const { c } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]), {
      type: withCmp,
    });
    expect(c.hasBudget()).toBe(true);
    expect(c.cmpRequired()).toBe(true);
    expect(c.cmpMinCount()).toBe(3);
  });

  it('survives a failing type fetch (error branch on listApplicationTypesFull)', async () => {
    const { c } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]), {
      api: { listApplicationTypesFull: jest.fn(() => throwError(() => new Error('boom'))) },
    });
    expect(c.loading()).toBe(false);
    expect(c.groups()).toHaveLength(1);
  });

  it('clears the loading flag when the draft fetch fails', async () => {
    const { c } = await setup(draft([]), {
      api: { getFormDraft: jest.fn(() => throwError(() => new Error('boom'))) },
    });
    expect(c.loading()).toBe(false);
  });

  it('defaults description/active/version when the draft omits them', async () => {
    const { c } = await setup({
      applicationTypeId: 'f1',
      fields: [{ key: 't', type: 'text', label: { de: 'T', en: '' } }],
    });
    expect(c.description()).toEqual({ de: '', en: '' });
    expect(c.active()).toBe(false);
    expect(c.hasVersion()).toBe(false);
    expect(c.formVersion()).toBeNull();
  });
});

describe('FormEditorComponent — activation toggle', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('activates an inactive form and toasts success', async () => {
    const { c, setFormActive, toast } = await setup({
      applicationTypeId: 'f1',
      formVersionId: 'fv1',
      version: 1,
      active: false,
      fields: [{ key: 't', type: 'text', label: { de: 'T', en: '' } }],
    });
    c.toggleActive();
    expect(setFormActive).toHaveBeenCalledWith('f1', true);
    expect(c.active()).toBe(true);
    expect(c.hasVersion()).toBe(true);
    expect(c.togglingActive()).toBe(false);
    expect(toast.success).toHaveBeenCalled();
  });

  it('deactivates an active form', async () => {
    const { c, setFormActive } = await setup({
      applicationTypeId: 'f1',
      formVersionId: 'fv1',
      version: 1,
      active: true,
      fields: [{ key: 't', type: 'text', label: { de: 'T', en: '' } }],
    });
    c.toggleActive();
    expect(setFormActive).toHaveBeenCalledWith('f1', false);
    expect(c.active()).toBe(false);
  });

  it('reports an error and resets the toggling flag on failure', async () => {
    const { c, toast } = await setup(
      {
        applicationTypeId: 'f1',
        formVersionId: 'fv1',
        active: false,
        fields: [{ key: 't', type: 'text', label: { de: 'T', en: '' } }],
      },
      { api: { setFormActive: jest.fn(() => throwError(() => new Error('x'))) } },
    );
    c.toggleActive();
    expect(c.togglingActive()).toBe(false);
    expect(toast.error).toHaveBeenCalled();
  });

  it('no-ops when there is no id', async () => {
    const { c, setFormActive } = await setup(draft([]), { paramId: null });
    c.toggleActive();
    expect(setFormActive).not.toHaveBeenCalled();
  });

  it('no-ops while a toggle is already in flight', async () => {
    const { c, setFormActive } = await setup({
      applicationTypeId: 'f1',
      formVersionId: 'fv1',
      active: false,
      fields: [{ key: 't', type: 'text', label: { de: 'T', en: '' } }],
    });
    c.togglingActive.set(true);
    c.toggleActive();
    expect(setFormActive).not.toHaveBeenCalled();
  });
});

describe('FormEditorComponent — title/description/label helpers', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('sets title and description per language', async () => {
    const { c, v } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]));
    c.title.set({ ...c.title(), en: 'English' });
    expect(c.title()).toEqual({ de: 'Förderantrag', en: 'English' });
    v.setDescription('de', 'Hallo');
    v.setDescription('en', 'Hi');
    expect(c.description()).toEqual({ de: 'Hallo', en: 'Hi' });
  });

  it('resolves an i18n map and returns empty for undefined', async () => {
    const { c } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]));
    expect(c.resolved({ de: 'D', en: 'E' })).toBe('D');
    expect(c.resolved(undefined)).toBe('');
  });

  it('returns the localized type label', async () => {
    const { v } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]));
    expect(typeof v.typeLabel('text')).toBe('string');
    expect(v.typeLabel('text').length).toBeGreaterThan(0);
  });
});

describe('FormEditorComponent — group & question mutations', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /** jsdom in jest has no structuredClone, and the component relies on the browser global. */
  const g = globalThis as unknown as { structuredClone?: <T>(v: T) => T };
  const savedClone = g.structuredClone;
  beforeAll(() => {
    g.structuredClone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
  });
  afterAll(() => {
    g.structuredClone = savedClone;
  });

  function base() {
    return setup(
      draft([
        { key: 'q1', type: 'text', label: { de: 'A', en: '' } },
        { key: 'q2', type: 'text', label: { de: 'B', en: '' } },
      ]),
    );
  }

  it('removes a group', async () => {
    const { c, v } = await base();
    v.addGroup();
    expect(c.groups()).toHaveLength(2);
    v.removeGroup(1);
    expect(c.groups()).toHaveLength(1);
  });

  /**
   * Out-of-bounds targets are no-ops. The test calls the private reorderGroup with equal indices to
   * cover the guard.
   */
  it('reorder is a no-op at the edges and when from===to', async () => {
    const { c, v } = await base();
    v.addGroup();
    v.setGroupTitle(0, { ...c.groups()[0].title, de: 'First' });
    v.moveGroup(0, -1);
    expect(c.groups()).toHaveLength(2);
    expect(c.groups()[0].title['de']).toBe('First');
    v.moveGroup(1, 1);
    expect(c.groups()).toHaveLength(2);
    v.reorderGroup(0, 0);
    expect(c.groups()[0].title['de']).toBe('First');
  });

  it('removes a question from a group', async () => {
    const { c, v } = await base();
    v.removeQuestion({ gi: 0, qi: 0 });
    expect(c.groups()[0].fields).toHaveLength(1);
    expect(c.groups()[0].fields[0].key).toBe('q2');
  });

  /** An empty key stays empty. */
  it('duplicates a question, suffixing _copy (and handling an empty key)', async () => {
    const { c, v } = await base();
    v.duplicateQuestion({ gi: 0, qi: 0 });
    expect(c.groups()[0].fields).toHaveLength(3);
    expect(c.groups()[0].fields[1].key).toBe('q1_copy');
    c.groups()[0].fields[0].key = '';
    v.touch();
    v.duplicateQuestion({ gi: 0, qi: 0 });
    expect(c.groups()[0].fields[1].key).toBe('');
  });

  it('moves a question within its group', async () => {
    const { c, v } = await base();
    v.moveQuestion({ gi: 0, qi: 0 }, 1);
    expect(c.groups()[0].fields.map((f: FormFieldDef) => f.key)).toEqual(['q2', 'q1']);
  });

  it('moveQuestion is a no-op for a non-existent group', async () => {
    const { c, v } = await base();
    v.moveQuestion({ gi: 5, qi: 0 }, 1);
    expect(c.groups()[0].fields).toHaveLength(2);
  });

  /**
   * The last question of group 0 goes forward into group 1, and back again onto the end of group 0.
   */
  it('passes a boundary question into the next/previous group', async () => {
    const { c, v } = await base();
    v.addGroup();
    v.moveQuestion({ gi: 0, qi: 1 }, 1);
    expect(c.groups()[0].fields).toHaveLength(1);
    expect(c.groups()[1].fields[0].key).toBe('q2');
    v.moveQuestion({ gi: 1, qi: 0 }, -1);
    expect(c.groups()[1].fields).toHaveLength(0);
    expect(c.groups()[0].fields.map((f: FormFieldDef) => f.key)).toEqual(['q1', 'q2']);
  });

  /**
   * The first question with direction -1 and the last question with direction +1 have no neighbour
   * group.
   */
  it('moveQuestion at a boundary with no neighbour group does nothing', async () => {
    const { c, v } = await base();
    v.moveQuestion({ gi: 0, qi: 0 }, -1);
    expect(c.groups()[0].fields.map((f: FormFieldDef) => f.key)).toEqual(['q1', 'q2']);
    v.moveQuestion({ gi: 0, qi: 1 }, 1);
    expect(c.groups()[0].fields.map((f: FormFieldDef) => f.key)).toEqual(['q1', 'q2']);
  });
});

describe('FormEditorComponent — type adaptation & options', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('adds options when switching to a choice type', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.onTypeChange({ gi: 0, qi: 0 }, 'select');
    expect(c.groups()[0].fields[0].type).toBe('select');
    expect(c.groups()[0].fields[0].options).toHaveLength(1);
  });

  it('keeps existing options when switching to multiselect', async () => {
    const { c, v } = await setup(
      draft([
        {
          key: 'q',
          type: 'select',
          label: { de: 'A', en: '' },
          options: [{ value: 'x', label: { de: 'X', en: '' } }],
        },
      ]),
    );
    v.onTypeChange({ gi: 0, qi: 0 }, 'multiselect');
    expect(c.groups()[0].fields[0].options).toHaveLength(1);
  });

  it('seeds a compute object for the computed type', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.onTypeChange({ gi: 0, qi: 0 }, 'computed');
    expect(c.groups()[0].fields[0].compute).toEqual({ var: '' });
  });

  it('strips promotion metadata for non-numeric types', async () => {
    const { c, v } = await setup(
      draft([
        {
          key: 'q',
          type: 'currency',
          label: { de: 'A', en: '' },
          isPromoted: true,
          promoteTarget: 'amount',
        },
      ]),
    );
    v.onTypeChange({ gi: 0, qi: 0 }, 'text');
    expect(c.groups()[0].fields[0].isPromoted).toBeUndefined();
    expect(c.groups()[0].fields[0].promoteTarget).toBeUndefined();
  });

  it('adds and removes options', async () => {
    const { c, v } = await setup(
      draft([
        {
          key: 'q',
          type: 'select',
          label: { de: 'A', en: '' },
          options: [{ value: 'x', label: { de: 'X', en: '' } }],
        },
      ]),
    );
    v.addOption({ gi: 0, qi: 0 });
    expect(c.groups()[0].fields[0].options).toHaveLength(2);
    v.removeOption({ gi: 0, qi: 0 }, 0);
    expect(c.groups()[0].fields[0].options).toHaveLength(1);
  });

  it('addOption falls back to an empty list when options is undefined', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.addOption({ gi: 0, qi: 0 });
    expect(c.groups()[0].fields[0].options).toHaveLength(1);
  });

  it('removeOption falls back gracefully when options is undefined', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.removeOption({ gi: 0, qi: 0 }, 0);
    expect(c.groups()[0].fields[0].options).toEqual([]);
  });
});

describe('FormEditorComponent — expansion, type predicates', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('toggles and reports the expanded state per question', async () => {
    const { v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(false);
    v.toggleExpanded({ gi: 0, qi: 0 });
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(true);
    v.toggleExpanded({ gi: 0, qi: 0 });
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(false);
  });

  it('classifies field types via the predicates', async () => {
    const { v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    expect(v.isChoice('select')).toBe(true);
    expect(v.isChoice('multiselect')).toBe(true);
    expect(v.isChoice('text')).toBe(false);
    expect(v.isPositions('positions')).toBe(true);
    expect(v.isPositions('text')).toBe(false);
    expect(v.isNumeric('number')).toBe(true);
    expect(v.isNumeric('currency')).toBe(true);
    expect(v.isNumeric('text')).toBe(false);
    expect(v.isText('text')).toBe(true);
    expect(v.isText('textarea')).toBe(true);
    expect(v.isText('number')).toBe(false);
  });
});

describe('FormEditorComponent — validation setters & JsonLogic', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('sets and clears numeric validation values', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'number', label: { de: 'A', en: '' } }]));
    v.setVal({ gi: 0, qi: 0 }, 'min', '5');
    expect(c.groups()[0].fields[0].validation).toEqual({ min: 5 });
    v.setVal({ gi: 0, qi: 0 }, 'min', '');
    expect(c.groups()[0].fields[0].validation).toEqual({});
  });

  it('sets a string pattern (non-numeric key)', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.setVal({ gi: 0, qi: 0 }, 'pattern', '^a+$');
    expect(c.groups()[0].fields[0].validation).toEqual({ pattern: '^a+$' });
  });

  /** Allowed is the default, so the key is removed instead of storing true. */
  it('setAllowNoOffers stores only the false value and clears on allow', async () => {
    const { c, v } = await setup(
      draft([{ key: 'q', type: 'positions', label: { de: 'A', en: '' } }]),
    );
    v.setAllowNoOffers({ gi: 0, qi: 0 }, false);
    expect(c.groups()[0].fields[0].validation).toEqual({ allowNoOffers: false });
    v.setAllowNoOffers({ gi: 0, qi: 0 }, true);
    expect(c.groups()[0].fields[0].validation).toEqual({});
  });

  /** Specs 003000-003004: the switches that are on by default store only false. */
  it('stores the hint texts of positions and only false for the funding cap (spec 003004, 003010)', async () => {
    const { c, v, fixture } = await setup(
      draft([
        { key: 'q', type: 'positions', label: { de: 'A', en: '' } },
        { key: 'f', type: 'funding', label: { de: 'F', en: '' } },
      ]),
    );
    v.setHint({ gi: 0, qi: 0 }, 'below', { de: 'Summe {costTotal}', en: '' });
    v.setHint({ gi: 0, qi: 0 }, 'noFileTitle', { de: 'Ohne Anhang?', en: '' });
    expect(c.groups()[0].fields[0].validation).toEqual({
      hints: { below: { de: 'Summe {costTotal}', en: '' }, noFileTitle: { de: 'Ohne Anhang?', en: '' } },
    });
    v.setHint({ gi: 0, qi: 0 }, 'below', { de: ' ', en: '' });
    v.setHint({ gi: 0, qi: 0 }, 'noFileTitle', { de: '', en: '' });
    expect(c.groups()[0].fields[0].validation).toEqual({});
    v.setDefaultOn({ gi: 0, qi: 1 }, 'capAtCost', false);
    expect(c.groups()[0].fields[1].validation).toEqual({ capAtCost: false });
    v.selectQuestion({ gi: 0, qi: 0 }, false);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Unter der Summe');
    expect(fixture.nativeElement.textContent).not.toContain('Summenzeile anzeigen');
  });

  it('parses valid JsonLogic into the field and reflects the raw input', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.onLogicInput({ gi: 0, qi: 0 }, 'visibleIf', '{"var":"x"}');
    expect(c.groups()[0].fields[0].visibleIf).toEqual({ var: 'x' });
    expect(v.logicRaw(0, 0, 'visibleIf')).toBe('{"var":"x"}');
  });

  it('keeps the field unchanged on invalid JSON but stores the raw text', async () => {
    const { c, v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    v.onLogicInput({ gi: 0, qi: 0 }, 'compute', '{ not json');
    expect(c.groups()[0].fields[0].compute).toBeUndefined();
    expect(v.logicRaw(0, 0, 'compute')).toBe('{ not json');
  });

  /** The field key is dropped (trimmed empty), but the raw text is kept verbatim. */
  it('removes the logic key when cleared to empty', async () => {
    const { c, v } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' }, visibleIf: { var: 'x' } }]),
    );
    v.onLogicInput({ gi: 0, qi: 0 }, 'visibleIf', '   ');
    expect(c.groups()[0].fields[0].visibleIf).toBeUndefined();
    expect(v.logicRaw(0, 0, 'visibleIf')).toBe('   ');
  });

  it('logicRaw stringifies the current value when no raw edit exists', async () => {
    const { v } = await setup(draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]));
    expect(v.logicRaw(0, 0, 'compute', { var: 'y' })).toBe('{"var":"y"}');
    expect(v.logicRaw(0, 0, 'compute')).toBe('');
  });
});

describe('FormEditorComponent — save branches', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('refuses to save an invalid form and toasts the error', async () => {
    const { c, createFormVersion, toast } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: '', en: '' } }]),
    );
    expect(c.formValid()).toBe(false);
    c.save();
    expect(createFormVersion).not.toHaveBeenCalled();
    expect(toast.error).toHaveBeenCalled();
  });

  it('no-ops while already saving', async () => {
    const { c, createFormVersion } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]),
    );
    c.saving.set(true);
    c.save();
    expect(createFormVersion).not.toHaveBeenCalled();
  });

  it('patches the type then creates a version when the type changed', async () => {
    const { c, updateApplicationType, createFormVersion } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]),
    );
    c.cmpRequired.set(true);
    c.save();
    expect(updateApplicationType).toHaveBeenCalledTimes(1);
    expect(updateApplicationType.mock.calls[0][1]).toEqual(
      expect.objectContaining({
        comparisonOffers: expect.objectContaining({ required: true, minCount: 2 }),
      }),
    );
    expect(createFormVersion).toHaveBeenCalledTimes(1);
    expect(c.active()).toBe(true);
    expect(c.hasVersion()).toBe(true);
    expect(c.saving()).toBe(false);
  });

  it('detects a minCount change as a type change', async () => {
    const { c, updateApplicationType } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]),
    );
    c.cmpMinCount.set(5);
    c.save();
    expect(updateApplicationType).toHaveBeenCalledTimes(1);
  });

  it('skips the type patch when nothing on the type changed', async () => {
    const { c, updateApplicationType, createFormVersion } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]),
    );
    c.save();
    expect(updateApplicationType).not.toHaveBeenCalled();
    expect(createFormVersion).toHaveBeenCalledTimes(1);
  });

  it('toasts a save failure and resets the saving flag', async () => {
    const { c, toast } = await setup(
      draft([{ key: 'q', type: 'text', label: { de: 'A', en: '' } }]),
      { api: { createFormVersion: jest.fn(() => throwError(() => new Error('x'))) } },
    );
    c.save();
    expect(c.saving()).toBe(false);
    expect(toast.error).toHaveBeenCalled();
  });
});

describe('FormEditorComponent — nullish/branch edges', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('falls back to empty strings when the type name lacks de/en keys', async () => {
    const noNames = { id: 'f1', name: {}, hasBudget: false } as unknown as ApplicationTypeFull;
    const { c } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]), {
      type: noNames,
    });
    expect(c.title()).toEqual({ de: '', en: '' });
  });

  /** setFormActive returns a draft without `active`, which counts as false. */
  it('treats a returned draft without an active flag as inactive on toggle', async () => {
    const { c } = await setup(
      {
        applicationTypeId: 'f1',
        formVersionId: 'fv1',
        active: false,
        fields: [{ key: 't', type: 'text', label: { de: 'T', en: '' } }],
      },
      { api: { setFormActive: jest.fn(() => of({ applicationTypeId: 'f1', formVersionId: 'fv1', fields: [] })) } },
    );
    c.toggleActive();
    expect(c.active()).toBe(false);
    expect(c.hasVersion()).toBe(true);
  });

  it('sets the EN group title (else-branch of the de/en ternary)', async () => {
    const { c, v } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]));
    v.setGroupTitle(0, { ...c.groups()[0].title, en: 'Step EN' });
    expect(c.groups()[0].title['en']).toBe('Step EN');
    expect(c.groups()[0].title['de']).toBe('');
  });

  it('only mutates the addressed question, leaving siblings untouched', async () => {
    const { c, v } = await setup(
      draft([
        { key: 'a', type: 'text', label: { de: 'A', en: '' } },
        { key: 'b', type: 'text', label: { de: 'B', en: '' } },
      ]),
    );
    v.addOption({ gi: 0, qi: 1 });
    expect(c.groups()[0].fields[0].options).toBeUndefined();
    expect(c.groups()[0].fields[1].options).toHaveLength(1);
  });

  it('errorsFor returns an empty array for an unknown position', async () => {
    const { v } = await setup(draft([{ key: 't', type: 'text', label: { de: 'T', en: '' } }]));
    expect(v.errorsFor(9, 9)).toEqual([]);
  });
});

describe('FormEditorComponent — layout of the redesign', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * jsdom in jest has no structuredClone, and the duplicate action relies on the browser global.
   */
  const g = globalThis as unknown as { structuredClone?: <T>(v: T) => T };
  const savedClone = g.structuredClone;
  beforeAll(() => {
    g.structuredClone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
  });
  afterAll(() => {
    g.structuredClone = savedClone;
  });

  const TWO_GROUPS: FormFieldDef[] = [
    { key: 'section_1', type: 'section', label: { de: 'Vorhaben', en: 'Project' } },
    { key: 'title', type: 'text', label: { de: 'Titel', en: '' }, required: true },
    { key: 'cat', type: 'select', label: { de: 'Kategorie', en: '' }, options: [{ value: 'k', label: { de: 'Kultur', en: 'Culture' } }] },
    { key: 'section_2', type: 'section', label: { de: 'Kosten', en: 'Costs' } },
    { key: 'kosten', type: 'positions', label: { de: 'Kostenaufstellung', en: '' } },
    { key: 'eintritt', type: 'currency', label: { de: 'Eintritt', en: '' } },
    { key: 'summe', type: 'computed', label: { de: 'Summe', en: '' }, compute: { var: 'eintritt' } },
  ];

  /** Every type becomes a question of the group whose menu is open. */
  it('offers every question type in the type menu (the section marker is no question)', async () => {
    const { c, v } = await setup(draft(TWO_GROUPS));
    await userEvent.click(screen.getAllByRole('button', { name: 'Frage hinzufügen' })[1]);
    const items = screen.getAllByRole('menuitem').map((m) => m.textContent?.trim());
    expect(items).toHaveLength(FIELD_TYPES.length - 1);
    for (const type of FIELD_TYPES.filter((t) => t !== 'section')) {
      expect(items).toContain(v.typeLabel(type));
    }
    expect(items).not.toContain('Abschnitt (neuer Schritt)');
    await userEvent.click(screen.getByRole('menuitem', { name: 'Kostenpositionen' }));
    expect(c.groups()[1].fields.at(-1).type).toBe('positions');
    expect(v.typeMenuGroup()).toBeNull();
  });

  it('shows every group one below the other, each with its heading and its question cards', async () => {
    const { container } = await setup(draft(TWO_GROUPS));
    const groups = screen.getAllByRole('region', { name: /^Abschnitt/ });
    expect(groups.map((g) => g.getAttribute('aria-label'))).toEqual(['Abschnitt 1 · Vorhaben', 'Abschnitt 2 · Kosten']);
    expect(within(groups[0]).getByRole('heading', { name: 'Abschnitt 1 · Vorhaben' })).toBeInTheDocument();
    expect(within(groups[0]).getByRole('button', { name: 'Frage hinzufügen' })).toBeInTheDocument();
    expect(within(groups[1]).getByRole('button', { name: 'Aktionen für Abschnitt 2' })).toBeInTheDocument();
    expect(container.querySelectorAll('article.fe__card')).toHaveLength(5);
  });

  it('selects the first question on load', async () => {
    const { c, container } = await setup(draft(TWO_GROUPS));
    expect(c.selected()).toEqual({ gi: 0, qi: 0 });
    expect(container.querySelector('.fe__card--sel')?.getAttribute('data-q')).toBe('0:0');
  });

  /** A click into a card selects its question without moving the page. */
  it('a click into a card selects its question', async () => {
    const { c, v, fixture, container } = await setup(draft(TWO_GROUPS));
    v.focusCard({ gi: 1, qi: 2 });
    expect(c.selected()).toEqual({ gi: 1, qi: 2 });
    fixture.detectChanges();
    expect(container.querySelector('.fe__card--sel')?.getAttribute('data-q')).toBe('1:2');
  });

  /**
   * The choice question of group 1 has its options with value, DE and EN. The expression of a
   * computed field shows without the advanced options.
   */
  it('shows the options of each type: choice options, cost positions and the computed expression', async () => {
    await setup(draft(TWO_GROUPS));
    expect(screen.getByText('Auswahloptionen')).toBeInTheDocument();
    expect(await screen.findByDisplayValue('Kultur')).toBeInTheDocument();
    expect(screen.getByText('Kostenpositionen', { selector: 'legend' })).toBeInTheDocument();
    expect(screen.getByLabelText('Min. Vergleichsangebote')).toBeInTheDocument();
    expect(screen.getByLabelText('Min. Positionen')).toBeInTheDocument();
    expect(screen.getByText('Verzicht auf Vergleichsangebote erlauben')).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByLabelText('Berechnung (JsonLogic)')).toHaveValue('{"var":"eintritt"}'),
    );
  });

  it('opens the advanced options per question: PII, metric, validation and visibleIf', async () => {
    await setup(draft(TWO_GROUPS));
    expect(screen.queryByText('Personenbezogen (PII)')).not.toBeInTheDocument();
    const toggles = screen.getAllByRole('button', { name: 'Erweiterte Optionen' });
    expect(toggles[3]).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(toggles[3]);
    expect(toggles[3]).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('Personenbezogen (PII)')).toBeInTheDocument();
    expect(screen.getByText('In Kennzahl übernehmen')).toBeInTheDocument();
    expect(screen.getByText('Validierung')).toBeInTheDocument();
    expect(screen.getByLabelText('Minimum')).toBeInTheDocument();
    expect(screen.getByLabelText('Sichtbar wenn (JsonLogic)')).toHaveAttribute('placeholder', 'leer: immer sichtbar');
  });

  /** The required switch is a settings row; it takes its value once the model settles. */
  it('the required switch sets the flag of the question', async () => {
    const { c } = await setup(draft(TWO_GROUPS));
    const boxes = screen.getAllByRole('switch', { name: 'Pflichtfeld' });
    await waitFor(() => expect(boxes[0]).toBeChecked());
    await userEvent.click(boxes[1]);
    expect(c.groups()[0].fields[1].required).toBe(true);
    await userEvent.click(boxes[0]);
    expect(c.groups()[0].fields[0].required).toBe(false);
  });

  /** A move and its way back leave the form as it was. */
  it('save creates a form version with every group and question', async () => {
    const { c, v, fixture, createFormVersion } = await setup(draft(TWO_GROUPS));
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    v.moveQuestion({ gi: 0, qi: 0 }, 1);
    v.moveQuestion({ gi: 0, qi: 1 }, -1);
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    v.setGroupTitle(0, { ...c.groups()[0].title, de: 'Neu' });
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(createFormVersion).toHaveBeenCalledTimes(1);
    const fields = createFormVersion.mock.calls[0][1] as FormFieldDef[];
    expect(fields.map((f) => f.key)).toEqual(['section_1', 'title', 'cat', 'section_2', 'kosten', 'eintritt', 'summe']);
  });

  /**
   * At the edge the question moves into the next group, and the selection goes with it. Removing a
   * question above the selection keeps the selection on the same question. A move of another
   * question leaves the selection alone.
   */
  it('the selection follows a question that moves, is duplicated, added or removed', async () => {
    const { c, v } = await setup(draft(TWO_GROUPS));
    v.moveQuestion({ gi: 0, qi: 0 }, 1);
    expect(c.selected()).toEqual({ gi: 0, qi: 1 });
    v.moveQuestion({ gi: 0, qi: 1 }, 1);
    expect(c.selected()).toEqual({ gi: 1, qi: 0 });
    v.moveQuestion({ gi: 1, qi: 0 }, -1);
    expect(c.selected()).toEqual({ gi: 0, qi: 1 });
    v.duplicateQuestion({ gi: 0, qi: 1 });
    expect(c.selected()).toEqual({ gi: 0, qi: 2 });
    v.addQuestion(1, 'email');
    expect(c.selected()).toEqual({ gi: 1, qi: 3 });
    v.removeQuestion({ gi: 1, qi: 0 });
    expect(c.selected()).toEqual({ gi: 1, qi: 2 });
    v.removeQuestion({ gi: 1, qi: 2 });
    expect(c.selected()).toBeNull();
    v.selectQuestion({ gi: 0, qi: 0 }, false);
    v.moveQuestion({ gi: 1, qi: 0 }, 1);
    expect(c.selected()).toEqual({ gi: 0, qi: 0 });
  });

  it('the ⋮ menu of a group moves it within the edges and deletes it; the selection follows', async () => {
    const { c, v } = await setup(draft(TWO_GROUPS));
    const ids = (gi: number) => v.groupMenu(gi).flatMap((sec: { items: { id: string }[] }) => sec.items.map((i) => i.id));
    expect(ids(0)).toEqual(['down', 'delete']);
    expect(ids(1)).toEqual(['up', 'delete']);
    v.onGroupMenu(1, { id: 'up', label: '' });
    expect(c.groups()[0].title['de']).toBe('Kosten');
    expect(c.selected()).toEqual({ gi: 1, qi: 0 });
    v.onGroupMenu(0, { id: 'down', label: '' });
    expect(c.groups()[1].title['de']).toBe('Kosten');
    expect(c.selected()).toEqual({ gi: 0, qi: 0 });
    v.onGroupMenu(1, { id: 'unknown', label: '' });
    expect(c.groups()).toHaveLength(2);
    v.selectQuestion({ gi: 1, qi: 0 }, false);
    v.onGroupMenu(0, { id: 'delete', label: '' });
    expect(c.groups()).toHaveLength(1);
    expect(c.selected()).toEqual({ gi: 0, qi: 0 });
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000635) */
  it('the phone header menu holds "Verwerfen" while the form has changes', async () => {
    const { c, v, api } = await setup(draft(TWO_GROUPS, { de: 'Hallo', en: '' }));
    const getFormDraft = api['getFormDraft'] as jest.Mock;
    v.setDescription('de', 'Neu');
    expect(c.headerMenu()[0].items.map((i: { id: string }) => i.id)).toEqual(['toggleActive', 'preview', 'discard']);
    const reads = getFormDraft.mock.calls.length;
    c.onHeaderMenu({ id: 'discard', label: '' });
    expect(getFormDraft.mock.calls.length).toBe(reads + 1);
    expect(c.description()).toEqual({ de: 'Hallo', en: '' });
    c.typeId.set('');
    c.discard();
    expect(getFormDraft.mock.calls.length).toBe(reads + 1);
  });

  it('the phone header menu holds activate/deactivate and the preview', async () => {
    const { c, setFormActive } = await setup(draft(TWO_GROUPS));
    expect(c.headerMenu()[0].items.map((i: { id: string }) => i.id)).toEqual(['toggleActive', 'preview']);
    c.onHeaderMenu({ id: 'preview', label: '' });
    expect(c.preview()).toBe(true);
    expect(c.headerMenu()[0].items[1].label).toBe('Bearbeiten');
    c.onHeaderMenu({ id: 'toggleActive', label: '' });
    expect(setFormActive).toHaveBeenCalledWith('f1', false);
    c.onHeaderMenu({ id: 'other', label: '' });
    expect(c.preview()).toBe(true);
  });

  it('shows the version beside the title and the state of the form as text', async () => {
    const { c } = await setup(draft(TWO_GROUPS));
    expect(c.versionMeta()).toBe('v1');
    expect(screen.getByText('v1')).toBeInTheDocument();
    expect(screen.getByText('Aktiv', { selector: 'app-status-text' })).toBeInTheDocument();
  });

  /**
   * A press inside the menu keeps it; a press elsewhere closes it. A scroll closes an open menu
   * too.
   */
  it('opens the type menu below its button, or above it near the bottom, and closes it on a press outside', async () => {
    const { v } = await setup(draft(TWO_GROUPS));
    const button = (top: number, right = 500) =>
      ({ currentTarget: { getBoundingClientRect: () => ({ right, top, bottom: top + 32 }) } }) as unknown as Event;
    v.toggleTypeMenu(0, button(100));
    expect(v.typeMenuGroup()).toBe(0);
    expect(v.menuPos()).toEqual({ left: 500 - 440, top: 136, bottom: null });
    v.toggleTypeMenu(0, button(100));
    v.toggleTypeMenu(0, button(100, 300));
    expect(v.menuPos().left).toBe(8);
    v.toggleTypeMenu(0, button(100));
    expect(v.typeMenuGroup()).toBeNull();
    v.toggleTypeMenu(1, button(window.innerHeight - 40));
    expect(v.menuPos().top).toBeNull();
    expect(v.menuPos().bottom).toBe(44);
    const inside = document.createElement('div');
    inside.className = 'fe__menu';
    v.onDocumentPointerDown({ target: inside } as unknown as PointerEvent);
    expect(v.typeMenuGroup()).toBe(1);
    v.onDocumentPointerDown({ target: document.body } as unknown as PointerEvent);
    expect(v.typeMenuGroup()).toBeNull();
    v.toggleTypeMenu(0, button(100));
    window.dispatchEvent(new Event('scroll'));
    expect(v.typeMenuGroup()).toBeNull();
  });

  it('a scroll does not close the type menu on a phone, where it is a bottom sheet', async () => {
    const { v } = await setup(draft(TWO_GROUPS));
    v.phone = () => true;
    const button = { currentTarget: { getBoundingClientRect: () => ({ left: 0, top: 100, bottom: 132 }) } } as unknown as Event;
    v.toggleTypeMenu(0, button);
    window.dispatchEvent(new Event('scroll'));
    expect(v.typeMenuGroup()).toBe(0);
  });

  /** Tab leaves the menu the same way: it closes, and the button has the focus. */
  it('the type menu works with the keyboard: the focus goes in, arrows move, Escape closes and refocuses', async () => {
    const { fixture } = await setup(draft(TWO_GROUPS));
    const add = screen.getAllByRole('button', { name: 'Frage hinzufügen' })[0];
    add.focus();
    await userEvent.keyboard('{Enter}');
    fixture.detectChanges();
    const menu = await screen.findByRole('menu');
    const items = within(menu).getAllByRole('menuitem');
    await waitFor(() => expect(document.activeElement).toBe(items[0]));
    await userEvent.keyboard('{ArrowDown}');
    expect(document.activeElement).toBe(items[1]);
    await userEvent.keyboard('{ArrowUp}{ArrowUp}');
    expect(document.activeElement).toBe(items.at(-1));
    await userEvent.keyboard('{Home}');
    expect(document.activeElement).toBe(items[0]);
    await userEvent.keyboard('{End}');
    expect(document.activeElement).toBe(items.at(-1));
    await userEvent.keyboard('{Escape}');
    fixture.detectChanges();
    expect(screen.queryByRole('menu')).toBeNull();
    expect(document.activeElement).toBe(add);
    await userEvent.keyboard('{Enter}');
    fixture.detectChanges();
    await waitFor(() => expect(screen.getByRole('menu').contains(document.activeElement)).toBe(true));
    await userEvent.keyboard('{Tab}');
    fixture.detectChanges();
    expect(screen.queryByRole('menu')).toBeNull();
    expect(document.activeElement).toBe(add);
  });

  /**
   * "Kategorie" is the last question of group 1, and "Nach unten" hands it to group 2. Within a
   * group the selection goes with the question, not to the neighbour. Duplicate selects the copy;
   * delete clears the selection.
   */
  it('the move buttons of a card: the moved question keeps the selection, also into the next group', async () => {
    const { c, v, fixture } = await setup(draft(TWO_GROUPS));
    v.selectQuestion({ gi: 0, qi: 1 }, false);
    fixture.detectChanges();
    const card = document.querySelector<HTMLElement>('[data-q="0:1"]')!;
    await userEvent.click(within(card).getByRole('button', { name: 'Nach unten' }));
    expect(c.selected()).toEqual({ gi: 1, qi: 0 });
    expect(c.groups()[1].fields[0].key).toBe('cat');
    fixture.detectChanges();
    const first = document.querySelector<HTMLElement>('[data-q="1:0"]')!;
    await userEvent.click(within(first).getByRole('button', { name: 'Nach unten' }));
    expect(c.selected()).toEqual({ gi: 1, qi: 1 });
    expect(c.groups()[1].fields[1].key).toBe('cat');
    fixture.detectChanges();
    const moved = document.querySelector<HTMLElement>('[data-q="1:1"]')!;
    await userEvent.click(within(moved).getByRole('button', { name: 'Duplizieren' }));
    expect(c.selected()).toEqual({ gi: 1, qi: 2 });
    fixture.detectChanges();
    const copy = document.querySelector<HTMLElement>('[data-q="1:2"]')!;
    await userEvent.click(within(copy).getByRole('button', { name: 'Löschen' }));
    expect(c.selected()).toBeNull();
  });

  /**
   * "Kategorie" moves down into group 2. "Titel" keeps its own state. An arrow move, a duplicate,
   * a delete and a group move re-key the state the same way.
   */
  it('the raw JsonLogic text and the open advanced options move with their question', async () => {
    const { v } = await setup(draft(TWO_GROUPS));
    v.toggleExpanded({ gi: 0, qi: 1 });
    v.onLogicInput({ gi: 0, qi: 1 }, 'visibleIf', '{"==": [');
    v.moveQuestion({ gi: 0, qi: 1 }, 1);
    expect(v.logicRaw(1, 0, 'visibleIf')).toBe('{"==": [');
    expect(v.isExpanded({ gi: 1, qi: 0 })).toBe(true);
    expect(v.logicRaw(0, 0, 'visibleIf')).toBe('');
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(false);
    v.duplicateQuestion({ gi: 1, qi: 0 });
    expect(v.logicRaw(1, 1, 'visibleIf')).toBe('');
    expect(v.logicRaw(1, 0, 'visibleIf')).toBe('{"==": [');
    v.removeQuestion({ gi: 1, qi: 1 });
    v.moveGroup(1, -1);
    expect(v.logicRaw(0, 0, 'visibleIf')).toBe('{"==": [');
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(true);
    v.removeQuestion({ gi: 0, qi: 0 });
    expect(v.logicRaw(0, 0, 'visibleIf')).toBe('');
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(false);
    v.toggleExpanded({ gi: 1, qi: 0 });
    v.removeGroup(0);
    expect(v.isExpanded({ gi: 0, qi: 0 })).toBe(true);
  });
});

describe('group serialize/deserialize round-trip', () => {
  it('preserves a markerless flat form exactly', () => {
    const flat: KitFormFieldDef[] = [
      { key: 'title', type: 'text', label: { de: 'Titel', en: '' } },
      { key: 'amount', type: 'currency', label: { de: 'Betrag', en: '' } },
    ];
    expect(groupsToFields(groupsFromFields(flat))).toEqual(flat);
  });

  it('preserves a multi-section flat form (section keys re-numbered to section_N)', () => {
    const flat: KitFormFieldDef[] = [
      { key: 'title', type: 'text', label: { de: 'Titel', en: '' } },
      { key: 'section_1', type: 'section', label: { de: 'Budget', en: 'Budget' } },
      { key: 'amount', type: 'currency', label: { de: 'Betrag', en: '' } },
    ];
    expect(groupsToFields(groupsFromFields(flat))).toEqual(flat);
  });

  it('keeps a leading section marker as the first group title', () => {
    const flat: KitFormFieldDef[] = [
      { key: 'section_1', type: 'section', label: { de: 'Erster', en: 'First' } },
      { key: 'q1', type: 'text', label: { de: 'A', en: '' } },
    ];
    const groups = groupsFromFields(flat);
    expect(groups).toHaveLength(1);
    expect(groups[0].title['de']).toBe('Erster');
    expect(groupsToFields(groups)).toEqual(flat);
  });
  describe('rules, participants, root and "Anhang Pflicht" (spec 003010, 001670, 001680, 001732)', () => {
    const rule = {
      logic: { '>=': [{ var: 'amount' }, 500] },
      message: { de: 'Ab 500 €.', en: 'From 500 €.' },
      severity: 'block' as const,
    };

    it('loads, changes, orders and saves the rules through the rule dialog', async () => {
      const d = { ...draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]), rules: [rule] };
      const { c, v, fixture, createFormVersion } = await setup(d);
      v.page.set('rules');
      fixture.detectChanges();
      expect(screen.getByText('Ab 500 €.')).toBeInTheDocument();
      expect(c.rules()[0].logic).toBe(JSON.stringify(rule.logic));
      await userEvent.click(screen.getByText('Regel hinzufügen'));
      fixture.detectChanges();
      expect(screen.getByRole('dialog', { name: 'Neue Regel' })).toBeInTheDocument();
      expect(v.ruleEditProblem()).toBe('admin.forms.rules.logicInvalid');
      v.patchRule({ logic: '{"var":"costTotal"}' });
      expect(v.ruleEditProblem()).toBe('admin.forms.rules.messageMissing');
      v.patchRule({ message: { de: 'Kosten', en: 'Cost' }, severity: 'warn' });
      expect(v.ruleEditProblem()).toBeNull();
      v.patchRule({ logic: '{"eval":["x"]}' });
      expect(v.ruleEditProblem()).toBe('admin.forms.rules.logicInvalid');
      v.patchRule({ logic: '[1]' });
      expect(v.ruleEditProblem()).toBe('admin.forms.rules.logicInvalid');
      v.patchRule({ logic: '{"var":"costTotal"}' });
      expect(c.rules()).toHaveLength(1);
      v.onRuleAction('apply');
      expect(c.rules()).toHaveLength(2);
      expect(v.ruleErrors()).toEqual([null, null]);
      v.moveRule(1, -1);
      v.moveRule(0, -1);
      v.moveRule(1, 1);
      expect(c.rules().map((r: { severity: string }) => r.severity)).toEqual(['warn', 'block']);
      fixture.detectChanges();
      expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
      c.save();
      expect(createFormVersion.mock.calls[0][3]).toEqual([
        { logic: { var: 'costTotal' }, message: { de: 'Kosten', en: 'Cost' }, severity: 'warn' },
        rule,
      ]);
      v.openRule(0);
      v.patchRule({ severity: 'block' });
      v.onRuleAction('cancel');
      expect(c.rules()[0].severity).toBe('warn');
      fixture.detectChanges();
      expect(screen.getAllByRole('button', { name: /^Aktionen für / })).toHaveLength(2);
      v.removing.set({ kind: 'rule', index: 0 });
      v.confirmRemove();
      expect(c.rules()).toHaveLength(1);
      expect(v.removing()).toBeNull();
    });

    it('lets one number field be the number of participants', async () => {
      const { c, v } = await setup(
        draft([
          { key: 'n', type: 'number', label: { de: 'N', en: '' } },
          { key: 'm', type: 'number', label: { de: 'M', en: '' } },
        ]),
      );
      expect(v.participantsTaken(c.groups()[0].fields[1])).toBe(false);
      v.setParticipants({ gi: 0, qi: 0 }, true);
      expect(c.groups()[0].fields[0].validation).toEqual({ participants: true });
      expect(v.participantsTaken(c.groups()[0].fields[1])).toBe(true);
      expect(v.participantsTaken(c.groups()[0].fields[0])).toBe(false);
      v.setParticipants({ gi: 0, qi: 1 }, true);
      expect(v.fundingIssue()).toBe('admin.form.participantsTwice');
      v.setParticipants({ gi: 0, qi: 1 }, false);
      expect(v.fundingIssue()).toBeNull();
    });

    it('sets and clears the root of a cost-centre picker', async () => {
      const { c, v } = await setup(draft([{ key: 'ks', type: 'budget_select', label: { de: 'KS', en: '' } }]));
      v.setRootPath({ gi: 0, qi: 0 }, 'QSM');
      expect(c.groups()[0].fields[0].validation).toEqual({ rootPath: 'QSM' });
      v.setRootPath({ gi: 0, qi: 0 }, ' ');
      expect(c.groups()[0].fields[0].validation).toEqual({});
    });

    it('saves "Anhang Pflicht" with the type', async () => {
      const { c, updateApplicationType } = await setup(
        draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]),
        { type: { ...TYPE, attachmentRequired: false } },
      );
      c.attachmentRequired.set(true);
      c.save();
      expect(updateApplicationType.mock.calls[0][1]).toMatchObject({ attachmentRequired: true });
    });

    it('signature rows: edits, orders and saves the filled rows with the type (spec 003005)', async () => {
      const rows = [
        { label: 'Geprüft', signer: 'Kasse' },
        { label: 'Frei', signer: 'Vorsitz' },
      ];
      const { c, v, fixture, updateApplicationType } = await setup(
        draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]),
        { type: { ...TYPE, signatureRows: rows } },
      );
      v.page.set('form');
      fixture.detectChanges();
      expect(fixture.nativeElement.textContent).toContain('Unterschriftenzeilen');
      expect(screen.getByText('Geprüft')).toBeInTheDocument();
      v.moveSignatureRow(0, 1);
      v.moveSignatureRow(1, 1);
      await userEvent.click(screen.getByText('Zeile hinzufügen'));
      fixture.detectChanges();
      expect(screen.getByRole('dialog', { name: 'Neue Unterschriftenzeile' })).toBeInTheDocument();
      v.patchSignature({ label: 'Halb' });
      v.onSignatureAction('apply');
      v.openSignature(0);
      v.patchSignature({ signer: ' Vorstand ' });
      v.onSignatureAction('apply');
      v.removing.set({ kind: 'signature', index: 1 });
      v.confirmRemove();
      v.openSignature(1);
      v.patchSignature({ label: 'Neu', signer: 'Wer' });
      v.onSignatureAction('apply');
      v.openSignature(null);
      v.patchSignature({ label: 'Weg' });
      v.onSignatureAction('cancel');
      c.save();
      expect(updateApplicationType.mock.calls[0][1]).toMatchObject({
        signatureRows: [
          { label: 'Frei', signer: 'Vorstand' },
          { label: 'Neu', signer: 'Wer' },
        ],
      });
    });
  });
});

describe('adminFormTabs', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('opens the rules from the tab bar and returns to the questions (spec 003171)', async () => {
    const rule = { logic: { '==': [1, 1] }, message: { de: 'Hinweis', en: 'Note' }, severity: 'warn' as const };
    const d = { ...draft([{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }]), rules: [rule] };
    const { v, fixture } = await setup(d);
    expect(screen.queryByText('Hinweis')).not.toBeInTheDocument();
    expect(screen.getAllByRole('tab').map((t) => t.textContent?.trim())).toEqual(['Fragen', 'Formular', 'Regeln', 'Versionen']);
    await userEvent.click(screen.getByRole('tab', { name: 'Regeln' }));
    fixture.detectChanges();
    expect(v.page()).toBe('rules');
    expect(screen.getByText('Hinweis')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('tab', { name: 'Fragen' }));
    fixture.detectChanges();
    expect(v.page()).toBe('questions');
    expect(screen.queryByText('Hinweis')).not.toBeInTheDocument();
  });
});

describe('FormEditorComponent — audience (spec 003450)', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  const fields: FormFieldDef[] = [{ key: 'title', type: 'text', label: { de: 'Titel', en: '' } }];
  const teams = [{ id: 't1', name: 'Finanzreferat', parentName: null }];

  it('loads the audience of the type and names a team without a name by its id', async () => {
    const { c } = await setup(draft(fields), {
      type: { ...TYPE, public: false, teamIds: ['t1', 't9'] },
      teams: () => of(teams),
    });
    expect(c.audiencePublic()).toBe(false);
    expect(c.audienceTeams()).toEqual([
      { id: 't1', name: 'Finanzreferat' },
      { id: 't9', name: 't9' },
    ]);
  });

  it('keeps no team names when the team list fails', async () => {
    const { c } = await setup(draft(fields), {
      type: { ...TYPE, public: false, teamIds: ['t1'] },
      teams: () => throwError(() => new Error('x')),
    });
    expect(c.allTeams()).toEqual([]);
    expect(c.audienceTeams()).toEqual([{ id: 't1', name: 't1' }]);
  });

  it('adds a picked team once, ignores a person, closes the dialog and saves the audience', async () => {
    const { c, updateApplicationType } = await setup(draft(fields), {
      type: { ...TYPE, public: false, teamIds: [] },
      teams: () => of(teams),
    });
    c.teamDialog.set(true);
    c.addTeam({ kind: 'team', id: 't1', name: 'Finanzreferat', logoUrl: null });
    c.addTeam({ kind: 'team', id: 't1', name: 'Finanzreferat', logoUrl: null });
    c.addTeam({ kind: 'person', id: 'p1', name: 'Mika' });
    expect(c.audienceTeamIds()).toEqual(['t1']);
    expect(c.teamDialog()).toBe(false);
    c.save();
    expect(updateApplicationType).toHaveBeenCalledWith(
      'f1',
      expect.objectContaining({ public: false, teamIds: ['t1'] }),
    );
  });

  it('takes the rows of the kit view after a removal', async () => {
    const { c } = await setup(draft(fields), {
      type: { ...TYPE, public: false, teamIds: ['t1', 't2'] },
    });
    c.setAudienceTeams([{ id: 't2', name: 't2' }]);
    expect(c.audienceTeamIds()).toEqual(['t2']);
  });
});
