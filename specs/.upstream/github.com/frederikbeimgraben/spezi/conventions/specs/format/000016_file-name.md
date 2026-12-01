---
id: "000016"
title: The file name is number and name
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_check.py:test_check_finds_a_spec_name_without_md
  - tests/test_check.py:test_the_schema_beside_its_spec_has_a_valid_name
implementation:
  - src/spezi/check.py
  - src/spezi/project.py
scope:
  - specs/
---

# The file name is number and name

The file name must have the form `<number>_<name>.md`:

- `<number>` is the six-digit number of the rule.
- `<name>` is a short name of the rule in lower case, with `-` between the words.

Example: `000024_every-vote-is-secret.md`.

A file in a kind folder (spec 000004) whose name starts with `<number>_` must end with `.md`. The schema file of a protocol spec (spec 000028) is the only exception: `<number>_<name>.schema.json` is valid when `<number>_<name>.md` is beside it. A different file in a kind folder, for example a picture, can have a different name.

Reason: The files of a topic sort by number, and the name tells the content without a tool.

Test: `spezi check`: the file name matches `^[0-9]{6}_[a-z0-9]+(-[a-z0-9]+)*\.md$`. A file `000101_ask.MD` in a kind folder gives an error.
