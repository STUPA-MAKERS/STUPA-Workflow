---
id: "003584"
title: privacy.erase, privacy.export and admin.privacy split the privacy rights
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/privacy
  - frontend/src/app/pages/admin/privacy
---

# privacy.erase, privacy.export and admin.privacy split the privacy rights

The permission `privacy.manage` must not exist. Three permissions of the scope `organisation` must take its place:

| Permission | The holder can |
| --- | --- |
| `privacy.erase` | Run or reject an erasure request (spec 000457), erase an e-mail address or an account, anonymize an Antrag and delete a document that an erasure names (spec 003367). |
| `privacy.export` | Read the data export of one e-mail address (spec 000458). |
| `admin.privacy` | Change the retention time and the other settings of the page "Datenschutz". |

The page "Datenschutz" (`/admin/privacy`) must open for a person with at least one of the three and must show only the parts that the person can use. No OAuth scope must carry one of the three. The migration must give all three to each role that holds `privacy.manage` (spec 003562).

Reason: An erasure cannot be undone, an export shows all data of a person, and the retention time is a setting. One key gave all three to the same role. With three keys, a role answers a request for information without the right to erase.

Test: A backend test runs an erasure request with only `privacy.erase` and gets 403 for the export and for the retention time. A person with only `privacy.export` reads the export and gets 403 for the run of an erasure request. A person with only `admin.privacy` changes the retention time. A migration test gives a role `privacy.manage` and finds the three keys after the migration.
