---
id: "000680"
title: A script writes the generated parts of the UML structure specs, and CI checks that they are current
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_structures_are_written_with_the_same_bytes"
  - "backend/tests/unit/scripts/test_build_uml.py:test_committed_structures_are_current"
  - "backend/tests/unit/scripts/test_build_uml.py:test_render_keeps_the_hand_written_text"
implementation:
  - scripts/build_uml.py
  - .github/workflows/ci.yml
scope:
  - specs/
  - scripts/
  - .github/workflows
---

# A script writes the generated parts of the UML structure specs, and CI checks that they are current

The script `scripts/build_uml.py` must write `## Diagram`, `## Elements` and `implementation` of each generated structure spec (spec 000679) from the code. Nobody must edit these three parts by hand. A person writes the title and the rest of the text, and the script must keep it. The script must write the same text for the same code.

`scripts/build_uml.py --write` must write the parts, and must make a new spec with the next free number and the status `draft` for a new module or layer. `scripts/build_uml.py --check` must fail when a part differs from the part that the script would write now, when a spec is missing, or when a spec shows a module that the code does not have any more and does not have the status `removed`. The CI job `specs` must run `--check`. A change of a model, a module import or a compose service must also commit the changed specs.

Reason: A diagram that a person draws is wrong after the next change. A diagram that CI compares with the code is always true.

Test: The CI job `specs`, and unit tests that compare two runs and keep a changed rule text.
