import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { GroupListComponent } from './group-list.component';

async function setup(groups: readonly string[] = ['stupa-gast']) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(GroupListComponent, {
    inputs: { heading: 'Nicht mit einer dieser Gruppen', name: 'excludedGroup', groups },
  });
  const list = () => view.fixture.componentInstance.groups();
  return { ...view, list, field: () => screen.getByRole('textbox', { name: 'Gruppe' }) };
}

describe('GroupListComponent (spec 003710)', () => {
  it('shows one row for each group and removes a group', async () => {
    const { list } = await setup(['stupa-gast', 'stupa-alt']);
    expect(screen.getByText('stupa-gast')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Entfernen: stupa-gast' }));
    expect(list()).toEqual(['stupa-alt']);
  });

  it('adds the typed group with the button and with Enter, trimmed', async () => {
    const { list, field } = await setup();
    const add = screen.getByRole('button', { name: 'Gruppe hinzufügen' });
    expect(add).toBeDisabled();
    await userEvent.type(field(), ' stupa-alt ');
    await userEvent.click(add);
    expect(list()).toEqual(['stupa-gast', 'stupa-alt']);
    expect(field()).toHaveValue('');
    await userEvent.type(field(), 'x{Enter}');
    expect(list()).toEqual(['stupa-gast', 'stupa-alt', 'x']);
  });

  it('adds no group twice and no empty name', async () => {
    const { list, field } = await setup();
    await userEvent.type(field(), 'stupa-gast{Enter}');
    expect(list()).toEqual(['stupa-gast']);
    expect(field()).toHaveValue('');
    await userEvent.type(field(), '   {Enter}');
    expect(list()).toEqual(['stupa-gast']);
  });

  it('adds the typed group when the focus leaves the field', async () => {
    const { list, field } = await setup([]);
    await userEvent.type(field(), 'stupa-neu');
    await userEvent.tab();
    expect(list()).toEqual(['stupa-neu']);
  });
});
