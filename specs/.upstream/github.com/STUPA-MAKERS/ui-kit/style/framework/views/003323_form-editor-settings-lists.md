---
id: "003323"
title: The settings and lists of the form editor are row groups
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation:
  - views/form-editor/src/form-editor-view.component.html
scope:
  - views/form-editor
---

# The settings and lists of the form editor are row groups

The tab "Formular" of the form editor view (spec 002278) must show, in this order:

1. The section "Formular" (`app-section`): the title, the description, then one settings row group (spec 000631) with the switches "Mit Budget" (only while the app has its budget on), "Anhang Pflicht" and "Vergleichsangebote erforderlich". While "Vergleichsangebote erforderlich" is on, the number field "Mindestanzahl" follows directly under the group.
2. The section "Unterschriftenzeilen": one row group with a row (`app-list-item`) per signature row, in the order of the PDF. The title of a row is the label, its sub line the signer. The move buttons (`app-move-buttons`) at the end of the row move it up and down, and the ⋮ menu of the row (`app-row-menu`) holds "Zeile entfernen". Under the group follows the add row (`app-add-row`) "Zeile hinzufügen".

The tab "Regeln" must show the section "Regeln": one row group with a row per rule, in its order. The title of a row is the message of the rule in the content language, its sub line the effect ("Blockiert das Einreichen" or "Nur Hinweis"). A rule with a problem shows the status "Fehler" beside its title. The move buttons at the end of the row move it, and its ⋮ menu holds "Regel entfernen". Under the group follows the add row "Regel hinzufügen".

A press on a row opens a dialog with the fields of the row: for a signature row the label and the signer, for a rule the condition, the message and the effect. The add row opens the same dialog empty. The dialog has the actions "Abbrechen" and "Übernehmen"; "Übernehmen" puts the draft into the list and is locked while the label of a signature row is empty or the rule has a problem. "Zeile entfernen" and "Regel entfernen" in the ⋮ menu ask first. A change in a dialog is a change of the page draft, so "Speichern" of the page stores it, as before.

The two tabs add no inset of their own around their sections: the fields and the rows are as wide as the frame of the page, so the content cuts at the rounded frame of the administration sheet (spec 000193).

In the tab "Fragen" each question keeps its card. The card shows the type and the key side by side, then the texts and the fields of its type. One settings row group closes the card, with the switch "Pflichtfeld", then the switch of its type ("Verzicht auf Vergleichsangebote erlauben" for a cost list, "Höchstens die Gesamtkosten" for a funding field, "Teilnehmerzahl" for a number field), then the row "Erweiterte Optionen". While it is open, the switches "Personenbezogen (PII)", "In Kennzahl übernehmen" (a numeric field) and "Ist der Antragsbetrag" (a computed field) follow as rows of the same group, and then a row with the other advanced fields. No check box remains among the settings of the editor; only the preview shows the check box of a question of that type.

Reason: A bare check box and fields that stand loose with their buttons below them looked different from every other page of Verwaltung, where one value is a settings row and a list is a row group with an add row. An inset that no surface draws let the content cut in the empty space before the edge of the sheet.

Test: The unit tests of the Formular-Editor of the app, which run against the view (spec 002278), find the switches of the tab Formular in one `rowgroup rowgroup--settings`, one row per signature row and per rule, the add rows, and the dialog that a row and an add row open; "Übernehmen" changes the model, "Abbrechen" does not. A screenshot shows the three tabs and both dialogs in the light and the dark look, in "Hoher Kontrast" and in "Sehr hoher Kontrast", on a desktop and on a phone.
