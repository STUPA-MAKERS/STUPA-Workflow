---
id: "002211"
title: The kit and its apps share one number space
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation: null
scope:
  - specs
---

# The kit and its apps share one number space

The number of a spec must be unique over the specs of the kit and of STUPA-Workflow. A new spec must get the highest number of both repositories and their open pull requests, plus one. A spec that moves between the two repositories must keep its number.

Reason: A moved rule keeps its identity, and a number never names two rules. `spezi new` counts only the numbers of one repository.

Test: Review of each spec pull request with `spezi list` of both repositories.
