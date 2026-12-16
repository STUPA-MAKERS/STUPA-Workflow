---
id: "001720"
title: A closed Antrag offers "Erneut beantragen"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/applications/service/new_version.py
  - backend/app/modules/applications/new_version_router.py
  - frontend/src/app/features/apply/status-timeline.component.ts
  - frontend/src/app/pages/applications/application-actions.util.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
  - frontend/src/app/features/apply
---

# A closed Antrag offers "Erneut beantragen"

An Antrag in a terminal state must offer the entry `Erneut beantragen` (`Apply again`) to its applicant and to a person with the permission `application.manage`. A person who only observes the Antrag does not get the entry. A state that is not terminal must not offer the entry. The flags `Abgelehnt` and `editAllowed` do not change this.

The entry must be in the ⋮ menu of the head of the Antrag: in the detail on the page Anträge and on the page of the applicant. It must not be a button in the group of the transitions. The entry has the icon `copy`. It acts at once, without a dialog.

The entry must create a new draft of the same Antragsart and open it. The draft must get each answer of the Antrag whose field key exists in the current form version of the Antragsart and whose value is valid there. The Kostenaufstellung is such an answer. File fields must stay empty. A PII field must stay empty when the person cannot read the PII of the Antrag. A session of the applicant that is bound to the old Antrag gets the link to the draft by e-mail.

The link between the two Anträge does not change (spec 001721). The old Antrag keeps its state.

Reason: The button `Neue Fassung` confused people. In an editable state it stood beside `Bearbeiten` and made a second Antrag without files. In the group of the transitions it looked like a step of the flow. The owner chose the terminal states, the ⋮ menu and the label on 2026-12-13.

Test: A backend integration test creates a new version of an Antrag in a terminal state, checks the prefilled values, and gets 409 for a state that is not terminal. A frontend unit test checks that the ⋮ menu of the detail and of the page of the applicant has `Erneut beantragen` only in a terminal state, and that the group of the transitions has no such button.
