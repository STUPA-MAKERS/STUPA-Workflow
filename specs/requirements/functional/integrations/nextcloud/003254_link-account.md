---
id: "003254"
title: A person links a Nextcloud account with OAuth2
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/accounts.py
  - backend/app/modules/nextcloud/router.py
  - backend/app/modules/nextcloud/client.py
  - frontend/src/app/core/api/nextcloud.service.ts
  - frontend/src/app/pages/account/nextcloud.component.ts
  - frontend/src/app/pages/account/account-pages.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# A person links a Nextcloud account with OAuth2

The account page `/account/nextcloud` must list each cloud of (spec 003252) with the button `Verbinden` or, for a linked cloud, the Nextcloud user name and the button `Trennen`. `Verbinden` must start the OAuth2 authorization code grant of that cloud, with a `state` that is bound to the session and valid for 10 minutes. The callback `GET /api/nextcloud/callback` must take the code only with a valid `state`, must get the tokens, and must read the user id with `GET /ocs/v2.php/cloud/user`. A person must have at most one account for each cloud. `Trennen` must delete the tokens and the account row.

Reason: The platform reads a file only with the rights of the person in Nextcloud. The person gives these rights on the consent page of Nextcloud.

Test: An integration test runs the grant against a fake Nextcloud, refuses a callback with a wrong `state`, links a second time and keeps one row, and deletes the row with `Trennen`.
