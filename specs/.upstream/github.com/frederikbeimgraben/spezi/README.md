# Specs

The binding rules of this project. The kind folders of `specs/` hold the rules of the project, `specs/.upstream/` the rules of different repositories and `specs/.templates/` the templates. The command `spezi install` writes this file. Do not change it by hand (spec 000007).

A new spec starts with `spezi new <kind> <area>/<topic> <name> "<title>" --scope <path>` (spec 000008).

## Tree

```
specs/
  requirements/
    functional/
      cli/  add, agents, check, configure, init, install, list, lsp, mcp, migrate, new, output, program, questions, remove, resolve, search, settings, setup-ide, show, update
    non-functional/
      cli/  startup
  structures/
    specs/  lifecycle, model
  conventions/
    specs/  content, decisions, format, layout, protocols, references, structures
  workflow/
    kit/    migrations, release, tests
    specs/  process
  agents/
    work/  approval, questions
  decisions/
    cli/  devshell
  .upstream/
    github.com/frederikbeimgraben/spezi-functional/
    github.com/frederikbeimgraben/spezi-python/
```

## Index

| ID | Title | Status |
| --- | --- | --- |
| [000045](agents/work/approval/000045_one-spec-per-question.md) | An agent asks for the approval of one spec in one question | approved |
| [000046](agents/work/approval/000046_show-the-whole-spec.md) | An agent shows the whole spec for its approval | approved |
| [000043](agents/work/questions/000043_ask-each-detail.md) | An agent asks the user about each open detail | approved |
| [000044](agents/work/questions/000044_follow-the-spec.md) | To follow a spec is not an assumption | approved |
| [000345](agents/work/questions/000345_one-detail-per-question.md) | An agent asks about one detail in one question | approved |
| [000018](conventions/specs/content/000018_only-the-rule.md) | A spec contains only the rule | approved |
| [000019](conventions/specs/content/000019_one-thing.md) | One rule controls one thing | approved |
| [000020](conventions/specs/content/000020_examinable.md) | A rule can be examined | approved |
| [000021](conventions/specs/content/000021_must-and-must-not.md) | The rule text uses must and must not | approved |
| [000022](conventions/specs/content/000022_reason.md) | A rule gives its reason | approved |
| [000023](conventions/specs/content/000023_test.md) | A rule names its test | approved |
| [000024](conventions/specs/content/000024_current-rule.md) | A spec states the current rule | approved |
| [000025](conventions/specs/content/000025_ste.md) | A spec is written in ASD-STE100 | approved |
| [000026](conventions/specs/content/000026_product-terms.md) | Product terms stay as the product shows them | approved |
| [000097](conventions/specs/content/000097_present-tense-facts.md) | A fact in a rule is in the present tense | approved |
| [000098](conventions/specs/content/000098_short-keeps-reason.md) | A shorter version of a rule keeps the cause | approved |
| [000099](conventions/specs/content/000099_unit-tests-key.md) | The unit tests of a rule are in tests | approved |
| [000100](conventions/specs/content/000100_dates.md) | A spec shows a date only when the rule depends on it | approved |
| [000101](conventions/specs/content/000101_no-tickets.md) | A spec does not refer to tickets, pull requests or threads | approved |
| [000102](conventions/specs/content/000102_english.md) | A spec is in English | approved |
| [000103](conventions/specs/content/000103_instruction-length.md) | An instruction has at most 20 words | approved |
| [000104](conventions/specs/content/000104_description-length.md) | A description has at most 25 words | approved |
| [000105](conventions/specs/content/000105_active-voice.md) | A spec uses the active voice | approved |
| [000106](conventions/specs/content/000106_one-instruction.md) | One sentence holds one instruction | approved |
| [000107](conventions/specs/content/000107_one-word.md) | A spec uses one word for one thing | approved |
| [000108](conventions/specs/content/000108_no-ing.md) | A spec uses no -ing form as a noun or an adjective | approved |
| [000346](conventions/specs/content/000346_measurable-words.md) | A rule gives a value for a quality word | approved |
| [000042](conventions/specs/decisions/000042_whole-decision.md) | A decision spec has fixed sections | approved |
| [000109](conventions/specs/decisions/000109_one-decision.md) | A decision spec records one decision | approved |
| [000008](conventions/specs/format/000008_copy-the-template.md) | A new spec starts as a copy of the template | approved |
| [000009](conventions/specs/format/000009_front-matter.md) | A spec starts with a YAML front matter | approved |
| [000010](conventions/specs/format/000010_status.md) | The status shows the approval | approved |
| [000011](conventions/specs/format/000011_one-rule-per-file.md) | One file holds one rule | approved |
| [000012](conventions/specs/format/000012_rule-id.md) | The rule ID has kind, path and number | approved |
| [000013](conventions/specs/format/000013_unique-number.md) | The number is the identity of a rule | approved |
| [000014](conventions/specs/format/000014_moved-rule.md) | A moved rule keeps its number | approved |
| [000015](conventions/specs/format/000015_labels.md) | Labels in a rule are fixed | approved |
| [000016](conventions/specs/format/000016_file-name.md) | The file name is number and name | approved |
| [000017](conventions/specs/format/000017_spec-reference.md) | Code refers to a rule with (spec <number>) | approved |
| [000110](conventions/specs/format/000110_copy-with-new.md) | spezi new makes the copy of the template | approved |
| [000111](conventions/specs/format/000111_front-matter-block.md) | A spec starts with a front matter block | approved |
| [000112](conventions/specs/format/000112_valid-yaml.md) | The front matter is valid YAML | approved |
| [000113](conventions/specs/format/000113_no-other-keys.md) | The front matter has no other keys | approved |
| [000114](conventions/specs/format/000114_paths-exist.md) | Each path of the front matter exists | approved |
| [000115](conventions/specs/format/000115_no-body-metadata.md) | The body holds no metadata | approved |
| [000116](conventions/specs/format/000116_approval-in-words.md) | An agent sets approved only after the approval in words | approved |
| [000117](conventions/specs/format/000117_replaced-is-named.md) | A replaced rule is in replaces of a rule in force | approved |
| [000118](conventions/specs/format/000118_replaced-by-list.md) | replaced_by lists each rule that replaces the rule | approved |
| [000119](conventions/specs/format/000119_body-order.md) | The body has the title, the rule text and the labels | approved |
| [000120](conventions/specs/format/000120_no-other-headings.md) | A spec uses no other headings | approved |
| [000121](conventions/specs/format/000121_id-from-path.md) | The file does not hold the rule ID | approved |
| [000122](conventions/specs/format/000122_next-number.md) | A new rule gets the highest number plus one | approved |
| [000123](conventions/specs/format/000123_renumber-on-conflict.md) | The later pull request gives its specs new numbers | approved |
| [000124](conventions/specs/format/000124_never-reuse.md) | A number is never used again | approved |
| [000125](conventions/specs/format/000125_move-references.md) | A move changes every reference in the same pull request | removed |
| [000126](conventions/specs/format/000126_label-paragraph.md) | A label starts its own paragraph | approved |
| [000127](conventions/specs/format/000127_labels-last.md) | The labels come after the rule text and the sections | approved |
| [000128](conventions/specs/format/000128_reference-list.md) | One reference can hold a list of rules | approved |
| [000129](conventions/specs/format/000129_no-range.md) | A reference holds no range of numbers | approved |
| [000130](conventions/specs/format/000130_no-bare-number.md) | A Markdown file has no rule number outside a reference | approved |
| [000199](conventions/specs/format/000199_new-key-same-pr.md) | A new key of the front matter changes the model in the same pull request | approved |
| [000200](conventions/specs/format/000200_no-way-back.md) | A replaced or removed spec stays out of force | approved |
| [000201](conventions/specs/format/000201_comeback-new-spec.md) | A rule that comes back gets a new spec | approved |
| [000405](conventions/specs/format/000405_no-break-in-sentence.md) | A sentence in Markdown has no line break | approved |
| [000004](conventions/specs/layout/000004_tree.md) | The tree sorts by kind, then by area and topic | approved |
| [000005](conventions/specs/layout/000005_folder-names.md) | Folder names are lower case kebab case | approved |
| [000006](conventions/specs/layout/000006_one-place.md) | A rule is written in one place | approved |
| [000007](conventions/specs/layout/000007_index.md) | The index lists every rule | approved |
| [000051](conventions/specs/layout/000051_project-rules-only.md) | specs/ holds the rules of the project and the files of the kit | approved |
| [000131](conventions/specs/layout/000131_kind-order.md) | A rule goes to the first kind that applies | approved |
| [000132](conventions/specs/layout/000132_area-topic.md) | Below the kind folder are the area and the topic | approved |
| [000133](conventions/specs/layout/000133_topic-folder.md) | A rule is in the topic folder that it controls | approved |
| [000134](conventions/specs/layout/000134_owning-area.md) | A rule for two areas is in the area that owns the code | approved |
| [000135](conventions/specs/layout/000135_index-copies.md) | The index lists the rules of the copies | approved |
| [000136](conventions/specs/layout/000136_index-not-by-hand.md) | Nobody changes the index by hand | approved |
| [000137](conventions/specs/layout/000137_index-in-pr.md) | A pull request with a new rule updates the index | approved |
| [000027](conventions/specs/protocols/000027_whole-format.md) | A protocol spec has fixed sections | approved |
| [000028](conventions/specs/protocols/000028_schema-file.md) | A JSON format has a JSON Schema file beside its spec | approved |
| [000029](conventions/specs/protocols/000029_checked-example.md) | A protocol has a complete example | approved |
| [000030](conventions/specs/protocols/000030_breaking-change.md) | A change that breaks a format is a new protocol spec | approved |
| [000031](conventions/specs/protocols/000031_code-against-schema.md) | A test checks the output of the code against the schema | approved |
| [000032](conventions/specs/protocols/000032_protocols-key.md) | A rule names the formats that it uses | approved |
| [000138](conventions/specs/protocols/000138_one-format.md) | A protocol spec describes one format | approved |
| [000139](conventions/specs/protocols/000139_format-in-one-spec.md) | One format is in one protocol spec | approved |
| [000140](conventions/specs/protocols/000140_schema-dialect.md) | A schema uses JSON Schema 2020-12 | approved |
| [000141](conventions/specs/protocols/000141_schema-by-hand.md) | A person writes the schema file | approved |
| [000142](conventions/specs/protocols/000142_no-schema-for-other.md) | A format that is not JSON has no schema file | approved |
| [000143](conventions/specs/protocols/000143_schema-table.md) | A format that is not JSON has a table in Schema | approved |
| [000144](conventions/specs/protocols/000144_json-is-schema.md) | Each JSON file below protocols is a schema file | approved |
| [000145](conventions/specs/protocols/000145_example-matches-schema.md) | A JSON example matches its schema | approved |
| [000146](conventions/specs/protocols/000146_version-number.md) | The version of a format is a whole number from 1 | approved |
| [000147](conventions/specs/protocols/000147_compatible-in-place.md) | A compatible change keeps the spec and its version | approved |
| [000148](conventions/specs/protocols/000148_old-format-replaced.md) | The old format is replaced when the product drops it | approved |
| [000149](conventions/specs/protocols/000149_compatible-changes.md) | Only two changes of a format are compatible | approved |
| [000150](conventions/specs/protocols/000150_test-makes-format.md) | The test makes the format with the code | approved |
| [000151](conventions/specs/protocols/000151_test-reads-fixture.md) | The test of a read format validates its fixture | approved |
| [000152](conventions/specs/protocols/000152_no-empty-protocols.md) | A spec without a format has no key protocols | approved |
| [000153](conventions/specs/protocols/000153_protocols-in-force.md) | Each entry of protocols is in force | approved |
| [000047](conventions/specs/references/000047_foreign-reference.md) | A reference to a rule of a different repository names the repository | approved |
| [000048](conventions/specs/references/000048_upstream-copy.md) | The rules of a different repository are an unchanged copy | approved |
| [000049](conventions/specs/references/000049_upstream-applies.md) | Each rule of a different repository applies unless a project rule replaces it | approved |
| [000050](conventions/specs/references/000050_no-contradiction.md) | A rule of the project does not contradict a rule of a different repository | approved |
| [000082](conventions/specs/references/000082_lock-file.md) | spezi.lock holds the commit and the hash of each copy | approved |
| [000092](conventions/specs/references/000092_transitive-copy.md) | A copy brings the upstreams of its repository | approved |
| [000154](conventions/specs/references/000154_same-repo-number.md) | A reference to a rule of the same repository is the number | approved |
| [000155](conventions/specs/references/000155_short-form.md) | Code, front matter and spec text use the short form | approved |
| [000156](conventions/specs/references/000156_reference-in-force.md) | A reference names a rule in force | approved |
| [000157](conventions/specs/references/000157_include-limits.md) | include limits the copy to its folders | approved |
| [000158](conventions/specs/references/000158_include-folder-form.md) | A folder of include is a path of kebab-case folders | approved |
| [000159](conventions/specs/references/000159_own-left-out.md) | A copy leaves out the own folders of its repository | approved |
| [000160](conventions/specs/references/000160_include-wins.md) | include wins over own | approved |
| [000161](conventions/specs/references/000161_no-hidden-folders.md) | A copy leaves out the hidden folders | approved |
| [000162](conventions/specs/references/000162_migrated-copy.md) | A copy of an older kit holds the migrated rules | approved |
| [000163](conventions/specs/references/000163_copy-not-by-hand.md) | Nobody changes a file of a copy by hand | approved |
| [000164](conventions/specs/references/000164_copy-commands.md) | Only these commands change a copy | approved |
| [000165](conventions/specs/references/000165_gitattributes-line.md) | gitattributes keeps the line ends of the copies | approved |
| [000166](conventions/specs/references/000166_install-adds-line.md) | spezi install adds the line to gitattributes | approved |
| [000167](conventions/specs/references/000167_keep-line.md) | No command removes the line of gitattributes | approved |
| [000168](conventions/specs/references/000168_replace-upstream-rule.md) | A project rule replaces a rule of a copy that must not apply | approved |
| [000169](conventions/specs/references/000169_drop-with-decision.md) | A decision spec drops a rule of a copy | approved |
| [000170](conventions/specs/references/000170_no-reference-to-replaced.md) | A reference does not point to a replaced rule | approved |
| [000171](conventions/specs/references/000171_report-contradiction.md) | An agent reports a contradiction to the owner | approved |
| [000172](conventions/specs/references/000172_ref-form.md) | ref names a tag, a branch or a commit | approved |
| [000173](conventions/specs/references/000173_lock-writers.md) | Only six commands write spezi.lock | approved |
| [000174](conventions/specs/references/000174_lock-not-by-hand.md) | Nobody changes spezi.lock by hand | approved |
| [000175](conventions/specs/references/000175_lock-check.md) | spezi check finds a lock that does not agree | approved |
| [000176](conventions/specs/references/000176_transitive-cases.md) | Each repository of transitive gets a copy or a skip | approved |
| [000177](conventions/specs/references/000177_direct-copy-lock.md) | The copy of a direct upstream holds its spezi.lock | approved |
| [000178](conventions/specs/references/000178_transitive-no-lock.md) | The copy of a transitive upstream holds no spezi.lock | approved |
| [000179](conventions/specs/references/000179_include-union.md) | One commit of a transitive upstream gives the union of include | approved |
| [000180](conventions/specs/references/000180_commit-conflict.md) | Two commits of a transitive upstream are an error | approved |
| [000181](conventions/specs/references/000181_direct-table-wins.md) | A direct table removes the conflict of two commits | approved |
| [000182](conventions/specs/references/000182_transitive-same-rules.md) | A copy of a transitive upstream follows the copy rules | approved |
| [000183](conventions/specs/references/000183_transitive-commands.md) | Only init, add and update change transitive | approved |
| [000033](conventions/specs/structures/000033_whole-structure.md) | A structure spec has fixed sections | approved |
| [000034](conventions/specs/structures/000034_mermaid-diagram.md) | The diagram is one Mermaid block of a fixed type | approved |
| [000035](conventions/specs/structures/000035_elements-table.md) | Each element of the diagram has a row in the element table | approved |
| [000036](conventions/specs/structures/000036_element-path.md) | An element names the code that holds it | approved |
| [000037](conventions/specs/structures/000037_diagram-size.md) | A diagram has at most 25 elements | approved |
| [000038](conventions/specs/structures/000038_diagram-follows-code.md) | A change of the structure changes the diagram | approved |
| [000039](conventions/specs/structures/000039_structures-key.md) | A rule names the structures that it uses | approved |
| [000184](conventions/specs/structures/000184_one-structure.md) | A structure spec shows one structure | approved |
| [000185](conventions/specs/structures/000185_structure-in-one-spec.md) | One structure is in one structure spec | approved |
| [000186](conventions/specs/structures/000186_binding-property.md) | A structure spec names the property that binds the code | approved |
| [000187](conventions/specs/structures/000187_diagram-type.md) | The first line of the diagram names its type | approved |
| [000188](conventions/specs/structures/000188_no-styles.md) | The diagram holds no styles | approved |
| [000189](conventions/specs/structures/000189_row-name.md) | A row names one element with its name in the diagram | approved |
| [000190](conventions/specs/structures/000190_row-for-each-element.md) | Each element of the diagram has a row | approved |
| [000191](conventions/specs/structures/000191_meaning-sentence.md) | Meaning tells in one sentence what the element is | approved |
| [000192](conventions/specs/structures/000192_path-exists.md) | The path of an element exists | approved |
| [000193](conventions/specs/structures/000193_path-dash.md) | An element without code has the path - | approved |
| [000194](conventions/specs/structures/000194_paths-in-implementation.md) | A structure spec lists its element paths in implementation | approved |
| [000195](conventions/specs/structures/000195_diagram-shows-code.md) | A diagram shows the code as it is | approved |
| [000196](conventions/specs/structures/000196_planned-structure.md) | A planned structure is a draft without implementation | approved |
| [000197](conventions/specs/structures/000197_no-empty-structures.md) | A spec without a structure has no key structures | approved |
| [000198](conventions/specs/structures/000198_structures-in-force.md) | Each entry of structures is in force | approved |
| [000369](decisions/cli/devshell/000369_no-flake.md) | spezi writes no flake | approved |
| [000068](requirements/functional/cli/add/000068_add-copy.md) | spezi add adds the copy of a different repository | approved |
| [000303](requirements/functional/cli/add/000303_default-ref.md) | Without a ref, spezi add takes the highest version | approved |
| [000304](requirements/functional/cli/add/000304_repo-name.md) | A repository name has a host and one or more groups | approved |
| [000305](requirements/functional/cli/add/000305_add-include.md) | spezi add copies only the chosen folders | approved |
| [000306](requirements/functional/cli/add/000306_include-no-nested.md) | include holds no folder below a different folder of include | approved |
| [000307](requirements/functional/cli/add/000307_add-stops.md) | spezi add stops for a known repository or a missing folder | approved |
| [000308](requirements/functional/cli/add/000308_add-transitive.md) | spezi add copies the chosen transitive upstreams | approved |
| [000381](requirements/functional/cli/add/000381_known-repositories.md) | The kit lists the known repositories in repositories/ | approved |
| [000387](requirements/functional/cli/add/000387_add-message.md) | spezi add names the repository in its message | approved |
| [000396](requirements/functional/cli/add/000396_no-self-copy.md) | A project does not copy itself | approved |
| [000079](requirements/functional/cli/agents/000079_agents-file.md) | spezi writes the rules for agents to AGENTS.md | approved |
| [000271](requirements/functional/cli/agents/000271_block-markers.md) | The block starts and ends with a marker line | approved |
| [000272](requirements/functional/cli/agents/000272_block-content.md) | The block holds the approved A and W rules | approved |
| [000273](requirements/functional/cli/agents/000273_block-keeps-text.md) | The text around the block stays | approved |
| [000274](requirements/functional/cli/agents/000274_block-current.md) | spezi check finds a block that is not current | approved |
| [000275](requirements/functional/cli/agents/000275_claude-file.md) | spezi init writes CLAUDE.md | approved |
| [000276](requirements/functional/cli/agents/000276_claude-file-kept.md) | spezi init keeps a CLAUDE.md without the import | approved |
| [000277](requirements/functional/cli/agents/000277_old-markers.md) | A migration gives an old block the new markers | approved |
| [000354](requirements/functional/cli/agents/000354_block-markers-broken.md) | spezi stops at broken block markers | approved |
| [000065](requirements/functional/cli/check/000065_check-specs.md) | spezi check checks the specs | approved |
| [000093](requirements/functional/cli/check/000093_check-ste.md) | spezi check checks the rules of ASD-STE100 | approved |
| [000094](requirements/functional/cli/check/000094_own-references.md) | spezi check finds a reference to a rule of own in a file for projects | approved |
| [000209](requirements/functional/cli/check/000209_check-copies-agree.md) | spezi check checks the settings, the lock and the copies | approved |
| [000210](requirements/functional/cli/check/000210_check-references.md) | spezi check checks each reference to a rule | approved |
| [000211](requirements/functional/cli/check/000211_check-unreadable-copy.md) | spezi check reports a rule of a copy that it cannot read | approved |
| [000212](requirements/functional/cli/check/000212_check-copy-conventions.md) | spezi check runs no convention check on a copy | approved |
| [000213](requirements/functional/cli/check/000213_check-line-order.md) | spezi check prints the errors before the warnings | approved |
| [000214](requirements/functional/cli/check/000214_check-count-line.md) | The last line of spezi check counts the rules and the findings | approved |
| [000215](requirements/functional/cli/check/000215_check-error-line.md) | An error line names the path and the line | approved |
| [000216](requirements/functional/cli/check/000216_check-path-line.md) | An error of a folder names only the path | approved |
| [000217](requirements/functional/cli/check/000217_check-exit-code.md) | spezi check exits with 1 for an error | approved |
| [000218](requirements/functional/cli/check/000218_check-no-write.md) | spezi check changes no file | approved |
| [000219](requirements/functional/cli/check/000219_check-offline.md) | spezi check needs no network | approved |
| [000338](requirements/functional/cli/check/000338_ste-not-copies.md) | The check of ASD-STE100 skips the copies | approved |
| [000339](requirements/functional/cli/check/000339_ste-switch.md) | ste = false turns off the check of ASD-STE100 | approved |
| [000340](requirements/functional/cli/check/000340_ste-prose.md) | The check of ASD-STE100 reads only the prose | approved |
| [000341](requirements/functional/cli/check/000341_ste-words.md) | A word and a sentence have fixed limits | approved |
| [000342](requirements/functional/cli/check/000342_ste-lists.md) | The word lists come from the reference skill | approved |
| [000343](requirements/functional/cli/check/000343_ste-warning-line.md) | A warning line names the path and the line | approved |
| [000344](requirements/functional/cli/check/000344_ste-exit-code.md) | A warning does not change the exit code | approved |
| [000356](requirements/functional/cli/check/000356_skill-replaced-hint.md) | spezi check tells to run spezi install for a replaced rule in a skill | approved |
| [000385](requirements/functional/cli/check/000385_check-without-git.md) | Without git, spezi check reads all Markdown files | approved |
| [000400](requirements/functional/cli/check/000400_check-test-function.md) | spezi check finds each test function | approved |
| [000406](requirements/functional/cli/check/000406_skip-submodules.md) | spezi check skips a nested git repository | approved |
| [000407](requirements/functional/cli/check/000407_reference-at-ref.md) | spezi check checks a reference at a ref | approved |
| [000086](requirements/functional/cli/configure/000086_configure.md) | spezi configure changes the settings in spezi.toml | approved |
| [000264](requirements/functional/cli/configure/000264_menu-loop.md) | The menu comes back after each item | approved |
| [000265](requirements/functional/cli/configure/000265_menu-save.md) | save writes spezi.toml when the settings are correct | approved |
| [000266](requirements/functional/cli/configure/000266_menu-discard.md) | discard and Ctrl+C stop without a change | approved |
| [000267](requirements/functional/cli/configure/000267_configure-key.md) | spezi configure sets one key without questions | approved |
| [000268](requirements/functional/cli/configure/000268_configure-bad-value.md) | spezi configure stops for a bad key or value | approved |
| [000269](requirements/functional/cli/configure/000269_configure-no-terminal.md) | spezi configure needs a terminal or a key | approved |
| [000270](requirements/functional/cli/configure/000270_configure-keeps-text.md) | spezi configure keeps the other text of spezi.toml | approved |
| [000391](requirements/functional/cli/configure/000391_empty-checklist.md) | The menu asks no checklist without choices | approved |
| [000066](requirements/functional/cli/init/000066_install-kit.md) | spezi init adds the kit to a project | approved |
| [000283](requirements/functional/cli/init/000283_init-ci.md) | The CI job runs spezi check | approved |
| [000284](requirements/functional/cli/init/000284_init-devshell.md) | spezi init gives the project a devShell | replaced |
| [000285](requirements/functional/cli/init/000285_flake-input.md) | The flake input spezi names the commit of the lock | approved |
| [000286](requirements/functional/cli/init/000286_flake-no-follows.md) | The input spezi does not follow nixpkgs | replaced |
| [000287](requirements/functional/cli/init/000287_init-forge.md) | spezi init proposes the forge of the remote | approved |
| [000288](requirements/functional/cli/init/000288_init-stops.md) | spezi init stops in six cases | approved |
| [000360](requirements/functional/cli/init/000360_init-keeps-files.md) | spezi init keeps the files that exist | approved |
| [000362](requirements/functional/cli/init/000362_init-error-restores.md) | An error of spezi init after Run? restores the project | approved |
| [000370](requirements/functional/cli/init/000370_init-flake-hints.md) | spezi init shows how to add the devShell | approved |
| [000397](requirements/functional/cli/init/000397_init-subfolder.md) | spezi init below the root of git turns the CI job off | approved |
| [000083](requirements/functional/cli/install/000083_install.md) | spezi install brings a project to the state of its settings | approved |
| [000289](requirements/functional/cli/install/000289_transitive-hints.md) | spezi install tells each new and each changed transitive upstream | approved |
| [000290](requirements/functional/cli/install/000290_mcp-json-stop.md) | spezi install stops for a broken .mcp.json | approved |
| [000291](requirements/functional/cli/install/000291_install-offline.md) | spezi install of a current project needs no network | approved |
| [000292](requirements/functional/cli/install/000292_end-steps.md) | Five commands end with the steps of spezi install | approved |
| [000293](requirements/functional/cli/install/000293_older-program.md) | An older program stops the command | replaced |
| [000355](requirements/functional/cli/install/000355_skills-resolve-replaced.md) | A skill names the project rule in place of a rule that it replaces | approved |
| [000377](requirements/functional/cli/install/000377_start-command.md) | The entries of the servers use the way the program started | approved |
| [000398](requirements/functional/cli/install/000398_kit-files-from-git.md) | A program without the kit files loads them from the kit repository | approved |
| [000072](requirements/functional/cli/list/000072_list-specs.md) | spezi list prints every rule | approved |
| [000227](requirements/functional/cli/list/000227_list-kind.md) | spezi list with a kind prints only this kind | approved |
| [000228](requirements/functional/cli/list/000228_list-unknown-kind.md) | spezi list stops for an unknown kind | approved |
| [000229](requirements/functional/cli/list/000229_list-line.md) | A line of spezi list has four columns | approved |
| [000230](requirements/functional/cli/list/000230_list-mcp-kind.md) | The MCP tool list takes an optional kind | approved |
| [000088](requirements/functional/cli/lsp/000088_language-server.md) | spezi lsp runs the language server | approved |
| [000322](requirements/functional/cli/lsp/000322_lsp-diagnostics.md) | The language server shows each finding of the check | approved |
| [000323](requirements/functional/cli/lsp/000323_lsp-line-one.md) | A finding without a line goes to line 1 | approved |
| [000324](requirements/functional/cli/lsp/000324_lsp-check-times.md) | The language server checks at three times | approved |
| [000325](requirements/functional/cli/lsp/000325_lsp-reference.md) | A reference in the editor is a rule ID or a spec reference | approved |
| [000326](requirements/functional/cli/lsp/000326_lsp-hover.md) | The hover shows the rule | approved |
| [000327](requirements/functional/cli/lsp/000327_lsp-definition.md) | The definition opens the spec | approved |
| [000328](requirements/functional/cli/lsp/000328_lsp-range.md) | The hover marks only the rule ID | approved |
| [000329](requirements/functional/cli/lsp/000329_lsp-no-write.md) | The language server writes no file | approved |
| [000392](requirements/functional/cli/lsp/000392_lsp-not-initialized.md) | The language server answers a request before initialize with -32002 | approved |
| [000393](requirements/functional/cli/lsp/000393_lsp-files-only.md) | The language server checks only documents that are files | approved |
| [000074](requirements/functional/cli/mcp/000074_mcp-server.md) | spezi mcp runs the MCP server | approved |
| [000233](requirements/functional/cli/mcp/000233_mcp-same-result.md) | An MCP tool gives the result of its command | approved |
| [000234](requirements/functional/cli/mcp/000234_mcp-configure.md) | The MCP tool configure takes a key and a value | approved |
| [000235](requirements/functional/cli/mcp/000235_mcp-read-only-tools.md) | Five MCP tools write no file | approved |
| [000236](requirements/functional/cli/mcp/000236_mcp-plain.md) | The MCP server returns plain text | approved |
| [000359](requirements/functional/cli/mcp/000359_mcp-one-write.md) | The MCP server runs one writing tool at a time | approved |
| [000394](requirements/functional/cli/mcp/000394_mcp-bad-line.md) | The MCP server answers a line that is not a message | approved |
| [000395](requirements/functional/cli/mcp/000395_mcp-version.md) | The MCP server gives the version of the program | approved |
| [000081](requirements/functional/cli/migrate/000081_migrations.md) | spezi migrates a project and its copies to a new kit | approved |
| [000278](requirements/functional/cli/migrate/000278_migration-once.md) | A migration changes only the old format | approved |
| [000279](requirements/functional/cli/migrate/000279_migration-order.md) | A command runs each migration that a ref does not hold | approved |
| [000280](requirements/functional/cli/migrate/000280_old-name.md) | The command reads the files of the old name | approved |
| [000281](requirements/functional/cli/migrate/000281_newer-kit.md) | A copy that needs a newer kit stops the command | approved |
| [000282](requirements/functional/cli/migrate/000282_migrated-line.md) | Each migration that changed a file gives one line | approved |
| [000069](requirements/functional/cli/new/000069_new-spec.md) | spezi new makes a new spec from its template | approved |
| [000220](requirements/functional/cli/new/000220_new-number.md) | spezi new gives the next free number | approved |
| [000221](requirements/functional/cli/new/000221_new-keys.md) | spezi new fills the front matter | approved |
| [000222](requirements/functional/cli/new/000222_new-scope.md) | spezi new needs a scope that exists | approved |
| [000223](requirements/functional/cli/new/000223_new-owner.md) | spezi new takes the owner from the option or from git | approved |
| [000224](requirements/functional/cli/new/000224_new-schema.md) | spezi new writes a schema for a JSON protocol | approved |
| [000225](requirements/functional/cli/new/000225_new-mcp-scope.md) | The MCP tool new takes the scope as a list | approved |
| [000076](requirements/functional/cli/output/000076_formatted-output.md) | spezi formats its output for a terminal | approved |
| [000077](requirements/functional/cli/output/000077_changed-files.md) | spezi lists the files that a command changes | approved |
| [000080](requirements/functional/cli/output/000080_json-output.md) | spezi prints its data as JSON | approved |
| [000237](requirements/functional/cli/output/000237_count-line-color.md) | The color of the count line tells the result | approved |
| [000238](requirements/functional/cli/output/000238_raw-plain.md) | Raw output is plain text | approved |
| [000239](requirements/functional/cli/output/000239_help-color.md) | The help has color | approved |
| [000240](requirements/functional/cli/output/000240_help-plain.md) | The help has color only on a terminal | approved |
| [000241](requirements/functional/cli/output/000241_list-place.md) | The list of files comes before the report of the check | approved |
| [000242](requirements/functional/cli/output/000242_list-sorted-relative.md) | The list of files is sorted by relative path | approved |
| [000243](requirements/functional/cli/output/000243_record-each-write.md) | Each write of a file goes to the list | approved |
| [000244](requirements/functional/cli/output/000244_same-content.md) | A write with the same content is no change | approved |
| [000245](requirements/functional/cli/output/000245_copied-folder.md) | A copied folder lists only its changed files | approved |
| [000246](requirements/functional/cli/output/000246_mcp-changed.md) | The MCP tools return the list of files | approved |
| [000247](requirements/functional/cli/output/000247_raw-json.md) | --json and --raw do not go together | approved |
| [000248](requirements/functional/cli/output/000248_rule-object.md) | A rule object has five keys | approved |
| [000249](requirements/functional/cli/output/000249_error-object.md) | An error object has four keys | approved |
| [000250](requirements/functional/cli/output/000250_changed-object.md) | An object of changed has a mark and a path | approved |
| [000251](requirements/functional/cli/output/000251_json-stop.md) | A stop with --json gives an error object | approved |
| [000252](requirements/functional/cli/output/000252_json-path.md) | A path in JSON is relative | approved |
| [000365](requirements/functional/cli/output/000365_interrupted.md) | Ctrl+C outside a question stops with the line interrupted | approved |
| [000366](requirements/functional/cli/output/000366_system-error.md) | An error of the system stops with one line | approved |
| [000378](requirements/functional/cli/output/000378_line-endings.md) | A write keeps the line endings of the file | approved |
| [000380](requirements/functional/cli/output/000380_spinner.md) | A spinner shows each network step of git | approved |
| [000382](requirements/functional/cli/output/000382_error-blocks.md) | An error or a warning on a terminal is a block with the message first | approved |
| [000389](requirements/functional/cli/output/000389_no-line-break.md) | The program does not break a long line | approved |
| [000390](requirements/functional/cli/output/000390_unknown-character.md) | A character that the output cannot encode becomes ? | approved |
| [000403](requirements/functional/cli/output/000403_rule-in-message.md) | A message names a rule that the project can read | approved |
| [000404](requirements/functional/cli/output/000404_rule-at-end.md) | A message names its rule at the end | approved |
| [000371](requirements/functional/cli/program/000371_readable-commits.md) | update and add take only commits that this program can read | approved |
| [000372](requirements/functional/cli/program/000372_newer-commit-hint.md) | update and add show the newer commit that they do not take | approved |
| [000373](requirements/functional/cli/program/000373_given-ref-stops.md) | A given ref that this program cannot read stops the command | approved |
| [000374](requirements/functional/cli/program/000374_unknown-own-commit.md) | A program without its own commit has no limit | approved |
| [000375](requirements/functional/cli/program/000375_older-program-stops.md) | A program older than the kit of the project stops the command | approved |
| [000383](requirements/functional/cli/program/000383_outside-a-project.md) | A command outside a project stops | approved |
| [000384](requirements/functional/cli/program/000384_git-never-asks.md) | Git never asks for a user name or a password | approved |
| [000399](requirements/functional/cli/program/000399_version-option.md) | spezi --version shows the version of the program | approved |
| [000085](requirements/functional/cli/questions/000085_questions.md) | init, add and update ask questions on a terminal | approved |
| [000311](requirements/functional/cli/questions/000311_show-proposal.md) | Each question shows its proposal | approved |
| [000312](requirements/functional/cli/questions/000312_argument-wins.md) | A value of the command line replaces its question | approved |
| [000313](requirements/functional/cli/questions/000313_no-terminal.md) | Without a terminal, each question takes its proposal | approved |
| [000314](requirements/functional/cli/questions/000314_risk-stops.md) | A question with a risk stops a command without a terminal | approved |
| [000315](requirements/functional/cli/questions/000315_ctrl-c.md) | Ctrl+C or Ctrl+D stops the questions with an error | approved |
| [000316](requirements/functional/cli/questions/000316_init-questions.md) | The questions of spezi init | approved |
| [000317](requirements/functional/cli/questions/000317_add-questions.md) | The questions of spezi add | approved |
| [000318](requirements/functional/cli/questions/000318_update-questions.md) | The questions of spezi update | approved |
| [000319](requirements/functional/cli/questions/000319_run-question.md) | spezi init asks Run? before the copy | approved |
| [000320](requirements/functional/cli/questions/000320_run-summary.md) | The summary shows the answers or the changes | approved |
| [000321](requirements/functional/cli/questions/000321_init-no-write-before-run.md) | spezi init writes no file before Run? | approved |
| [000349](requirements/functional/cli/questions/000349_trial-run.md) | spezi update and spezi add run first in a temporary copy | approved |
| [000350](requirements/functional/cli/questions/000350_one-run-question.md) | spezi update and spezi add ask Run? one time | approved |
| [000351](requirements/functional/cli/questions/000351_nothing-to-update.md) | spezi update without a change does not ask Run? | approved |
| [000352](requirements/functional/cli/questions/000352_summary-repositories.md) | The summary gives one part for each repository | approved |
| [000353](requirements/functional/cli/questions/000353_summary-files.md) | The summary lists the changed files outside the copies | approved |
| [000361](requirements/functional/cli/questions/000361_own-folders-unticked.md) | The folder checklist shows the own folders unticked | approved |
| [000363](requirements/functional/cli/questions/000363_ask-before-write.md) | init and setup-ide ask each question before they change a file | approved |
| [000367](requirements/functional/cli/questions/000367_init-trial.md) | spezi init runs first in a temporary copy | approved |
| [000368](requirements/functional/cli/questions/000368_init-summary.md) | The summary of spezi init shows a table of the answers | approved |
| [000386](requirements/functional/cli/questions/000386_conflict-in-trial-run.md) | A conflict in the trial run stops before Run? | approved |
| [000087](requirements/functional/cli/remove/000087_remove.md) | spezi remove removes the copy of a different repository | approved |
| [000309](requirements/functional/cli/remove/000309_remove-keeps-lines.md) | spezi remove keeps the other lines of spezi.toml | approved |
| [000310](requirements/functional/cli/remove/000310_remove-stops.md) | spezi remove stops for the kit and for an unknown repository | approved |
| [000364](requirements/functional/cli/remove/000364_remove-error-restores.md) | An error of spezi remove or spezi configure restores the project | approved |
| [000070](requirements/functional/cli/resolve/000070_resolve-id.md) | spezi resolve prints the path of a rule | approved |
| [000226](requirements/functional/cli/resolve/000226_unknown-id.md) | resolve and show stop for an unknown ID | approved |
| [000073](requirements/functional/cli/search/000073_search-specs.md) | spezi search finds rules by a text | approved |
| [000231](requirements/functional/cli/search/000231_search-case.md) | spezi search ignores the case | approved |
| [000232](requirements/functional/cli/search/000232_queries-no-write.md) | A query writes no file | approved |
| [000078](requirements/functional/cli/settings/000078_settings.md) | spezi.toml holds the settings of the spezi command | approved |
| [000084](requirements/functional/cli/settings/000084_feature-switches.md) | spezi.toml switches the optional parts of the kit on and off | approved |
| [000253](requirements/functional/cli/settings/000253_template-no-comment.md) | The template of spezi.toml has no comment | approved |
| [000254](requirements/functional/cli/settings/000254_old-comments.md) | A migration removes the comments of an old template | approved |
| [000255](requirements/functional/cli/settings/000255_bad-settings.md) | A bad setting stops each command | approved |
| [000256](requirements/functional/cli/settings/000256_no-switch.md) | The index, the copies and the templates have no switch | approved |
| [000257](requirements/functional/cli/settings/000257_write-only-on.md) | A command writes only the parts that are on | approved |
| [000258](requirements/functional/cli/settings/000258_remove-off.md) | spezi install removes the parts that are off | approved |
| [000259](requirements/functional/cli/settings/000259_flake-off.md) | spezi update keeps flake.nix when flake is off | replaced |
| [000260](requirements/functional/cli/settings/000260_ci-off.md) | With ci off, a command ignores the GitLab file | approved |
| [000261](requirements/functional/cli/settings/000261_agents-off.md) | With agents off, spezi check skips the block | approved |
| [000262](requirements/functional/cli/settings/000262_claude-needs-agents.md) | claude needs agents | approved |
| [000263](requirements/functional/cli/settings/000263_bad-switch.md) | An unknown switch is an error | approved |
| [000089](requirements/functional/cli/setup-ide/000089_setup-ide.md) | spezi setup-ide adds the language server to Zed or VS Code | approved |
| [000330](requirements/functional/cli/setup-ide/000330_ide-start.md) | The extension starts spezi lsp | approved |
| [000331](requirements/functional/cli/setup-ide/000331_server-json.md) | server.json holds the program and the suffixes | approved |
| [000332](requirements/functional/cli/setup-ide/000332_zed-languages.md) | Each suffix has its Zed language | approved |
| [000333](requirements/functional/cli/setup-ide/000333_ide-rewrite.md) | spezi setup-ide writes the whole folder again | approved |
| [000334](requirements/functional/cli/setup-ide/000334_ide-gitignore.md) | The editor folder goes to .gitignore | approved |
| [000335](requirements/functional/cli/setup-ide/000335_code-install.md) | spezi setup-ide code offers to install the extension | approved |
| [000336](requirements/functional/cli/setup-ide/000336_zed-install.md) | spezi setup-ide zed tells how to install the extension | approved |
| [000337](requirements/functional/cli/setup-ide/000337_no-vsix.md) | spezi setup-ide code stops without spezi.vsix | approved |
| [000388](requirements/functional/cli/setup-ide/000388_folder-mode.md) | The folder of an editor extension has the mode of a new folder | approved |
| [000071](requirements/functional/cli/show/000071_show-spec.md) | spezi show prints the full text of a spec | approved |
| [000067](requirements/functional/cli/update/000067_update-copy.md) | spezi update resolves the refs again and replaces the copies | approved |
| [000294](requirements/functional/cli/update/000294_update-include.md) | spezi update keeps include | approved |
| [000295](requirements/functional/cli/update/000295_update-message.md) | spezi update gives one line for each repository | approved |
| [000296](requirements/functional/cli/update/000296_update-transitive-lines.md) | spezi update gives one line for each transitive upstream | approved |
| [000297](requirements/functional/cli/update/000297_update-transitive.md) | spezi update follows the new lock of a direct upstream | approved |
| [000298](requirements/functional/cli/update/000298_update-kit-files.md) | spezi update of the kit replaces the kit files | approved |
| [000299](requirements/functional/cli/update/000299_update-ide.md) | spezi update writes the editor folders again | approved |
| [000300](requirements/functional/cli/update/000300_update-flake.md) | spezi update tells to set the flake input to the new commit | approved |
| [000301](requirements/functional/cli/update/000301_update-shell-hint.md) | spezi update tells to load the devShell again | replaced |
| [000302](requirements/functional/cli/update/000302_update-stops.md) | spezi update stops in four cases | approved |
| [000357](requirements/functional/cli/update/000357_trial-links.md) | The trial copy holds the content behind a link | approved |
| [000358](requirements/functional/cli/update/000358_write-error-rollback.md) | A write error after Run? restores the project | approved |
| [000379](requirements/functional/cli/update/000379_bad-ref.md) | A ref that git cannot fetch gives one error line | approved |
| [000095](requirements/non-functional/cli/startup/000095_load-only-needed-libraries.md) | A command loads only the libraries that it needs | approved |
| [000041](structures/specs/lifecycle/000041_status-life-cycle.md) | The status of a spec moves from draft to approved, replaced or removed | approved |
| [000040](structures/specs/model/000040_spec-model.md) | A spec has a front matter, a body and links to other specs | approved |
| [000090](workflow/kit/migrations/000090_migration-ci.md) | The CI migrates demo projects from each migration | approved |
| [000203](workflow/kit/migrations/000203_start-commits.md) | The start commits come from the migrations | approved |
| [000204](workflow/kit/migrations/000204_install-twice.md) | A migrated demo installs two times | approved |
| [000402](workflow/kit/migrations/000402_update-demo.md) | A demo from init updates with --yes | approved |
| [000091](workflow/kit/release/000091_release-workflow.md) | A tag publishes the package and the binaries | approved |
| [000205](workflow/kit/release/000205_pr-builds-only.md) | A pull request builds and tests the release | approved |
| [000206](workflow/kit/release/000206_publish-after-binaries.md) | The release publishes only after the binaries, the wheel and the tests pass | approved |
| [000207](workflow/kit/release/000207_version-from-git.md) | The version comes from the git tag | approved |
| [000208](workflow/kit/release/000208_flake-version.md) | The flake sets the version from the commit | approved |
| [000376](workflow/kit/release/000376_own-commit.md) | Each build of the program knows its own commit | approved |
| [000401](workflow/kit/release/000401_run-in-empty-project.md) | Each built program runs in an empty project | approved |
| [000096](workflow/kit/tests/000096_parallel-tests.md) | The tests of the kit run in parallel | approved |
| [000347](workflow/kit/tests/000347_xdist-in-shell.md) | The development shell has pytest-xdist | approved |
| [000348](workflow/kit/tests/000348_test-isolation.md) | A test uses only its own files | approved |
| [000001](workflow/specs/process/000001_precedence.md) | A spec wins over other guidance | approved |
| [000002](workflow/specs/process/000002_spec-first.md) | A change request starts as a spec | approved |
| [000003](workflow/specs/process/000003_change-process.md) | A change goes through a pull request | approved |
| [000202](workflow/specs/process/000202_tell-the-owner.md) | An agent tells the owner when code and a spec do not agree | approved |

