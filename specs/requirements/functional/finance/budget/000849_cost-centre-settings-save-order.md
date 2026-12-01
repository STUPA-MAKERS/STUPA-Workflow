---
id: "000849"
title: The settings of a Kostenstelle save one change after the other
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-14
tests:
  - "frontend/src/app/pages/budget/cost-centre/cost-centre-settings.component.spec.ts:CostCentreSettingsComponent"
implementation:
  - frontend/src/app/pages/budget/cost-centre/cost-centre-settings.component.ts
scope:
  - frontend/src/app/pages/budget
---

# The settings of a Kostenstelle save one change after the other

The section "Kostenstelle" (spec 000831) must save its changes one after the other. A change that the person makes during a save must be saved after it, for the Kostenstelle that the person made it for. This holds when changes for more than one Kostenstelle wait, and when the change sets the field back to the value before. A field that holds its saved value must send nothing, also when the person selected another Kostenstelle in the meantime, and a value that another person set back must be saved again, also for a Kostenstelle that the person left and selects again. Each change of a field that goes back and forth must be saved, also when the value in between is "no Gremium" and when the tree of an earlier save comes while a later save of the field runs. A save, refused or not, must not change the text that the person types in another field or in a field of another Kostenstelle, and a refused save must not change a control whose later choice waits. The switch "Aktiv" must stay enabled and keep the keyboard focus while a save runs, and a switch or a select must show the last choice of the person until its save ends. A field must keep the last text or choice of the person until a tree holds the value of its last save, because the tree of the save before can arrive after the answer of the last save. When two trees after that save hold another value, the field must show that value, because it is the value of another person. A Kostenstelle that the person selects again while a save of one of its fields runs must show the value of that save in the field, so a leave of the field sends nothing. A change of that field that waits for the save must show instead, because it is the last value of the person.

Reason: Two writes that run at the same moment can reach the server in the other order, and the tree that the page reads after the first one is older than the second one. The last choice of the person would then be neither saved nor shown.

Test: The component tests type in a field while the page gives the section the saved values again, press the switch twice while a save runs, read the switch while the tree holds the state of the first press, type in the name while the save of the key is refused, press the switch during a save and then the switch of another Kostenstelle, refuse a save of the Kostenstelle before, set a select back while its save runs, save a name again that the tree took back, refuse a save while a later press of the switch waits, and select another Kostenstelle while a press that is back at the saved state and a field without a change wait. One test leaves a Kostenstelle after a save, selects it again with another saved value and saves the first value again. One test answers the tree of the save before after the last save of a name and of a select and reads the last text and choice. One test gives the section two trees with the value of another person after a save and reads that value in the field. One test selects a Kostenstelle again during the save of its name and reads the text of that save and one request. One test selects a Kostenstelle again while a text waits for the save of its switch and reads that text and its request. One test presses the switch a third time while the tree holds the state of the first press, one removes a Gremium and sets it again during the save, and one presses the switch a fourth time after the trees of the first two saves came during the third.
