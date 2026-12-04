---
id: "001425"
title: The graph has filters above the drawing
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - views/graph
---
# The graph has filters above the drawing

The page must have these filters:

| Filter | Effect |
| --- | --- |
| "Art" (`Kind`) | several kinds; only nodes of these kinds are hits |
| "Zeitraum" (`Period`) | from and to; only nodes with their date in the period are hits |
| "Beziehungen" (`Relations`) | several kinds of relation that the app offers; only lines of these kinds show |
| search | only nodes with the term in their title are hits |

The hits show, and their neighbours up to the count of steps. The app sets the dates of the nodes, the values of a fresh page and which filters it applies on the server. "Zurücksetzen" (`Reset`) must go back to the fresh page, and it must show only while a filter differs from the fresh page.

The drawing must fill the height of the page. The filters and the panel of the chosen node must float over the drawing, the filters on one surface. The search and the filters must stay in one line: when the room is short, the search gets narrower first, and then the filters scroll sideways. They must not wrap to a second line. The page must not show a title. On a phone the drawing must fill the screen above the bar of the shell, and the filters must be one strip from edge to edge at the top of the drawing, with the search in its full width.

Reason: A graph of every year is too large to read. The person narrows it to the question at hand. Filters that float over the drawing leave the drawing its full height.

Test: A unit test of the view sets each filter and reads the hits.
