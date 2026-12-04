---
id: "003262"
title: Linked Nextcloud accounts follow the privacy rules
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/privacy/nextcloud.py
  - backend/app/modules/privacy/service.py
  - backend/app/modules/admin/principal_merge.py
scope:
  - backend/app/
---

# Linked Nextcloud accounts follow the privacy rules

The Auskunft export (Art. 15) must list each linked Nextcloud account of the person with the cloud name, the Nextcloud user id and the date of the link, and without a token. The erasure of a person must delete the linked accounts and their tokens. An account merge must keep the account of the target for a cloud and must delete the account of the source for the same cloud.

Reason: The link names an account of the person in a different system, and its tokens give access to the files of the person.

Test: A backend unit test exports a person with a linked account, erases the person, and merges two persons with an account for the same cloud.
