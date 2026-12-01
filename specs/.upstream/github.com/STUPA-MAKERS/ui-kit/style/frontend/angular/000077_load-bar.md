---
id: "000077"
title: Only foreground reads show the load bar
kind: style
status: replaced
owner: frederikbeimgraben
updated: 2026-11-20
replaced_by:
  - "000189"
scope:
  - src/lib
---

# Only foreground reads show the load bar

The load bar counts only GET requests in the foreground. A mutation never counts. A poll, a refresh after a mutation, a typeahead and a load with its own spinner use `skipLoading()` or `quietly()`.
