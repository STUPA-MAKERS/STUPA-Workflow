---
id: "003433"
title: Each row of the Anträge has the menu of its detail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - frontend/src/app/pages/applications
scope:
  - frontend/src/app/pages/applications
---

# Each row of the Anträge has the menu of its detail

Each row of an Antrag on the page Anträge must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). The entries of a row come from the same function as the actions of the detail, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| The transitions of the Antrag | The person has `org.application.status.change` and does not only observe the Antrag | Fires the transition, as the button in the detail does. |
| Erneut beantragen | The person has `org.application.edit`, does not only observe the Antrag, and the Antrag is in a terminal state (spec 001720) | Makes the new draft and opens it, as in the detail. |
| Beschluss erfassen | The person has `org.application.decision.record`, does not only observe the Antrag, and the Antrag is in a state of the kind vote | Opens the dialog of the detail. |
| Status setzen | The person has `org.application.status.force` | Opens the dialog of the detail. |
| Archivieren or Aus Archiv holen | The person has `org.application.archive` | Archives the Antrag or takes it out of the archive. |
| Als PDF öffnen | Always | Opens the PDF of the Antrag, as in the detail. |
| Löschen | The person has `org.application.delete` | Asks with the question of the detail, then deletes the Antrag. |

The row loads its transitions when its menu opens. The detail shows the same transitions as buttons in its head. `Erneut beantragen` is no button there. The two take their labels and their conditions from the same function.

These actions of the detail stay out of the row menu: Bearbeiten, Bewilligung bearbeiten, Antragsart ändern, Beobachter:innen, Versionen vergleichen and the Löschantrag.

In the head of the detail, "Als PDF öffnen" is the icon button beside Bearbeiten. "Erneut beantragen", "Archivieren" and "Aus Archiv holen" are in the ⋮ menu of the head.

After an entry from a row, the list must show the new state. An open detail of that Antrag must load again, or close after a delete.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The owner chose the entries of the Anträge one by one, and wants the PDF in the head of the detail in place of the archive button.

Test: A unit test of the list compares the entries of a row with the actions of the detail. It covers a person with all rights, a person without rights, an observer and a state of the kind vote. It checks that the head of the detail has the PDF button and that the ⋮ menu of the head has "Archivieren", and "Erneut beantragen" in a terminal state.
