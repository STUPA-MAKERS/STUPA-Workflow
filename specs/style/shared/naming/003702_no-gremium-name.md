---
id: "003702"
title: No name in the code, the API, the database or the UI says Gremium or committee
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/
  - frontend/
  - mcp/
---

# No name in the code, the API, the database or the UI says Gremium or committee

A name in the backend, the frontend and the MCP server must not hold `gremium`, `gremien` or `committee`, in upper or lower case. This applies to a module, a file, a class, a function, a variable, a route, a field, a query key, a table, a column, a problem code, an audit action, a mail template, a placeholder, a kind of a link, of a search hit or of a graph node, an MCP tool and the key of a UI text. A UI text in German or in English must not hold "Gremium", "Gremien" or "committee". The word for a group of persons is `team`, in the UI "Team" and "Teams" (spec 003514). A field, a query key and a column that names a team must be `teamId` and `team_id`, with a prefix where one is necessary (`viewTeamId`, `view_team_id`).

These places are the only exceptions:

- the migrations in `backend/migrations/` and their tests, which read and delete the old tables, columns and stored names (spec 003564, 003703);
- the table of the old page addresses in `frontend/src/app/core/routing` and its test (spec 000592);
- an entry of the audit log from the time before the migration, which keeps its action and its target type (spec 000183);
- the code in `backend/app/modules/audit_log` that reads such an entry, which may know the stored old name of a target type and of an action.

Reason: Two words for one thing make each reader ask for the difference, and a Gremium is a team (spec 003514). The audit log does not change an old entry, so the code that shows it must know its old names.

Test: A unit test searches `backend/app`, `backend/worker`, `frontend/src`, `mcp/` and the two catalogue files of the UI texts for the three words and finds them only in the places of the exceptions. A backend unit test reads the columns of the metadata and the fields of the OpenAPI document and finds none of the words.
