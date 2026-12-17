import type { FormDef } from '@stupa-makers/ui-kit';
import type { FormValue } from '@stupa-makers/ui-kit/screens';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { StaffFormDialogComponent, type StaffDialog } from './staff-form-dialog.component';

const FORM: FormDef = {
  sections: [{ key: 's', fields: [{ key: 'name', kind: 'text', label: 'Name', required: true }] }],
};

interface Inner {
  change(value: FormValue): void;
  act(key: string): void;
}

async function setup(dialog: StaffDialog | null, notes: readonly string[] = []) {
  localStorage.setItem('ap.locale', 'de');
  const closed = jest.fn();
  const view = await render(StaffFormDialogComponent, {
    inputs: { dialog, notes },
    on: { closed },
  });
  return { ...view, closed, inner: view.fixture.componentInstance as unknown as Inner };
}

describe('StaffFormDialogComponent (spec 003632)', () => {
  it('shows nothing without a dialog', async () => {
    await setup(null);
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('saves a valid value, keeps a not valid one and tells a change', async () => {
    const save = jest.fn();
    const changed = jest.fn();
    const { inner, closed, fixture } = await setup(
      { heading: 'Eintrag', subtitle: 'Erika', form: FORM, value: { name: '' }, save, changed },
      ['Vorschau'],
    );
    expect(screen.getByRole('dialog', { name: /Eintrag/ })).toBeInTheDocument();
    expect(screen.getByText('Vorschau')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(save).not.toHaveBeenCalled();
    inner.change({ name: 'A' });
    fixture.detectChanges();
    expect(changed).toHaveBeenCalledWith({ name: 'A' });
    inner.act('submit');
    expect(save).toHaveBeenCalledWith({ name: 'A' });
    inner.act('cancel');
    expect(closed).toHaveBeenCalled();
  });

  it('asks without a field, with its own label, and builds a form from the value', async () => {
    const save = jest.fn();
    const { inner, rerender, fixture } = await setup({
      heading: 'Löschen',
      submitLabel: 'Ja, löschen',
      danger: true,
      form: { sections: [] },
      value: {},
      save,
    });
    expect(screen.queryByRole('textbox')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Ja, löschen' }));
    expect(save).toHaveBeenCalledWith({});
    const form = jest.fn((value: FormValue): FormDef => (value['name'] === 'x' ? { sections: [] } : FORM));
    await rerender({ inputs: { dialog: { heading: 'Neu', form, value: { name: 'B' }, save }, notes: [] } });
    expect(screen.getByRole('textbox', { name: /Name/ })).toBeInTheDocument();
    inner.change({ name: 'x' });
    fixture.detectChanges();
    expect(screen.queryByRole('textbox')).toBeNull();
  });
});
