---
id: "003192"
title: The database models of the module calendar
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/calendar/models.py
  - backend/app/modules/teams/models.py
scope:
  - backend/app/modules/calendar
---

# The database models of the module calendar

The SQLAlchemy models of the module `calendar` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Answer {
    +appointment_id: CHAR PK
    +principal_id: CHAR PK
    +answer: TEXT in accept, tentative, decline
    +answered_at: DATETIME
  }
  class Appointment {
    +title: TEXT
    +starts_on: DATE
    +ends_on: DATE
    +start_time: TIME NULL
    +end_time: TIME NULL
    +place: TEXT NULL
    +description: TEXT NULL
    +creator_id: CHAR NULL
    +for_all: BOOLEAN
    +public: BOOLEAN
    +sequence: INTEGER
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class ExternalCalendar {
    +name: TEXT
    +url: TEXT
    +team_id: CHAR NULL
    +interval_minutes: INTEGER in 15, 60, 360, 1440
    +due_at: DATETIME
    +last_attempt_at: DATETIME NULL
    +last_success_at: DATETIME NULL
    +last_error: TEXT NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class ExternalEntry {
    +calendar_id: CHAR
    +title: TEXT
    +starts_on: DATE
    +ends_on: DATE
    +start_time: TIME NULL
    +end_time: TIME NULL
    +place: TEXT NULL
    +description: TEXT NULL
    +id: CHAR PK
  }
  class Invitation {
    +appointment_id: CHAR
    +team_id: CHAR NULL
    +principal_id: CHAR NULL
    +id: CHAR PK
  }
  class Principal
  class Team
  Answer "*" --> "1" Appointment : appointment_id, CASCADE
  Answer "*" --> "1" Principal : principal_id, CASCADE
  Appointment "*" --> "1" Principal : creator_id, SET NULL
  ExternalCalendar "*" --> "1" Team : team_id, CASCADE
  ExternalEntry "*" --> "1" ExternalCalendar : calendar_id, CASCADE
  Invitation "*" --> "1" Appointment : appointment_id, CASCADE
  Invitation "*" --> "1" Principal : principal_id, CASCADE
  Invitation "*" --> "1" Team : team_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Answer` | backend/app/modules/calendar/models.py | The answer of one invited person to a Termin. |
| `Appointment` | backend/app/modules/calendar/models.py | A Termin: a dated entry of the Kalender that a person creates. |
| `ExternalCalendar` | backend/app/modules/calendar/models.py | An ICS feed of another system that an admin subscribed. |
| `ExternalEntry` | backend/app/modules/calendar/models.py | One dated entry of an external calendar, as plain text. |
| `Invitation` | backend/app/modules/calendar/models.py | One invited team or one invited person of a Termin. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `Team` | backend/app/modules/teams/models.py | The model of the table team of the module teams. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
