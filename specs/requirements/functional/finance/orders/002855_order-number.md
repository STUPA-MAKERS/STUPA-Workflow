---
id: "002855"
title: A new Bestellung gets a random number of eight characters
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/orders/numbers.py
scope:
  - backend/app/modules/orders
---

# A new Bestellung gets a random number of eight characters

A new Bestellung must get a number of the form `B-` and eight random characters from the digits `2` to `9` and the capital letters without `I`, `L` and `O`. The characters must come from a cryptographic random source. The number must be unique and must not change.

Reason: People name a Bestellung in a mail or in a meeting. A number is shorter than a title and does not show how many Bestellungen exist. The left-out characters look like `0` and `1`.

Test: A backend unit test creates two Bestellungen and checks the form and the difference of the numbers.
