---
id: "003703"
title: The migration gives each stored name with Gremium or committee its new name
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
protocols:
  - "003701"
implementation: null
scope:
  - backend/migrations
  - backend/app/modules/flow
  - backend/app/modules/forms
  - backend/app/modules/config_revision
  - backend/app/modules/notifications
  - backend/app/modules/todos
  - backend/app/modules/webhooks
  - backend/app/modules/translations
---

# The migration gives each stored name with Gremium or committee its new name

The migration must replace each old name of the table with its new name in each row that holds it:

| Place | Old name | New name |
| --- | --- | --- |
| The JSON of each flow version, and each `snapshot` of a flow in `config_revision` | The state fields `gremiumId` and `gremiumSource`, the guards `isInCommittee` and `isInVoteGremium`, the action `assignBudgetFromApplicantGremium`, the recipient kinds `gremium`, `voteGremium` and `budgetGremium` | `teamId` and `teamSource`, `isInTeam` and `isInVoteTeam`, `assignBudgetFromApplicantTeam`, `team`, `voteTeam` and `budgetTeam` |
| The JSON of each form version, and each `snapshot` of a form in `config_revision` | The field type `gremium_select` | `team_select` |
| Each override of a mail template | The template key `gremium_message`, the placeholders `gremiumName` and `gremium` in the subject and in the text | `team_message`, `teamName` and `team` |
| `link` | The kind `gremium` | `team` |
| The document configuration | The fact `gremium` | `team` |
| `webhook` | The chosen field `gremium` | `team` |
| `ui_translation` | Each key that holds `gremien`, `gremium` or `committee` | The key of the same text in the built-in catalogue |

A stored name with `gremium`, `gremien` or `committee` that the table does not hold must get its new name by the same pattern. The migration must delete an override in `ui_translation` whose text the built-in catalogue no longer has. The migration must not change an entry of the audit log (spec 000183): an old entry keeps its action, for example `gremium_info_update`, and its target type `gremium`. The audit page must show such a name as it is stored. The downgrade must give each name its old name.

Reason: The code knows only the new names (spec 003702), so a stored old name is a flow, a form or a template that does not work. The audit log is a hash chain, and a change of an old entry breaks it.

Test: A migration test stores each old name of the table in its place, runs the migration and reads the new names. A search of the stored JSON, of the overrides and of the keys finds none of the three words. The count and the hashes of the audit entries are the same as before. The downgrade gives the old names back.
