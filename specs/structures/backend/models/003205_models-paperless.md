---
id: "003205"
title: The database models of the module paperless
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/document_store/models.py
  - backend/app/modules/paperless/models.py
scope:
  - backend/app/modules/paperless
---

# The database models of the module paperless

The SQLAlchemy models of the module `paperless` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class PaperlessDocument {
    +document_id: INTEGER
    +title: TEXT
    +document_type: TEXT NULL
    +created: DATE NULL
    +stored_at: DATETIME
    +id: CHAR PK
  }
  class PaperlessFiling {
    +kind: TEXT in protocol, protocol_public, application, attachment, plan, document
    +element_id: CHAR
    +source_id: CHAR
    +source_at: DATETIME
    +application_id: CHAR NULL
    +version_id: CHAR NULL
    +title: TEXT
    +link: TEXT NULL
    +actor: TEXT NULL
    +state: TEXT in pending, uploaded, filed, failed
    +attempts: INTEGER
    +due_at: DATETIME
    +last_error: TEXT NULL
    +failed_at: DATETIME NULL
    +task_id: TEXT NULL
    +uploaded_at: DATETIME NULL
    +document_id: INTEGER NULL
    +filed_at: DATETIME NULL
    +replaced_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class PaperlessSettings {
    +id: INTEGER PK
    +base_url: TEXT NULL
    +public_url: TEXT NULL
    +token: TEXT NULL
    +file_protocols: BOOLEAN
    +protocols_since: DATETIME NULL
    +file_applications: BOOLEAN
    +applications_since: DATETIME NULL
    +file_plans: BOOLEAN
    +plans_since: DATETIME NULL
    +file_documents: BOOLEAN
    +documents_since: DATETIME NULL
    +insert_enabled: BOOLEAN
    +link_enabled: BOOLEAN
  }
  class DocumentVersion
  PaperlessFiling "*" --> "1" DocumentVersion : version_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `PaperlessDocument` | backend/app/modules/paperless/models.py | A Paperless document that a link names (spec 002763). |
| `PaperlessFiling` | backend/app/modules/paperless/models.py | One file that the platform files in Paperless, with the state of its job. |
| `PaperlessSettings` | backend/app/modules/paperless/models.py | The connection to one Paperless-ngx instance and its switches (single row id=1). |
| `DocumentVersion` | backend/app/modules/document_store/models.py | The model of the table document_version of the module document_store. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
