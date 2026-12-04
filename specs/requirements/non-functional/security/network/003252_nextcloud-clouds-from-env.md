---
id: "003252"
title: The allowed Nextcloud instances come from the deploy settings
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/clouds.py
  - backend/app/settings.py
  - backend/app/main.py
scope:
  - backend/app/
---

# The allowed Nextcloud instances come from the deploy settings

The deploy setting `NEXTCLOUD_CLOUDS` must name each Nextcloud instance that the platform can use. It must be a JSON list. Each entry must have `key` (lower case letters, digits and `-`), `name`, `url` (an `https` address without a path after the base), `clientId` and `clientSecret` of the OAuth2 client that an admin of that Nextcloud made. With an empty or a missing list, the integration must have no cloud and must show no element. The platform must call only the addresses of the list and must not follow a redirect. A wrong entry must stop the start of the API with a message that names the entry, without its secret.

Reason: A person can link only a cloud that the operator allows. An address that comes from a person lets the server call each internal host (spec 002514).

Test: A backend unit test reads a list with two clouds, refuses an entry with `http`, and calls a cloud whose answer is a redirect and gets no second request.
