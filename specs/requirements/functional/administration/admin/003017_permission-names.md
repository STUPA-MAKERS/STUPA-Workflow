---
id: "003017"
title: Every organisation permission has a German and an English name
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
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
| `application.read` | Anträge lesen | Read applications |
| `application.read_all` | Alle Anträge lesen | Read all applications |
| `application.transition` | Status von Anträgen ändern | Change application status |
| `application.force_status` | Status erzwingen | Force a status |
| `application.record_decision` | Beschluss eintragen | Record a decision |
| `application.amend_decision` | Bewilligten Betrag ändern | Amend the approved amount |
| `application.manage` | Anträge bearbeiten | Edit applications |
| `application.edit_any` | Anträge in jedem Status bearbeiten | Edit applications in any status |
| `application.delete` | Anträge löschen | Delete applications |
| `application.archive` | Anträge archivieren | Archive applications |
| `application.create_on_behalf` | Anträge für andere erfassen | Submit applications for others |
| `application.change_type` | Antragsart ändern | Change the application type |
| `form.configure` | Formulare bearbeiten | Edit forms |
| `flow.configure` | Flow bearbeiten | Edit the flow |
| `budget.view` | Haushalt lesen | Read the budget |
| `budget.structure` | Haushalt aufbauen | Build the budget |
| `budget.book` | Buchen | Book |
| `finance.export` | Finanzen exportieren | Export finances |
| `budget.plan.set_state` | Status des Haushaltsplans setzen | Set the budget plan status |
| `application.export` | Anträge exportieren | Export applications |
| `webhook.manage` | Webhooks verwalten | Manage webhooks |
| `audit.read` | Audit-Log lesen | Read the audit log |
| `audit.verify` | Audit-Log prüfen | Verify the audit log |
| `audit.revert` | Änderungen zurücknehmen | Revert changes |
| `admin.site` | Branding und Texte verwalten | Manage branding and texts |
| `admin.teams` | Teams verwalten | Manage teams |
| `admin.types` | Antragsarten verwalten | Manage application types |
| `admin.types_delete` | Antragsarten löschen | Delete application types |
| `admin.roles` | Rollen verwalten | Manage roles |
| `admin.offices` | Ämter vergeben | Assign offices |
| `admin.users` | Benutzer verwalten | Manage users |
| `admin.users.merge` | Konten zusammenführen | Merge accounts |
| `admin.users.revoke_groups` | Rechte entziehen | Revoke rights |
| `admin.cd_variants` | Dokument-Varianten verwalten | Manage document variants |
| `admin.deadlines` | Fristen verwalten | Manage deadlines |
| `admin.translations` | Übersetzungen verwalten | Manage translations |
| `admin.notifications` | Benachrichtigungen verwalten | Manage notifications |
| `admin.statuses` | Zustände verwalten | Manage statuses |
| `admin.integrations` | Integrationen verwalten | Manage integrations |
| `admin.documents` | Dokumentvorlagen zuordnen | Map document templates |
| `admin.privacy` | Datenschutz einstellen | Set up privacy |
| `privacy.erase` | Daten löschen (DSGVO) | Erase data (GDPR) |
| `privacy.export` | Auskunft exportieren (DSGVO) | Export data (GDPR) |
| `document.view` | Dokumente ansehen | View documents |
| `document.manage` | Dokumente verwalten | Manage documents |
| `backup.manage` | Backups verwalten | Manage backups |
| `mcp.use` | Agent-Zugänge nutzen | Use agent access |
| `order.manage` | Bestellungen verwalten | Manage orders |
| `invoice.manage` | Rechnungen verwalten | Manage invoices |
| `calendar.manage` | Kalender verwalten | Manage the calendar |
| `calendar.publish` | Termine veröffentlichen | Publish appointments |
| `admin.features` | Funktionen schalten | Switch features |
| `graph.view` | Graph öffnen | Open the graph |
| `pretix.use` | Pretix nutzen | Use pretix |
| `paperless.use` | Paperless nutzen | Use Paperless |
| `org.staff.absence.view` | Abwesenheiten der Beschäftigten sehen | View staff absences |
| `org.staff.approve` | Abwesenheiten genehmigen und Monate abzeichnen | Approve absences and sign off months |
| `org.staff.manage` | Personal verwalten | Manage staff |
| `org.admin.staff.manage` | Personal einstellen | Set up staff |

Reason: A key such as `budget.plan.set_state` does not tell an admin what the right allows. The names come from the UI catalogue, so the admin can adapt them without a code change.

Test: A backend unit test reads both catalogue files and fails for each key of the scope `organisation` without a non-empty `admin.perm.<key>` text.
