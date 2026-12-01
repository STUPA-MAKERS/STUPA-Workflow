---
id: "003200"
title: The database models of the module media
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/media/models.py
  - backend/app/modules/meetings/models.py
scope:
  - backend/app/modules/media
---

# The database models of the module media

The SQLAlchemy models of the module `media` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class MarkdownDocument {
    +id: CHAR PK
    +storage_key: TEXT
    +name: TEXT
    +size: BIGINT
    +pages: INTEGER
    +meeting_id: CHAR NULL
    +paperless_document_id: BIGINT NULL
    +created_at: DATETIME
  }
  class MarkdownImage {
    +id: CHAR PK
    +storage_key: TEXT
    +mime: TEXT in image/png, image/jpeg, image/gif, image/webp
    +size: BIGINT
    +width: INTEGER
    +height: INTEGER
    +created_at: DATETIME
  }
  class Meeting
  MarkdownDocument "*" --> "1" Meeting : meeting_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `MarkdownDocument` | backend/app/modules/media/models.py | An uploaded, checked PDF that a protocol text embeds (spec 000862). |
| `MarkdownImage` | backend/app/modules/media/models.py | An uploaded, re-encoded image that a Markdown text refers to. |
| `Meeting` | backend/app/modules/meetings/models.py | The model of the table meeting of the module meetings. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
