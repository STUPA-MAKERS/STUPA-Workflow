---
id: "003593"
title: A permission key names its scope, its object and its action
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/shared
  - backend/app/modules/teams
---

# A permission key names its scope, its object and its action

Each key of the permission catalogue (spec 003537) must have one of these forms:

| Scope | Form | Example |
| --- | --- | --- |
| `team` | `team.{action}` | `team.view` |
| `team` | `team.{object}.{action}` | `team.meeting.view` |
| `organisation` | `org.{area}.{action}` | `org.backup.manage` |
| `organisation` | `org.{area}.{object}.{action}` | `org.admin.user.merge` |

The first segment must be `team` for a key of the scope `team` and `org` for a key of the scope `organisation`. Each segment must match `[a-z]+(_[a-z]+)*`. An object must be a noun in the singular.

The area must be one of `application`, `finance`, `calendar`, `document`, `graph`, `integration`, `admin`, `audit`, `privacy`, `backup` and `staff`. The area `admin` must hold each key that sets up the platform.

The action must be a verb of this table. A qualifier can follow the verb after `_`, for example `view_all`.

| Verb | Meaning |
| --- | --- |
| `view` | Read. |
| `edit` | Change the content. |
| `configure` | Change the setup and not the content. |
| `manage` | Make, change and delete. |
| `create`, `delete`, `export`, `use` | Do this one action. |
| `amend`, `approve`, `archive`, `assign`, `cast`, `change`, `erase`, `finalize`, `force`, `merge`, `notify`, `publish`, `record`, `revert`, `revoke`, `run`, `substitute` | Do this one action of one feature. No verb of the rows above fits it. |

The code mark `nextcloud.use` is no key of the catalogue. It holds no right of a role and only marks a token with the scope `nextcloud:use` (spec 003263). It must have the name `org.integration.nextcloud.use`.

No key must use the verb `read` or `write`. No key must be the start of a different key. A key must not include a different key because of its name (spec 003577).

Reason: The keys came from two catalogues. They had `read` and `view` for one action, five words for a change and no sign of the scope. With one form, a reader sees the scope and the action of a key without the catalogue.

Test: A unit test reads each key of the catalogue. It checks the count of the segments, the first segment against the scope, the area against the list and the verb against the table. It finds no key that is the start of a different key.
