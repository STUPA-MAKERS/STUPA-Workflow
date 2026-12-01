---
id: "003194"
title: The database models of the module delegations
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/delegations/models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/meetings/models.py
scope:
  - backend/app/modules/delegations
---

# The database models of the module delegations

The SQLAlchemy models of the module `delegations` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class MeetingDelegation {
    +meeting_id: CHAR
    +gremium_id: CHAR
    +delegator_principal_id: CHAR
    +delegate_principal_id: CHAR
    +delegate_voting: BOOLEAN
    +via_pool: BOOLEAN
    +created_by: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class Gremium
  class Meeting
  class Principal
  MeetingDelegation "*" --> "1" Gremium : gremium_id, CASCADE
  MeetingDelegation "*" --> "1" Meeting : meeting_id, CASCADE
  MeetingDelegation "*" --> "1" Principal : delegate_principal_id, CASCADE
  MeetingDelegation "*" --> "1" Principal : delegator_principal_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `MeetingDelegation` | backend/app/modules/delegations/models.py | Delegation for a single meeting that transfers the voting right. |
| `Gremium` | backend/app/modules/gremien/models.py | The model of the table gremium of the module gremien. |
| `Meeting` | backend/app/modules/meetings/models.py | The model of the table meeting of the module meetings. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
