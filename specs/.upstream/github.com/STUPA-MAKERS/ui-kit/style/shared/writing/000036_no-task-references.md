---
id: "000036"
title: Texts do not refer to old tasks
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - .claude/
  - specs/
scope:
  - .
  - .claude/
  - specs/
---

# Texts do not refer to old tasks

Code, comments, docstrings, skills, docs, CI files and deploy files must not refer to old tasks, issues or pull requests. They must not refer to spec sections or decision codes. They must state the rule itself. References to RFCs, OpenID, DSGVO, a product ticket number such as `T-0042` and a spec rule in the form `(spec N)` are allowed. The sign `§` names only a paragraph of a law or of a statute.

Reason: An old reference means nothing to the next reader and goes stale.
