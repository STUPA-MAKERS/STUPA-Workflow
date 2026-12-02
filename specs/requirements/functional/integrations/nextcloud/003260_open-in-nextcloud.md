---
id: "003260"
title: A Nextcloud file opens in Nextcloud
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/clouds.py
  - backend/app/modules/nextcloud/files.py
scope:
  - backend/app/
  - frontend/src/app/
---

# A Nextcloud file opens in Nextcloud

A press on a Nextcloud end with access must open `<url>/f/<fileId>` of its cloud in a new tab. The platform must not download, proxy or copy the content of a Nextcloud file, and must not make a share link in Nextcloud.

Reason: Nextcloud shows each file with its own viewer and checks the rights there again. A copy in the platform would escape these rights.

Test: A frontend unit test finds the address of the row. A backend unit test runs a link read against the fake Nextcloud and finds no request for content.
