---
id: "003298"
title: A text renamed in place is app-inline-edit
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation:
  - src/lib/inline-edit
scope:
  - src/lib
---

# A text renamed in place is app-inline-edit

A text that is renamed in place, such as a title or the text of a row, must be edited in `app-inline-edit`:

- It takes the font of the text it replaces, so the text does not move. Its background reaches `--space-2` out on each side. Its focus ring sits inside the field.
- It wraps a long text over several lines and grows with it, and never cuts it.
- It gets the focus with the cursor at the end. A line break never enters the text.
- `Enter` commits, `Escape` cancels and a blur leaves. The page decides what each one does. The field has no buttons.

Reason: The app drew its own one-line fields for a rename, with their own buttons. The app must have no styles of its own (spec 002205), so the field is in the kit.

Test: `inline-edit.component.spec.ts` checks the focus, the line breaks, `Enter`, `Escape` and the blur.
