---
id: "003444"
title: The print for filling by hand is a FAB and opens in the file viewer
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-11
implementation:
  - frontend/src/app/pages/documents/document-form.component.ts
  - frontend/src/app/shared/viewer/file-open.service.ts
scope:
  - frontend/src/app/
---

# "Zum Ausfüllen drucken" is a FAB and opens the print in the file viewer

When a person has picked a document form in "Dokument erstellen" (spec 003343), the page must show "Zum Ausfüllen drucken" (spec 003365) as the `action` of the form screen (spec github.com/STUPA-MAKERS/ui-kit:002242): a neutral FAB with the icon `printer`, before "Dokument erstellen". The form must have no row with a button for the print.

The PDF of the print must open in the file viewer of the kit (spec github.com/STUPA-MAKERS/ui-kit:001080), not in a new tab and not as a download. The page must check that the answer starts with `%PDF-` and must give the viewer a `Blob` of the type `application/pdf`, so the browser never reads it as a page. The bar of the viewer must offer the download with the name `<form key>.pdf` and the print of the kit (spec github.com/STUPA-MAKERS/ui-kit:003408). The page must free the blob when the viewer closes. On a device with a coarse pointer the PDF must open in a new tab, as each other PDF (spec github.com/STUPA-MAKERS/ui-kit:001081).

Reason: The print is the second action of the page and belongs beside the first one, not as a small button in the form. A person checks the print before the paper leaves the printer. The print has no address on the server, because the platform stores it nowhere (spec 003365), so the viewer shows a copy in the page.

Test: A frontend unit test picks a form and finds the FAB "Zum Ausfüllen drucken" and no print button in the form. A press opens the file viewer with a PDF blob and the name `<form key>.pdf`. An answer without `%PDF-` opens no viewer and shows the error toast. Closing the viewer frees the blob.
