---
id: "003510"
title: The holders of a manual role are readable through the API and the MCP
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/modules/admin
  - mcp/
---

# The holders of a manual role are readable through the API and the MCP

The API must answer the assignments of a role with the history, and the holders on a date (spec 003507), behind `admin.roles` or `admin.offices`. The MCP must have a tool for each of the two reads. No MCP tool must add, change or remove an assignment (spec 000154).

Reason: An agent can answer who holds a role. A write stays with a person on the page of the role.

Test: The MCP tool test reads the assignments of a role and the holders on a date. The tool list of the MCP has no tool that writes an assignment.
