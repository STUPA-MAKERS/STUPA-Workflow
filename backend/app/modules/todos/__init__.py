"""To-dos: kanban boards of a team, of one person and of a team.

A team board belongs to the members whose team role holds ``team.board.edit``;
``team.board.configure`` edits its columns, labels and name. A personal board belongs to
its owner only. A team board belongs to the members of its team. A root-team
``team.board.edit`` writes and
``team.board.view`` reads every team and team board, never a personal one, and
neither configures a board or makes a member. A card links to applications, meetings,
agenda items and other cards; a target that the viewer cannot read shows
without its title. There is no audit entry for to-dos: ``todo_event`` is the
timeline of a card.
"""
