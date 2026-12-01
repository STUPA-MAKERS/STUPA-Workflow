---
id: "003197"
title: The database models of the module flow
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/flow/models.py
scope:
  - backend/app/modules/flow
---

# The database models of the module flow

The SQLAlchemy models of the module `flow` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class FlowVersion {
    +version: INTEGER
    +active: BOOLEAN
    +editor_layout: JSONB
    +id: CHAR PK
    +created_at: DATETIME
  }
  class State {
    +flow_version_id: CHAR
    +key: TEXT
    +label_i18n: JSONB
    +color: TEXT NULL
    +edit_allowed: BOOLEAN
    +is_initial: BOOLEAN
    +is_terminal: BOOLEAN
    +is_approved: BOOLEAN
    +is_denied: BOOLEAN
    +is_replaced_target: BOOLEAN
    +kind: TEXT in normal, vote
    +config: JSONB
    +id: CHAR PK
  }
  class Transition {
    +flow_version_id: CHAR
    +from_state_id: CHAR
    +to_state_id: CHAR
    +label_i18n: JSONB
    +color: TEXT NULL
    +guard: JSONB NULL
    +actions: JSONB
    +order: INTEGER
    +automatic: BOOLEAN
    +branch: TEXT NULL
    +requires_action: BOOLEAN
    +offer_on_order_status: TEXT NULL
    +id: CHAR PK
  }
  State "*" --> "1" FlowVersion : flow_version_id, CASCADE
  Transition "*" --> "1" FlowVersion : flow_version_id, CASCADE
  Transition "*" --> "1" State : from_state_id, CASCADE
  Transition "*" --> "1" State : to_state_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `FlowVersion` | backend/app/modules/flow/models.py | The global flow: one graph for all application types. |
| `State` | backend/app/modules/flow/models.py | A flow state. |
| `Transition` | backend/app/modules/flow/models.py | A directed edge between two states of a flow version. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
