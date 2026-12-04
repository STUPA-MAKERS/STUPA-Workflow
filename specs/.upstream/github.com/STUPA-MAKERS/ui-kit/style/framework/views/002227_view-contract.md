---
id: "002227"
title: Each domain view has a contract spec before it is built
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
implementation: null
scope:
  - specs
---

# Each domain view has a contract spec before it is built

Before a domain view of (spec 002203) is built, its contract must be a spec in the kit: the view model of its inputs, its outputs, the texts it needs and the states it shows. The contracts are (spec 002270) (graph), (spec 002271) (board), (spec 002272) (calendar), (spec 002273) (protocol), (spec 002274) (voting), (spec 002275) (meeting), (spec 002276) (chat), (spec 002277) (flow editor), (spec 002278) (form editor), (spec 002279) (plan table) and (spec 002280) (activity).

Reason: A contract first keeps the view free of the app API and lets the app write its adapter at the same time.

Test: Review of the contract spec in the pull request of the view.
