---
id: "002255"
title: A field of a form is a FieldDef of a fixed kind
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - screens/src/form/form.component.ts
  - src/lib/select/select.component.ts
scope:
  - src/lib
  - screens
---

# A field of a form is a FieldDef of a fixed kind

A `FormDef` (spec 002222) must have this type:

```ts
interface FormDef { readonly sections: readonly FormSection[]; }
interface FormSection { readonly key: string; readonly label?: string; readonly autosave?: boolean; // 002256
  readonly fields: readonly FieldDef[]; }
type FieldDef =
  | Base & { kind: 'text' | 'textarea' | 'email' | 'url' | 'iban'; maxLength?: number; pattern?: string;
             patternError?: string }
  | Base & { kind: 'number' | 'money'; min?: number; max?: number; step?: number; currency?: string }
  | Base & { kind: 'date' | 'date-range' | 'time'; min?: string; max?: string; shortcuts?: boolean } // 000700
  | Base & { kind: 'select' | 'multi-select'; options: readonly SelectOption[]; search?: boolean }
  | Base & { kind: 'tree-select'; tree: readonly TreeOption[]; leavesOnly?: boolean }
  | Base & { kind: 'checkbox' | 'switch' }
  | Base & { kind: 'file'; accept?: string; maxBytes?: number; multiple?: boolean }             // through the upload port
  | Base & { kind: 'markdown'; tools?: readonly string[] }
  | Base & { kind: 'repeat'; fields: readonly FieldDef[]; min?: number; max?: number; addLabel: string }
  | Base & { kind: 'lookup'; search: LookupSearch; placeholder?: string; emptyLabel: string;
             clearLabel: string; icon?: string }                                          // 003421
  | Base & { kind: 'display'; text: string }
  | Base & { kind: 'slot' };                                                                   // the app renders it
interface TreeOption { readonly value: string; readonly label: string; readonly children?: readonly TreeOption[]; }
interface Base { readonly key: string; readonly label: string; readonly required?: boolean;
  readonly visible?: boolean; readonly disabled?: boolean; readonly lang?: string; readonly width?: 'full' | 'half'; }
```

The types are in core; `app-form` is in `/screens`, because a Markdown field needs `/markdown-editor` (spec 002215). A multi-select is a group of check boxes under its label, and a tree select is a select with the options indented by depth. A file field uploads through the upload port of the app (spec 002260) and keeps `{ url, name }` for each file.

A select with `search` must show a search field above its options. The search field must filter the options by their label, ignore the case, and keep the arrow keys and Enter working from the search field.

A field with `pattern` and `patternError` must show `patternError` as its error when its value does not match the pattern. Without `patternError`, it must show the text of the kit for a pattern error.

A `lookup` field must show an `app-lookup` (spec 003421). Its value is the chosen option or `null`.

A `slot` field must show the template that the app gives with `<ng-template appFormSlot="<key>" let-field>`. The template must get the id, the label, the value, the error and a function `set(value)` of the field. The value of a slot field must be part of the value of the form like each field, and the form must check `required` for it. `app-form-screen` must pass each `appFormSlot` template to its form. Without a template for its key, the form must show nothing for the field.

The kit must show the label above each field, a form error as a text next to the field (spec 000519), no helper text (spec 000206), and a required mark that is not colour alone (spec 000502). A button beside a field must be as high as the field (spec 001910).

Reason: A fixed set of field kinds keeps every field the same in every form. A slot field lets the app put a field of its own domain into a form, for example the cost centre picker that needs the budget of the app.

Test: Unit tests of `app-form` for each kind, a select with `search` that filters its options, a slot field that sets the value through its template, a field with `patternError` that shows this text, and the jest-axe test.
