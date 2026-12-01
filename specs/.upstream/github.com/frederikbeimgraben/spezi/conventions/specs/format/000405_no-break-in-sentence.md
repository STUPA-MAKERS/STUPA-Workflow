---
id: "000405"
title: A sentence in Markdown has no line break
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_breaks.py:test_a_line_break_inside_a_sentence_is_found
  - tests/test_breaks.py:test_a_sentence_on_each_line_is_no_break
  - tests/test_breaks.py:test_the_exceptions_are_no_break
  - tests/test_breaks.py:test_a_list_item_on_two_lines_is_a_break
  - tests/test_breaks.py:test_inline_code_at_the_end_of_a_line_is_a_break
  - tests/test_breaks.py:test_check_warns_for_a_line_break_in_a_markdown_file
implementation:
  - src/spezi/breaks.py
  - src/spezi/check.py
scope:
  - specs/
---

# A sentence in Markdown has no line break

In a Markdown file, a line break must not stand inside a sentence. A line of text must end with the end of a sentence: `.`, `!`, `?` or `:`, also when a bracket, a quote or `*` closes the sentence. These parts are the only exceptions: the front matter, a heading, a table, an HTML line and a code block.

A line can hold one sentence or more sentences. A list item is on one line.

Reason: A line break inside a sentence can break inline code and links in a Markdown viewer.

Test: `spezi check` gives a warning for a line of text that does not end a sentence when the next line continues the text.
