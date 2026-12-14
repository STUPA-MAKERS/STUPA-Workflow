---
id: "003612"
title: "Urlaub and Zeitausgleich need a decision"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Urlaub and Zeitausgleich need a decision

An employee must be able to request an absence of a kind with "braucht Genehmigung". Before the send, the form must show the work days and the remaining vacation or the time credit after the request. An open request must book nothing. A holder of `staff.approve` must be able to approve or reject it. An approval must book the absence. A rejection must need a reason of 1 to 500 characters. The employee must be able to withdraw an open request.

Reason: This replaces the Word form "Urlaubsantrag / Antrag auf Zeitausgleich" and its approval by the STUPA.

Test: A backend unit test requests 2 days of Urlaub, finds the remaining vacation unchanged, approves the request and finds 2 days less. A rejection without a reason gets 422.
