import { permissionSections } from './permission-sections';

describe('permissionSections', () => {
  it('groups the catalogue by prefix, in display order, and keeps the catalogue order', () => {
    const out = permissionSections([
      'org.audit.view',
      'org.application.view',
      'org.finance.budget.view',
      'org.admin.form.manage',
      'team.meeting.view',
      'org.application.archive',
      'org.integration.mcp.use',
      'org.admin.webhook.manage',
    ]);
    expect(out.map((s) => s.key)).toEqual(['applications', 'budget', 'meetings', 'admin', 'security']);
    expect(out[0].keys).toEqual(['org.application.view', 'org.application.archive']);
    expect(out[3].keys).toEqual(['org.admin.form.manage', 'org.admin.webhook.manage']);
    expect(out[4].keys).toEqual(['org.audit.view', 'org.integration.mcp.use']);
    expect(out[0].title).toBe('admin.roles.section.applications');
  });

  it('puts team.view with the meetings', () => {
    const out = permissionSections(['team.view', 'team.meeting.view']);
    expect(out.map((s) => s.key)).toEqual(['meetings']);
    expect(out[0].keys).toEqual(['team.view', 'team.meeting.view']);
  });

  it('puts an unknown prefix into "Weitere" and leaves out empty sections', () => {
    const out = permissionSections(['zzz.new', 'org.finance.booking.manage']);
    expect(out.map((s) => s.key)).toEqual(['budget', 'other']);
    expect(out[1].keys).toEqual(['zzz.new']);
  });

  it('puts the right of the Bestellungen with the budget', () => {
    const out = permissionSections(['org.finance.booking.manage', 'org.finance.order.manage', 'org.finance.invoice.manage', 'org.finance.export']);
    expect(out.map((s) => s.key)).toEqual(['budget']);
    expect(out[0].keys).toEqual(['org.finance.booking.manage', 'org.finance.order.manage', 'org.finance.invoice.manage', 'org.finance.export']);
  });

  it('gives nothing for an empty catalogue', () => {
    expect(permissionSections([])).toEqual([]);
  });
});
