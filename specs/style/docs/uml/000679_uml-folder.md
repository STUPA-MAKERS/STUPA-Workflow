---
id: "000679"
title: The UML data of the app is in docs/uml
kind: style
status: draft
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_format_finds_unknown_edge_ends_and_double_ids"
implementation:
  - scripts/build_uml.py
  - docs/uml
scope:
  - docs/
  - scripts/
---

# The UML data of the app is in docs/uml

The UML data of the whole app must be in the folder `docs/uml/`, one JSON file for each view:

| File | View | Source |
| --- | --- | --- |
| `components.json` | Component diagram of the backend modules (spec 000681) | generated |
| `classes.json` | Class diagram of the database models (spec 000682) | generated |
| `deployment.json` | Deployment diagram of the compose stack (spec 000683) | generated |
| `states/<name>.json` | State diagram of one life cycle (spec 000684) | written by hand |

Each file must have the keys `view`, `title` and `elements`, and a file with lines between the elements must also have `edges`. Each element must have an `id` that is unique in its file, a `name`, and a `path`: the file or folder in the repository that holds the element. An edge must have `from` and `to`, which are element IDs of the same file. Names and IDs are the names in the code, in English.

Reason: The model of the app then has one place and one version beside the code. `specs/` holds only rules (spec github.com/frederikbeimgraben/spezi:000051). A reader of a ref sees the structure of the code at this ref, and a tool can link an element to the specs whose scope holds its path.

Test: `scripts/build_uml.py --check` reads every file of the folder against these keys.
