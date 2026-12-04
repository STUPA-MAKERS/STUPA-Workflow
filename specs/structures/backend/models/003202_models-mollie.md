---
id: "003202"
title: The database models of the module mollie
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/budget/tree_models.py
  - backend/app/modules/mollie/models.py
scope:
  - backend/app/modules/mollie
---

# The database models of the module mollie

The SQLAlchemy models of the module `mollie` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class MollieBooking {
    +source: TEXT in payment, refund, chargeback, settlement
    +source_id: TEXT
    +state: TEXT in booked, failed
    +expense_id: CHAR NULL
    +error: TEXT NULL
    +updated_at: DATETIME
    +id: CHAR PK
    +created_at: DATETIME
  }
  class MollieMove {
    +id: TEXT PK
    +kind: TEXT in refund, chargeback
    +payment_id: TEXT
    +amount: NUMERIC
    +currency: TEXT
    +status: TEXT
    +at: DATETIME NULL
    +settlement_id: TEXT NULL
  }
  class MolliePayment {
    +id: TEXT PK
    +amount: NUMERIC
    +currency: TEXT
    +fee: NUMERIC NULL
    +status: TEXT
    +created: DATETIME NULL
    +paid_at: DATETIME NULL
    +settlement_id: TEXT NULL
    +organizer: TEXT NULL
    +event_slug: TEXT NULL
    +order_code: TEXT NULL
  }
  class MollieSettings {
    +id: INTEGER PK
    +token: TEXT NULL
    +organization: TEXT NULL
    +fee_budget_id: CHAR NULL
    +unassigned_budget_id: CHAR NULL
    +read_ok_at: DATETIME NULL
    +read_error: TEXT NULL
    +text_fees: TEXT NULL
    +text_unassigned: TEXT NULL
    +text_refund: TEXT NULL
    +text_chargeback: TEXT NULL
  }
  class MollieSettlement {
    +id: TEXT PK
    +reference: TEXT
    +status: TEXT
    +settled_at: DATETIME NULL
    +amount: NUMERIC
    +currency: TEXT
    +fees: NUMERIC
  }
  class Budget
  class BudgetExpense
  MollieBooking "*" --> "1" BudgetExpense : expense_id, SET NULL
  MollieSettings "*" --> "1" Budget : fee_budget_id, SET NULL
  MollieSettings "*" --> "1" Budget : unassigned_budget_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `MollieBooking` | backend/app/modules/mollie/models.py | One payment, refund, chargeback or settlement that the platform booked. |
| `MollieMove` | backend/app/modules/mollie/models.py | One refund or chargeback of a payment. |
| `MolliePayment` | backend/app/modules/mollie/models.py | One payment as the worker read it, only its money values (spec 003098). |
| `MollieSettings` | backend/app/modules/mollie/models.py | The connection to one Mollie organization (single row id=1). |
| `MollieSettlement` | backend/app/modules/mollie/models.py | One settlement: the sum paid out to the bank and its costs (spec 003096, 003097). |
| `Budget` | backend/app/modules/budget/tree_models.py | The model of the table budget of the module budget. |
| `BudgetExpense` | backend/app/modules/budget/tree_models.py | The model of the table budget_expense of the module budget. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
