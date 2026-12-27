---
id: "003596"
title: The migration gives each stored permission key its new name
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/migrations
  - backend/app/modules/teams
  - backend/app/modules/flow
  - backend/app/modules/config_revision
  - backend/app/modules/translations
---

# The migration gives each stored permission key its new name

The migration must replace each old key of the table with its new key in these places:

| Place | What holds the key |
| --- | --- |
| `team_role_permission` | The column `permission` of each row. |
| The flow | The `ref` of each recipient of the kind `permission`, in each state and each transition of each flow version. |
| `config_revision` | The same `ref` in each `snapshot`. |
| `ui_translation` | The column `key` of each row with the key `admin.perm.{old key}`. It becomes `admin.perm.{new key}`. |

| Old key | New key |
| --- | --- |
| `team.roles` | `team.role.manage` |
| `info.write` | `team.info.edit` |
| `members.notify` | `team.member.notify` |
| `meeting.view` | `team.meeting.view` |
| `agenda.write` | `team.meeting.edit` |
| `session.manage` | `team.meeting.run` |
| `meeting.delete_finalized` | `team.meeting.delete_final` |
| `vote.manage` | `team.vote.run` |
| `vote.cast` | `team.vote.cast` |
| `protocol.write` | `team.protocol.edit` |
| `protocol.finalize` | `team.protocol.finalize` |
| `todo.read` | `team.board.view` |
| `todo.write` | `team.board.edit` |
| `todo.configure` | `team.board.configure` |
| `delegation.substitute` | `team.vote.substitute` |
| `application.read` | `org.application.view` |
| `application.read_all` | `org.application.view_all` |
| `application.transition` | `org.application.status.change` |
| `application.force_status` | `org.application.status.force` |
| `application.record_decision` | `org.application.decision.record` |
| `application.amend_decision` | `org.application.decision.amend` |
| `application.manage` | `org.application.edit` |
| `application.edit_any` | `org.application.edit_locked` |
| `application.delete` | `org.application.delete` |
| `application.archive` | `org.application.archive` |
| `application.create_on_behalf` | `org.application.create_on_behalf` |
| `application.change_type` | `org.application.type.change` |
| `application.export` | `org.application.export` |
| `budget.view` | `org.finance.budget.view` |
| `budget.structure` | `org.finance.budget.configure` |
| `budget.book` | `org.finance.booking.manage` |
| `budget.plan.set_state` | `org.finance.plan.manage` |
| `finance.export` | `org.finance.export` |
| `order.manage` | `org.finance.order.manage` |
| `invoice.manage` | `org.finance.invoice.manage` |
| `calendar.manage` | `org.calendar.manage` |
| `calendar.publish` | `org.calendar.publish` |
| `document.view` | `org.document.view` |
| `document.manage` | `org.document.manage` |
| `graph.view` | `org.graph.view` |
| `paperless.use` | `org.integration.paperless.use` |
| `pretix.use` | `org.integration.pretix.use` |
| `mcp.use` | `org.integration.mcp.use` |
| `admin.site` | `org.admin.site.manage` |
| `admin.features` | `org.admin.feature.manage` |
| `admin.translations` | `org.admin.translation.manage` |
| `admin.teams` | `org.admin.team.manage` |
| `admin.roles` | `org.admin.role.manage` |
| `admin.offices` | `org.admin.office.assign` |
| `admin.users` | `org.admin.user.manage` |
| `admin.users.merge` | `org.admin.user.merge` |
| `admin.users.revoke_groups` | `org.admin.user.revoke_groups` |
| `admin.types` | `org.admin.type.manage` |
| `admin.types_delete` | `org.admin.type.delete` |
| `form.configure` | `org.admin.form.manage` |
| `flow.configure` | `org.admin.flow.manage` |
| `admin.statuses` | `org.admin.status.manage` |
| `admin.deadlines` | `org.admin.deadline.manage` |
| `admin.cd_variants` | `org.admin.cd_variant.manage` |
| `admin.documents` | `org.admin.doc_template.manage` |
| `admin.integrations` | `org.admin.integration.manage` |
| `admin.calendars` | `org.admin.calendar.manage` |
| `admin.notifications` | `org.admin.notification.manage` |
| `webhook.manage` | `org.admin.webhook.manage` |
| `audit.read` | `org.audit.view` |
| `audit.verify` | `org.audit.view` |
| `audit.revert` | `org.audit.revert` |
| `privacy.erase` | `org.privacy.erase` |
| `privacy.export` | `org.privacy.export` |
| `admin.privacy` | `org.admin.privacy.manage` |
| `backup.manage` | `org.backup.manage` |

A role that holds `audit.read` or `audit.verify` must hold `org.audit.view` exactly once after the migration. When one language has an override of `admin.perm.audit.read` and of `admin.perm.audit.verify`, the migration must keep the override of `admin.perm.audit.read`.

The migration must not change an entry of the audit log (spec 000183). After the migration, no row of `team_role_permission` must hold a key that the catalogue does not hold (spec 003537).

Reason: Each right of each person must be the same before and after the migration, except the join of the two audit keys (spec 003594). The audit log is a hash chain, and a change of an old entry breaks it. An old entry keeps its old key, and the page shows a key without a name as the key (spec 003018).

Test: A migration test gives each old key of the table to a role, runs the migration and reads the new keys. A role with `audit.read` and `audit.verify` holds `org.audit.view` once. A recipient with the `ref` `privacy.erase` in a transition and in a snapshot has the `ref` `org.privacy.erase`. An override of `admin.perm.budget.book` has the key `admin.perm.org.finance.booking.manage`. The count and the hashes of the audit entries are the same as before.
