---
id: "002244"
title: The settings screen has a fixed interface
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - shell
  - src/lib
---

# The settings screen has a fixed interface

`app-settings-screen` is a copy of the settings pages of STUPA-Workflow (Benachrichtigungen, Funktionen, Hilfe). It must have this interface:

```ts
head: ScreenHead
groups: readonly SettingsGroup[]
state?: SettingsState              // default ready
save?: { readonly dirty: boolean; readonly busy?: boolean; readonly disabled?: boolean } | null
notice?: { readonly kind: NoteKind; readonly text: string } | null
empty?: { readonly icon: IconName; readonly heading: string } | null

interface SettingsGroup {
  readonly key: string; readonly label?: string; readonly rows: readonly SettingsRow[];
  readonly always?: boolean; readonly foot?: string;
}
interface SettingsRow {
  readonly key: string; readonly label: string; readonly meta?: string;
  readonly control: 'switch' | 'link' | 'value' | 'action';
  readonly value?: boolean | string; readonly link?: RouteLink; readonly action?: Action;
  readonly disabled?: boolean;
}
type SettingsState =
  | { state: 'loading'; skeleton?: { variant: 'lines' | 'rows'; count: number } }
  | { state: 'ready' }
  | { state: 'forbidden'; message: string }
  | { state: 'error'; message: string; retry: () => void };
```

Slots: `screenGroup="<key>"` (optional, a custom body for one group with kit components, for example the Wiki address) and `screenSkeleton="<key>"` (optional, the body of that group while the screen loads; the `screenGroup` slot shows only when the screen is ready).

Outputs: `change: { key, value }`, `action: { key }`, `save`, `discard`.

Behaviour:

- The title is the page header; a group with a label is a section with its heading, its rows are a settings row group; each row is at least 56 px high (spec 000631). A switch row toggles on a press of the whole row (spec 000204); `meta` is a muted line under the label: a value of the row or a text from the configuration, never a hint text of the code (spec 000206).
- Without `save` each change goes out at once (Benachrichtigungen). With `save` the changes are a draft: while it has changes, Verwerfen stands in the head and a FAB "Speichern" saves (Funktionen, Hilfe & Tickets). `disabled` keeps the FAB but locks it while a field of the draft has an error (Benachrichtigungen, Hilfe & Tickets).
- Loading shows the real labels with a grey switch; with `skeleton` it shows that many plain grey lines or rows instead (Verwaltung and Konto Benachrichtigungen). The missing right shows as a warning note with a lock, and no note when the message is empty; a load error is a toast with "Erneut versuchen" (`app-load-state` of the app).
- A group with `always` shows in every state, after the other groups, and its slot carries its own load state (a list that shows also when the settings themselves are forbidden).
- `notice` is a note under the head in every state, with role alert (a failed save of Konto Benachrichtigungen, which saves at once). `empty` shows when the screen is ready and has no groups; its face centres vertically in the free height of the page or pane (spec 002405).
- `foot` is a muted line 20 px under a ready group, with a text from the configuration (spec 000206).
- An action with `confirm` asks first.
- In the pane of a list/detail page the screen starts 32 px below the top of the sheet, and the page ends with room for the FAB. On a phone the bar names the page from the start (`ListDetailScreenConfig.barTitle`), as the administration of the app does.
- The labels have the normal weight.
- The container widths of the admin pages apply (spec 000637).

Decisions, each approved on its own card:

- Both save kinds; the page picks with `save`.
- The kit shows loading, the missing right and the load error.
- The labels have the normal weight, as on Funktionen and Hilfe.

Reason: Every settings page then has the same row groups.

Test: Unit tests and a jest-axe test of `app-settings-screen`, at phone, narrow and wide width.
