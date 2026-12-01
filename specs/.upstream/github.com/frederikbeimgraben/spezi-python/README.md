# Specs

The binding rules of this project. The kind folders of `specs/` hold the rules of the project, `specs/.upstream/` the rules of different repositories and `specs/.templates/` the templates. The command `spezi install` writes this file. Do not change it by hand (spec github.com/frederikbeimgraben/spezi:000007).

A new spec starts with `spezi new <kind> <area>/<topic> <name> "<title>" --scope <path>` (spec github.com/frederikbeimgraben/spezi:000008).

## Tree

```
specs/
  style/
    python/  docs, errors, functional, lint, naming, testing, typing, version
  .upstream/
    github.com/frederikbeimgraben/spezi/
    github.com/frederikbeimgraben/spezi-functional/
```

## Index

| ID | Title | Status |
| --- | --- | --- |
| [000003](style/python/docs/000003_docstrings.md) | Each module, class and function has a docstring | approved |
| [000022](style/python/docs/000022_no-body-comments.md) | A function body holds no comment | approved |
| [000011](style/python/errors/000011_base-exception.md) | A Python package has one base exception class | approved |
| [000012](style/python/errors/000012_entry-point-catch.md) | The entry point catches only three exceptions | approved |
| [000034](style/python/errors/000034_exception-subclass.md) | Each exception class of a package is a subclass of its base exception | approved |
| [000004](style/python/functional/000004_python-means.md) | Python code binds a local once | approved |
| [000023](style/python/functional/000023_no-mutation-means.md) | Python code changes no value in place | approved |
| [000024](style/python/functional/000024_comprehension-means.md) | Python code builds a value with a comprehension | approved |
| [000025](style/python/functional/000025_assert-never.md) | A match that the type checker cannot see as exhaustive ends with assert_never | approved |
| [000026](style/python/functional/000026_frozen-dataclass.md) | A Python data type is a frozen dataclass with slots | approved |
| [000027](style/python/functional/000027_immutable-field-types.md) | A collection field has the type tuple, frozenset or Mapping | approved |
| [000005](style/python/lint/000005_ruff-clean.md) | ruff reports no warning | approved |
| [000006](style/python/lint/000006_ruff-format.md) | ruff format changes nothing | approved |
| [000028](style/python/lint/000028_ruff-rules.md) | The rule selection of ruff holds these rules | approved |
| [000029](style/python/lint/000029_explicit-selection.md) | The rule selection of ruff is an explicit list | approved |
| [000030](style/python/lint/000030_noqa.md) | Code turns off a ruff rule only when it cannot obey it | approved |
| [000017](style/python/naming/000017_private-names.md) | A name that a module does not export starts with _ | approved |
| [000007](style/python/testing/000007_tests-folder.md) | Python tests are in tests/ | approved |
| [000008](style/python/testing/000008_mirror-package.md) | tests/ mirrors the folders of a package with subpackages | approved |
| [000009](style/python/testing/000009_test-functions.md) | A Python test is a function test_<behavior> | approved |
| [000010](style/python/testing/000010_checked-tests.md) | The code checks also apply to the tests | approved |
| [000031](style/python/testing/000031_test-file-names.md) | A Python test file has the name test_<topic>.py | approved |
| [000032](style/python/testing/000032_assert-checks.md) | A Python test checks its result with assert | approved |
| [000033](style/python/testing/000033_no-test-classes.md) | A Python test is not in a class | approved |
| [000002](style/python/typing/000002_strict-types.md) | basedpyright reports no error | approved |
| [000020](style/python/typing/000020_no-explicit-any.md) | Python code uses no explicit Any | approved |
| [000021](style/python/typing/000021_closed-sets.md) | A closed set of values is an Enum or a Literal | approved |
| [000035](style/python/typing/000035_strict-mode.md) | basedpyright checks in the strict mode | approved |
| [000001](style/python/version/000001_python-313.md) | Python code needs Python 3.13 or later | approved |
| [000018](style/python/version/000018_ruff-target.md) | The target version of ruff is Python 3.13 | approved |
| [000019](style/python/version/000019_basedpyright-target.md) | The Python version of basedpyright is 3.13 | approved |

