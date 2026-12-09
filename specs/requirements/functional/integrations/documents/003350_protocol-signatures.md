---
id: "003350"
title: The signature fields of a protocol are configured
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
  - frontend/src/app/pages/admin/documents
---

# The signature fields of a protocol are configured

The assignment of the protocol (spec 003348) must hold a list of at most 6 signature fields. Each field has a role text, an optional statement and a signer. The signer is `keepers` or `none`. For `keepers`, `name` in the dataset must be the names of the minute takers of the Sitzung, with a comma between them. For `none`, `name` must be `null`. The platform must write the list into `data.signatures` (spec 003351). Without a configured list, `data` must have no key `signatures`. The code must hold no role text.

Reason: Who signs the minutes depends on the rules of one student government. The platform knows only the minute takers of a Sitzung, so each other signer is a role text and a line.

Test: A backend unit test builds the signature fields from a configuration with one row `keepers` and one row `none`. It reads the names of two minute takers in the first field and `null` in the second. A list of 7 rows gets 422.
