---
id: "003391"
title: A linked web address is https on port 443 with an allowed host
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/web_links/address.py
scope:
  - backend/app/
---

# A linked web address is https on port 443 with an allowed host

The server must accept a web address for a link (spec 003390) only when all of these are true:

- the scheme is `https`;
- the address has at most 2000 characters and no control character;
- the address has no user name and no password;
- the port is empty or 443;
- the host is a DNS name, not an IP address;
- the host is allowed by the list of (spec 003392).

Before the check, the server must normalise the address: the host in lower case, an international host name in punycode, no dot at the end of the host, no port 443 and no fragment (`#…`). The path and the query must stay as the person gave them.

A different address must answer 422 `link_url_invalid`. An address with a host that the list does not allow must answer 422 `link_url_host_not_allowed`.

Reason: Only a host that an admin allows may become a link, so a link cannot lead a reader to a phishing page. Without `http`, a user name or an IP address, the address shows where it leads.

Test: A backend unit test normalises `https://Example.ORG.:443/a?b#c` to `https://example.org/a?b`. It refuses `http://`, a user name, port 8443, an IP address and a host outside the list, each with its code.
