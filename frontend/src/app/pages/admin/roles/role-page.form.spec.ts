import {
  keyValid,
  nameOfValue,
  permissionGroups,
  roleForm,
  roleValue,
  termsOfValue,
} from './role-page.form';

const t = (key: string, params?: Record<string, string | number>): string =>
  key === 'admin.perm.org.application.view' ? 'Anträge lesen' : params ? `${key} ${params['lang']}` : key;
const LANGS = ['de', 'en'];
const choices = { isNew: false, sourceFixed: false, langs: LANGS, months: [{ value: '9', label: 'September' }] };

describe('rolePageForm (spec 003903)', () => {
  it('starts a new role with the source manual and empty fields', () => {
    expect(roleValue(null, LANGS)).toEqual({
      key: '',
      'name.de': '',
      'name.en': '',
      source: 'manual',
      holderLimit: null,
      termEndDay: null,
      termEndMonth: '',
    });
  });

  it('reads the fields of a role and writes them back', () => {
    const value = roleValue(
      {
        id: 'r',
        teamId: 't',
        key: 'kasse',
        name: { de: 'Kasse' },
        terms: { source: 'manual', holderLimit: 2, termEndDay: 30, termEndMonth: 9 },
      },
      LANGS,
    );
    expect(value['termEndMonth']).toBe('9');
    expect(termsOfValue(value)).toEqual({ source: 'manual', holderLimit: 2, termEndDay: 30, termEndMonth: 9 });
    expect(nameOfValue({ ...value, 'name.en': ' Cash ' }, LANGS)).toEqual({ de: 'Kasse', en: 'Cash' });
  });

  it('gives a role with the source oidc no limit and no default end', () => {
    expect(termsOfValue({ source: 'oidc', holderLimit: 3, termEndDay: 1, termEndMonth: '2' })).toEqual({
      source: 'oidc',
      holderLimit: null,
      termEndDay: null,
      termEndMonth: null,
    });
    expect(roleValue({ id: 'r', teamId: 't', key: 'sync', name: {} }, LANGS)['source']).toBe('oidc');
  });

  it('checks the key of a new role', () => {
    expect(keyValid({ key: ' kasse_2 ' })).toBe(true);
    expect(keyValid({ key: 'Kasse' })).toBe(false);
    expect(keyValid({})).toBe(false);
  });

  it('locks the key of a role that exists and shows the terms only for the source manual', () => {
    const fields = (source: string, more = {}) =>
      roleForm({ source }, { ...choices, ...more }, false, t).sections[0].fields;
    const manual = fields('manual');
    expect(manual.find((f) => f.key === 'key')).toMatchObject({ disabled: true, required: false });
    expect(manual.find((f) => f.key === 'name.en')?.label).toBe('admin.roles.name EN');
    expect(manual.find((f) => f.key === 'holderLimit')?.visible).toBe(true);
    expect(fields('oidc').find((f) => f.key === 'termEndMonth')?.visible).toBe(false);
    expect(fields('manual', { isNew: true }).find((f) => f.key === 'key')).toMatchObject({
      disabled: false,
      required: true,
    });
    expect(fields('manual', { sourceFixed: true }).find((f) => f.key === 'source')?.disabled).toBe(true);
    expect(roleForm({}, choices, true, t).sections[0].fields.every((f) => f.disabled)).toBe(true);
    expect(fields('manual').find((f) => f.key === 'key')).toMatchObject({ code: true });
  });

  it('names a permission and shows its key below, and a key without a name as the label (spec 003018)', () => {
    const groups = permissionGroups(['org.application.view', 'org.new.key'], new Set(['org.new.key']), false, false, t);
    expect(groups.map((g) => g.key)).toEqual(['applications', 'other']);
    expect(groups[0].rows[0]).toEqual({
      key: 'org.application.view',
      label: 'Anträge lesen',
      meta: 'org.application.view',
      code: 'meta',
      control: 'switch',
      value: false,
      disabled: false,
    });
    expect(groups[1].rows[0]).toEqual({ key: 'org.new.key', label: 'org.new.key', control: 'switch', value: true, disabled: false });
  });

  it('holds each permission and changes none for the role admin', () => {
    const [group] = permissionGroups(['org.application.view'], new Set(), false, true, t);
    expect(group.rows[0]).toMatchObject({ value: true, disabled: true });
  });
});
