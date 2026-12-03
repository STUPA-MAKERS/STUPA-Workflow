---
id: "003286"
title: The database models of the module nextcloud
kind: structure
status: draft
owner: frederikbeimgraben
updated: 2026-12-03
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/nextcloud/models.py
scope:
  - backend/app/modules/nextcloud
---

# The database models of the module nextcloud

The SQLAlchemy models of the module `nextcloud` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class NextcloudAccount {
    +principal_id: CHAR
    +cloud_key: TEXT
    +user_id: TEXT
    +display_name: TEXT
    +access_token: TEXT NULL
    +refresh_token: TEXT NULL
    +expires_at: DATETIME NULL
    +linked_at: DATETIME
    +id: CHAR PK
  }
  class NextcloudFile {
    +id: CHAR PK
    +cloud_key: TEXT
    +file_id: BIGINT
    +stored_at: DATETIME
  }
  class Principal
  NextcloudAccount "*" --> "1" Principal : principal_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `NextcloudAccount` | backend/app/modules/nextcloud/models.py | The Nextcloud account of a person in one cloud (spec 003254, 003255). |
| `NextcloudFile` | backend/app/modules/nextcloud/models.py | A linked Nextcloud file: the key of its cloud and its `fileId` (spec 003256). |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
