---
id: "000017"
title: Code refers to a rule with (spec <number>)
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/test_check.py:test_check_finds_a_bad_reference
  - tests/test_check.py:test_check_finds_an_old_reference_in_the_code
implementation:
  - src/spezi/check.py
  - spezi.toml
scope:
  - specs/
---

# Code refers to a rule with (spec <number>)

A text must refer to a rule with `(spec <ref>)`. `<ref>` is the short form of the rule (spec 000047). Examples: `(spec 000024)`, `(spec github.com/frederikbeimgraben/spezi:000012)`.

This rule applies to these texts:

1. A docstring and a code comment in the folders of `code_dirs` in `spezi.toml`.
2. A spec and each other Markdown file that git tracks.
3. A commit message and the text of a pull request.

Reason: One search for `(spec ` finds every text that refers to a rule. Code and text use one form.

Test: `spezi check`: every `(spec ...)` holds only short forms of rules that exist. No text of
1. or 2. has `§` before a rule number.
