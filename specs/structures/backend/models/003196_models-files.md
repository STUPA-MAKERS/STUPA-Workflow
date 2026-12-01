---
id: "003196"
title: The database models of the module files
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/files/models.py
  - backend/app/modules/orders/models.py
  - backend/app/modules/tickets/models.py
  - backend/app/modules/todos/models.py
scope:
  - backend/app/modules/files
---

# The database models of the module files

The SQLAlchemy models of the module `files` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Attachment {
    +application_id: CHAR NULL
    +ticket_id: CHAR NULL
    +ticket_note_id: CHAR NULL
    +todo_comment_id: CHAR NULL
    +order_id: CHAR NULL
    +comment_id: CHAR NULL
    +field_key: TEXT NULL
    +filename: TEXT
    +mime: TEXT
    +size: BIGINT
    +storage_key: TEXT NULL
    +scanned: BOOLEAN
    +scan_result: TEXT NULL
    +created_at: DATETIME
    +draft_token_hash: BLOB NULL
    +id: CHAR PK
  }
  class AttachmentDraftToken {
    +token_hash: BLOB PK
    +expires_at: DATETIME
  }
  class Application
  class Comment
  class PurchaseOrder
  class Ticket
  class TicketNote
  class TodoComment
  Attachment "*" --> "1" Application : application_id, CASCADE
  Attachment "*" --> "1" AttachmentDraftToken : draft_token_hash, CASCADE
  Attachment "*" --> "1" Comment : comment_id, CASCADE
  Attachment "*" --> "1" PurchaseOrder : order_id, CASCADE
  Attachment "*" --> "1" Ticket : ticket_id, CASCADE
  Attachment "*" --> "1" TicketNote : ticket_note_id, CASCADE
  Attachment "*" --> "1" TodoComment : todo_comment_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Attachment` | backend/app/modules/files/models.py | An attachment of an application, or a draft upload of the wizard. |
| `AttachmentDraftToken` | backend/app/modules/files/models.py | The lifetime of one draft token of the wizard. |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `Comment` | backend/app/modules/applications/models.py | The model of the table comment of the module applications. |
| `PurchaseOrder` | backend/app/modules/orders/models.py | The model of the table purchase_order of the module orders. |
| `Ticket` | backend/app/modules/tickets/models.py | The model of the table ticket of the module tickets. |
| `TicketNote` | backend/app/modules/tickets/models.py | The model of the table ticket_note of the module tickets. |
| `TodoComment` | backend/app/modules/todos/models.py | The model of the table todo_comment of the module todos. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
