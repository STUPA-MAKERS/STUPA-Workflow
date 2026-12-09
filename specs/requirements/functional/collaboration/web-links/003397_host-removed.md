---
id: "003397"
title: A web link whose host is no longer allowed does not show
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/todos/links.py
  - backend/app/modules/graph/relations.py
scope:
  - backend/app/
---

# A web link whose host is no longer allowed does not show

When the list of (spec 003394) no longer allows the host of a stored address, the platform must keep its links but must not show them: not in `Verknüpft`, not in the graph and not in an answer of the API or of an MCP tool. When the list allows the host again, the links must show again. The remove of a hidden link must stay possible for a person with the change right of the other element.

Reason: An admin removes a host because its pages must no longer be opened. A host that the admin removes by mistake must not cost the links.

Test: A backend unit test links an address, removes its host from the list and reads no link, and adds the host again and reads the link.
