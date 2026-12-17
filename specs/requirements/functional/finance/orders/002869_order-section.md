---
id: "002869"
title: The Antrag lists its Bestellungen under Verknüpft
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - frontend/src/app/pages/applications/applications-detail.component.ts
  - frontend/src/app/features/todos/linked-list/todo-linked-list.component.ts
scope:
  - frontend/src/app/pages/applications
  - frontend/src/app/features/todos
---

# The Antrag lists its Bestellungen under Verknüpft

The detail of an Antrag must show each Bestellung of the Antrag as a row of the list "Verknüpft", like a linked element. The row must show the Bezeichnung, the status and the price, and it must open the Bestellung on the page "Bestellungen" (spec 002883). The detail of an Antrag must not have a section "Bestellungen" and must not open a dialog for a Bestellung. For a person with `org.finance.order.manage` the actions in the head of the detail of an Antrag must have the action "Bestellung anlegen", which opens the form on the page "Bestellungen" with this Antrag (spec 002937). The action must show only for an approved Antrag of a type with money whose approved amount is above 0. The head of "Verknüpft" must not have this action.
In the applicant view the row must show the values of (spec 002864) and must not be a link.

Reason: A section with a dialog inside the Antrag hides the Bestellungen and is slow to work with. A person looks for a new step of the Antrag with its other actions, not in the list of its links. Without an approved amount nothing can be bought. The page "Bestellungen" is the place of the work, and the Antrag only points to it, like to every other linked element.

Test: A frontend unit test renders an Antrag with two Bestellungen, reads the two rows under "Verknüpft" with their link to the page and finds no section "Bestellungen". It finds "Bestellung anlegen" in the head actions of an Antrag with an approved amount, and not for an approved amount of 0 or in the head of "Verknüpft".