## Upstream

The rules of different repositories that apply to this project (spec github.com/frederikbeimgraben/spezi:000049).

| ID | Title | Status |
| --- | --- | --- |
| [github.com/frederikbeimgraben/spezi-functional:000001](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000001_body-shape.md) | A function body has one shape | approved |
| [github.com/frederikbeimgraben/spezi-functional:000002](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000002_readability-limit.md) | An expression is at most three levels deep | approved |
| [github.com/frederikbeimgraben/spezi-functional:000003](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000003_bind-once.md) | A local is bound once | approved |
| [github.com/frederikbeimgraben/spezi-functional:000004](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000004_no-mutation.md) | A value is not mutated | approved |
| [github.com/frederikbeimgraben/spezi-functional:000005](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000005_comprehensions.md) | Comprehensions instead of loops | approved |
| [github.com/frederikbeimgraben/spezi-functional:000006](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000006_exhaustive-match.md) | A match is exhaustive | approved |
| [github.com/frederikbeimgraben/spezi-functional:000007](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000007_frozen-data.md) | A data type is immutable | approved |
| [github.com/frederikbeimgraben/spezi-functional:000008](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000008_exceptions.md) | The exceptions of the functional style are named | approved |
| [github.com/frederikbeimgraben/spezi-functional:000009](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000009_readability-length.md) | An expression has at most 8 lines | approved |
| [github.com/frederikbeimgraben/spezi-functional:000010](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000010_effect-loop.md) | A loop that only causes effects is a for statement | approved |
| [github.com/frederikbeimgraben/spezi-functional:000011](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000011_match-from-three.md) | A branch with three or more outcomes is a match | approved |
| [github.com/frederikbeimgraben/spezi-functional:000012](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000012_two-outcomes.md) | A branch with two values is a conditional expression | approved |
| [github.com/frederikbeimgraben/spezi-functional:000013](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000013_flat-conditional.md) | A conditional expression is nested at most one level | approved |
| [github.com/frederikbeimgraben/spezi-functional:000014](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000014_frozen-fields.md) | The collection fields of a data type are immutable | approved |
| [github.com/frederikbeimgraben/spezi:000045](.upstream/github.com/frederikbeimgraben/spezi/agents/work/approval/000045_one-spec-per-question.md) | An agent asks for the approval of one spec in one question | approved |
| [github.com/frederikbeimgraben/spezi:000046](.upstream/github.com/frederikbeimgraben/spezi/agents/work/approval/000046_show-the-whole-spec.md) | An agent shows the whole spec for its approval | approved |
| [github.com/frederikbeimgraben/spezi:000043](.upstream/github.com/frederikbeimgraben/spezi/agents/work/questions/000043_ask-each-detail.md) | An agent asks the user about each open detail | approved |
| [github.com/frederikbeimgraben/spezi:000044](.upstream/github.com/frederikbeimgraben/spezi/agents/work/questions/000044_follow-the-spec.md) | To follow a spec is not an assumption | approved |
| [github.com/frederikbeimgraben/spezi:000345](.upstream/github.com/frederikbeimgraben/spezi/agents/work/questions/000345_one-detail-per-question.md) | An agent asks about one detail in one question | approved |
| [github.com/frederikbeimgraben/spezi:000018](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000018_only-the-rule.md) | A spec contains only the rule | approved |
| [github.com/frederikbeimgraben/spezi:000019](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000019_one-thing.md) | One rule controls one thing | approved |
| [github.com/frederikbeimgraben/spezi:000020](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000020_examinable.md) | A rule can be examined | approved |
| [github.com/frederikbeimgraben/spezi:000021](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000021_must-and-must-not.md) | The rule text uses must and must not | approved |
| [github.com/frederikbeimgraben/spezi:000022](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000022_reason.md) | A rule gives its reason | approved |
| [github.com/frederikbeimgraben/spezi:000023](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000023_test.md) | A rule names its test | approved |
| [github.com/frederikbeimgraben/spezi:000024](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000024_current-rule.md) | A spec states the current rule | approved |
| [github.com/frederikbeimgraben/spezi:000025](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000025_ste.md) | A spec is written in ASD-STE100 | approved |
| [github.com/frederikbeimgraben/spezi:000026](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000026_product-terms.md) | Product terms stay as the product shows them | approved |
| [github.com/frederikbeimgraben/spezi:000097](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000097_present-tense-facts.md) | A fact in a rule is in the present tense | approved |
| [github.com/frederikbeimgraben/spezi:000098](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000098_short-keeps-reason.md) | A shorter version of a rule keeps the cause | approved |
| [github.com/frederikbeimgraben/spezi:000099](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000099_unit-tests-key.md) | The unit tests of a rule are in tests | approved |
| [github.com/frederikbeimgraben/spezi:000100](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000100_dates.md) | A spec shows a date only when the rule depends on it | approved |
| [github.com/frederikbeimgraben/spezi:000101](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000101_no-tickets.md) | A spec does not refer to tickets, pull requests or threads | approved |
| [github.com/frederikbeimgraben/spezi:000102](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000102_english.md) | A spec is in English | approved |
| [github.com/frederikbeimgraben/spezi:000103](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000103_instruction-length.md) | An instruction has at most 20 words | approved |
| [github.com/frederikbeimgraben/spezi:000104](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000104_description-length.md) | A description has at most 25 words | approved |
| [github.com/frederikbeimgraben/spezi:000105](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000105_active-voice.md) | A spec uses the active voice | approved |
| [github.com/frederikbeimgraben/spezi:000106](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000106_one-instruction.md) | One sentence holds one instruction | approved |
| [github.com/frederikbeimgraben/spezi:000107](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000107_one-word.md) | A spec uses one word for one thing | approved |
| [github.com/frederikbeimgraben/spezi:000108](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000108_no-ing.md) | A spec uses no -ing form as a noun or an adjective | approved |
| [github.com/frederikbeimgraben/spezi:000346](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000346_measurable-words.md) | A rule gives a value for a quality word | approved |
| [github.com/frederikbeimgraben/spezi:000042](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/decisions/000042_whole-decision.md) | A decision spec has fixed sections | approved |
| [github.com/frederikbeimgraben/spezi:000109](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/decisions/000109_one-decision.md) | A decision spec records one decision | approved |
| [github.com/frederikbeimgraben/spezi:000008](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000008_copy-the-template.md) | A new spec starts as a copy of the template | approved |
| [github.com/frederikbeimgraben/spezi:000009](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000009_front-matter.md) | A spec starts with a YAML front matter | approved |
| [github.com/frederikbeimgraben/spezi:000010](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000010_status.md) | The status shows the approval | approved |
| [github.com/frederikbeimgraben/spezi:000011](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000011_one-rule-per-file.md) | One file holds one rule | approved |
| [github.com/frederikbeimgraben/spezi:000012](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000012_rule-id.md) | The rule ID has kind, path and number | approved |
| [github.com/frederikbeimgraben/spezi:000013](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000013_unique-number.md) | The number is the identity of a rule | approved |
| [github.com/frederikbeimgraben/spezi:000014](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000014_moved-rule.md) | A moved rule keeps its number | approved |
| [github.com/frederikbeimgraben/spezi:000015](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000015_labels.md) | Labels in a rule are fixed | approved |
| [github.com/frederikbeimgraben/spezi:000016](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000016_file-name.md) | The file name is number and name | approved |
| [github.com/frederikbeimgraben/spezi:000017](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000017_spec-reference.md) | Code refers to a rule with (spec <number>) | approved |
| [github.com/frederikbeimgraben/spezi:000110](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000110_copy-with-new.md) | spezi new makes the copy of the template | approved |
| [github.com/frederikbeimgraben/spezi:000111](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000111_front-matter-block.md) | A spec starts with a front matter block | approved |
| [github.com/frederikbeimgraben/spezi:000112](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000112_valid-yaml.md) | The front matter is valid YAML | approved |
| [github.com/frederikbeimgraben/spezi:000113](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000113_no-other-keys.md) | The front matter has no other keys | approved |
| [github.com/frederikbeimgraben/spezi:000114](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000114_paths-exist.md) | Each path of the front matter exists | approved |
| [github.com/frederikbeimgraben/spezi:000115](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000115_no-body-metadata.md) | The body holds no metadata | approved |
| [github.com/frederikbeimgraben/spezi:000116](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000116_approval-in-words.md) | An agent sets approved only after the approval in words | approved |
| [github.com/frederikbeimgraben/spezi:000117](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000117_replaced-is-named.md) | A replaced rule is in replaces of a rule in force | approved |
| [github.com/frederikbeimgraben/spezi:000118](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000118_replaced-by-list.md) | replaced_by lists each rule that replaces the rule | approved |
| [github.com/frederikbeimgraben/spezi:000119](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000119_body-order.md) | The body has the title, the rule text and the labels | approved |
| [github.com/frederikbeimgraben/spezi:000120](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000120_no-other-headings.md) | A spec uses no other headings | approved |
| [github.com/frederikbeimgraben/spezi:000121](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000121_id-from-path.md) | The file does not hold the rule ID | approved |
| [github.com/frederikbeimgraben/spezi:000122](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000122_next-number.md) | A new rule gets the highest number plus one | approved |
| [github.com/frederikbeimgraben/spezi:000123](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000123_renumber-on-conflict.md) | The later pull request gives its specs new numbers | approved |
| [github.com/frederikbeimgraben/spezi:000124](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000124_never-reuse.md) | A number is never used again | approved |
| [github.com/frederikbeimgraben/spezi:000126](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000126_label-paragraph.md) | A label starts its own paragraph | approved |
| [github.com/frederikbeimgraben/spezi:000127](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000127_labels-last.md) | The labels come after the rule text and the sections | approved |
| [github.com/frederikbeimgraben/spezi:000128](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000128_reference-list.md) | One reference can hold a list of rules | approved |
| [github.com/frederikbeimgraben/spezi:000129](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000129_no-range.md) | A reference holds no range of numbers | approved |
| [github.com/frederikbeimgraben/spezi:000130](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000130_no-bare-number.md) | A Markdown file has no rule number outside a reference | approved |
| [github.com/frederikbeimgraben/spezi:000199](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000199_new-key-same-pr.md) | A new key of the front matter changes the model in the same pull request | approved |
| [github.com/frederikbeimgraben/spezi:000200](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000200_no-way-back.md) | A replaced or removed spec stays out of force | approved |
| [github.com/frederikbeimgraben/spezi:000201](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000201_comeback-new-spec.md) | A rule that comes back gets a new spec | approved |
| [github.com/frederikbeimgraben/spezi:000405](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000405_no-break-in-sentence.md) | A sentence in Markdown has no line break | approved |
| [github.com/frederikbeimgraben/spezi:000004](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000004_tree.md) | The tree sorts by kind, then by area and topic | approved |
| [github.com/frederikbeimgraben/spezi:000005](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000005_folder-names.md) | Folder names are lower case kebab case | approved |
| [github.com/frederikbeimgraben/spezi:000006](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000006_one-place.md) | A rule is written in one place | approved |
| [github.com/frederikbeimgraben/spezi:000007](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000007_index.md) | The index lists every rule | approved |
| [github.com/frederikbeimgraben/spezi:000051](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000051_project-rules-only.md) | specs/ holds the rules of the project and the files of the kit | approved |
| [github.com/frederikbeimgraben/spezi:000131](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000131_kind-order.md) | A rule goes to the first kind that applies | approved |
| [github.com/frederikbeimgraben/spezi:000132](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000132_area-topic.md) | Below the kind folder are the area and the topic | approved |
| [github.com/frederikbeimgraben/spezi:000133](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000133_topic-folder.md) | A rule is in the topic folder that it controls | approved |
| [github.com/frederikbeimgraben/spezi:000134](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000134_owning-area.md) | A rule for two areas is in the area that owns the code | approved |
| [github.com/frederikbeimgraben/spezi:000135](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000135_index-copies.md) | The index lists the rules of the copies | approved |
| [github.com/frederikbeimgraben/spezi:000136](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000136_index-not-by-hand.md) | Nobody changes the index by hand | approved |
| [github.com/frederikbeimgraben/spezi:000137](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000137_index-in-pr.md) | A pull request with a new rule updates the index | approved |
| [github.com/frederikbeimgraben/spezi:000027](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000027_whole-format.md) | A protocol spec has fixed sections | approved |
| [github.com/frederikbeimgraben/spezi:000028](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000028_schema-file.md) | A JSON format has a JSON Schema file beside its spec | approved |
| [github.com/frederikbeimgraben/spezi:000029](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000029_checked-example.md) | A protocol has a complete example | approved |
| [github.com/frederikbeimgraben/spezi:000030](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000030_breaking-change.md) | A change that breaks a format is a new protocol spec | approved |
| [github.com/frederikbeimgraben/spezi:000031](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000031_code-against-schema.md) | A test checks the output of the code against the schema | approved |
| [github.com/frederikbeimgraben/spezi:000032](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000032_protocols-key.md) | A rule names the formats that it uses | approved |
| [github.com/frederikbeimgraben/spezi:000138](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000138_one-format.md) | A protocol spec describes one format | approved |
| [github.com/frederikbeimgraben/spezi:000139](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000139_format-in-one-spec.md) | One format is in one protocol spec | approved |
| [github.com/frederikbeimgraben/spezi:000140](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000140_schema-dialect.md) | A schema uses JSON Schema 2020-12 | approved |
| [github.com/frederikbeimgraben/spezi:000141](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000141_schema-by-hand.md) | A person writes the schema file | approved |
| [github.com/frederikbeimgraben/spezi:000142](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000142_no-schema-for-other.md) | A format that is not JSON has no schema file | approved |
| [github.com/frederikbeimgraben/spezi:000143](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000143_schema-table.md) | A format that is not JSON has a table in Schema | approved |
| [github.com/frederikbeimgraben/spezi:000144](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000144_json-is-schema.md) | Each JSON file below protocols is a schema file | approved |
| [github.com/frederikbeimgraben/spezi:000145](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000145_example-matches-schema.md) | A JSON example matches its schema | approved |
| [github.com/frederikbeimgraben/spezi:000146](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000146_version-number.md) | The version of a format is a whole number from 1 | approved |
| [github.com/frederikbeimgraben/spezi:000147](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000147_compatible-in-place.md) | A compatible change keeps the spec and its version | approved |
| [github.com/frederikbeimgraben/spezi:000148](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000148_old-format-replaced.md) | The old format is replaced when the product drops it | approved |
| [github.com/frederikbeimgraben/spezi:000149](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000149_compatible-changes.md) | Only two changes of a format are compatible | approved |
| [github.com/frederikbeimgraben/spezi:000150](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000150_test-makes-format.md) | The test makes the format with the code | approved |
| [github.com/frederikbeimgraben/spezi:000151](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000151_test-reads-fixture.md) | The test of a read format validates its fixture | approved |
| [github.com/frederikbeimgraben/spezi:000152](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000152_no-empty-protocols.md) | A spec without a format has no key protocols | approved |
| [github.com/frederikbeimgraben/spezi:000153](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000153_protocols-in-force.md) | Each entry of protocols is in force | approved |
| [github.com/frederikbeimgraben/spezi:000047](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000047_foreign-reference.md) | A reference to a rule of a different repository names the repository | approved |
| [github.com/frederikbeimgraben/spezi:000048](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000048_upstream-copy.md) | The rules of a different repository are an unchanged copy | approved |
| [github.com/frederikbeimgraben/spezi:000049](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000049_upstream-applies.md) | Each rule of a different repository applies unless a project rule replaces it | approved |
| [github.com/frederikbeimgraben/spezi:000050](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000050_no-contradiction.md) | A rule of the project does not contradict a rule of a different repository | approved |
| [github.com/frederikbeimgraben/spezi:000082](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000082_lock-file.md) | spezi.lock holds the commit and the hash of each copy | approved |
| [github.com/frederikbeimgraben/spezi:000092](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000092_transitive-copy.md) | A copy brings the upstreams of its repository | approved |
| [github.com/frederikbeimgraben/spezi:000154](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000154_same-repo-number.md) | A reference to a rule of the same repository is the number | approved |
| [github.com/frederikbeimgraben/spezi:000155](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000155_short-form.md) | Code, front matter and spec text use the short form | approved |
| [github.com/frederikbeimgraben/spezi:000156](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000156_reference-in-force.md) | A reference names a rule in force | approved |
| [github.com/frederikbeimgraben/spezi:000157](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000157_include-limits.md) | include limits the copy to its folders | approved |
| [github.com/frederikbeimgraben/spezi:000158](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000158_include-folder-form.md) | A folder of include is a path of kebab-case folders | approved |
| [github.com/frederikbeimgraben/spezi:000159](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000159_own-left-out.md) | A copy leaves out the own folders of its repository | approved |
| [github.com/frederikbeimgraben/spezi:000160](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000160_include-wins.md) | include wins over own | approved |
| [github.com/frederikbeimgraben/spezi:000161](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000161_no-hidden-folders.md) | A copy leaves out the hidden folders | approved |
| [github.com/frederikbeimgraben/spezi:000162](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000162_migrated-copy.md) | A copy of an older kit holds the migrated rules | approved |
| [github.com/frederikbeimgraben/spezi:000163](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000163_copy-not-by-hand.md) | Nobody changes a file of a copy by hand | approved |
| [github.com/frederikbeimgraben/spezi:000164](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000164_copy-commands.md) | Only these commands change a copy | approved |
| [github.com/frederikbeimgraben/spezi:000165](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000165_gitattributes-line.md) | gitattributes keeps the line ends of the copies | approved |
| [github.com/frederikbeimgraben/spezi:000166](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000166_install-adds-line.md) | spezi install adds the line to gitattributes | approved |
| [github.com/frederikbeimgraben/spezi:000167](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000167_keep-line.md) | No command removes the line of gitattributes | approved |
| [github.com/frederikbeimgraben/spezi:000168](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000168_replace-upstream-rule.md) | A project rule replaces a rule of a copy that must not apply | approved |
| [github.com/frederikbeimgraben/spezi:000169](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000169_drop-with-decision.md) | A decision spec drops a rule of a copy | approved |
| [github.com/frederikbeimgraben/spezi:000170](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000170_no-reference-to-replaced.md) | A reference does not point to a replaced rule | approved |
| [github.com/frederikbeimgraben/spezi:000171](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000171_report-contradiction.md) | An agent reports a contradiction to the owner | approved |
| [github.com/frederikbeimgraben/spezi:000172](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000172_ref-form.md) | ref names a tag, a branch or a commit | approved |
| [github.com/frederikbeimgraben/spezi:000173](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000173_lock-writers.md) | Only six commands write spezi.lock | approved |
| [github.com/frederikbeimgraben/spezi:000174](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000174_lock-not-by-hand.md) | Nobody changes spezi.lock by hand | approved |
| [github.com/frederikbeimgraben/spezi:000175](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000175_lock-check.md) | spezi check finds a lock that does not agree | approved |
| [github.com/frederikbeimgraben/spezi:000176](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000176_transitive-cases.md) | Each repository of transitive gets a copy or a skip | approved |
| [github.com/frederikbeimgraben/spezi:000177](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000177_direct-copy-lock.md) | The copy of a direct upstream holds its spezi.lock | approved |
| [github.com/frederikbeimgraben/spezi:000178](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000178_transitive-no-lock.md) | The copy of a transitive upstream holds no spezi.lock | approved |
| [github.com/frederikbeimgraben/spezi:000179](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000179_include-union.md) | One commit of a transitive upstream gives the union of include | approved |
| [github.com/frederikbeimgraben/spezi:000180](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000180_commit-conflict.md) | Two commits of a transitive upstream are an error | approved |
| [github.com/frederikbeimgraben/spezi:000181](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000181_direct-table-wins.md) | A direct table removes the conflict of two commits | approved |
| [github.com/frederikbeimgraben/spezi:000182](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000182_transitive-same-rules.md) | A copy of a transitive upstream follows the copy rules | approved |
| [github.com/frederikbeimgraben/spezi:000183](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000183_transitive-commands.md) | Only init, add and update change transitive | approved |
| [github.com/frederikbeimgraben/spezi:000033](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000033_whole-structure.md) | A structure spec has fixed sections | approved |
| [github.com/frederikbeimgraben/spezi:000034](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000034_mermaid-diagram.md) | The diagram is one Mermaid block of a fixed type | approved |
| [github.com/frederikbeimgraben/spezi:000035](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000035_elements-table.md) | Each element of the diagram has a row in the element table | approved |
| [github.com/frederikbeimgraben/spezi:000036](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000036_element-path.md) | An element names the code that holds it | approved |
| [github.com/frederikbeimgraben/spezi:000037](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000037_diagram-size.md) | A diagram has at most 25 elements | approved |
| [github.com/frederikbeimgraben/spezi:000038](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000038_diagram-follows-code.md) | A change of the structure changes the diagram | approved |
| [github.com/frederikbeimgraben/spezi:000039](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000039_structures-key.md) | A rule names the structures that it uses | approved |
| [github.com/frederikbeimgraben/spezi:000184](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000184_one-structure.md) | A structure spec shows one structure | approved |
| [github.com/frederikbeimgraben/spezi:000185](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000185_structure-in-one-spec.md) | One structure is in one structure spec | approved |
| [github.com/frederikbeimgraben/spezi:000186](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000186_binding-property.md) | A structure spec names the property that binds the code | approved |
| [github.com/frederikbeimgraben/spezi:000187](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000187_diagram-type.md) | The first line of the diagram names its type | approved |
| [github.com/frederikbeimgraben/spezi:000188](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000188_no-styles.md) | The diagram holds no styles | approved |
| [github.com/frederikbeimgraben/spezi:000189](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000189_row-name.md) | A row names one element with its name in the diagram | approved |
| [github.com/frederikbeimgraben/spezi:000190](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000190_row-for-each-element.md) | Each element of the diagram has a row | approved |
| [github.com/frederikbeimgraben/spezi:000191](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000191_meaning-sentence.md) | Meaning tells in one sentence what the element is | approved |
| [github.com/frederikbeimgraben/spezi:000192](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000192_path-exists.md) | The path of an element exists | approved |
| [github.com/frederikbeimgraben/spezi:000193](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000193_path-dash.md) | An element without code has the path - | approved |
| [github.com/frederikbeimgraben/spezi:000194](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000194_paths-in-implementation.md) | A structure spec lists its element paths in implementation | approved |
| [github.com/frederikbeimgraben/spezi:000195](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000195_diagram-shows-code.md) | A diagram shows the code as it is | approved |
| [github.com/frederikbeimgraben/spezi:000196](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000196_planned-structure.md) | A planned structure is a draft without implementation | approved |
| [github.com/frederikbeimgraben/spezi:000197](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000197_no-empty-structures.md) | A spec without a structure has no key structures | approved |
| [github.com/frederikbeimgraben/spezi:000198](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000198_structures-in-force.md) | Each entry of structures is in force | approved |
| [github.com/frederikbeimgraben/spezi:000041](.upstream/github.com/frederikbeimgraben/spezi/structures/specs/lifecycle/000041_status-life-cycle.md) | The status of a spec moves from draft to approved, replaced or removed | approved |
| [github.com/frederikbeimgraben/spezi:000040](.upstream/github.com/frederikbeimgraben/spezi/structures/specs/model/000040_spec-model.md) | A spec has a front matter, a body and links to other specs | approved |
| [github.com/frederikbeimgraben/spezi:000001](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000001_precedence.md) | A spec wins over other guidance | approved |
| [github.com/frederikbeimgraben/spezi:000002](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000002_spec-first.md) | A change request starts as a spec | approved |
| [github.com/frederikbeimgraben/spezi:000003](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000003_change-process.md) | A change goes through a pull request | approved |
| [github.com/frederikbeimgraben/spezi:000202](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000202_tell-the-owner.md) | An agent tells the owner when code and a spec do not agree | approved |
