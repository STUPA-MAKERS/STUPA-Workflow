---
id: "000205"
title: Empty states use one component
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
implementation: null
scope:
  - src/lib
---

# Empty states use one component

An empty state must use `app-empty-state` with a message and at most one action, which creates something. (spec 001360) says where the face shows and (spec 001363) that an empty state has no reset.
