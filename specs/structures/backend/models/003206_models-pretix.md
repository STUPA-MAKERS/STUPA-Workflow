---
id: "003206"
title: The database models of the module pretix
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/budget/tree_models.py
  - backend/app/modules/events/models.py
  - backend/app/modules/pretix/models.py
scope:
  - backend/app/modules/pretix
---

# The database models of the module pretix

The SQLAlchemy models of the module `pretix` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class PretixBooking {
    +slug: TEXT
    +source: TEXT in payment, refund
    +source_key: TEXT
    +state: TEXT in booked, failed
    +expense_id: CHAR NULL
    +error: TEXT NULL
    +updated_at: DATETIME
    +id: CHAR PK
    +created_at: DATETIME
  }
  class PretixEventLink {
    +event_id: CHAR
    +organizer: TEXT
    +slug: TEXT
    +name: TEXT
    +date_from: DATE NULL
    +subevent_id: INTEGER NULL
    +subevent_name: TEXT NULL
    +subevent_date: DATE NULL
    +income_budget_id: CHAR NULL
    +sales: JSONB NULL
    +sales_ok_at: DATETIME NULL
    +refreshed_at: DATETIME NULL
    +income_read_at: DATETIME NULL
    +created_by: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class PretixOrderDates {
    +organizer: TEXT
    +slug: TEXT
    +code: TEXT
    +weights: JSONB
    +updated_at: DATETIME
    +id: CHAR PK
  }
  class PretixSettings {
    +id: INTEGER PK
    +base_url: TEXT NULL
    +organizer: TEXT NULL
    +token: TEXT NULL
    +show_sales: BOOLEAN
    +book_income: BOOLEAN
    +text_income: TEXT NULL
    +text_refund: TEXT NULL
  }
  class Budget
  class BudgetExpense
  class Event
  class Principal
  PretixBooking "*" --> "1" BudgetExpense : expense_id, SET NULL
  PretixEventLink "*" --> "1" Budget : income_budget_id, SET NULL
  PretixEventLink "*" --> "1" Principal : created_by, SET NULL
  PretixEventLink "1" --> "1" Event : event_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `PretixBooking` | backend/app/modules/pretix/models.py | One payment or one refund of an order that the platform booked (spec 003086). |
| `PretixEventLink` | backend/app/modules/pretix/models.py | The link of one Event to one pretix event or one date of a series (spec 003083). |
| `PretixOrderDates` | backend/app/modules/pretix/models.py | The weights of the dates of one order of a series (spec 003296). |
| `PretixSettings` | backend/app/modules/pretix/models.py | The connection to one organizer of a pretix instance (single row id=1). |
| `Budget` | backend/app/modules/budget/tree_models.py | The model of the table budget of the module budget. |
| `BudgetExpense` | backend/app/modules/budget/tree_models.py | The model of the table budget_expense of the module budget. |
| `Event` | backend/app/modules/events/models.py | The model of the table event of the module events. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
