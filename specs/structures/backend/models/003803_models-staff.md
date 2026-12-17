---
id: "003803"
title: The database models of the module staff
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/document_store/models.py
  - backend/app/modules/staff/models.py
scope:
  - backend/app/modules/staff
---

# The database models of the module staff

The SQLAlchemy models of the module `staff` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class StaffAbsence {
    +employment_id: CHAR
    +kind_id: CHAR
    +first_day: DATE
    +last_day: DATE
    +first_half: BOOLEAN
    +last_half: BOOLEAN
    +remark: TEXT NULL
    +certificate: BOOLEAN
    +state: TEXT in requested, approved, rejected, withdrawn, cancelled
    +requested_by: CHAR NULL
    +decided_by: CHAR NULL
    +decided_at: DATETIME NULL
    +reason: TEXT NULL
    +document_id: CHAR NULL
    +document_pending: BOOLEAN
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffAbsenceKind {
    +name: TEXT
    +effect: TEXT in vacation, time_off, ist_equals_soll, none
    +needs_decision: BOOLEAN
    +active: BOOLEAN
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffCorrection {
    +employment_id: CHAR
    +on_date: DATE
    +credit_minutes: INTEGER
    +vacation_days: NUMERIC
    +reason: TEXT
    +created_by: CHAR NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffEmployment {
    +principal_id: CHAR
    +starts_on: DATE
    +ends_on: DATE NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffEntitlement {
    +employment_id: CHAR
    +year: SMALLINT
    +days: NUMERIC
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffFreeDay {
    +on_date: DATE
    +name: TEXT
    +half: BOOLEAN
    +removed: BOOLEAN
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffMonth {
    +employment_id: CHAR
    +year: SMALLINT
    +month: SMALLINT
    +state: TEXT in open, closed, signed_off
    +closed_by: CHAR NULL
    +closed_at: DATETIME NULL
    +signed_by: CHAR NULL
    +signed_at: DATETIME NULL
    +reason: TEXT NULL
    +document_id: CHAR NULL
    +document_pending: BOOLEAN
    +fixes: JSONB
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffSettings {
    +id: SMALLINT PK
    +region: TEXT NULL
    +first_work: INTEGER
    +first_break: INTEGER
    +second_work: INTEGER
    +second_break: INTEGER
    +day_work: INTEGER
    +retention_years: SMALLINT
    +hints: JSONB
    +preset_years: ARRAY
  }
  class StaffStartValue {
    +employment_id: CHAR
    +on_date: DATE
    +credit_minutes: INTEGER
    +vacation_days: NUMERIC
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffTimeEntry {
    +employment_id: CHAR
    +day: DATE
    +begins_at: DATETIME
    +ends_at: DATETIME NULL
    +break_minutes: INTEGER
    +remark: TEXT NULL
    +auto_end: BOOLEAN
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class StaffValueSet {
    +employment_id: CHAR
    +valid_from: DATE
    +soll_minutes: ARRAY
    +vacation_days: NUMERIC
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class Document
  class Principal
  StaffAbsence "*" --> "1" Document : document_id, SET NULL
  StaffAbsence "*" --> "1" Principal : decided_by, SET NULL
  StaffAbsence "*" --> "1" Principal : requested_by, SET NULL
  StaffAbsence "*" --> "1" StaffAbsenceKind : kind_id, RESTRICT
  StaffAbsence "*" --> "1" StaffEmployment : employment_id, CASCADE
  StaffCorrection "*" --> "1" Principal : created_by, SET NULL
  StaffCorrection "*" --> "1" StaffEmployment : employment_id, CASCADE
  StaffEmployment "1" --> "1" Principal : principal_id, RESTRICT
  StaffEntitlement "*" --> "1" StaffEmployment : employment_id, CASCADE
  StaffMonth "*" --> "1" Document : document_id, SET NULL
  StaffMonth "*" --> "1" Principal : closed_by, SET NULL
  StaffMonth "*" --> "1" Principal : signed_by, SET NULL
  StaffMonth "*" --> "1" StaffEmployment : employment_id, CASCADE
  StaffStartValue "*" --> "1" StaffEmployment : employment_id, CASCADE
  StaffTimeEntry "*" --> "1" StaffEmployment : employment_id, CASCADE
  StaffValueSet "*" --> "1" StaffEmployment : employment_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `StaffAbsence` | backend/app/modules/staff/models.py | One absence or request (spec 003611, 003612, 003615). |
| `StaffAbsenceKind` | backend/app/modules/staff/models.py | One kind of absence with its effect (spec 003610). |
| `StaffCorrection` | backend/app/modules/staff/models.py | A correction of a balance with its reason (spec 003616). |
| `StaffEmployment` | backend/app/modules/staff/models.py | The employment of one account (spec 003604). |
| `StaffEntitlement` | backend/app/modules/staff/models.py | The confirmed entitlement of one partial calendar year (spec 003617). |
| `StaffFreeDay` | backend/app/modules/staff/models.py | One entry of the list of free days (spec 003608). |
| `StaffMonth` | backend/app/modules/staff/models.py | The state of one month of an employment (spec 003619, 003620). |
| `StaffSettings` | backend/app/modules/staff/models.py | The one row of the settings of the feature (spec 003636). |
| `StaffStartValue` | backend/app/modules/staff/models.py | The balances of an employment at a date (spec 003618). |
| `StaffTimeEntry` | backend/app/modules/staff/models.py | One time entry (spec 003605, 003606). |
| `StaffValueSet` | backend/app/modules/staff/models.py | The SOLL per weekday and the vacation days from a date (spec 003604). |
| `Document` | backend/app/modules/document_store/models.py | The model of the table document of the module document_store. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
