---
id: "003215"
title: The database models of the module webhooks
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
diagram: class
implementation:
  - backend/app/modules/webhooks/models.py
scope:
  - backend/app/modules/webhooks
---

# The database models of the module webhooks

The SQLAlchemy models of the module `webhooks` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Webhook {
    +name: TEXT
    +url: TEXT
    +secret: TEXT NULL
    +active: BOOLEAN
    +subscriptions: JSONB
    +team_ids: JSONB
    +type_ids: JSONB
    +state_keys: JSONB
    +id: CHAR PK
    +created_at: DATETIME
  }
  class WebhookDelivery {
    +webhook_id: CHAR
    +event: TEXT
    +payload: JSONB
    +status: TEXT in pending, ok, failed, dead
    +attempts: INTEGER
    +idempotency_key: TEXT NULL
    +last_at: DATETIME NULL
    +response_code: BIGINT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  WebhookDelivery "*" --> "1" Webhook : webhook_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Webhook` | backend/app/modules/webhooks/models.py | Outbound webhook config (`org.admin.webhook.manage`). |
| `WebhookDelivery` | backend/app/modules/webhooks/models.py | Delivery attempt of a webhook. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
