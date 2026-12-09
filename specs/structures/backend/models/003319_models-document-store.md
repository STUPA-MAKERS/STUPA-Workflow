---
id: "003319"
title: The database models of the module document_store
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
diagram: class
implementation:
  - backend/app/modules/application_types/models.py
  - backend/app/modules/auth/models.py
  - backend/app/modules/document_store/models.py
scope:
  - backend/app/modules/document_store
---

# The database models of the module document_store

The SQLAlchemy models of the module `document_store` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Document {
    +number: TEXT
    +type: TEXT NULL
    +edition: TEXT NULL
    +title: TEXT NULL
    +correspondent: TEXT NULL
    +from_kind: TEXT NULL
    +from_id: CHAR NULL
    +variant: TEXT NULL
    +current: INTEGER
    +created_by: CHAR NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class DocumentMapping {
    +type: TEXT
    +edition: TEXT
    +source_kind: TEXT in application
    +application_type_id: CHAR NULL
    +fields: JSONB
    +updated_by: CHAR NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class DocumentVersion {
    +document_id: CHAR
    +number: INTEGER
    +origin: TEXT in generated, uploaded
    +storage_key: TEXT
    +size: INTEGER
    +dataset: JSONB NULL
    +read_source: TEXT NULL
    +signature: TEXT in valid, invalid, unknown_key, absent
    +read_date: DATE NULL
    +created_by: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class ApplicationType
  class Principal
  Document "*" --> "1" Principal : created_by, SET NULL
  DocumentMapping "*" --> "1" ApplicationType : application_type_id, CASCADE
  DocumentMapping "*" --> "1" Principal : updated_by, SET NULL
  DocumentVersion "*" --> "1" Document : document_id, CASCADE
  DocumentVersion "*" --> "1" Principal : created_by, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Document` | backend/app/modules/document_store/models.py | One document (spec 003302). |
| `DocumentMapping` | backend/app/modules/document_store/models.py | The fields of a document type, read from the data of the platform (spec 003310). |
| `DocumentVersion` | backend/app/modules/document_store/models.py | One PDF of a document (spec 003309). |
| `ApplicationType` | backend/app/modules/application_types/models.py | The model of the table application_type of the module application_types. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
