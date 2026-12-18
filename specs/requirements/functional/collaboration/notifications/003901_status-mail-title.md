---
id: "003901"
title: A status mail names the Antrag in its subject and its body
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
implementation:
  - backend/app/modules/notifications/service.py
scope:
  - backend/app/modules/notifications
---

# A status mail names the Antrag in its subject and its body

The built-in mail `status_update` must contain the title of the Antrag in its subject and in its body.

- The German subject must be `Aktualisierung zu Ihrem Antrag „<Titel>“`.
- The English subject must be `Update on your application "<title>"`.
- The first sentence of the German body must be `es gibt eine Aktualisierung zu Ihrem Antrag „<Titel>“.`
- The first sentence of the English body must be `there is an update on your application "<title>".`
- If the Antrag has no title, the subject and the body must not contain the quotation marks.

The title is the value `data.title` of the Antrag.

Reason: An applicant with more than one Antrag cannot see in the inbox or in the mail which Antrag changed.

Test: A unit test renders the subject and the body of `status_update` with a title and without a title, in German and in English.
