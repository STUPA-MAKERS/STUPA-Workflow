---
id: "003290"
title: The icon of a form head stands as far from the side as from the top
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
replaces:
  - "001891"
implementation: null
scope:
  - shell
---

# The icon of a form head stands as far from the side as from the top

In the head bar of a form (spec 001890), the icon must stand as far from the start edge as from the top edge of the bar. The bar stays 60px high and the icon 18px, so the icon stands 21px from the top and 21px from the side, in the corner of the bar. The title follows the icon after a gap of 12px.

The X at the end is a round button, 40px wide and high around an 18px glyph. Its glyph ends 21px from the end edge as well, so the button stands 11px closer to the edge.

This applies to every head of spec 001890 and to the form screen (spec 002242), for example "Veranstaltung anlegen" and "Bestellung anlegen".

On a narrow screen the head keeps the side inset of the page, as before.

Reason: The icon stood 32px from the side but 21px from the top, so it looked pushed inward from the corner, and the title stood close to the icon.

Test: A unit test reads the style of the head bar and expects the start padding to be half of the bar height less the icon, the gap 12px, the end padding the side inset less the 11px around the glyph of the X, and the X 40px wide.
