---
id: "003479"
title: An upload opens the check of its file in a dialog first
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - frontend/src/app/pages/documents
---

# An upload opens the check of its file in a dialog first

On the page "Dokumente" (spec 003313) the head action "PDF oder Bilder hochladen" (person with `document.manage`) or "Datei prüfen" (each other signed-in person) must open the file pick of an upload. The chosen files must go to the check (spec 003476). The answer must open the dialog "Datei prüfen" of the ui-kit (`app-dialog`; a sheet on a phone) over the list. The dialog must show one outer section with two sections, in the layout of the facts of a document (spec 003345):

- "Signatur": "Zustand" (the words of the state), "Signiert von" ("Diese Plattform" for the key of the platform, else the key name), "Verfahren" (`Ed25519 + ML-DSA-65` for `Ed25519+ML-DSA-65`, else `Ed25519`), "Schlüssel" (the first 8 characters as `app-status-text` chip, spec 003475) and "Öffentlicher Schlüssel" (the whole key, mono). A row without a value is not shown.
- "In Workflow": "Gleiche Datei" and "Dokument" (the number and the title as a link when the person may read it, else "Vorhanden"; "Nein" when there is none), "Dokumenttyp" and "Ausgabe" of the recognized type and revision ("Nicht erkannt" when there is none).

The actions of the dialog must be "Abbrechen" and, for a person with `document.manage`, "Hochladen" as the main action. "Hochladen" must be disabled when the check gives that an upload is not possible. "Hochladen" must send the same files to the upload (spec 003307), which reads them again. After the upload the dialog closes and the pane opens the document (spec 003366, 003477). Only the page asks for the check: the API, the MCP tools and the scan import upload without it.

Reason: A person sees what the platform knows about a file before it changes anything, and the upload is one action of that view. The upload reads the file again, so it never trusts an older answer.

Test: A frontend unit test picks a file, gets a check answer and finds the dialog with both sections, the 8 characters of the key and "Verfahren" with `Ed25519 + ML-DSA-65`. "Hochladen" sends the same file to the upload and opens the document. A check that refuses the upload shows "Hochladen" disabled. A person without `document.manage` sees "Datei prüfen" and a dialog with only "Abbrechen".
