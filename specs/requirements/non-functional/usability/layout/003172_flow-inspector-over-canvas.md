---
id: "003172"
title: The flow inspector opens in the side sheet of the app
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "frontend/src/app/pages/admin/flow/flow-editor.component.spec.ts:FlowEditorComponent.sheetOpen"
  - "frontend/src/app/pages/admin/flow/flow-editor.component.spec.ts:FlowEditorComponent.sheetActions"
implementation:
  - frontend/src/app/pages/admin/flow/flow-editor.component.html
scope:
  - frontend/src/app/pages/admin/flow
---

# The flow inspector opens in the side sheet of the app

In the detail pane, the canvas of the flow editor must use the full width of the pane. The inspector must open in the side sheet of the app (`app-side-sheet`, over everything, from the end of the window) only when a state, a transition or a group is selected, or when "Versionen" is on. The title of the sheet is on the left of its head. The action of the selection ("Status löschen", "Übergang löschen", "Gruppe auflösen") and the close button are one button group on the right of the same row. The close button, Escape and a click on the scrim must close the sheet. The canvas must keep the selected item visible beside the sheet. On the phone, the sheet opens from the bottom.

Reason: The pane is too narrow for the canvas and a fixed inspector side by side, and the inspector then looks and works like every other sheet of the app.

Test: A unit test selects a state and expects the sheet with its title and its delete action, then presses Escape and expects no sheet; a second test runs the actions of the head.
