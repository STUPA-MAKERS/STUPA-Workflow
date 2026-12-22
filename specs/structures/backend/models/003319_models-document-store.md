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
  - backend/app/modules/config_revision/models.py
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
    +format: TEXT in form, minutes
    +type_id: CHAR NULL
    +type: TEXT NULL
    +edition: TEXT NULL
    +title: TEXT NULL
    +correspondent: TEXT NULL
    +from_kind: TEXT NULL
    +from_id: CHAR NULL
    +variant: TEXT NULL
    +current: INTEGER
    +rerender: BOOLEAN
    +created_by: CHAR NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class DocumentType {
    +kind: TEXT in form, application, protocol, plan, staff_request, staff_month
    +application_type_id: CHAR NULL
    +key: TEXT NULL
    +edition: TEXT NULL
    +title: TEXT NULL
    +content: JSONB
    +active: BOOLEAN
    +revision_id: CHAR NULL
    +deleted_at: DATETIME NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class DocumentVersion {
    +document_id: CHAR
    +number: INTEGER
    +origin: TEXT in generated, uploaded, paperless
    +storage_key: TEXT
    +size: INTEGER
    +revision_id: CHAR NULL
    +content_hash: TEXT NULL
    +dataset: JSONB NULL
    +elements: JSONB NULL
    +fields: JSONB NULL
    +read_source: TEXT NULL
    +signature: TEXT in signed, valid, invalid, unknown_key, absent
    +read_date: DATE NULL
    +printed_version: INTEGER NULL
    +pages: JSONB NULL
    +scan_state: TEXT NULL
    +scan_tries: INTEGER
    +scan_fields: JSONB NULL
    +file_sha256: TEXT NULL
    +paperless_id: INTEGER NULL
    +signer_key: TEXT NULL
    +signer_name: TEXT NULL
    +created_by: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class ApplicationType
  class ConfigRevision
  class Principal
  Document "*" --> "1" DocumentType : type_id, RESTRICT
  Document "*" --> "1" Principal : created_by, SET NULL
  DocumentType "*" --> "1" ApplicationType : application_type_id, SET NULL
  DocumentType "*" --> "1" ConfigRevision : revision_id, RESTRICT
  DocumentVersion "*" --> "1" ConfigRevision : revision_id, RESTRICT
  DocumentVersion "*" --> "1" Document : document_id, CASCADE
  DocumentVersion "*" --> "1" Principal : created_by, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Document` | backend/app/modules/document_store/models.py | One document (spec 003302). |
| `DocumentType` | backend/app/modules/document_store/models.py | One document type (spec 003368); ``id`` is the Type UUID. |
| `DocumentVersion` | backend/app/modules/document_store/models.py | One PDF of a document (spec 003309). |
| `ApplicationType` | backend/app/modules/application_types/models.py | The model of the table application_type of the module application_types. |
| `ConfigRevision` | backend/app/modules/config_revision/models.py | The model of the table config_revision of the module config_revision. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
