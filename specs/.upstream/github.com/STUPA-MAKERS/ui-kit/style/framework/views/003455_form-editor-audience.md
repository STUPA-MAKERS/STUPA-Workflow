---
id: "003455"
title: The tab Formular of the form editor sets the audience
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
implementation:
  - views/form-editor/src/form-editor-view.component.html
  - views/form-editor/src/form-editor-view.component.ts
scope:
  - views/form-editor
---

# The tab Formular of the form editor sets the audience

The tab "Formular" of the form editor view (spec 002278, 003323) must show the section "Zugang" between the section "Formular" and the section "Unterschriftenzeilen". The section must hold one settings row group (spec 000631) with the switch "Öffentlich". While the switch is off, a row group follows with one row (`app-list-item`) per team of the audience, in the order of the names. The title of a row is the name of the team. The ⋮ menu of the row (`app-row-menu`) holds "Team entfernen", which asks first, like "Zeile entfernen", and then removes the team from the draft. Under the group follows the add row (`app-add-row`) "Team hinzufügen". The view emits the add row as an output; the app opens its own team picker and puts the chosen team into the list. A team that is already in the list is not offered again. While the switch is on, the view shows no team list and keeps the list of the draft.

A change of the switch or of the list is a change of the page draft, so "Speichern" of the page stores it.

Reason: The audience of an Antragsart (app spec STUPA-Workflow 003450) is a setting of the type, like "Anhang Pflicht", so it belongs in the same tab and has the same look as the other settings and lists there.

Test: The unit tests of the Formular-Editor of the app find the switch "Öffentlich" in a settings row group of the section "Zugang", the team rows only while the switch is off, the output of the add row and the removal through the ⋮ menu. A screenshot shows the section with the switch on and off in the light and the dark look, in "Hoher Kontrast" and in "Sehr hoher Kontrast", on a desktop and on a phone.
