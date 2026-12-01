---
id: "000681"
title: The layer specs show the backend modules, their layers and their imports
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_layer_specs_have_each_module_and_at_most_25_elements"
implementation:
  - scripts/build_uml.py
  - specs/structures/backend/layers
scope:
  - specs/
  - scripts/
  - backend/pyproject.toml
---

# The layer specs show the backend modules, their layers and their imports

The folder `specs/structures/backend/layers/` must hold one overview spec and one spec for each layer of the import contract in `backend/pyproject.toml` (spec 000643). The overview must show each layer as one node, from 1 (top) to 7, and one edge for each pair of layers where a module of the first layer imports a module of the second one. Layer 7 is the shared code (spec 000644).

The spec of a layer must show each module of the layer as one node and each lower layer that it imports as one node. It must hold one edge for each import from a module of the layer to a module of the layer or to a lower layer, also through an import inside a function. Each edge must have the number of import lines. The script must read the imports with the same import graph that `lint-imports` uses.

Reason: The layers of (spec 000643) are a list of names. The specs show which modules use which other modules, and how strongly, in diagrams of at most 25 elements (spec github.com/frederikbeimgraben/spezi:000037).

Test: A unit test finds each module of the import contract in the spec of its layer.
