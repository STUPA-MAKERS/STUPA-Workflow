---
id: "003328"
title: Each PDF of the platform names its type, its revision and its document as metadata
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# Each PDF of the platform names its type, its revision and its document as metadata

The dataset of each PDF that the platform makes (spec 003306, 003337, 003365) must hold `metadata` with these keys, in this sequence:

| Key | Value | Present |
| --- | --- | --- |
| `t` | The Type UUID of the document type (spec 003368). | In each PDF. |
| `r` | The Revision UUID of the revision that the PDF shows (spec 003369, 003373). | In each PDF. |
| `d` | The UUID of the document. | Only in a version of a document. |
| `v` | The number of the version (spec 003309), as a JSON number. | Only in a version of a document. |

The values of `t`, `r` and `d` must be the 16 bytes of the UUID in base64url without padding (RFC 4648), a text of 22 characters. The platform must write no other key into `metadata`. `metadata` must not hold the ID or the edition of the type.

Reason: The symbol of each page holds `metadata` (rule 000009 of STUPA-MAKERS/templates), so a scan gives the values back (spec 003307, 003366). The ID and the edition are texts that an admin can change, and the fixed part of the symbol already holds them. The two UUIDs name the configuration of the printed copy also after such a change. `v` names the version whose dataset the examination of a scan needs (spec 003384). The object must have at most 128 bytes (rule 000029 of STUPA-MAKERS/templates). In this form it has 94 bytes for the version 1, and with three UUIDs of 36 characters it would have 136. A short object also leaves more bytes of the symbol for the correspondent (spec 003329).

Test: A unit test builds the dataset of version 1 of a document. The type has the UUID `2b9d6c1e-8f40-4a37-b5c2-91e0d3a47f68`, the revision `c4a1e7d2-3b56-4f89-a0cd-5e6f7a8b9c0d` and the document `7f3c2a10-5b1e-4c7a-9d2f-0a1b2c3d4e5f`. The test reads `{"t":"K51sHo9ASje1wpHg06R_aA","r":"xKHn0jtWT4mgzV5veoucDQ","d":"fzwqEFseTHqdLwobLD1OXw","v":1}` and counts 94 bytes. The dataset of an empty form has `t` and `r` and no `d` and no `v`.
