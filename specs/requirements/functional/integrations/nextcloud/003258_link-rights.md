---
id: "003258"
title: A person adds a Nextcloud link only with access to the file
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/todos/link_service.py
  - backend/app/modules/todos/links.py
scope:
  - backend/app/
  - frontend/src/app/
---

# A person adds a Nextcloud link only with access to the file

A person must be able to add a link with a Nextcloud end only with the change right of the other element (spec 001404) and a read of the file with the own token (spec 003257). Else the add must answer 403 `link_forbidden`. The remove of a link must need only the change right of the other element. The platform must not have a permission of its own for the integration: a linked account is the condition.

Reason: The rights in Nextcloud decide who knows a file. A person who lost access to a file must still be able to remove a link that is wrong.

Test: An integration test adds a link with a file that the fake Nextcloud refuses and gets 403, and removes a link as a person without a linked account.
