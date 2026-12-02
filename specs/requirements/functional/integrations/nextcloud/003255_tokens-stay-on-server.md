---
id: "003255"
title: The Nextcloud tokens of a person stay on the server
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/models.py
  - backend/app/modules/nextcloud/accounts.py
  - backend/app/modules/nextcloud/schemas.py
scope:
  - backend/app/
---

# The Nextcloud tokens of a person stay on the server

The platform must store the access token and the refresh token of a person in sealed columns (`Sealed`). No route and no log must return or write a token. Before the access token runs out, or after an answer 401, the platform must get a new pair with the refresh token, once. If Nextcloud refuses the refresh token, the platform must delete both tokens, and the account page must show the cloud with the button `Neu verbinden`.

Reason: A token of a person opens all files of that person. The browser must never hold it.

Test: A backend unit test reads the account page and finds no token, refreshes an expired token, and marks the account after a refused refresh.
