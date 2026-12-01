---
id: "000012"
title: The entry point catches only three exceptions
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation: null
scope:
  - specs/
---

# The entry point catches only three exceptions

The command line entry point of a Python package must catch no exception other than these:

| Exception | What the entry point does |
| --- | --- |
| The base exception class of the package (spec 000011) | It shows the message of the error. |
| `OSError` | It shows one line with the cause and no traceback. |
| `KeyboardInterrupt` | It stops with the exit code 130 and shows no traceback. |

Reason: An expected error shows a message. A full disk and Ctrl+C are not errors of the program, so one line is sufficient for a person. Each other error stops the program with its traceback, so a person sees it.

Test: A review checks the entry point.
