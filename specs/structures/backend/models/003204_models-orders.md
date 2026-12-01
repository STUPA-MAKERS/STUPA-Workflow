---
id: "003204"
title: The database models of the module orders
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/auth/models.py
  - backend/app/modules/budget/tree_models.py
  - backend/app/modules/orders/models.py
scope:
  - backend/app/modules/orders
---

# The database models of the module orders

The SQLAlchemy models of the module `orders` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class PurchaseOrder {
    +number: TEXT
    +application_id: CHAR NULL
    +kind: TEXT in order, outlay
    +status: TEXT
    +title: TEXT
    +supplier: TEXT NULL
    +url: TEXT NULL
    +order_number: TEXT NULL
    +planned_amount: NUMERIC NULL
    +actual_amount: NUMERIC NULL
    +ordered_on: DATE NULL
    +delivered_on: DATE NULL
    +buyer_id: CHAR NULL
    +buyer_name: TEXT NULL
    +note: TEXT NULL
    +invoice_id: CHAR NULL
    +version: INTEGER
    +created_by: TEXT NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class PurchaseOrderPosition {
    +order_id: CHAR PK
    +position_id: TEXT PK
  }
  class Application
  class Invoice
  class Principal
  PurchaseOrder "*" --> "1" Application : application_id, CASCADE
  PurchaseOrder "*" --> "1" Invoice : invoice_id, SET NULL
  PurchaseOrder "*" --> "1" Principal : buyer_id, SET NULL
  PurchaseOrderPosition "*" --> "1" PurchaseOrder : order_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `PurchaseOrder` | backend/app/modules/orders/models.py | One Bestellung, of an Antrag or without one (F/finance/orders/003014). |
| `PurchaseOrderPosition` | backend/app/modules/orders/models.py | One position of the Kostenaufstellung that a Bestellung covers. |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `Invoice` | backend/app/modules/budget/tree_models.py | The model of the table invoice of the module budget. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
