---
id: "000128"
title: One reference can hold a list of rules
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_check.py:test_check_reads_each_item_of_a_list
  - tests/test_spec_references.py:test_a_list_gives_each_item
implementation:
  - src/spezi/check.py
  - spezi.toml
scope:
  - specs/
---

# One reference can hold a list of rules

One pair of parentheses `(spec ...)` (spec 000017) can hold a list of rules. A `, ` must separate two items. An item is a local or a foreign short form, for example `(spec 000047, 000048)`.

Reason: A text that names several rules stays short.

Test: `spezi check` reads each item of the list.
