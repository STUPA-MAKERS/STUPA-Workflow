---
id: "003245"
title: The database models of the module event_sales
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/event_sales/models.py
scope:
  - backend/app/modules/event_sales
---

# The database models of the module event_sales

The SQLAlchemy models of the module `event_sales` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class SalesSyncState {
    +id: INTEGER PK
    +manual_run_at: DATETIME NULL
  }
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `SalesSyncState` | backend/app/modules/event_sales/models.py | The state of the runs (single row id=1). |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
