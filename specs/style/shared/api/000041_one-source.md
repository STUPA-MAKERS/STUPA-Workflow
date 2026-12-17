---
id: "000041"
title: Shared data has one source
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-11-06
implementation:
  - backend/
  - frontend/
  - mcp/
  - deploy/
scope:
  - backend/
  - frontend/
  - mcp/
  - deploy/
---

# Shared data has one source

Data that two parts of the system read must exist in one file only. Both parts read that file. Do not commit a generated copy. Example: the UI texts live only in `backend/app/modules/translations/catalog/{de,en}.json`. The backend reads them as package data, and the frontend takes the type of the keys from the same file and the texts from the backend.

Reason: A copy drifts from its source.
