---
id: "000684"
title: A state spec is written by hand and has the states of its check constraint
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_state_spec_must_have_the_values_of_its_check_constraint"
implementation:
  - scripts/build_uml.py
  - specs/structures/backend/lifecycles
scope:
  - specs/
  - scripts/
  - backend/app/modules
---

# A state spec is written by hand and has the states of its check constraint

The code changes a status in many functions, so a script cannot find the transitions. A state spec is therefore written by hand, one spec `specs/structures/backend/lifecycles/<number>_<table>-<column>.md` for each status column with a life cycle, with `-` in place of each `_`. The life cycles are at least: `meeting-status`, `meeting-guest-status`, `vote-status`, `protocol-status` and `backup-status`.

A state spec must show one state for each value of the column, exactly one arrow from `[*]` to the first state, and one arrow for each transition with the action that causes it in a few words. The row of a state must name the file that sets it.

When the column has a check constraint that lists its values, `scripts/build_uml.py --check` must fail if the states of the spec are not exactly these values. A change that adds or removes a value must change the spec in the same commit.

Reason: The life cycles are the part of the model that a reader needs most and that the tables show least. The check keeps the hand-written states equal to the database.

Test: `scripts/build_uml.py --check` in the CI job `specs`, and a unit test with a wrong state.
