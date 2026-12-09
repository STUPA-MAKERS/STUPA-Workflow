---
id: "003392"
title: A host entry matches its host exactly, and `*.` matches the subdomains
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/web_links/address.py
scope:
  - backend/app/
---

# A host entry matches its host exactly, and `*.` matches the subdomains

An entry of the list of the page `Link-Hosts` (spec 003394) must be a host name, such as `example.org`, or a host name after `*.`, such as `*.example.org`. The entry `example.org` must allow only the host `example.org`. The entry `*.example.org` must allow each host that ends in `.example.org`, at any depth, but not `example.org` itself. The server must compare the entry and the host in lower case and in punycode.

Reason: An exact entry allows nothing that the admin did not name. The entry with `*.` allows the many subdomains of one organisation, such as a university, with one line.

Test: A backend unit test matches `example.org` against `example.org`, `www.example.org` and `badexample.org`, and `*.example.org` against `a.b.example.org`, `example.org` and `example.org.evil.net`.
