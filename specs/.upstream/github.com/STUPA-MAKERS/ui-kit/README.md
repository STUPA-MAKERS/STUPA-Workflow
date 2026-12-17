# Specs

The binding rules of this project. The kind folders of `specs/` hold the rules of the project, `specs/.upstream/` the rules of different repositories and `specs/.templates/` the templates. The command `spezi install` writes this file. Do not change it by hand (spec github.com/frederikbeimgraben/spezi:000007).

A new spec starts with `spezi new <kind> <area>/<topic> <name> "<title>" --scope <path>` (spec github.com/frederikbeimgraben/spezi:000008).

## Tree

```
specs/
  requirements/
    functional/
      administration/  admin, files
      applications/    applications, flow, forms
      collaboration/   activity, graph, todos
      finance/         budget, invoices
      meetings/        calendar, meetings, protocols, voting
      public/          public-pages
    non-functional/
      accessibility/  conformance, interaction, language, perception, settings, statement
      compatibility/  pwa
      performance/    loading
      usability/      controls, layout
  style/
    framework/  actions, architecture, config, forms, material, overlays, packages, screens, shell, state, testing, texts, types, views
    frontend/   angular
    shared/     writing
  conventions/
    specs/  sharing
  workflow/
    changes/  git
  agents/
    work/  conduct
  .upstream/
    github.com/frederikbeimgraben/spezi/
    github.com/frederikbeimgraben/spezi-functional/
```

## Index

