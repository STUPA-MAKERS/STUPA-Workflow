import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { RoleTerms } from '../admin.models';
import { RoleTermsComponent } from './role-terms.component';

const MANUAL: RoleTerms = { source: 'manual', holderLimit: 2, termEndDay: 30, termEndMonth: 9 };
const OIDC: RoleTerms = { source: 'oidc', holderLimit: null, termEndDay: null, termEndMonth: null };

async function setup(terms: RoleTerms, inputs: Record<string, unknown> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(RoleTermsComponent, { componentInputs: { terms, ...inputs } });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  const changed = jest.fn();
  view.fixture.componentInstance.termsChange.subscribe(changed);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return { ...view, changed, inst: view.fixture.componentInstance as any };
}

describe('RoleTermsComponent (spec 003528)', () => {
  it('shows the source, the holder limit and the default end of a role with the source manual', async () => {
    await setup(MANUAL);
    expect(screen.getByText('Herkunft')).toBeInTheDocument();
    expect(screen.getByLabelText('Höchstzahl')).toHaveValue(2);
    expect(screen.getByLabelText('Amtsende: Tag')).toHaveValue(30);
    expect(screen.getByText('Amtsende: Monat')).toBeInTheDocument();
    expect(screen.getByText('September')).toBeInTheDocument();
  });

  it('shows only the source of a role with the source oidc', async () => {
    await setup(OIDC);
    expect(screen.getByText('Aus OIDC-Gruppen')).toBeInTheDocument();
    expect(screen.queryByLabelText('Höchstzahl')).toBeNull();
    expect(screen.queryByLabelText('Amtsende: Tag')).toBeNull();
  });

  it('gives a new holder limit and clears it for an empty field', async () => {
    const { changed } = await setup(MANUAL);
    const limit = screen.getByLabelText('Höchstzahl');
    await userEvent.clear(limit);
    expect(changed).toHaveBeenLastCalledWith({ ...MANUAL, holderLimit: null });
    await userEvent.type(limit, '5');
    expect(changed).toHaveBeenLastCalledWith({ ...MANUAL, holderLimit: 5 });
  });

  it('gives the day and the month of the default end', async () => {
    const { changed, inst } = await setup(MANUAL);
    inst.set('termEndDay', '31');
    expect(changed).toHaveBeenLastCalledWith({ ...MANUAL, termEndDay: 31 });
    inst.set('termEndMonth', null);
    expect(changed).toHaveBeenLastCalledWith({ ...MANUAL, termEndMonth: null });
    inst.set('termEndDay', '0');
    expect(changed).toHaveBeenLastCalledWith({ ...MANUAL, termEndDay: null });
  });

  it('says that the day and the month go together', async () => {
    await setup({ ...MANUAL, termEndMonth: null });
    expect(screen.getByText('Tag und Monat gehören zusammen.')).toBeInTheDocument();
  });

  it('drops the limit and the default end when the source becomes oidc', async () => {
    const { changed, inst } = await setup(MANUAL);
    inst.setSource('oidc');
    expect(changed).toHaveBeenLastCalledWith(OIDC);
    inst.setSource('manual');
    expect(changed).toHaveBeenLastCalledWith(MANUAL);
    changed.mockClear();
    inst.setSource(null);
    expect(changed).not.toHaveBeenCalled();
  });

  it('is read-only for a person who cannot change the role', async () => {
    await setup(MANUAL, { locked: true });
    expect(screen.getByLabelText('Höchstzahl')).toBeDisabled();
    expect(screen.getByLabelText('Amtsende: Tag')).toBeDisabled();
  });
});
