---
id: "000047"
title: A reference to a rule of a different repository names the repository
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_spec_references.py:test_a_text_of_the_kit_gets_the_foreign_form
  - tests/test_kit.py:test_init_gives_the_skills_the_foreign_short_form
  - tests/test_spec_references.py:test_a_reference_at_a_ref_is_a_short_form
implementation:
  - src/spezi/refs.py
  - src/spezi/project.py
  - src/spezi/check.py
scope:
  - specs/
---

# A reference to a rule of a different repository names the repository

A reference to a rule of a different repository must put the repository before the rule, in the form `<host>/<group>/.../<repo>:<number>`. The path between the host and the colon must be the full path of the repository, with each group and subgroup.

A reference can also name the rule at a ref of the repository. Then `@<ref>` stands directly before the colon. `<ref>` is a tag, a branch or a commit. For the same repository, the reference starts with `@`.

| Rule | Short form |
| --- | --- |
| Same repository | `000012` |
| Same repository at a ref | `@v0.1.0:000012` |
| Different repository | `github.com/frederikbeimgraben/spezi:000012` |
| Different repository at a ref | `github.com/frederikbeimgraben/spezi@v0.1.0:000012` |

The short form is the only form of a rule ID. No text and no output of spezi uses a form with the kind letter and the folders of the rule, for example `C/specs/format/000012`.

Reason: Two repositories can use the same number. The host and the full path make the reference unique. A GitLab project can be in subgroups, so the path can have more than two parts. A ref names the text of a rule at one point in its history.

Test: `spezi check` finds each reference to a different repository. It checks that the rule exists in the copy (spec 000048).
