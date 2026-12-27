---
id: "003537"
title: One permission catalogue gives each permission a scope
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

# One permission catalogue gives each permission a scope

The platform must have one permission catalogue. Each permission must have the scope `organisation` or `team`. The catalogue must hold exactly the keys of the two tables of this rule. Each key must have the form of the name rule (spec 003593).

These 16 keys must have the scope `team`:

| Key | What it gives in a team |
| --- | --- |
| `team.view` | Read the team: its page, its Info, its members and its child teams (spec 003574). |
| `team.role.manage` | Change the roles of the team and their memberships (spec 003583). |
| `team.info.edit` | Change the Info of the team (spec 001011). |
| `team.member.notify` | Send a message to the members of the team (spec 001851). |
| `team.meeting.view` | Read the meetings of the team (spec 003576). |
| `team.meeting.edit` | Make the meetings of the team and change their settings and agenda items (spec 003576). |
| `team.meeting.run` | Run the meetings of the team (spec 000345). |
| `team.meeting.delete_final` | Delete a meeting of the team that has a final protocol. |
| `team.vote.run` | Open and close the votes of the team (spec 000345). |
| `team.vote.cast` | Vote in the meetings of the team and count for the quorum (spec 003543). |
| `team.protocol.edit` | Write the protocol of a meeting of the team (spec 000345). |
| `team.protocol.finalize` | Make the protocol of a meeting of the team final and send it. |
| `team.board.view` | Read the board of the team (spec 003587). |
| `team.board.edit` | Work on the cards of the board of the team (spec 003587). |
| `team.board.configure` | Change the columns, the labels and the settings of the board of the team (spec 003587). |
| `team.vote.substitute` | Be a substitute of the team (spec 003524). |

These 59 keys must have the scope `organisation`:

| Group | Keys |
| --- | --- |
| Anträge | `org.application.view`, `org.application.view_all`, `org.application.status.change`, `org.application.status.force`, `org.application.decision.record`, `org.application.decision.amend`, `org.application.edit`, `org.application.edit_locked`, `org.application.delete`, `org.application.archive`, `org.application.create_on_behalf`, `org.application.type.change`, `org.application.export` |
| Finanzen | `org.finance.budget.view`, `org.finance.budget.configure`, `org.finance.booking.manage`, `org.finance.plan.manage`, `org.finance.export`, `org.finance.order.manage`, `org.finance.invoice.manage` |
| Inhalte | `org.calendar.manage`, `org.calendar.publish`, `org.document.view`, `org.document.manage`, `org.graph.view`, `org.integration.paperless.use`, `org.integration.pretix.use`, `org.integration.mcp.use` |
| Verwaltung | `org.admin.site.manage`, `org.admin.feature.manage`, `org.admin.translation.manage`, `org.admin.team.manage`, `org.admin.role.manage`, `org.admin.office.assign`, `org.admin.user.manage`, `org.admin.user.merge`, `org.admin.user.revoke_groups`, `org.admin.type.manage`, `org.admin.type.delete`, `org.admin.form.manage`, `org.admin.flow.manage`, `org.admin.status.manage`, `org.admin.deadline.manage`, `org.admin.cd_variant.manage`, `org.admin.doc_template.manage`, `org.admin.integration.manage`, `org.admin.calendar.manage`, `org.admin.notification.manage`, `org.admin.webhook.manage`, `org.admin.staff.manage` |
| Personal | `org.staff.absence.view`, `org.staff.approve`, `org.staff.manage` |
| Prüfung und Daten | `org.audit.view`, `org.audit.revert`, `org.privacy.erase`, `org.privacy.export`, `org.admin.privacy.manage`, `org.backup.manage` |

A new key must come into the catalogue only with a change of this rule. The catalogue must hold no key `team.create` and no key `team.manage`: only `org.admin.team.manage` makes a team and changes its settings (spec 003565, 003583).

Reason: The global rights and the Gremium rights were two catalogues. The scope keeps what the code needs from the two: where a permission acts. One list in one rule shows each key and makes a key that two rules name in different ways visible.

Test: A unit test compares the catalogue of the code with the two tables: 16 keys of the scope `team`, 59 keys of the scope `organisation`, and no other key.
