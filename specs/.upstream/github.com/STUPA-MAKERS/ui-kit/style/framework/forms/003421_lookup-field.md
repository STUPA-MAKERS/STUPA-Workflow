---
id: "003421"
title: A lookup field searches its options through the app
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - src/lib/lookup/lookup.component.ts
  - src/lib/autocomplete/autocomplete.component.ts
  - screens/src/form/form.component.ts
scope:
  - src/lib
  - screens
---

# A lookup field searches its options through the app

The kit must have the component `app-lookup` and the field kind `lookup` of `app-form` (spec 002255). A form field of the kind `lookup` must show an `app-lookup`. The app must be able to use `app-lookup` also outside of a form.

An option of a lookup has this type:

```ts
interface LookupOption { readonly value: string; readonly label: string; readonly detail?: string; }
type LookupSearch = (query: string) => Observable<readonly LookupOption[]>;
```

`app-lookup` must have these inputs: `label`, `placeholder`, `search` (a `LookupSearch`), `emptyLabel` (the text when the search finds nothing), `clearLabel`, `icon` (optional, shown before the chosen option), `required`, `disabled` and `error`. Its value must be the chosen `LookupOption` or `null`.

`app-lookup` must behave like this:

- It must show a filled field (the look of `app-input`). The person types a query in the field.
- 250 ms after the last key, it must call `search` with the query and show the options under the field. It must show the `label` of each option, and the `detail` as a second line when the option has one.
- It must cancel the search of an older query when the person types again. It must show a loading state while a search runs, and `emptyLabel` when the search finds no option.
- The arrow keys must move in the options, Enter must choose an option and Escape must close the options. It must follow the combobox pattern of WAI-ARIA.
- A chosen option must show its `label` in the field, with `icon` before it and a button with `clearLabel` that removes the choice. The value of the field must be the whole option, so a form keeps the label of a stored choice.
- It must hold no text of its own. Each text comes from the app.

Reason: Several forms pick a record from a long list that only the server can search, for example an Antrag or an account. One kit field gives each such pick the same look and keyboard rules, and the app gives only the search.

Test: Unit tests of `app-lookup`: a query calls `search` once after 250 ms, a second query cancels the first search, Enter chooses an option, the clear button sets `null`, `emptyLabel` shows for an empty result. A unit test of `app-form` with a `required` lookup field that is empty. The jest-axe test with open options.
