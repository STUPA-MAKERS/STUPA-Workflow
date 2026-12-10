---
id: "003382"
title: An upload of images becomes one PDF
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/document_store/scans.py
  - backend/app/modules/document_store/service.py
  - backend/app/modules/document_pages/router.py
  - frontend/src/app/pages/documents/documents-page.component.ts
scope:
  - backend/app/
  - frontend/src/app/pages/documents
  - mcp/
---

# An upload of images becomes one PDF

An upload (spec 003307) must be one PDF, or 1 to 20 images. An image must be a PNG or a JPEG. The platform must find the type of each file from its bytes and not from its name. It must refuse a different file and a mix of a PDF and images with 422 `document_not_recognized` (spec 003330). The platform must make one PDF from the images, with one page for each image, in the sequence of the upload. It must not change the size of an image in points of the image, and it must not turn an image. It must remove the data of the camera (EXIF) from each image. It must refuse an image with more than 40 million points with 422 `document_not_recognized`. The platform must read, match and store this PDF as each other upload. It must not store the images.

Reason: A person without a scanner takes a photo of each page. A version of a document is one PDF (spec 003309), so the file viewer and the download need no second file type. The service makes each page straight with its register marks (rule 000072 of STUPA-MAKERS/templates), so the platform does not turn a photo. A photo holds the place and the device of the person, which the record does not need.

Test: An integration test uploads two PNG images. It finds one read call with a PDF of two pages. It reads one new version whose PDF has two pages. A second test uploads a PDF and an image together and gets `document_not_recognized`. A third test uploads a text file with the name `scan.png` and gets `document_not_recognized`. A unit test makes a PDF from a JPEG with EXIF data and finds no EXIF data in the PDF.
