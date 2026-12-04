---
id: "002292"
title: The accessibility menu has an entry to report a barrier
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - shell/src/shell-menu/shell-menu.component.ts
  - shell/src/framework/framework-shell.component.ts
  - shell/src/framework/framework-public-header.component.html
scope:
  - shell
---

# The accessibility menu has an entry to report a barrier

While the address of `reportBarrier` in the config is not empty, the accessibility menu must show "Barriere melden" after the link to the statement, in the rail, in More and in the public header, with and without a login. The entry must be a link to this address. An `http` or `https` address must open in a new tab. While the address is empty, the menu must not show the entry.

Reason: The law requires a feedback route that a user finds where the accessibility settings are.

Test: A unit test of the menu checks the link with an address and no entry with an empty address.