## Upstream

The rules of different repositories that apply to this project (spec 000049).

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
| [github.com/frederikbeimgraben/spezi-python:000003](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/docs/000003_docstrings.md) | Each module, class and function has a docstring | approved |
| [github.com/frederikbeimgraben/spezi-python:000022](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/docs/000022_no-body-comments.md) | A function body holds no comment | approved |
| [github.com/frederikbeimgraben/spezi-python:000011](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/errors/000011_base-exception.md) | A Python package has one base exception class | approved |
| [github.com/frederikbeimgraben/spezi-python:000012](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/errors/000012_entry-point-catch.md) | The entry point catches only three exceptions | approved |
| [github.com/frederikbeimgraben/spezi-python:000034](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/errors/000034_exception-subclass.md) | Each exception class of a package is a subclass of its base exception | approved |
| [github.com/frederikbeimgraben/spezi-python:000004](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000004_python-means.md) | Python code binds a local once | approved |
| [github.com/frederikbeimgraben/spezi-python:000023](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000023_no-mutation-means.md) | Python code changes no value in place | approved |
| [github.com/frederikbeimgraben/spezi-python:000024](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000024_comprehension-means.md) | Python code builds a value with a comprehension | approved |
| [github.com/frederikbeimgraben/spezi-python:000025](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000025_assert-never.md) | A match that the type checker cannot see as exhaustive ends with assert_never | approved |
| [github.com/frederikbeimgraben/spezi-python:000026](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000026_frozen-dataclass.md) | A Python data type is a frozen dataclass with slots | approved |
| [github.com/frederikbeimgraben/spezi-python:000027](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000027_immutable-field-types.md) | A collection field has the type tuple, frozenset or Mapping | approved |
| [github.com/frederikbeimgraben/spezi-python:000005](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000005_ruff-clean.md) | ruff reports no warning | approved |
| [github.com/frederikbeimgraben/spezi-python:000006](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000006_ruff-format.md) | ruff format changes nothing | approved |
| [github.com/frederikbeimgraben/spezi-python:000028](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000028_ruff-rules.md) | The rule selection of ruff holds these rules | approved |
| [github.com/frederikbeimgraben/spezi-python:000029](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000029_explicit-selection.md) | The rule selection of ruff is an explicit list | approved |
| [github.com/frederikbeimgraben/spezi-python:000030](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000030_noqa.md) | Code turns off a ruff rule only when it cannot obey it | approved |
| [github.com/frederikbeimgraben/spezi-python:000017](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/naming/000017_private-names.md) | A name that a module does not export starts with _ | approved |
| [github.com/frederikbeimgraben/spezi-python:000007](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000007_tests-folder.md) | Python tests are in tests/ | approved |
| [github.com/frederikbeimgraben/spezi-python:000008](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000008_mirror-package.md) | tests/ mirrors the folders of a package with subpackages | approved |
| [github.com/frederikbeimgraben/spezi-python:000009](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000009_test-functions.md) | A Python test is a function test_<behavior> | approved |
| [github.com/frederikbeimgraben/spezi-python:000010](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000010_checked-tests.md) | The code checks also apply to the tests | approved |
| [github.com/frederikbeimgraben/spezi-python:000031](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000031_test-file-names.md) | A Python test file has the name test_<topic>.py | approved |
| [github.com/frederikbeimgraben/spezi-python:000032](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000032_assert-checks.md) | A Python test checks its result with assert | approved |
| [github.com/frederikbeimgraben/spezi-python:000033](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000033_no-test-classes.md) | A Python test is not in a class | approved |
| [github.com/frederikbeimgraben/spezi-python:000002](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000002_strict-types.md) | basedpyright reports no error | approved |
| [github.com/frederikbeimgraben/spezi-python:000020](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000020_no-explicit-any.md) | Python code uses no explicit Any | approved |
| [github.com/frederikbeimgraben/spezi-python:000021](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000021_closed-sets.md) | A closed set of values is an Enum or a Literal | approved |
| [github.com/frederikbeimgraben/spezi-python:000035](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000035_strict-mode.md) | basedpyright checks in the strict mode | approved |
| [github.com/frederikbeimgraben/spezi-python:000001](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/version/000001_python-313.md) | Python code needs Python 3.13 or later | approved |
| [github.com/frederikbeimgraben/spezi-python:000018](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/version/000018_ruff-target.md) | The target version of ruff is Python 3.13 | approved |
| [github.com/frederikbeimgraben/spezi-python:000019](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/version/000019_basedpyright-target.md) | The Python version of basedpyright is 3.13 | approved |
