---
id: "000390"
title: The typst version is pinned in two places
kind: style
status: removed
owner: frederikbeimgraben
updated: 2026-12-08
scope:
  - .github/workflows
---

# The typst version is pinned in two places

The typst version is pinned and checksum-checked in the `Dockerfile` and in the CI `typst` job.
Both must name the same version.
