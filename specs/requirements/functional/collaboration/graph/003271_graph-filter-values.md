---
id: "003271"
title: The graph filters have fixed dates and a fresh state
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - backend/app/modules/graph
  - frontend/src/app/pages/graph
scope:
  - backend/app/modules
  - frontend/src/app/pages
---

# The graph filters have fixed dates and a fresh state

The graph page has the filters of (spec github.com/STUPA-MAKERS/ui-kit:001425). The page must have no filter for a Gremium.

The date of a node must be: the date of a meeting and of its TOPs, the start of a Termin, the invoice date of an invoice, the invoice date of a Buchung and else its creation, the due date of a card and else its creation, and the creation of an Antrag, a vote and a ticket. A Gremium and a cost centre have no date and must pass every period. The filters must be in the query of the URL. The server must apply the filters.

A fresh page must show the last 30 days: the period starts 30 days before today and has no end. A fresh page must show every kind. A fresh page must show only the links that a person made ("Nur Verknüpfungen"), not the relations of the data. The person can choose every day and every relation; the query then holds `period=all` and `rel=all`. A query without a period or without relations means the fresh page. "Zurücksetzen" (`Reset`) must go back to the fresh page, and it must show only while a filter differs from the fresh page.

Reason: A graph of every year is too large to read. The person narrows it to the question at hand, and the URL keeps the view for a reload or for a colleague. The work of the last weeks is the usual question. A Gremium is a node of the graph, so the search for its name with the steps shows what belongs to it, and a filter would say the same twice. The relations of the data are many and tie the whole drawing into one knot, and they say what the detail pages say already; the links are what a person decided to connect.

Test: A backend unit test per filter, and a frontend unit test that reads the filters from the URL.
