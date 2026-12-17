---
id: "003537"
title: One permission catalogue gives each permission a scope
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# One permission catalogue gives each permission a scope

The platform must have one permission catalogue. Each permission must have the scope `organisation` or `team`. The catalogue must hold exactly the keys of the two tables of this rule.

These 16 keys must have the scope `team`:

| Key | What it gives in a team |
| --- | --- |
| `team.view` | Read the team: its page, its Info, its members and its child teams (spec 003574). |
| `team.roles` | Change the roles of the team and their memberships (spec 003583). |
| `info.write` | Change the Info of the team (spec 001011). |
| `members.notify` | Send a message to the members of the team (spec 001851). |
| `meeting.view` | Read the meetings of the team (spec 003576). |
| `agenda.write` | Make the meetings of the team and change their settings and agenda items (spec 003576). |
| `session.manage` | Run the meetings of the team (spec 000345). |
| `meeting.delete_finalized` | Delete a meeting of the team that has a final protocol. |
| `vote.manage` | Open and close the votes of the team (spec 000345). |
| `vote.cast` | Vote in the meetings of the team and count for the quorum (spec 003543). |
| `protocol.write` | Write the protocol of a meeting of the team (spec 000345). |
| `protocol.finalize` | Make the protocol of a meeting of the team final and send it. |
| `todo.read` | Read the board of the team (spec 003587). |
| `todo.write` | Work on the cards of the board of the team (spec 003587). |
| `todo.configure` | Change the columns, the labels and the settings of the board of the team (spec 003587). |
| `delegation.substitute` | Be a substitute of the team (spec 003524). |

These 59 keys must have the scope `organisation`:

| Group | Keys |
| --- | --- |
| Anträge | `application.read`, `application.read_all`, `application.transition`, `application.force_status`, `application.record_decision`, `application.amend_decision`, `application.manage`, `application.edit_any`, `application.delete`, `application.archive`, `application.create_on_behalf`, `application.change_type`, `application.export` |
| Finanzen | `budget.view`, `budget.structure`, `budget.book`, `budget.plan.set_state`, `finance.export`, `order.manage`, `invoice.manage` |
| Inhalte | `calendar.manage`, `calendar.publish`, `document.view`, `document.manage`, `graph.view`, `paperless.use`, `pretix.use`, `mcp.use` |
| Verwaltung | `admin.site`, `admin.features`, `admin.translations`, `admin.teams`, `admin.roles`, `admin.offices`, `admin.users`, `admin.users.merge`, `admin.users.revoke_groups`, `admin.types`, `admin.types_delete`, `form.configure`, `flow.configure`, `admin.statuses`, `admin.deadlines`, `admin.cd_variants`, `admin.documents`, `admin.integrations`, `admin.notifications`, `webhook.manage` |
| Personal | `staff.use`, `staff.view_absences`, `staff.approve`, `staff.manage` (spec 003601) |
| Prüfung und Daten | `audit.read`, `audit.verify`, `audit.revert`, `privacy.erase`, `privacy.export`, `admin.privacy`, `backup.manage` |

A new key must come into the catalogue only with a change of this rule. The catalogue must hold no key `team.create` and no key `team.manage`: only `admin.teams` makes a team and changes its settings (spec 003565, 003583).

Reason: The global rights and the Gremium rights were two catalogues. The scope keeps what the code needs from the two: where a permission acts. One list in one rule shows each key and makes a key that two rules name in different ways visible.

Test: A unit test compares the catalogue of the code with the two tables: 16 keys of the scope `team`, 55 keys of the scope `organisation`, and no other key.
