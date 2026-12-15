---
id: "003590"
title: The OAuth scopes carry the keys of the new catalogue
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - mcp/
---

# The OAuth scopes carry the keys of the new catalogue

The OAuth scopes must carry these permissions of the scope `team` and these permissions that have a new name:

| Scope | Permissions |
| --- | --- |
| `read` | `team.view`, `meeting.view`, `todo.read` |
| `todos:write` | `todo.write`, `todo.configure` |
| `meetings:write` | `agenda.write`, `session.manage`, `protocol.write`, `protocol.finalize` |
| `committees:write` | `info.write`, `members.notify`, `team.create`, `team.manage` |
| `admin:write` | `admin.teams`, `admin.statuses` |

No scope must carry `team.roles`, `admin.offices`, `admin.integrations`, `privacy.erase`, `privacy.export` or `admin.privacy`. A token still gets a permission only when the person of the token holds it, in the team where the person holds it. The other permissions of each scope stay as they are.

Reason: The scopes named keys that the catalogue has no more. A change of who may do what, a secret of a different system and the privacy rights stay with a person in the browser (spec 003554, 003581, 003584).

Test: A unit test resolves each scope and finds the permissions of the table. It finds none of the six keys of this rule in any scope and no key that the catalogue does not hold (spec 003537).
