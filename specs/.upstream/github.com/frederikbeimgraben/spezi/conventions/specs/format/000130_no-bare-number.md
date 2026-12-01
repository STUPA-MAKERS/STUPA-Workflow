---
id: "000130"
title: A Markdown file has no rule number outside a reference
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_check.py:test_check_finds_a_bare_number_in_a_spec
  - tests/test_check.py:test_check_reads_each_markdown_file_that_git_tracks
  - tests/test_check.py:test_check_allows_a_number_that_names_no_rule
  - tests/test_spec_references.py:test_the_prose_has_no_code_and_no_front_matter
implementation:
  - src/spezi/check.py
  - spezi.toml
scope:
  - specs/
---

# A Markdown file has no rule number outside a reference

In a Markdown file, a rule number must not stand outside `(spec ...)`. These parts are the only exceptions: the front matter, the tables that `spezi` writes, and text in backticks or in a code block.

A rule number is a number of six digits or a foreign short form (spec 000047). It must name a rule of the project or of a copy (spec 000048). A different number of six digits is no rule number. An example is an order number.

Reason: Each rule number is then a reference that the check can examine (spec 000017).

Test: `spezi check` gives a warning for a rule number outside `(spec ...)`, outside the exceptions. A number of six digits that names no rule gives no warning.
