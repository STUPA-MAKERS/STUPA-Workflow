---
id: "003401"
title: The database models of the module web_links
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
diagram: class
implementation:
  - backend/app/modules/web_links/models.py
scope:
  - backend/app/modules/web_links
---

# The database models of the module web_links

The SQLAlchemy models of the module `web_links` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class LinkedUrl {
    +id: CHAR PK
    +url: TEXT
    +host: TEXT
    +title: TEXT NULL
    +stored_at: DATETIME
  }
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `LinkedUrl` | backend/app/modules/web_links/models.py | A web address that a link names, stored once (spec 003390). |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
