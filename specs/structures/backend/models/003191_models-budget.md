---
id: "003191"
title: The database models of the module budget
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/budget/plan_models.py
  - backend/app/modules/budget/tree_models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/orders/models.py
  - backend/app/modules/voting/models.py
scope:
  - backend/app/modules/budget
---

# The database models of the module budget

The SQLAlchemy models of the module `budget` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Budget {
    +parent_id: CHAR NULL
    +gremium_id: CHAR NULL
    +key: TEXT
    +path_key: TEXT
    +tree_path: TEXT
    +name: TEXT
    +currency: CHAR
    +active: BOOLEAN
    +color: TEXT NULL
    +view_gremium_id: CHAR NULL
    +decision_gremium_id: CHAR NULL
    +fiscal_start_month: SMALLINT
    +fiscal_start_day: SMALLINT
    +plan_enabled: BOOLEAN
    +plan_coverable_default: BOOLEAN
    +internal: BOOLEAN
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetAllocation {
    +budget_id: CHAR
    +fiscal_year_id: CHAR
    +allocated: NUMERIC
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetExpense {
    +budget_id: CHAR
    +fiscal_year_id: CHAR
    +application_id: CHAR NULL
    +invoice_id: CHAR NULL
    +order_id: CHAR NULL
    +transfer_id: CHAR NULL
    +kind: TEXT in expense, income
    +amount: NUMERIC
    +currency: CHAR
    +description: TEXT
    +actor: TEXT NULL
    +invoice_date: DATE NULL
    +payment_date: DATE NULL
    +correspondent: TEXT NULL
    +note: TEXT NULL
    +reference_number: TEXT NULL
    +payment_method: TEXT NULL
    +category: TEXT NULL
    +parent_expense_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetPlan {
    +fiscal_year_id: CHAR
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetPlanLine {
    +version_id: CHAR
    +budget_id: CHAR
    +amount: NUMERIC
    +note: TEXT NULL
    +name: TEXT NULL
    +path_key: TEXT NULL
    +draft_name: TEXT NULL
    +draft_key: TEXT NULL
    +side: TEXT NULL in income, expense
    +transferable: BOOLEAN
    +coverable: BOOLEAN
    +blocked: NUMERIC
    +predecessor_id: CHAR NULL
    +prev_amount: NUMERIC NULL
    +prev_actual: NUMERIC NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetPlanStep {
    +budget_id: CHAR
    +position: INTEGER
    +name: TEXT
    +gremium_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetPlanVersion {
    +plan_id: CHAR
    +number: INTEGER
    +state: TEXT in draft, in_progress, in_force, replaced
    +steps: JSONB
    +in_force_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class BudgetPlanVoteSnapshot {
    +vote_id: CHAR PK
    +document: JSONB
    +created_at: DATETIME
  }
  class FiscalYear {
    +budget_id: CHAR
    +year: INTEGER
    +start_date: DATE
    +end_date: DATE
    +active: BOOLEAN
    +closed_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class Invoice {
    +number: TEXT NULL
    +issue_date: DATE NULL
    +due_date: DATE NULL
    +supplier: TEXT NULL
    +net_amount: NUMERIC NULL
    +tax_amount: NUMERIC NULL
    +gross_amount: NUMERIC
    +currency: CHAR
    +note: TEXT NULL
    +status: TEXT in open, paid
    +file_object_key: TEXT NULL
    +file_name: TEXT NULL
    +file_mime: TEXT NULL
    +actor: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class Application
  class Gremium
  class PurchaseOrder
  class Vote
  Budget "*" --> "1" Budget : parent_id, RESTRICT
  Budget "*" --> "1" Gremium : decision_gremium_id, SET NULL
  Budget "*" --> "1" Gremium : gremium_id, CASCADE
  Budget "*" --> "1" Gremium : view_gremium_id, SET NULL
  BudgetAllocation "*" --> "1" Budget : budget_id, CASCADE
  BudgetAllocation "*" --> "1" FiscalYear : fiscal_year_id, CASCADE
  BudgetExpense "*" --> "1" Application : application_id, SET NULL
  BudgetExpense "*" --> "1" Budget : budget_id, CASCADE
  BudgetExpense "*" --> "1" BudgetExpense : parent_expense_id, CASCADE
  BudgetExpense "*" --> "1" FiscalYear : fiscal_year_id, CASCADE
  BudgetExpense "*" --> "1" Invoice : invoice_id, SET NULL
  BudgetExpense "*" --> "1" PurchaseOrder : order_id, SET NULL
  BudgetPlan "1" --> "1" FiscalYear : fiscal_year_id, CASCADE
  BudgetPlanLine "*" --> "1" Budget : budget_id, CASCADE
  BudgetPlanLine "*" --> "1" Budget : predecessor_id, SET NULL
  BudgetPlanLine "*" --> "1" BudgetPlanVersion : version_id, CASCADE
  BudgetPlanStep "*" --> "1" Budget : budget_id, CASCADE
  BudgetPlanStep "*" --> "1" Gremium : gremium_id, SET NULL
  BudgetPlanVersion "*" --> "1" BudgetPlan : plan_id, CASCADE
  BudgetPlanVoteSnapshot "1" --> "1" Vote : vote_id, CASCADE
  FiscalYear "*" --> "1" Budget : budget_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Budget` | backend/app/modules/budget/tree_models.py | Cost-center node. |
| `BudgetAllocation` | backend/app/modules/budget/tree_models.py | Top-down allocation ``Budget x FiscalYear``. |
| `BudgetExpense` | backend/app/modules/budget/tree_models.py | Actual expense or income booked against a cost center and a fiscal year. |
| `BudgetPlan` | backend/app/modules/budget/plan_models.py | Haushaltsplan of one fiscal year. |
| `BudgetPlanLine` | backend/app/modules/budget/plan_models.py | Ansatz of one cost center in one plan version. |
| `BudgetPlanStep` | backend/app/modules/budget/plan_models.py | One step that a plan version of a budget passes before it comes into force. |
| `BudgetPlanVersion` | backend/app/modules/budget/plan_models.py | One version of a Haushaltsplan: the Stammplan (0) or a Nachtrag. |
| `BudgetPlanVoteSnapshot` | backend/app/modules/budget/plan_models.py | The file of a plan version as it was when a vote on it opened (spec 000876). |
| `FiscalYear` | backend/app/modules/budget/tree_models.py | Fiscal year of one top-level budget, identified by ``year``, the start year. |
| `Invoice` | backend/app/modules/budget/tree_models.py | Invoice: a standalone receipt, optionally imported from ZUGFeRD/Factur-X. |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `Gremium` | backend/app/modules/gremien/models.py | The model of the table gremium of the module gremien. |
| `PurchaseOrder` | backend/app/modules/orders/models.py | The model of the table purchase_order of the module orders. |
| `Vote` | backend/app/modules/voting/models.py | The model of the table vote of the module voting. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
