---
id: "003478"
title: The check shows the name of an unknown key as not verified
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - frontend/src/app/pages/documents
---

# The check shows the name of an unknown key as not verified

With the state `unknown_key` the check of a file (spec 003476) must show the key name of the signer with the status colour `warn` and the words of the state `unknown_key`. It must show no key characters. The upload must stay possible.

Reason: The document service does not know the key, so the name is not verified. The colour and the words tell this, and the upload stays possible as before.

Test: A frontend unit test shows a check with the state `unknown_key`. It finds the key name with the colour `warn`, no key characters and an enabled action "Hochladen".
