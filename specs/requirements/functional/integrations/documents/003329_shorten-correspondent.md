---
id: "003329"
title: The platform shortens the correspondent for the symbol
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# The platform shortens the correspondent for the symbol

Before a render, the platform must build the JSON object of the symbol with the title `…` and without the key `page` (rule 000040 of STUPA-MAKERS/templates). If this object has more than 344 bytes, the platform must shorten `correspondent` in the dataset and end it with `…`, until the object has 344 bytes or less. The stored correspondent of the document (spec 003325) must not change.

Reason: The symbol holds 355 bytes. The service keeps 11 of them for the key `page` and refuses a dataset whose object without `page` has more than 344 bytes. The name of a Gremium can have 100 characters with letters of 2 bytes. A long name must not stop the PDF of a protocol.

Test: A unit test builds a dataset with a correspondent of 100 letters `ä` and an ID of 40 characters. It reads a shorter correspondent with `…` in the dataset and counts at most 344 bytes for the object without `page`. A second test builds a dataset whose object has 344 bytes and finds that the correspondent does not change. It adds one letter and reads a correspondent with `…`.
