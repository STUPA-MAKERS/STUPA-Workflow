---
id: "000051"
title: Commits are unsigned and have no trailers
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-06
implementation:
  - .
scope:
  - .
---

# Commits are unsigned and have no trailers

Make commits with `git -c commit.gpgsign=false commit`. A commit message must not have a `Co-Authored-By` trailer or any other attribution trailer.
