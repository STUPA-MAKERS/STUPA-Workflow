---
id: "003408"
title: The file viewer has a print button
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - src/lib
---

# The file viewer has a print button

The top bar of the file viewer must have a print button when it shows a PDF or an image that has loaded. The button must sit at the right, left of the download button, so the order is print, download, close. It must have the printer icon and the label "Drucken" (English "Print") as its accessible name and tooltip.

A click must open the print dialog of the browser for the shown file only, not for the page behind the viewer. A PDF must print with all its pages. An image must print fitted to the page.

The viewer must show no print button:

- while the file loads, after a load error, and for a file without a preview,
- on a phone (width below 768 px).

In Safari, and when the print copy fails, the button must open the file in a new tab, where the browser prints it.

Reason: A person who reads a protocol, an Antrag PDF or a receipt in the viewer often wants it on paper. The toolbar of the PDF viewer of the browser is small, and an image has none. Its print button is not beside the download and close buttons. On a phone a PDF opens in the system viewer (spec 001081), and the share sheet prints an image.

Test: Component test: the button appears after the load of an image and of a PDF, as the first button of the bar end. It calls the print with the URL and the kind. A file without a preview and a file with a load error have no button.
Unit test of the print: a PDF prints from a blob of type application/pdf in a hidden frame that keeps its box. An answer without the PDF header opens a new tab, and so does Safari. The release removes the frame and revokes the blob.
