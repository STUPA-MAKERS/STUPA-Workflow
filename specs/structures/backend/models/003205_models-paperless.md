---
id: "003205"
title: The database models of the module paperless
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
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
  class PaperlessImport {
    +paperless_id: INTEGER PK
    +result: TEXT in accepted, refused, pending
    +attempts: INTEGER
    +code: TEXT NULL
    +document_id: CHAR NULL
    +marked: BOOLEAN
    +processed_at: DATETIME
  }
  class PaperlessSettings {
    +id: INTEGER PK
    +base_url: TEXT NULL
    +public_url: TEXT NULL
    +token: TEXT NULL
    +insert_enabled: BOOLEAN
    +import_enabled: BOOLEAN
    +import_tag_inbox: INTEGER NULL
    +import_tag_done: INTEGER NULL
    +import_tag_refused: INTEGER NULL
    +import_interval: INTEGER
    +import_batch: INTEGER
    +import_actor: CHAR NULL
    +import_started_at: DATETIME NULL
    +import_accepted: INTEGER
    +import_refused: INTEGER
    +import_error: TEXT NULL
  }
  class Document
  class Principal
  PaperlessImport "*" --> "1" Document : document_id, SET NULL
  PaperlessSettings "*" --> "1" Principal : import_actor, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `PaperlessDocument` | backend/app/modules/paperless/models.py | A Paperless document that a link names (spec 002763). |
| `PaperlessImport` | backend/app/modules/paperless/models.py | A Paperless document that the scan import read (spec 003467). |
| `PaperlessSettings` | backend/app/modules/paperless/models.py | The connection to one Paperless-ngx instance and its switch (single row id=1). |
| `Document` | backend/app/modules/document_store/models.py | The model of the table document of the module document_store. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
