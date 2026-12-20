---
id: "003590"
title: The OAuth scopes carry the keys of the new catalogue
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
implementation: null
scope:
  - backend/app/modules/auth
  - mcp/
---

# The OAuth scopes carry the keys of the new catalogue

The OAuth scopes must carry these permissions of the scope `team` and these permissions that have a new name:

| Scope | Permissions |
| --- | --- |
| `read` | `team.view`, `team.meeting.view`, `team.board.view` |
| `todos:write` | `team.board.edit`, `team.board.configure` |
| `meetings:write` | `team.meeting.edit`, `team.meeting.run`, `team.protocol.edit`, `team.protocol.finalize` |
| `teams:write` | `team.info.edit`, `team.member.notify` |
| `admin:write` | `org.admin.team.manage`, `org.admin.status.manage` |

No scope must carry `team.role.manage`, `org.admin.role.manage`, `org.admin.office.assign`, `org.admin.integration.manage`, `org.privacy.erase`, `org.privacy.export` or `org.admin.privacy.manage`. A token still gets a permission only when the person of the token holds it, in the team where the person holds it. The other permissions of each scope stay as they are.

The name of the scope is in spec 003595.

Reason: The scopes named keys that the catalogue has no more, and one scope had the old word for a team (spec 003702). A change of who may do what, a secret of a different system and the privacy rights stay with a person in the browser (spec 003554, 003581, 003584).

Test: A unit test resolves each scope and finds the permissions of the table. It finds none of the seven keys of this rule in any scope and no key that the catalogue does not hold (spec 003537).
