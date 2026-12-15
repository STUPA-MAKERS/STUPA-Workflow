---
id: "002003"
title: The Markdown editor loads in a chunk of its own
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "frontend/src/app/bundle.contract.spec.ts:bundleContract"
implementation:
  - frontend/vendor/ui-kit/views/protocol/src/raw-format.ts
  - frontend/angular.json
scope:
  - frontend/src/app
  - frontend/angular.json
---

# The Markdown editor loads in a chunk of its own

The meeting page must load the Markdown editor (tiptap, KaTeX) only when the TOP sheet shows it. Only a component that defers the editor may import a value of the editor entry. The production build must fail when the meeting chunk is larger than 700 kB or the start bundle is larger than 1 MB.

Reason: A value import of a helper from the editor entry pulled the whole editor into the meeting chunk (1.39 MB), which every member loaded to follow a meeting.

Test: A contract test reads the sources. It fails for a value import of the editor entry outside the TOP sheet, and for missing budgets in `angular.json`.
