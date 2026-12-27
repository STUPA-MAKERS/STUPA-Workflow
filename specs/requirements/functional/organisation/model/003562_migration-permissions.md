---
id: "003562"
title: The migration renames, joins and splits the permissions of the old model
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The migration renames, joins and splits the permissions of the old model

The migration must change the permissions of each role as follows:

The keys in this rule are the names before the rename of spec 003596, which a later migration gives their new names.

| Old permission | New permissions of the same role |
| --- | --- |
| `admin.gremien` | `admin.teams` |
| `admin.group_mappings` | `admin.roles` |
| `gremien.gremium_roles` | `team.roles` |
| `admin.delegations` | `admin.offices` |
| `admin.order_statuses`, `admin.event_statuses` | `admin.statuses` |
| `admin.paperless`, `admin.pretix`, `admin.mollie`, `admin.link_hosts` | `admin.integrations` |
| `privacy.manage` | `privacy.erase`, `privacy.export`, `admin.privacy` |
| `todo.create_board`, `team.create` | None. The migration removes the key from the role. |
| `team.manage` | `team.roles`, `info.write`. The migration removes the key `team.manage` from the role. |
| `gremium.view_all` | `team.view` |
| `meeting.view_all` | `meeting.view` |
| `meeting.edit_all` | `meeting.view`, `agenda.write` |
| `todo.read_all` | `todo.read` |
| `todo.all` | `todo.read`, `todo.write` |

The migration must also give these permissions, so that no person loses a right other than the rights that this rule names below:

| Role | Gets |
| --- | --- |
| Each role that holds `budget.book` | `invoice.manage` |
| Each role that holds `session.manage` | `agenda.write` |
| Each role of the team of a Gremium | `team.view`, `meeting.view`, `todo.read` |
| Each role of a free team | `team.view`, `todo.read`, `todo.write` |
| The role "Leitung" that the migration makes from the managers of a free team (spec 003560) | `team.roles`, `todo.configure`, `info.write` |

The key `admin.calendars` must stay as it is until the rename (spec 003596). The migration must give no permission in place of `todo.create_board` and `team.create`, because only `admin.teams` makes a team (spec 003565). It must give no permission in place of the right of `team.manage` to change the settings of a team, because only `admin.teams` changes them (spec 003583). The migration must give the role `admin` no permission of the scope `team` in place of the old reach of an admin into each Gremium: the role keeps only the team permissions of its old rows (spec 003539). The role `member` of the root team must hold the permissions of the old global role `member` (spec 003709). After the migration, the catalogue must hold only the keys of spec 003537, and no role must hold a different key.

Reason: Each right of each person must be the same before and after the migration, except the right to make a board or a team, the right to change the settings of a team and the reach of an admin into each team. A holder of `gremien.gremium_roles` changed only the roles of the Gremien, so the role gets `team.roles`, which acts on the roles of each team but not on the roles of the organisation (spec 003546). The owner decided on 2026-12-16 that only the admins make a team and change its settings, and the role `admin` holds `admin.teams` (spec 003539). A holder of the old `team.manage` also changed the members and the Info of the team, so the role keeps these two rights. A Gremium is a team, so its admin right and its read right name the team. A member of a Gremium read its page, its meetings and its board without a permission; these reads are permissions now. An admin passed each check of each Gremium without a permission. The role `admin` holds a permission of the scope `team` only when a person gives it (spec 003539), so this reach ends with the migration.

Test: A migration test gives each old key to a role, runs the migration and reads the new keys of the first table. It reads the permissions of the second table for a role with `budget.book`, a role of a Gremium and the role "Leitung" of a free team. A role with `todo.create_board` and `team.create` holds neither key and no new key for them after the migration. A role with `team.manage` holds `team.roles` and `info.write` and no key `team.manage` after the migration. A global role with `gremien.gremium_roles` holds `team.roles` and not `admin.roles`. A unit test finds no old key in the catalogue. A person with only the old role `admin` holds, after the migration, no permission of the scope `team` that the old rows of the role did not give.
