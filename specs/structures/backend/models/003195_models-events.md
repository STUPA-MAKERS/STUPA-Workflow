---
id: "003195"
title: The database models of the module events
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/events/models.py
  - backend/app/modules/teams/models.py
  - backend/app/modules/todos/models.py
scope:
  - backend/app/modules/events
---

# The database models of the module events

The SQLAlchemy models of the module `events` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Event {
    +number: TEXT
    +team_id: CHAR
    +status: TEXT
    +title: TEXT
    +description_md: TEXT NULL
    +starts_on: DATE NULL
    +start_time: TIME NULL
    +ends_on: DATE NULL
    +end_time: TIME NULL
    +place: TEXT NULL
    +participants: INTEGER NULL
    +series_id: CHAR NULL
    +shop_url: TEXT NULL
    +version: INTEGER
    +created_by: CHAR NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class Principal
  class Team
  class TodoEventSeries
  Event "*" --> "1" Principal : created_by, SET NULL
  Event "*" --> "1" Team : team_id, RESTRICT
  Event "*" --> "1" TodoEventSeries : series_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Event` | backend/app/modules/events/models.py | One Veranstaltung. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `Team` | backend/app/modules/teams/models.py | The model of the table team of the module teams. |
| `TodoEventSeries` | backend/app/modules/todos/models.py | The model of the table todo_event_series of the module todos. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
