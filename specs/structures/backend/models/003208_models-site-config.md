---
id: "003208"
title: The database models of the module site_config
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/site_config/models.py
scope:
  - backend/app/modules/site_config
---

# The database models of the module site_config

The SQLAlchemy models of the module `site_config` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class CdVariant {
    +key: TEXT
    +name: TEXT
    +id: CHAR PK
    +created_at: DATETIME
  }
  class CdVariantLogo {
    +variant_id: CHAR
    +slot: TEXT in title, footer, square
    +position: INTEGER
    +vendored_name: TEXT NULL
    +object_key: TEXT NULL
    +file_name: TEXT NULL
    +mime: TEXT NULL
    +size: INTEGER NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class PdfAsset {
    +slot: TEXT in logo, footer
    +builtin: TEXT NULL
    +object_key: TEXT NULL
    +file_name: TEXT NULL
    +mime: TEXT NULL
    +size: INTEGER NULL
    +created_by: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class SiteConfigVersion {
    +version: INTEGER
    +active: BOOLEAN
    +created_by: TEXT NULL
    +branding: JSONB
    +id: CHAR PK
    +created_at: DATETIME
  }
  CdVariantLogo "*" --> "1" CdVariant : variant_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `CdVariant` | backend/app/modules/site_config/models.py | Corporate-design variant — an admin-managed set of document logos. |
| `CdVariantLogo` | backend/app/modules/site_config/models.py | One logo of a corporate-design variant, in one slot at one position. |
| `PdfAsset` | backend/app/modules/site_config/models.py | A graphic of the PDF branding (spec 000891, 000892), one row per slot. |
| `SiteConfigVersion` | backend/app/modules/site_config/models.py | Versioned branding and site config. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
