---
id: "000679"
title: The UML views of the app are structure specs in specs/structures
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_committed_structures_are_current"
implementation:
  - scripts/build_uml.py
  - specs/structures
scope:
  - specs/
  - scripts/
---

# The UML views of the app are structure specs in specs/structures

The UML views of the app must be structure specs (spec github.com/frederikbeimgraben/spezi:000184) in these folders of `specs/structures/`:

| Folder | View | Source |
| --- | --- | --- |
| `backend/layers/` | The layers of the backend modules and one spec for each layer (spec 000681) | generated |
| `backend/models/` | The database models of one module per spec (spec 000682) | generated |
| `deploy/stack/` | The services of the compose stack (spec 000683) | generated |
| `backend/lifecycles/` | The states of one status column per spec (spec 000684) | written by hand |

The app must not keep a second copy of these views in a different format.

Reason: The model of the app then has one place beside the code, in the format of all rules. `spezi check` checks the paths of each element, and a reader of a ref sees the structure of the code at this ref.

Test: `scripts/build_uml.py --check` in the CI job `specs`, and `spezi check`.