| ID | Title | Status |
| --- | --- | --- |
| [000175](agents/work/conduct/000175_prod-data.md) | Production data changes only on request | approved |
| [000426](agents/work/conduct/000426_ask-with-options.md) | Ask with options | approved |
| [000427](agents/work/conduct/000427_report-bugs.md) | Report a possible bug | approved |
| [000428](agents/work/conduct/000428_no-unasked-features.md) | Do not build what exists | approved |
| [000429](agents/work/conduct/000429_mockup-remark.md) | A mockup remark does not change the ui-kit | approved |
| [000430](agents/work/conduct/000430_attach-mockups.md) | Mockup images go into the thread | approved |
| [000431](agents/work/conduct/000431_plan-in-main.md) | Plan in the main session | approved |
| [000432](agents/work/conduct/000432_no-main-checkout.md) | Do not touch the main checkout | approved |
| [000433](agents/work/conduct/000433_no-imitation.md) | No page imitates an organization | approved |
| [002210](conventions/specs/sharing/002210_what-lives-in-the-kit.md) | A spec about the look and the behaviour of the UI lives in the kit | approved |
| [002211](conventions/specs/sharing/002211_shared-numbers.md) | The kit and its apps share one number space | approved |
| [002212](conventions/specs/sharing/002212_cross-repo-reference.md) | A reference to a spec of another repository names the repository | removed |
| [000165](requirements/functional/administration/admin/000165_admin-start.md) | Verwaltung keeps its frame widths | approved |
| [001080](requirements/functional/administration/files/001080_download-opens-viewer.md) | A download of a viewable file opens the file viewer | approved |
| [002281](requirements/functional/administration/files/002281_drop-zone.md) | A drop target accepts files by drag and drop | approved |
| [003408](requirements/functional/administration/files/003408_viewer-print-button.md) | The file viewer has a print button | approved |
| [000131](requirements/functional/applications/applications/000131_comments-button.md) | Comments open from a header button | approved |
| [001185](requirements/functional/applications/applications/001185_apply-step-spacing.md) | The blocks of step 1 have one even spacing | approved |
| [001703](requirements/functional/applications/applications/001703_bulk-result.md) | The bulk result shows success or error per element | approved |
| [002282](requirements/functional/applications/applications/002282_choice-step-groups.md) | A choice step shows its options by group with the group text | approved |
| [002283](requirements/functional/applications/applications/002283_visibility-switch-labels.md) | The visibility switch of a composer takes its labels from inputs | approved |
| [000137](requirements/functional/applications/flow/000137_flow-auto-layout.md) | The flow editor lays out automatically | approved |
| [000283](requirements/functional/applications/forms/000283_sections.md) | Section fields make wizard steps | approved |
| [001277](requirements/functional/collaboration/activity/001277_activity-row.md) | An activity row names the item, the actor, the change and the time | approved |
| [001425](requirements/functional/collaboration/graph/001425_graph-filters.md) | The graph has filters above the drawing | approved |
| [001426](requirements/functional/collaboration/graph/001426_graph-builds-up.md) | The graph builds up node by node | approved |
| [001427](requirements/functional/collaboration/graph/001427_graph-reduced-motion.md) | The graph does not move with reduced motion | approved |
| [001428](requirements/functional/collaboration/graph/001428_graph-text-alternative.md) | The drawing has a text alternative | approved |
| [001429](requirements/functional/collaboration/graph/001429_graph-node-press.md) | A press on a node shows the element and its neighbours | approved |
| [001430](requirements/functional/collaboration/graph/001430_graph-node-look.md) | A node shows the icon and the colour of its kind | approved |
| [001433](requirements/functional/collaboration/graph/001433_graph-node-drag.md) | A drag moves a node of the graph | approved |
| [000148](requirements/functional/collaboration/todos/000148_move-sheet.md) | One move sheet | approved |
| [001074](requirements/functional/collaboration/todos/001074_gremium-person-picker.md) | One search field picks groups and persons | approved |
| [001380](requirements/functional/collaboration/todos/001380_move-sheet-select-rows.md) | The move sheet lists the columns as the select sheet does | approved |
| [001967](requirements/functional/collaboration/todos/001967_column-menu-corner.md) | The menu of a board column stands in its top right corner | approved |
| [000146](requirements/functional/finance/budget/000146_legend.md) | The budget legend matches the drawing | approved |
| [001020](requirements/functional/finance/budget/001020_plan-table-amounts-one-edge.md) | The amounts of a plan table end on one edge | approved |
| [000262](requirements/functional/finance/invoices/000262_invoice-segments.md) | The invoice list has four segments | replaced |
| [000726](requirements/functional/meetings/calendar/000726_calendar-phone.md) | The Kalender on the phone is a list of days | approved |
| [000728](requirements/functional/meetings/calendar/000728_calendar-week-view.md) | The desktop Kalender has a week and a month view | approved |
| [000742](requirements/functional/meetings/calendar/000742_termin-invite-search-rows.md) | The invitation search of a Termin shows its hits as rows with an avatar | replaced |
| [000744](requirements/functional/meetings/calendar/000744_week-span-blocks.md) | A timed entry over several days is a block on each of its days in the week view | approved |
| [000746](requirements/functional/meetings/calendar/000746_week-whole-day.md) | The week view shows the whole day from 00:00 to 24:00 | approved |
| [001771](requirements/functional/meetings/calendar/001771_termin-button-in-tools-row.md) | The desktop Kalender has no visible title and its buttons end the tools row | approved |
| [000100](requirements/functional/meetings/meetings/000100_agenda-subtitle.md) | An agenda row has a subtitle only for an Antrag | approved |
| [000101](requirements/functional/meetings/meetings/000101_application-top-row.md) | A TOP with an Antrag shows the Antrag as its first row | approved |
| [000607](requirements/functional/meetings/meetings/000607_agenda-row-no-drag-handle.md) | An agenda row shows no drag handle | approved |
| [000610](requirements/functional/meetings/meetings/000610_attendance-month-without-meeting.md) | A month without a meeting is a narrow column with a dash | removed |
| [000611](requirements/functional/meetings/meetings/000611_attendance-cell-badges.md) | An attendance cell holds its badges | removed |
| [001460](requirements/functional/meetings/meetings/001460_votes-in-side-sheet.md) | The vote cards of an item are in a side sheet | approved |
| [001461](requirements/functional/meetings/meetings/001461_phone-open-vote-replaces-text.md) | On a phone an open vote takes the place of the text | approved |
| [001800](requirements/functional/meetings/meetings/001800_linked-items-in-side-sheet.md) | The linked rows of an item are in a side sheet | approved |
| [001801](requirements/functional/meetings/meetings/001801_attendance-edge-tab.md) | A tab at the end edge opens the attendance | approved |
| [001802](requirements/functional/meetings/meetings/001802_vote-sheet-head-add.md) | The vote sheet has its add button in the head and an empty state | approved |
| [002284](requirements/functional/meetings/meetings/002284_side-sheet-open-input.md) | A side sheet opens by itself on request | approved |
| [000689](requirements/functional/meetings/protocols/000689_blackout-internal.md) | Internal views show a marked segment as marked | approved |
| [000690](requirements/functional/meetings/protocols/000690_blackout-format-bar.md) | The format bar marks a segment for blackout | approved |
| [000863](requirements/functional/meetings/protocols/000863_pdf-file-badge.md) | An embedded PDF shows as a file badge | approved |
| [000873](requirements/functional/meetings/protocols/000873_time-note-tool.md) | A toolbar tool inserts a time note | approved |
| [000969](requirements/functional/meetings/protocols/000969_blackout-known-names.md) | The editor blacks out a known name after it is typed | approved |
| [001304](requirements/functional/meetings/protocols/001304_protocol-in-meeting-head.md) | The protocol state and its actions sit in the meeting head | approved |
| [002761](requirements/functional/meetings/protocols/002761_editor-insert-trigger.md) | A typed trigger text asks the consumer of the editor for an insert | replaced |
| [002769](requirements/functional/meetings/protocols/002769_editor-slash-menu.md) | A slash at the start of a word opens the command menu of the editor | approved |
| [002770](requirements/functional/meetings/protocols/002770_editor-slash-menu-keys.md) | The command menu filters, runs and closes with the keyboard | approved |
| [002771](requirements/functional/meetings/protocols/002771_protocol-text-slash-commands.md) | The protocol text offers its inserts as slash commands | approved |
| [001006](requirements/functional/meetings/voting/001006_vote-card-states-result-once.md) | The vote card states the result once | approved |
| [001007](requirements/functional/meetings/voting/001007_vote-card-one-action.md) | The vote card has one main action and a menu | approved |
| [002070](requirements/functional/meetings/voting/002070_vote-card-opaque-on-glass.md) | A vote card on a glass sheet is opaque in the light theme | approved |
| [000688](requirements/functional/public/public-pages/000688_blackout-bar-width.md) | A black bar has one fixed width and the text colour | approved |
| [002285](requirements/functional/public/public-pages/002285_blackout-bar.md) | A blackout block shows as one bar on screen | approved |
| [000490](requirements/non-functional/accessibility/conformance/000490_wcag-22-aa.md) | Every view meets WCAG 2.2 level AA | approved |
| [000491](requirements/non-functional/accessibility/conformance/000491_axe-every-route.md) | Every route passes an axe check in both themes | approved |
| [000492](requirements/non-functional/accessibility/conformance/000492_template-lint.md) | The template lint has the accessibility rules | approved |
| [000493](requirements/non-functional/accessibility/conformance/000493_axe-unit-per-component.md) | Every shared component has a jest-axe test | approved |
| [000217](requirements/non-functional/accessibility/interaction/000217_keyboard-and-labels.md) | Controls are reachable by keyboard and named | approved |
| [000218](requirements/non-functional/accessibility/interaction/000218_themes.md) | Light and dark themes are both supported | approved |
| [000219](requirements/non-functional/accessibility/interaction/000219_reduced-motion.md) | Motion follows the reduced motion setting | approved |
| [000508](requirements/non-functional/accessibility/interaction/000508_focus-ring.md) | The focus ring is 2 px and has a contrast of 3:1 | approved |
| [000509](requirements/non-functional/accessibility/interaction/000509_focus-not-hidden.md) | Sticky bars do not hide the focus | approved |
| [000510](requirements/non-functional/accessibility/interaction/000510_skip-link.md) | A skip link goes to the main content | approved |
| [000511](requirements/non-functional/accessibility/interaction/000511_page-title.md) | Each page has its own title | approved |
| [000512](requirements/non-functional/accessibility/interaction/000512_focus-after-navigation.md) | Focus goes to the heading after navigation | approved |
| [000513](requirements/non-functional/accessibility/interaction/000513_dialog-focus.md) | A dialog keeps the focus inside | approved |
| [000514](requirements/non-functional/accessibility/interaction/000514_gesture-alternative.md) | Each gesture has a single tap alternative | approved |
| [000515](requirements/non-functional/accessibility/interaction/000515_drag-alternative.md) | Each drag has an alternative without a drag | approved |
| [000516](requirements/non-functional/accessibility/interaction/000516_target-size.md) | A target is at least 24 by 24 px | approved |
| [000517](requirements/non-functional/accessibility/interaction/000517_status-announced.md) | A status message is announced | approved |
| [000518](requirements/non-functional/accessibility/interaction/000518_live-vote-announced.md) | The live vote announces its changes | approved |
| [000519](requirements/non-functional/accessibility/interaction/000519_form-errors.md) | A form error is a text next to the field | approved |
| [000520](requirements/non-functional/accessibility/interaction/000520_landmarks-headings.md) | Each page has landmarks and one h1 | approved |
| [000522](requirements/non-functional/accessibility/language/000522_page-language.md) | The page language follows the UI language | approved |
| [000523](requirements/non-functional/accessibility/language/000523_content-language.md) | Content in a different language has its lang | approved |
| [000499](requirements/non-functional/accessibility/perception/000499_text-contrast.md) | Text has a contrast of 4.5:1 | approved |
| [000500](requirements/non-functional/accessibility/perception/000500_non-text-contrast.md) | Control edges and icons have a contrast of 3:1 | approved |
| [000502](requirements/non-functional/accessibility/perception/000502_colour-not-alone.md) | Colour is not the only sign of a state | approved |
| [000503](requirements/non-functional/accessibility/perception/000503_reflow-320.md) | Every view works at a width of 320 px | approved |
| [000504](requirements/non-functional/accessibility/perception/000504_text-spacing.md) | User text spacing does not cut text | approved |
| [000506](requirements/non-functional/accessibility/perception/000506_image-alt.md) | A Markdown image has an alternative text | approved |
| [000507](requirements/non-functional/accessibility/perception/000507_chart-text.md) | A chart has a text alternative | approved |
| [002286](requirements/non-functional/accessibility/perception/002286_accent-clamp.md) | The accent check keeps the contrast | approved |
| [000593](requirements/non-functional/accessibility/settings/000593_display-settings-in-accessibility-menu.md) | The accessibility menu holds the display settings | approved |
| [000594](requirements/non-functional/accessibility/settings/000594_setting-overrides-system.md) | A display setting overrides the system setting | approved |
| [000595](requirements/non-functional/accessibility/settings/000595_more-contrast.md) | More contrast raises the contrast of text and borders | approved |
| [000596](requirements/non-functional/accessibility/settings/000596_less-transparency.md) | Less transparency makes the glass surfaces opaque | approved |
| [000598](requirements/non-functional/accessibility/settings/000598_highlight-fields.md) | Very high contrast highlights the fields black on yellow | approved |
| [000605](requirements/non-functional/accessibility/settings/000605_very-high-contrast.md) | Very high contrast shows the app in four colours | approved |
| [000606](requirements/non-functional/accessibility/settings/000606_very-high-contrast-includes-settings.md) | Very high contrast includes the other display settings | approved |
| [000608](requirements/non-functional/accessibility/settings/000608_display-reset-in-head-row.md) | The display reset lines up with the heading and the switches | approved |
| [000612](requirements/non-functional/accessibility/settings/000612_attendance-matrix-very-high-contrast.md) | The attendance matrix follows very high contrast | removed |
| [000614](requirements/non-functional/accessibility/settings/000614_yellow-means-press.md) | In very high contrast, yellow shows what a person can press | approved |
| [000615](requirements/non-functional/accessibility/settings/000615_chosen-is-yellow-fill.md) | In very high contrast, the chosen control of a choice is yellow filled | approved |
| [000616](requirements/non-functional/accessibility/settings/000616_navigation-yellow-text.md) | In very high contrast, the navigation has yellow text and yellow icons | approved |
| [000617](requirements/non-functional/accessibility/settings/000617_menus-black-yellow-rows.md) | In very high contrast, every menu is black with yellow rows | approved |
| [000618](requirements/non-functional/accessibility/settings/000618_choice-cards-keep-circle.md) | In very high contrast, a choice card has a yellow edge and a yellow circle | approved |
| [000619](requirements/non-functional/accessibility/settings/000619_row-title-yellow.md) | In very high contrast, a row that opens something has a yellow title | approved |
| [000620](requirements/non-functional/accessibility/settings/000620_switch-off-edge-on-fill.md) | In very high contrast, a switch, a checkbox and a radio button are filled only when on | approved |
| [000621](requirements/non-functional/accessibility/settings/000621_black-on-yellow-fill.md) | In very high contrast, everything on a yellow fill is black | approved |
| [000622](requirements/non-functional/accessibility/settings/000622_no-ring-on-script-focus.md) | A heading that a script focuses shows no focus ring | approved |
| [000623](requirements/non-functional/accessibility/settings/000623_scripts-read-motion-setting.md) | A script reads the motion setting, not the system | approved |
| [000647](requirements/non-functional/accessibility/settings/000647_accessibility-menu.md) | Accessibility has its own menu | approved |
| [000739](requirements/non-functional/accessibility/settings/000739_copy-box-yellow-fill.md) | In very high contrast, a box with a text to copy is a yellow fill | approved |
| [001352](requirements/non-functional/accessibility/settings/001352_very-high-contrast-button-group.md) | In very high contrast, a head group is yellow with black gaps | approved |
| [001980](requirements/non-functional/accessibility/settings/001980_very-high-contrast-tab-bar.md) | In very high contrast, a tab bar is one group with a yellow bar under the open tab | approved |
| [003020](requirements/non-functional/accessibility/settings/003020_disabled-switch-shows-state.md) | A disabled switch still shows whether it is on | approved |
| [002287](requirements/non-functional/accessibility/statement/002287_statement-link-slot.md) | The accessibility menu links to the accessibility statement | approved |
| [000220](requirements/non-functional/compatibility/pwa/000220_zoom.md) | Zoom is blocked only in the installed app | approved |
| [000221](requirements/non-functional/compatibility/pwa/000221_android-nav-bar.md) | The Android navigation bar has the manifest colour | approved |
| [000222](requirements/non-functional/compatibility/pwa/000222_update-offline.md) | The app shows update and offline bars | replaced |
| [000411](requirements/non-functional/compatibility/pwa/000411_status-bar-theme.md) | The status bar follows the theme | approved |
| [000578](requirements/non-functional/compatibility/pwa/000578_server-unreachable-bar.md) | The offline bar shows when the server is unreachable | approved |
| [000579](requirements/non-functional/compatibility/pwa/000579_reload-after-unreachable.md) | An unreachable server shows no error toast, and the page loads again | approved |
| [002151](requirements/non-functional/compatibility/pwa/002151_reload-on-new-version.md) | A new app version reloads the app at once | approved |
| [002152](requirements/non-functional/compatibility/pwa/002152_reload-loop-guard.md) | The app reloads at most twice for the same server version | approved |
| [002153](requirements/non-functional/compatibility/pwa/002153_offline-bar.md) | The app shows the offline bar | approved |
| [000189](requirements/non-functional/performance/loading/000189_load-bar.md) | The load bar shows only for slow foreground reads | approved |
| [000191](requirements/non-functional/performance/loading/000191_search-as-you-type.md) | Search runs as you type | approved |
| [000893](requirements/non-functional/performance/loading/000893_skeleton-shape.md) | A skeleton has the shape of the loaded page | approved |
| [002288](requirements/non-functional/performance/loading/002288_skeleton-until-images.md) | A list with images keeps its skeleton until the images have loaded | approved |
| [002289](requirements/non-functional/performance/loading/002289_row-intent.md) | A list reports a sign of intent for a row | approved |
| [000203](requirements/non-functional/usability/controls/000203_app-popover.md) | Every dropdown uses the app popover | approved |
| [000204](requirements/non-functional/usability/controls/000204_whole-control.md) | The whole control is clickable | approved |
| [000205](requirements/non-functional/usability/controls/000205_empty-state.md) | Empty states use one component | approved |
| [000206](requirements/non-functional/usability/controls/000206_no-helper-texts.md) | The UI has no helper texts | approved |
| [000207](requirements/non-functional/usability/controls/000207_no-title-counters.md) | Titles show no counters | replaced |
| [000208](requirements/non-functional/usability/controls/000208_separators.md) | A separator stands only between two items | approved |
| [000209](requirements/non-functional/usability/controls/000209_no-cut-urls.md) | URLs, IBANs and e-mail addresses are never cut | approved |
| [000210](requirements/non-functional/usability/controls/000210_press-feedback.md) | A press gives feedback | replaced |
| [000211](requirements/non-functional/usability/controls/000211_swipe-and-select.md) | A swipe never deletes | approved |
| [000212](requirements/non-functional/usability/controls/000212_tooltips.md) | A tooltip shows only for cut text | approved |
| [000213](requirements/non-functional/usability/controls/000213_segments.md) | Segments have equal width | approved |
| [000214](requirements/non-functional/usability/controls/000214_pill-icon.md) | A leading icon is centred on the end cap | approved |
| [000399](requirements/non-functional/usability/controls/000399_design-basics.md) | The design has one accent and plain status text | approved |
| [000400](requirements/non-functional/usability/controls/000400_danger-button.md) | A destructive action is an outlined red button | approved |
| [000401](requirements/non-functional/usability/controls/000401_error-toast.md) | Errors show as a toast | approved |
| [000410](requirements/non-functional/usability/controls/000410_tap-tint.md) | A tap tints the whole tile | approved |
| [000412](requirements/non-functional/usability/controls/000412_ghost-rows-for-lists.md) | Ghost rows are only for lists | replaced |
| [000416](requirements/non-functional/usability/controls/000416_empty-chart.md) | An empty chart is a grey skeleton | approved |
| [000528](requirements/non-functional/usability/controls/000528_segment-press.md) | A pressed segment shrinks its whole control | replaced |
| [000529](requirements/non-functional/usability/controls/000529_menu-row-tile.md) | A menu row is an inset rounded tile | approved |
| [000560](requirements/non-functional/usability/controls/000560_no-counts-in-headings-and-selectors.md) | Headings and selectors show no counts | approved |
| [000561](requirements/non-functional/usability/controls/000561_segment-pill.md) | A segmented control is a pill track | approved |
| [000562](requirements/non-functional/usability/controls/000562_phone-toast-top.md) | A toast shows at the top of a phone and at the bottom end of a wide screen | approved |
| [000563](requirements/non-functional/usability/controls/000563_phone-one-toast.md) | A phone shows one toast at a time | replaced |
| [000564](requirements/non-functional/usability/controls/000564_phone-toast-close.md) | A toast closes by a swipe, by its close button or by its time | approved |
| [000565](requirements/non-functional/usability/controls/000565_phone-toast-card.md) | A toast is a tinted glass card | approved |
| [000566](requirements/non-functional/usability/controls/000566_phone-toast-icon-action.md) | A phone toast action is an icon button | replaced |
| [000568](requirements/non-functional/usability/controls/000568_wide-toast-card.md) | A wide-screen toast is the same glass card | replaced |
| [000570](requirements/non-functional/usability/controls/000570_avatar-stack-cover.md) | An avatar in a stack covers the one before it | approved |
| [000576](requirements/non-functional/usability/controls/000576_load-error-toast.md) | A load error shows as a toast with a retry action | approved |
| [000577](requirements/non-functional/usability/controls/000577_load-error-toast-stays.md) | A load error toast stays until it is closed | replaced |
| [000581](requirements/non-functional/usability/controls/000581_card-add-buttons-dashed.md) | The add buttons of a card look like its chips with a dashed border | approved |
| [000582](requirements/non-functional/usability/controls/000582_empty-linked-section.md) | An empty "Verknüpft" section shows an empty state | approved |
| [000597](requirements/non-functional/usability/controls/000597_one-ghost-row-in-sections.md) | A section in a detail and a small tile show one ghost row | replaced |
| [000603](requirements/non-functional/usability/controls/000603_one-centre-line-in-controls.md) | Text, icons and counts of a control share one centre line | approved |
| [000604](requirements/non-functional/usability/controls/000604_count-plate-in-button.md) | A count in a button is the count plate of the kit button | approved |
| [000613](requirements/non-functional/usability/controls/000613_one-ghost-row-holds-message.md) | One ghost row holds the message and shows no bars | replaced |
| [000631](requirements/non-functional/usability/controls/000631_settings-row.md) | A settings row is a row of a row group, 56 px high | approved |
| [000633](requirements/non-functional/usability/controls/000633_note-is-data-state.md) | A note shows a state of the data, not a failed request | approved |
| [000661](requirements/non-functional/usability/controls/000661_list-search-names-the-count.md) | The search field of a list names the count | approved |
| [000662](requirements/non-functional/usability/controls/000662_no-shown-of-total-counter.md) | A list shows no "X von Y" counter | approved |
| [000663](requirements/non-functional/usability/controls/000663_filter-chip-label.md) | A filter chip shows its name, then name and value | approved |
| [000665](requirements/non-functional/usability/controls/000665_empty-detail-pane-text.md) | The empty detail pane says "Kein … geöffnet" | approved |
| [000666](requirements/non-functional/usability/controls/000666_create-wording.md) | A create form has the name of its button | approved |
| [000667](requirements/non-functional/usability/controls/000667_status-filter-is-a-chip.md) | A list filters the status with a chip | approved |
| [000669](requirements/non-functional/usability/controls/000669_linked-section-icon-actions.md) | The actions of a "Verknüpft" section are icon buttons | approved |
| [000671](requirements/non-functional/usability/controls/000671_one-place-per-action.md) | A view shows an action in one place | approved |
| [000675](requirements/non-functional/usability/controls/000675_phone-row-end.md) | A phone list row ends with a menu or with nothing | approved |
| [000678](requirements/non-functional/usability/controls/000678_live-connection-lost-toast.md) | A lost live connection shows as a toast | approved |
| [000700](requirements/non-functional/usability/controls/000700_date-field-relative-shortcut.md) | A date field takes a shortcut relative to today | approved |
| [000701](requirements/non-functional/usability/controls/000701_date-shortcut-resolves-on-commit.md) | A date shortcut becomes the date when the field commits | approved |
| [000702](requirements/non-functional/usability/controls/000702_date-shortcut-month-end.md) | A month or year shortcut stops at the end of the month | approved |
| [000741](requirements/non-functional/usability/controls/000741_load-more-button.md) | A button that loads more rows of a list is centred with a chevron | approved |
| [001082](requirements/non-functional/usability/controls/001082_open-label.md) | A button that opens a file says Öffnen | approved |
| [001305](requirements/non-functional/usability/controls/001305_head-status-chip.md) | The status in the head of a page is a chip | approved |
| [001306](requirements/non-functional/usability/controls/001306_head-meta-chips.md) | The meta line in the head of a detail is a list of chips | approved |
| [001314](requirements/non-functional/usability/controls/001314_press-ripple.md) | A press shows a ripple | approved |
| [001315](requirements/non-functional/usability/controls/001315_segment-ripple.md) | A pressed segment ripples only inside its segment | approved |
| [001330](requirements/non-functional/usability/controls/001330_search-palette-concentric-corner.md) | The search window has a corner concentric with its search bar | approved |
| [001350](requirements/non-functional/usability/controls/001350_head-actions-button-group.md) | The buttons of a head form one connected button group | approved |
| [001351](requirements/non-functional/usability/controls/001351_selected-group-button.md) | A selected button of a group is filled and fully round | approved |
| [001353](requirements/non-functional/usability/controls/001353_confirm-row-button-group.md) | The buttons of a dialog footer form a button group with a filled main action | approved |
| [001354](requirements/non-functional/usability/controls/001354_every-button-in-a-group.md) | Every button of the app stands in a button group | approved |
| [001355](requirements/non-functional/usability/controls/001355_selection-bar-grey-inset.md) | The selection bar in a list is a grey surface with an inset around its actions | approved |
| [001356](requirements/non-functional/usability/controls/001356_public-header-button-group.md) | The buttons of the public header are one button group | approved |
| [001360](requirements/non-functional/usability/controls/001360_empty-list-face.md) | An empty list shows a face in a ring of dots | approved |
| [001361](requirements/non-functional/usability/controls/001361_empty-state-face-motion.md) | The face of an empty state moves until motion is reduced | approved |
| [001362](requirements/non-functional/usability/controls/001362_empty-state-face-very-high-contrast.md) | The face of an empty state is white in very high contrast | approved |
| [001363](requirements/non-functional/usability/controls/001363_empty-state-no-reset.md) | An empty state has no reset button | approved |
| [001364](requirements/non-functional/usability/controls/001364_empty-state-icon-by-context.md) | The icon of an empty state names what is missing | approved |
| [001790](requirements/non-functional/usability/controls/001790_pick-dialog-select-rows.md) | A pick dialog lists its choices as the select sheet does | approved |
| [001791](requirements/non-functional/usability/controls/001791_pick-dialog-empty-centred.md) | The empty state of a pick dialog is centred in the list area | approved |
| [001803](requirements/non-functional/usability/controls/001803_empty-state-face-room-above.md) | The empty-state face has room above and below | approved |
| [001810](requirements/non-functional/usability/controls/001810_long-press-selects-in-every-list.md) | A long press selects in every list with a multiple selection | approved |
| [001811](requirements/non-functional/usability/controls/001811_every-multi-select-list-works-the-same.md) | Every list with a multiple selection works the same | approved |
| [001812](requirements/non-functional/usability/controls/001812_list-head-order-and-more-menu.md) | A list head has one order and the export in the ⋮ menu | approved |
| [001870](requirements/non-functional/usability/controls/001870_open-in-link-filters.md) | A link to a list page opens the list filtered to its source | approved |
| [001875](requirements/non-functional/usability/controls/001875_open-in-link-text-button.md) | An open-in link is a text button | approved |
| [001892](requirements/non-functional/usability/controls/001892_one-filter-chip-size.md) | Every filter chip has the one chip look | approved |
| [001910](requirements/non-functional/usability/controls/001910_field-button-same-height.md) | A button beside a field is as high as the field | approved |
| [001911](requirements/non-functional/usability/controls/001911_dialog-no-footer-close.md) | A dialog has no footer button that only closes it | approved |
| [001920](requirements/non-functional/usability/controls/001920_row-menu-on-hover.md) | The ⋮ of a list row shows only for the row in use | approved |
| [001960](requirements/non-functional/usability/controls/001960_confirm-row-one-height.md) | Every button of a confirm row is as high as a control | approved |
| [001961](requirements/non-functional/usability/controls/001961_meta-line-component.md) | A meta line draws its dots from the kit | approved |
| [001962](requirements/non-functional/usability/controls/001962_row-chevron-component.md) | Every row arrow is app-row-chevron | approved |
| [001963](requirements/non-functional/usability/controls/001963_error-text-component.md) | An error text in a dialog or a form comes from the kit | approved |
| [001964](requirements/non-functional/usability/controls/001964_no-uppercase-text.md) | No uppercase captions or subheadings | approved |
| [001965](requirements/non-functional/usability/controls/001965_fact-list-component.md) | A list of facts comes from one kit component | approved |
| [001977](requirements/non-functional/usability/controls/001977_link-picker-like-global-search.md) | The link picker looks like the global search | approved |
| [001981](requirements/non-functional/usability/controls/001981_no-open-in-row-menu.md) | The ⋮ of a list row has no "Öffnen" | approved |
| [002012](requirements/non-functional/usability/controls/002012_round-back-button.md) | Every back button of a head is a round tonal button | approved |
| [002290](requirements/non-functional/usability/controls/002290_back-closes-dialogs.md) | Back closes an open dialog | approved |
| [002405](requirements/non-functional/usability/controls/002405_load-error-face.md) | A failed load without content shows the empty-state face with the error text | approved |
| [002421](requirements/non-functional/usability/controls/002421_check-row.md) | A check box in a row group is a row with an inset | approved |
| [002650](requirements/non-functional/usability/controls/002650_empty-state-centred-in-tab-and-pane.md) | An empty state that is the content of a page, a tab or a pane is centred in the free area | approved |
| [002760](requirements/non-functional/usability/controls/002760_search-window.md) | The kit has one search window with the look of the global search | approved |
| [003079](requirements/non-functional/usability/controls/003079_small-button-label-centred.md) | The label of a small button sits on its middle | approved |
| [003120](requirements/non-functional/usability/controls/003120_icon-only-button-link.md) | A link with only an icon is drawn as an icon button | approved |
| [003238](requirements/non-functional/usability/controls/003238_search-hits-over-dialog.md) | The hits of a search field open over the dialog | approved |
| [003239](requirements/non-functional/usability/controls/003239_tight-dialog-bottom-space.md) | A tight dialog without a footer keeps the space at its bottom | approved |
| [003288](requirements/non-functional/usability/controls/003288_search-in-the-field.md) | A searchable picker searches in its own field | approved |
| [003298](requirements/non-functional/usability/controls/003298_inline-edit.md) | A text renamed in place is app-inline-edit | approved |
| [003321](requirements/non-functional/usability/controls/003321_repeat-rows.md) | A repeat field shows each row as one card | approved |
| [003322](requirements/non-functional/usability/controls/003322_pick-field.md) | A pick field looks like a select and opens a dialog of the app | removed |
| [003379](requirements/non-functional/usability/controls/003379_field-shown-by-row.md) | A field of a repeat row can depend on another field of the row | approved |
| [003403](requirements/non-functional/usability/controls/003403_row-blocks-selection-action.md) | A selected row can disable an action of the selection bar | approved |
| [003405](requirements/non-functional/usability/controls/003405_row-menu-detail-actions.md) | A list row has a ⋮ menu with the actions of its detail | approved |
| [003501](requirements/non-functional/usability/controls/003501_path-button-group.md) | The button group has the variant path with arrow gaps | approved |
| [000192](requirements/non-functional/usability/layout/000192_one-geometry.md) | All list and detail pages share one geometry | approved |
| [000193](requirements/non-functional/usability/layout/000193_scroll-edges.md) | A scroll area cuts at the edge of a surface | approved |
| [000194](requirements/non-functional/usability/layout/000194_phone-breakpoint.md) | The phone layout starts below 768 px | approved |
| [000195](requirements/non-functional/usability/layout/000195_bottom-bar.md) | The phone bottom bar is fixed | approved |
| [000196](requirements/non-functional/usability/layout/000196_phone-sheets.md) | The phone opens pickers as bottom sheets | approved |
| [000197](requirements/non-functional/usability/layout/000197_header-actions.md) | A header has a title, at most one action and a menu | approved |
| [000198](requirements/non-functional/usability/layout/000198_floating-actions.md) | Neu and Speichern float at the bottom | approved |
| [000200](requirements/non-functional/usability/layout/000200_surfaces.md) | Surfaces step up | approved |
| [000201](requirements/non-functional/usability/layout/000201_fill-or-centre.md) | Content fills its width or is centred | approved |
| [000202](requirements/non-functional/usability/layout/000202_top-layer.md) | Dialogs and toasts are on the top layer | approved |
| [000215](requirements/non-functional/usability/layout/000215_comments-beside.md) | Comments sit beside the fields | approved |
| [000406](requirements/non-functional/usability/layout/000406_desktop-unchanged.md) | The phone layout does not change the desktop | approved |
| [000407](requirements/non-functional/usability/layout/000407_mehr-and-search.md) | Mehr and Suche are always in reach | approved |
| [000408](requirements/non-functional/usability/layout/000408_bottom-inset.md) | Fixed bottom elements sit above the bottom bar | approved |
| [000409](requirements/non-functional/usability/layout/000409_phone-panes.md) | The phone shows tables as cards | approved |
| [000413](requirements/non-functional/usability/layout/000413_card-mode.md) | A table in card mode keeps its controls in the card head | approved |
| [000414](requirements/non-functional/usability/layout/000414_admin-heading.md) | Admin pages share one heading | approved |
| [000415](requirements/non-functional/usability/layout/000415_balanced-bars.md) | Bars and headers are vertically balanced | approved |
| [000417](requirements/non-functional/usability/layout/000417_antraege-pattern.md) | Work lists follow the Anträge pattern | approved |
| [000451](requirements/non-functional/usability/layout/000451_phone-one-pane.md) | The phone shows one pane at a time | approved |
| [000452](requirements/non-functional/usability/layout/000452_phone-dialog-sheet.md) | A phone dialog is a near-fullscreen sheet | approved |
| [000527](requirements/non-functional/usability/layout/000527_glass-list-head.md) | A list head is solid on a wide screen and glass on a phone | replaced |
| [000531](requirements/non-functional/usability/layout/000531_head-under-sheet.md) | The page head stays in view under an open sheet | approved |
| [000532](requirements/non-functional/usability/layout/000532_stacked-glass.md) | A sheet over a sheet is as opaque as the first one | approved |
| [000567](requirements/non-functional/usability/layout/000567_phone-fab-folds.md) | A phone FAB folds to its icon on scroll | approved |
| [000575](requirements/non-functional/usability/layout/000575_card-sheet-cut-at-edge.md) | The details of a card cut at the lower screen edge | replaced |
| [000580](requirements/non-functional/usability/layout/000580_card-end-clears-bottom-bar.md) | The end of a card keeps room above the bottom bar | approved |
| [000599](requirements/non-functional/usability/layout/000599_glass-head-top-fade.md) | A glass list head fades into the page colour at the top screen edge | replaced |
| [000601](requirements/non-functional/usability/layout/000601_scrollbar-below-glass-head.md) | The scroll bar of a list column starts below its head | approved |
| [000602](requirements/non-functional/usability/layout/000602_composer-bottom-gap.md) | The comment input has the same gap below as at its side | approved |
| [000609](requirements/non-functional/usability/layout/000609_attendance-matrix-row-group.md) | The attendance matrix looks like a row group | removed |
| [000634](requirements/non-functional/usability/layout/000634_admin-record-row.md) | A record row in Verwaltung has one anatomy | approved |
| [000635](requirements/non-functional/usability/layout/000635_discard-with-save.md) | A page with Speichern offers Verwerfen in its header | approved |
| [000660](requirements/non-functional/usability/layout/000660_nav-rail-shows-active-item.md) | The navigation rail shows the active item | approved |
| [000664](requirements/non-functional/usability/layout/000664_list-opens-no-item-by-itself.md) | A list page opens no item by itself | approved |
| [000670](requirements/non-functional/usability/layout/000670_detail-head-icons-and-menu.md) | A detail head has icon buttons and a menu | approved |
| [000672](requirements/non-functional/usability/layout/000672_content-language-in-page-head.md) | The language of a content editor stands in the page head | approved |
| [000673](requirements/non-functional/usability/layout/000673_phone-detail-tabs-packed.md) | The tabs of a phone detail are packed at the start | approved |
| [000674](requirements/non-functional/usability/layout/000674_phone-vote-detail-bar.md) | The phone vote detail uses the bar of the other details | approved |
| [000677](requirements/non-functional/usability/layout/000677_public-page-title-size.md) | A public page has a title of 28 px | replaced |
| [000743](requirements/non-functional/usability/layout/000743_week-day-lines-on-pull.md) | The day lines of the week grid stay when the hours are pulled | approved |
| [000745](requirements/non-functional/usability/layout/000745_week-blocks-overlap.md) | A later entry lies on an earlier one in the week view | approved |
| [001016](requirements/non-functional/usability/layout/001016_no-sticky-bar-in-tab-pager.md) | A search bar in a paged tab does not stick | approved |
| [001079](requirements/non-functional/usability/layout/001079_file-viewer-above-everything.md) | The file viewer lies above everything | approved |
| [001081](requirements/non-functional/usability/layout/001081_phone-pdf-system-viewer.md) | A PDF on a phone opens in the system viewer | approved |
| [001084](requirements/non-functional/usability/layout/001084_file-viewer-glass-bar.md) | The file viewer is dark frosted glass | approved |
| [001340](requirements/non-functional/usability/layout/001340_detail-head-equal-inset.md) | A detail head is as far from the top as from the side | approved |
| [001341](requirements/non-functional/usability/layout/001341_dialog-head-equal-inset.md) | A dialog or sheet head is as far from the top as from the side | approved |
| [001440](requirements/non-functional/usability/layout/001440_agenda-pane-split-head.md) | The agenda beside the protocol is a split head over its list | approved |
| [001441](requirements/non-functional/usability/layout/001441_rail-scroll-surface.md) | The scroll part of the navigation rail is a surface | approved |
| [001442](requirements/non-functional/usability/layout/001442_board-own-surface.md) | Each board lies on a surface of its own | approved |
| [001443](requirements/non-functional/usability/layout/001443_agenda-items-split-boxes.md) | The TOPs beside the protocol are split boxes like the agenda head | approved |
| [001481](requirements/non-functional/usability/layout/001481_admin-list-rows.md) | A row of the Verwaltung list is an ordinary list row | approved |
| [001500](requirements/non-functional/usability/layout/001500_list-title-on-search-edge.md) | A wide list column has no visible title and puts its buttons beside the search | approved |
| [001770](requirements/non-functional/usability/layout/001770_calendar-day-row-group.md) | The entries of the picked day are a row group without a frame | approved |
| [001780](requirements/non-functional/usability/layout/001780_calendar-month-segments.md) | Each day of the month grid is a segment of its own | approved |
| [001890](requirements/non-functional/usability/layout/001890_form-head-bar.md) | A form in place of a detail has the head bar of "Antrag bearbeiten" | approved |
| [001891](requirements/non-functional/usability/layout/001891_form-head-cancel-inset.md) | The label of "Abbrechen" in a form head ends at the side inset | replaced |
| [001895](requirements/non-functional/usability/layout/001895_scroll-lock-any-close-order.md) | The page scrolls again when the last overlay closes, in any order | approved |
| [001930](requirements/non-functional/usability/layout/001930_pane-page-rail-stays.md) | A pane page scrolls inside itself, so the rail stays in place | approved |
| [001931](requirements/non-functional/usability/layout/001931_wide-list-head-solid.md) | The head of a wide list column stays solid, also on a fast scroll | replaced |
| [001946](requirements/non-functional/usability/layout/001946_calendar-chips-below-search.md) | The Kalender filter chips stand in a row of their own below the search | approved |
| [002010](requirements/non-functional/usability/layout/002010_solid-bars.md) | Bars and heads are solid, and only floating boxes are glass | approved |
| [002011](requirements/non-functional/usability/layout/002011_bar-edge-visible.md) | No resting surface at the edge of a bar has the colour of the bar | approved |
| [002291](requirements/non-functional/usability/layout/002291_footer-on-request.md) | The shell shows the footer only on a screen that asks for it | replaced |
| [002420](requirements/non-functional/usability/layout/002420_head-opaque-before-script.md) | A head is opaque before the page notes that content scrolls under it | approved |
| [003133](requirements/non-functional/usability/layout/003133_rail-short-labels.md) | A rail label never breaks inside a word, and a long one has a short rail name | approved |
| [003244](requirements/non-functional/usability/layout/003244_dialog-body-round-frame.md) | The body of a dialog scrolls in a round frame | approved |
| [003290](requirements/non-functional/usability/layout/003290_form-head-icon-corner.md) | The icon of a form head stands as far from the side as from the top | approved |
| [003490](requirements/non-functional/usability/layout/003490_no-footer.md) | The shell shows no footer | approved |
| [003491](requirements/non-functional/usability/layout/003491_info-menu.md) | The menu Info holds the copyright line and the legal links | approved |
| [003492](requirements/non-functional/usability/layout/003492_public-screen-fills.md) | A public screen fills the window like a signed-in page | approved |
| [003493](requirements/non-functional/usability/layout/003493_public-title-top-left.md) | A public page shows its title only to a screen reader | approved |
| [003494](requirements/non-functional/usability/layout/003494_wizard-fills-window.md) | The wizard screen is one window high with a wide sheet | approved |
| [003800](requirements/non-functional/usability/layout/003800_wizard-body-round-frame.md) | The body of the wizard scrolls in a round frame | approved |
| [003801](requirements/non-functional/usability/layout/003801_wizard-discard-in-bar.md) | On a phone the wizard discards its draft from the bar | approved |
| [003802](requirements/non-functional/usability/layout/003802_wizard-no-step-line.md) | Beside the stepper the wizard shows no step line | approved |
| [002219](style/framework/actions/002219_action-model.md) | An action is data, and the screen places it | approved |
| [002200](style/framework/architecture/002200_apps-fill-screens.md) | An app only fills the screens of the kit | approved |
| [002201](style/framework/architecture/002201_screen-catalogue.md) | The kit has one screen for each page pattern | approved |
| [002202](style/framework/architecture/002202_data-driven-components.md) | A kit component is driven by its inputs | approved |
| [002203](style/framework/architecture/002203_domain-views-in-kit.md) | Domain views are kit components | approved |
| [002204](style/framework/architecture/002204_view-models.md) | A kit view model is a typed interface of the kit | approved |
| [002205](style/framework/architecture/002205_no-app-styles.md) | An app has no stylesheet of its own | approved |
| [002206](style/framework/architecture/002206_ui-features-everywhere.md) | Every UI feature of the kit is on in every app | approved |
| [002207](style/framework/architecture/002207_one-app-config.md) | An app configures the kit in one provider | approved |
| [002208](style/framework/architecture/002208_texts-through-inputs.md) | Content texts come from the app, control texts from the kit | approved |
| [002209](style/framework/architecture/002209_showcase.md) | Every screen and domain view has a page in the kit showcase | approved |
| [002213](style/framework/architecture/002213_style-ratchet.md) | The style lines of an app only fall until they reach zero | approved |
| [002224](style/framework/config/002224_routes-from-helpers.md) | An app builds the routes of a screen with a kit helper | approved |
| [002225](style/framework/config/002225_ports.md) | App data reaches the shell only through ports | approved |
| [002226](style/framework/config/002226_display-settings-in-shell.md) | The display settings and the accessibility menu are part of the shell | approved |
| [002222](style/framework/forms/002222_form-definition.md) | A form is built from a definition | approved |
| [002255](style/framework/forms/002255_field-def.md) | A field of a form is a FieldDef of a fixed kind | approved |
| [002256](style/framework/forms/002256_form-behaviour.md) | A form reports its value, its validity and its dirty state | approved |
| [003421](style/framework/forms/003421_lookup-field.md) | A lookup field searches its options through the app | approved |
| [002293](style/framework/material/002293_material-inside-wrappers.md) | A kit component may use an M3 component of Angular Material inside | approved |
| [002294](style/framework/material/002294_material-tokens-from-kit.md) | The M3 system tokens of Material come from the kit tokens | approved |
| [002295](style/framework/material/002295_material-display-modes.md) | The display modes reach the Material components | approved |
| [002251](style/framework/overlays/002251_dialog.md) | A dialog has a head, a body and a footer group | approved |
| [002252](style/framework/overlays/002252_sheets.md) | Side sheets, bottom sheets and select sheets have one frame | approved |
| [002253](style/framework/overlays/002253_toasts.md) | A toast is sent through the toast service | approved |
| [002214](style/framework/packages/002214_entry-points.md) | The kit has six kinds of entry points | approved |
| [002215](style/framework/packages/002215_layer-direction.md) | An entry point imports only the layers below it | approved |
| [002216](style/framework/screens/002216_screen-anatomy.md) | A screen has a head, a body and fixed places for the rest | approved |
| [002217](style/framework/screens/002217_screen-inputs.md) | A screen takes its frame as data and its content as slots | approved |
| [002218](style/framework/screens/002218_list-detail-contract.md) | The list/detail screen owns the list, the panes and the URL state | approved |
| [002240](style/framework/screens/002240_list-detail-screen.md) | The list/detail screen has a fixed interface | approved |
| [002241](style/framework/screens/002241_detail-screen.md) | The detail screen has a fixed interface | approved |
| [002242](style/framework/screens/002242_form-screen.md) | The form screen has a fixed interface | approved |
| [002243](style/framework/screens/002243_wizard-screen.md) | The wizard screen has a fixed interface | approved |
| [002244](style/framework/screens/002244_settings-screen.md) | The settings screen has a fixed interface | approved |
| [002245](style/framework/screens/002245_public-screen.md) | The public screen has a fixed interface | approved |
| [002246](style/framework/screens/002246_status-screen.md) | The status screen has a fixed interface | approved |
| [002247](style/framework/screens/002247_board-screen.md) | The board screen has a fixed interface | approved |
| [002248](style/framework/screens/002248_calendar-screen.md) | The calendar screen has a fixed interface | approved |
| [002249](style/framework/screens/002249_graph-screen.md) | The graph screen has a fixed interface | approved |
| [002250](style/framework/screens/002250_editor-screen.md) | The editor screen has a fixed interface | approved |
| [002257](style/framework/screens/002257_records-screen.md) | The records screen has a fixed interface | approved |
| [002258](style/framework/screens/002258_record-section.md) | The record section has a fixed interface | approved |
| [002259](style/framework/screens/002259_sections-screen.md) | The sections screen has a fixed interface | approved |
| [002792](style/framework/screens/002792_code-rows.md) | A row shows code in the monospace font | approved |
| [002793](style/framework/screens/002793_external-rows.md) | A row can link to another site | approved |
| [002794](style/framework/screens/002794_group-tone.md) | A row group of a list screen can have the warning colour | approved |
| [002795](style/framework/screens/002795_list-screen-scope-tools-body.md) | The list/detail screen has a scope, tools and a body in place of the rows | approved |
| [002796](style/framework/screens/002796_list-screen-reset.md) | The list/detail screen can reset the search and the filters | approved |
| [002797](style/framework/screens/002797_columns.md) | A detail body can have two columns | approved |
| [003075](style/framework/screens/003075_nested-rows.md) | A row of a tree list tells its level | approved |
| [003291](style/framework/screens/003291_form-head.md) | Every form head is the one component app-form-head | approved |
| [002260](style/framework/shell/002260_framework-config.md) | provideFramework takes one FrameworkConfig | approved |
| [002261](style/framework/shell/002261_port-types.md) | The ports have fixed types | approved |
| [002262](style/framework/shell/002262_route-helpers.md) | The route helpers have fixed signatures | approved |
| [002263](style/framework/shell/002263_frames.md) | The shell has four frames | approved |
| [002264](style/framework/shell/002264_menus.md) | The help, accessibility and account menus come from the shell | approved |
| [002292](style/framework/shell/002292_barrier-report-entry.md) | The accessibility menu has an entry to report a barrier | approved |
| [002798](style/framework/shell/002798_external-statement.md) | The accessibility statement can be on another site | approved |
| [002220](style/framework/state/002220_load-state.md) | A load state is one type for every view | approved |
| [002221](style/framework/state/002221_ui-state-in-kit.md) | A kit component holds its UI state and the app holds the data | approved |
| [002228](style/framework/testing/002228_tests-in-kit.md) | The kit tests a view, the app tests its adapter | approved |
| [002229](style/framework/testing/002229_api-change.md) | A change of a public kit API comes with the change of every app | approved |
| [002223](style/framework/texts/002223_kit-catalogue.md) | The texts of the kit have keys that an admin can override | approved |
| [002237](style/framework/texts/002237_view-texts.md) | Each view brings its own texts | approved |
| [002230](style/framework/types/002230_screen-head.md) | The head of a screen is a ScreenHead | approved |
| [002231](style/framework/types/002231_action-type.md) | The Action type has a fixed set of fields | approved |
| [002232](style/framework/types/002232_list-row.md) | A row of a list is a ListRow | approved |
| [002233](style/framework/types/002233_filter-sort-search.md) | Filters, sort and search are FilterDef, SortDef and SearchDef | approved |
| [002234](style/framework/types/002234_load-state-type.md) | LoadState has four cases | approved |
| [002235](style/framework/types/002235_screen-tab.md) | A tab of a screen is a ScreenTab with a slot | approved |
| [002236](style/framework/types/002236_route-link.md) | A link is a RouteLink | approved |
| [002227](style/framework/views/002227_view-contract.md) | Each domain view has a contract spec before it is built | approved |
| [002270](style/framework/views/002270_graph-view.md) | The graph view takes the canvas, the layout and the kind colours | approved |
| [002271](style/framework/views/002271_board-view.md) | The board views take the board, the rows, the list and the tiles | approved |
| [002272](style/framework/views/002272_calendar-view.md) | The calendar views take the grid, the week, the day list and the entry sheets | approved |
| [002273](style/framework/views/002273_protocol-view.md) | The protocol views take the TOP sheet and the protocol bar | approved |
| [002274](style/framework/views/002274_voting-view.md) | The voting views take votes, ballots and a voting port | approved |
| [002275](style/framework/views/002275_meeting-view.md) | The meeting views take the agenda, the attendance and the dock | approved |
| [002276](style/framework/views/002276_chat-view.md) | The chat view takes messages, events and a file port | approved |
| [002277](style/framework/views/002277_flow-editor-view.md) | The flow editor views take the inspectors, the transition lists and the guard editor | approved |
| [002278](style/framework/views/002278_form-editor-view.md) | The form editor view takes the body of the Formular-Editor | approved |
| [002279](style/framework/views/002279_plan-table-view.md) | The plan views take the line table, the tree rows and the sums | approved |
| [002280](style/framework/views/002280_activity-view.md) | The activity view takes entries | approved |
| [002791](style/framework/views/002791_uml-view.md) | The UML view takes the drawing of the spec explorer | approved |
| [003131](style/framework/views/003131_team-board-icon.md) | A team board shows the icon of the teams | approved |
| [003295](style/framework/views/003295_editable-card-moves.md) | A card that the board marks as editable moves on a read-only board | approved |
| [003323](style/framework/views/003323_form-editor-settings-lists.md) | The settings and lists of the form editor are row groups | approved |
| [003455](style/framework/views/003455_form-editor-audience.md) | The tab Formular of the form editor sets the audience | approved |
| [000074](style/frontend/angular/000074_production-build.md) | Run the production build after style changes | approved |
| [000075](style/frontend/angular/000075_narrow-with-as.md) | A template narrows a signal with as | approved |
| [000076](style/frontend/angular/000076_tailwind-borders.md) | A Tailwind border has a style | approved |
| [000077](style/frontend/angular/000077_load-bar.md) | Only foreground reads show the load bar | replaced |
| [000078](style/frontend/angular/000078_after-next-render.md) | Wait for a render with afterNextRender | approved |
| [000079](style/frontend/angular/000079_ui-kit-parts.md) | Shared UI parts live in the ui-kit | approved |
| [000080](style/frontend/angular/000080_standalone-components.md) | Components are standalone with own files | approved |
| [000395](style/frontend/angular/000395_semantic-tokens.md) | Components use semantic colour tokens | approved |
| [000632](style/frontend/angular/000632_admin-load-state.md) | An admin page shows its load states through app-load-state | removed |
| [000636](style/frontend/angular/000636_no-unused-class.md) | A component stylesheet has no class without a use | approved |
| [000637](style/frontend/angular/000637_admin-container-widths.md) | Container queries in Verwaltung use three named widths | approved |
| [003112](style/frontend/angular/003112_no-template-comments.md) | A template has no comments | approved |
| [003113](style/frontend/angular/003113_switch-for-many-cases.md) | A choice of three or more cases is a switch | approved |
| [003114](style/frontend/angular/003114_shared-markup-is-a-component.md) | Markup that two templates repeat is one component | approved |
| [000034](style/shared/writing/000034_ste-english.md) | Repository texts are written in STE English | approved |
| [000035](style/shared/writing/000035_stupa-in-capitals.md) | STUPA is written in capitals | approved |
| [000036](style/shared/writing/000036_no-task-references.md) | Texts do not refer to old tasks | approved |
| [000037](style/shared/writing/000037_current-fact.md) | Texts state the current fact | approved |
| [000038](style/shared/writing/000038_true-docstrings.md) | A docstring is true | approved |
| [000051](workflow/changes/git/000051_commits.md) | Commits are unsigned and have no trailers | approved |
| [000052](workflow/changes/git/000052_no-auto-merge.md) | A pull request is never set to auto-merge | approved |
| [000053](workflow/changes/git/000053_release-tags.md) | Only the owner tags a release | approved |
| [000054](workflow/changes/git/000054_merge-go.md) | A merge needs the go of the owner | approved |
| [000055](workflow/changes/git/000055_ui-screenshots.md) | A UI change is approved on screenshots | approved |
| [000056](workflow/changes/git/000056_ui-kit-flow.md) | ui-kit changes go to ui-kit development first | approved |
| [000224](workflow/changes/git/000224_target-development.md) | An app pull request targets development | approved |
| [000225](workflow/changes/git/000225_found-bugs.md) | A found bug is fixed, a behaviour change is asked | approved |
| [000423](workflow/changes/git/000423_one-pr-per-package.md) | One branch and one pull request per package | approved |
| [000424](workflow/changes/git/000424_sync-main.md) | Sync main into development first | approved |
| [000425](workflow/changes/git/000425_shared-in-kit.md) | Shared list parts live in the ui-kit | replaced |
| [000436](workflow/changes/git/000436_release-flow.md) | A release goes from development to main by pull request | approved |
| [000628](workflow/changes/git/000628_required-checks.md) | The branches development and main require the CI checks | approved |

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
