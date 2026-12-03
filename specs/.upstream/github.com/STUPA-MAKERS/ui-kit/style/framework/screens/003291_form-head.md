---
id: "003291"
title: Every form head is the one component app-form-head
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/lib/form-head/form-head.component.ts
scope:
  - src/lib
  - screens
---

# Every form head is the one component app-form-head

The head bar of a form in place of a detail (spec 001890) must be the kit component `app-form-head`, with this interface:

```ts
heading: string                 // the title, bold
icon?: IconName                 // the icon of the thing for a new one, `edit` (default) for an edit
subtitle?: string               // muted after the title, behind a middle dot
headingId?: string              // for aria-labelledby of the form
level?: number                  // 1 on a page of its own, 2 (default) in a pane
lang?: string                   // the language of the title, when it differs from the page
docked?: boolean                // the bar of the one-view layout shows the title; the head stays for screen readers
closable?: boolean              // false: no X (a page without a way out, spec 000635)
cancelLabel?: string            // the name of the X, "Abbrechen" by default
```

Output: `cancel`, when the X is pressed. Content after the X: a fade under the bar, or "Verwerfen".

The component owns the whole look: the 60px bar, the surface, the hairline below it, the icon in the corner, the 12px gap and the X as a round 40px icon button in a button group (spec 003290). A page sets only the inset of the icon (`--form-head-side`, 0 where the head lines up with the page edge), the surface (`--form-head-bg`) and its place (sticky).

The form screen (spec 002242), the forms in a pane of the app (Buchung, Umschichtung, Rechnung, Antrag erfassen, the bulk change) and "Antrag bearbeiten" use it. No page draws a form head of its own.

Reason: The heads were three copies. They drifted apart: the X was 40px wide in one and 48px in the others, and the hairline differed.

Test: The unit tests of `app-form-head` render the icon, the title, the subtitle and the X in a button group, read its style, and run axe. A test of the app finds no other form head.
