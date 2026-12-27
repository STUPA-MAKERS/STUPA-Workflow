---
id: "003017"
title: Every organisation permission has a German and an English name
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
tests:
  - "backend/tests/unit/test_permission_names.py:test_every_permission_has_a_name"
implementation:
  - backend/app/modules/translations/catalog/de.json
  - backend/app/modules/translations/catalog/en.json
scope:
  - backend/app/shared
  - frontend/src/app/core/i18n
  - frontend/src/app/pages/admin/roles
---

# Every organisation permission has a German and an English name

Each key of the scope `organisation` of the permission catalogue (spec 003537) must have a name in German and in English. The names must be the UI texts `admin.perm.<key>` of the built-in catalogue, so the page "Übersetzungen" can change them like any other UI text. A new key must not reach development without its two names.

The names of the keys of the scope `team` are in spec 003591. The names are:

| Key | German | English |
|---|---|---|
| `org.application.view` | Anträge lesen | Read applications |
| `org.application.view_all` | Alle Anträge lesen | Read all applications |
| `org.application.status.change` | Status von Anträgen ändern | Change application status |
| `org.application.status.force` | Status erzwingen | Force a status |
| `org.application.decision.record` | Beschluss eintragen | Record a decision |
| `org.application.decision.amend` | Bewilligten Betrag ändern | Amend the approved amount |
| `org.application.edit` | Anträge bearbeiten | Edit applications |
| `org.application.edit_locked` | Anträge in jedem Status bearbeiten | Edit applications in any status |
| `org.application.delete` | Anträge löschen | Delete applications |
| `org.application.archive` | Anträge archivieren | Archive applications |
| `org.application.create_on_behalf` | Anträge für andere erfassen | Submit applications for others |
| `org.application.type.change` | Antragsart ändern | Change the application type |
| `org.admin.form.manage` | Formulare bearbeiten | Edit forms |
| `org.admin.flow.manage` | Flow bearbeiten | Edit the flow |
| `org.finance.budget.view` | Haushalt lesen | Read the budget |
| `org.finance.budget.configure` | Haushalt aufbauen | Build the budget |
| `org.finance.booking.manage` | Buchen | Book |
| `org.finance.export` | Finanzen exportieren | Export finances |
| `org.finance.plan.manage` | Status des Haushaltsplans setzen | Set the budget plan status |
| `org.application.export` | Anträge exportieren | Export applications |
| `org.admin.webhook.manage` | Webhooks verwalten | Manage webhooks |
| `org.audit.view` | Audit-Log lesen und prüfen | Read and verify the audit log |
| `org.audit.revert` | Änderungen zurücknehmen | Revert changes |
| `org.admin.site.manage` | Branding und Texte verwalten | Manage branding and texts |
| `org.admin.team.manage` | Teams verwalten | Manage teams |
| `org.admin.type.manage` | Antragsarten verwalten | Manage application types |
| `org.admin.type.delete` | Antragsarten löschen | Delete application types |
| `org.admin.role.manage` | Rollen verwalten | Manage roles |
| `org.admin.office.assign` | Ämter vergeben | Assign offices |
| `org.admin.user.manage` | Benutzer verwalten | Manage users |
| `org.admin.user.merge` | Konten zusammenführen | Merge accounts |
| `org.admin.user.revoke_groups` | Rechte entziehen | Revoke rights |
| `org.admin.cd_variant.manage` | Dokument-Varianten verwalten | Manage document variants |
| `org.admin.deadline.manage` | Fristen verwalten | Manage deadlines |
| `org.admin.translation.manage` | Übersetzungen verwalten | Manage translations |
| `org.admin.notification.manage` | Benachrichtigungen verwalten | Manage notifications |
| `org.admin.status.manage` | Zustände verwalten | Manage statuses |
| `org.admin.integration.manage` | Integrationen verwalten | Manage integrations |
| `org.admin.calendar.manage` | Externe Kalender verwalten | Manage external calendars |
| `org.admin.doc_template.manage` | Dokumentvorlagen zuordnen | Map document templates |
| `org.admin.privacy.manage` | Datenschutz einstellen | Set up privacy |
| `org.privacy.erase` | Daten löschen (DSGVO) | Erase data (GDPR) |
| `org.privacy.export` | Auskunft exportieren (DSGVO) | Export data (GDPR) |
| `org.document.view` | Dokumente ansehen | View documents |
| `org.document.manage` | Dokumente verwalten | Manage documents |
| `org.backup.manage` | Backups verwalten | Manage backups |
| `org.integration.mcp.use` | Agent-Zugänge nutzen | Use agent access |
| `org.finance.order.manage` | Bestellungen verwalten | Manage orders |
| `org.finance.invoice.manage` | Rechnungen verwalten | Manage invoices |
| `org.calendar.manage` | Kalender verwalten | Manage the calendar |
| `org.calendar.publish` | Termine veröffentlichen | Publish appointments |
| `org.admin.feature.manage` | Funktionen schalten | Switch features |
| `org.graph.view` | Graph öffnen | Open the graph |
| `org.integration.pretix.use` | Pretix nutzen | Use pretix |
| `org.integration.paperless.use` | Paperless nutzen | Use Paperless |
| `org.staff.absence.view` | Abwesenheiten der Beschäftigten sehen | View staff absences |
| `org.staff.approve` | Abwesenheiten genehmigen und Monate abzeichnen | Approve absences and sign off months |
| `org.staff.manage` | Personal verwalten | Manage staff |
| `org.admin.staff.manage` | Personal einstellen | Set up staff |

Reason: A key such as `org.finance.plan.manage` does not tell an admin what the right allows. The names come from the UI catalogue, so the admin can adapt them without a code change.

Test: A backend unit test reads both catalogue files and fails for each key of the scope `organisation` without a non-empty `admin.perm.<key>` text.
