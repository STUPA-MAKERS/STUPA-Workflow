---
id: "003608"
title: "Free days have SOLL 0"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Free days have SOLL 0

The settings of the feature must have a Bundesland and a list of free days. The platform must calculate the public holidays of the set Bundesland for each year. Each entry of the list must have a date and the mark "halber Tag". A holiday and a full free day must have SOLL 0. A half free day must have half the SOLL. Without a Bundesland, only the list must count. A holder of `staff.manage` must be able to change the settings.

Reason: The holidays differ per Bundesland, and many employers also give 24 and 31 December free. A fixed Bundesland in the code would bind the platform to one installation.

Test: A backend unit test sets Baden-Württemberg and finds SOLL 0 on 6 January and on Fronleichnam. With 24 December as half day, it finds half the SOLL.
