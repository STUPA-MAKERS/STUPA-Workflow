---
id: "003171"
title: The form editor shows its parts as tabs
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "frontend/src/app/pages/admin/forms/form-editor.component.spec.ts:adminFormTabs"
implementation:
  - frontend/vendor/ui-kit/views/form-editor
scope:
  - frontend/src/app/pages/admin/forms
  - frontend/vendor/ui-kit/views/form-editor
---

# The form editor shows its parts as tabs

In the detail pane, the form editor must show one column with the tabs "Fragen", "Formular", "Regeln" and "Versionen" under the title. "Fragen" must show every group one below the other.
The head of a group must show its heading ("Abschnitt 2 · Kosten") and one button group with + (add a question) and ⋮ (the menu of the group). The group title and the cards of its questions follow, and "+ Gruppe" ends the tab. "Formular" must show the title, the description and the switches of the form, "Regeln" the rules, "Versionen" the version history. The editor must have no outline column.

Reason: The outline only repeated the cards, and the pane is too narrow for a second column.

Test: A unit test opens the tab "Regeln", expects the rules card, and returns to "Fragen".
