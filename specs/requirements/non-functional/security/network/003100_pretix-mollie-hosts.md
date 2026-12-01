---
id: "003100"
title: The pretix and Mollie clients call only allowed hosts
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/modules/pretix/client.py
  - backend/app/modules/mollie/client.py
  - backend/app/settings.py
scope:
  - backend/app/
  - frontend/src/app/
---
# The pretix and Mollie clients call only allowed hosts

The deploy setting `PRETIX_HOST_ALLOWLIST` must name the hosts that the pretix address can have.
The save of an address with a different host must answer 422 `pretix_host_not_allowed`, and with an empty list the save must refuse each address. The Mollie client must call only `api.mollie.com`. Both clients must not follow a redirect. The pretix client must take only the path and the query of the next address of a list, and must call them at the stored address.

Reason: pretix can run in the internal network, and an address that an admin sets freely lets the server call each internal host (spec 002514).

Test: A backend unit test saves a pretix address whose host is not in the list and expects 422, and reads a list of two pages whose next address names a different host.
