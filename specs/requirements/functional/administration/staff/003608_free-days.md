---
id: "003608"
title: "A list of free days lowers the SOLL, and a region only fills it"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A list of free days lowers the SOLL, and a region only fills it

The settings of the feature must have a list of free days. Each entry must have a date, a name and the mark for a half day. A full free day must have SOLL 0. A half free day must have half the SOLL. Only the list must decide the free days: the platform must calculate no free day outside the list.

The settings must have an optional region for the public holidays. The platform must have the public holidays of each German Bundesland as a preset. When a holder of `org.admin.staff.manage` sets or changes the region, the platform must add the public holidays of the region for the current year and the next year to the list. The worker must add the public holidays of a new year once, 60 days before the year starts. The preset must not add a date that the list already has and must not add again a date that a person deleted for that year. A holder of `org.admin.staff.manage` must be able to add, change and delete each entry, also an entry of the preset.

Reason: The holidays differ per Bundesland, and many employers also give 24 and 31 December free. A preset saves the typing, but the organisation decides each free day. A region in the code would bind the platform to one installation.

Test: A backend unit test sets the region Baden-Württemberg and finds 6 January and Fronleichnam in the list. It deletes 6 January, runs the preset again and still finds no 6 January and a SOLL above 0 on that day. With 24 December as a half day, it finds half the SOLL.
