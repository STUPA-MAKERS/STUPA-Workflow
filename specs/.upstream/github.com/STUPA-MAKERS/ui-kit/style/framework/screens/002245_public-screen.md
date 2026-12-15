---
id: "002245"
title: The public screen has a fixed interface
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation:
  - screens/src/public-screen/public-screen.component.ts
scope:
  - shell
  - screens
  - src/lib
---

# The public screen has a fixed interface

`app-public-screen` is a copy of the public pages of STUPA-Workflow (Erklärung zur Barrierefreiheit, Öffentliche Protokolle, Beschlüsse). It must have this interface:

```ts
head: ScreenHead                   // the title is 28 px at the top left (003493)
state?: LoadState<unknown>         // default ready
lede?: string | null               // the line under the title
crumbs?: readonly PublicCrumb[]    // "Start › Öffentliche Protokolle", shown in the public header (003492)
actions?: readonly Action[]        // the pill buttons under the lede ("Beschlüsse")
skeletonRows?: number              // default 6
emptyAction?: Action | null        // the pill button in the empty state ("Zur Startseite")

interface PublicCrumb { readonly label: string; readonly link?: RouteLink }
```

Slots: `screenBody` (the content while the state is ready).

Outputs: `action: { key }` (a pill button without a route).

Behaviour:

- The public frame of the shell draws the header with its button group (spec 001356) and the crumbs of the screen. It draws no footer (spec 003490). The screen draws its title and content.
- The head is the page header of the signed-in pages (`app-page-header`): the lede as its subtitle, the actions as a button group beside the title (under it on a phone).
- The screen fills the content area and the window height, and only its content scrolls (spec 003492).
- A crumb without a link is the current page. An action with a route is a link, else it reports its key.
- Loading shows `skeletonRows` skeleton rows. Empty shows the frameless kit empty state (spec 001360), with `emptyAction` as its button. A load error is a toast with "Erneut versuchen".

Decisions, each approved on its own card:

- The shell draws the header and footer, not the screen.
- Crumbs, lede and pill buttons are inputs.
- The empty state has the button of the app.
- A load error is a toast, as on the signed-in pages.
- The page picks the number of skeleton rows.
- The head is the page header of the signed-in pages.
- The empty state has no card.
- The crumb trail stays, in the public header.
- An empty statement shows the empty-state face, not a grey line.

Reason: Every public page then has the same header, width and head.

Test: Unit tests and a jest-axe test of `app-public-screen`, at phone, narrow and wide width.
