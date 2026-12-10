---
id: "003333"
title: A render with equal content adds no version
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A render with equal content adds no version

The platform must store a hash with each generated version. The hash must cover `format`, `type`, `version`, `correspondent` and `data` of the dataset in the canonical form of RFC 8785. It must not cover `metadata` and `signature`. If a render of a document of an element has the hash of the newest generated version, the platform must add no version. It must answer the current version of the document, also when the current version is an upload (spec 003307).

Reason: A signed scan of the paper must stay the PDF of the element when its content did not change. Each use of "Als PDF öffnen" would add a version with the same content. The versions that differ would then be hard to find. `metadata` names the revision and holds no content, so it must not be a part of the comparison.

Test: An integration test renders the document of an Antrag two times and reads one version and one call of the stub. It changes an answer, renders again and reads two versions. It changes the ID of the assignment, renders again and reads three versions. It uploads a scan, renders again without a change and reads four versions with the scan as the current one.
