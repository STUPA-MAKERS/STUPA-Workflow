---
id: "003185"
title: The database models of the module activity
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/activity/models.py
  - backend/app/modules/auth/models.py
scope:
  - backend/app/modules/activity
---

# The database models of the module activity

The SQLAlchemy models of the module `activity` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class ActivityVisit {
    +principal_id: CHAR PK
    +seen_at: DATETIME
  }
  class Principal
  ActivityVisit "1" --> "1" Principal : principal_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `ActivityVisit` | backend/app/modules/activity/models.py | The last visit of the activity page by one principal. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
