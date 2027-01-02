# Changelog

## 1.72.10 - 2026-12-31

- **The importers' error paths are pinned past ninety-five percent.**
  The mermaid, MS Project and gan importers all read foreign files
  with defensive branches no test ever reached - malformed dates,
  unreadable durations, invalid statuses, legacy colour tables,
  dependency metadata in shapes the writer never produces. Dedicated
  BDD suites now feed each importer the broken inputs its guards
  exist for, and all three modules measure over ninety-five percent
  covered: mermaid 95.7, msproject 95.2, gan 96.0.

- **The task form's save machinery is pinned through its conflicts.**
  The effort-reconciliation prompt, the constraint-conflict
  resolutions, the dependency-pulled start dates, the milestone and
  one-calendar dialog variants and the schedule reader's defensive
  ordering check answered to no test. Seventy scenarios now drive
  them directly - including the branches only reachable when the
  live reconciliation is unhooked, which is exactly where a paste or
  a programmatic write lands.

- **The task list's drag, paste and editor choreography is pinned.**
  The grid's deepest machinery - the drop-target thirds, the heading
  drags, the blank-tail materialization that turns an empty row into
  a real task, the clipboard paste paths, the chooser settle and
  focus probes, the link and unlink refusals - read as event
  choreography no unit test could reach. A hundred and fifty BDD
  scenarios now drive the widget through them, and the module's
  coverage climbed past the rest of the codebase's least-covered
  list.

- **Two hundred and forty-two end-to-end journeys drive the real
  application.** A suite of Gherkin scenarios builds plans the way a
  planner does - first tasks, phases by indenting, every dependency
  type with lag, constraints, resources and levelling, baselines,
  clipboard, undo chains, exports in all eight formats, imports
  round-tripped, filtering, sorting, searching, the chart and every
  view - asserting what a user observes rather than the internals,
  so the journeys keep their meaning as the code underneath moves.

- **The toolbar's action handlers are pinned past the menus' shape.**
  The menu tree's arrangement had tests; what each press *does* did
  not. A harness now builds the toolbar on a real window, answers its
  file dialogs by patch and stubs the chart and the task list to the
  slices the handlers ask - and the export family (svg, html, xlsx,
  png, MS Project, gan), the clipboard triad, undo and redo, edit,
  indent, the critical path rows, the grid filter window, the named
  filters and the timeline pane answer to scenarios for the first
  time.

- **The usage grid's task-row menu removes the right row.** The
  right-click menu on an assigned task row misread its own row id, so
  Remove this assignment lost the row it was asked about and the
  removal silently never happened. The id is now read the way the row
  was written, and the scenario that right-clicks the row proves the
  assignment leaves. The same test batch grew the usage grid's and the
  deliverables board's pin-down of their pickers, editors, undo, drop
  targets and status lines toward nine tenths of both widgets.

- **The boards' own filters and edits are pinned.** The deliverables
  board's search, status filter, gutter marks and cell editing, and the
  resource usage grid's search and type filter, answered to clicks and
  keystrokes no test ever made - the task picker's empty window shipped
  in exactly this blind spot. The scenarios drive the widgets the way a
  hand does: type, filter, tick, edit, abandon. Along the way the test
  batch grew past what the full-application fixture can survive in one
  process, so the new grid scenarios build the widget alone, the way
  the board tests always have.

- **The test suite reached the panels and menus it had not pinned.**
  The deliverable reports panel, the task list's right-click menu and
  the dashboard's arithmetic - weighted progress, the donut's slices,
  the summary box, lane packing, label clipping - carried no test at
  all, and a module nobody imports in a test run could ship broken, as
  the export pipeline once did. Forty-six BDD scenarios now pin them,
  and a smoke walk imports every production module by name. CI's
  coverage upload, silent since it was added because hidden files are
  not artifacts, now publishes a readable HTML report per Python
  version.

- **The log's opening line names the version.** Every run writes to
  the same log file, and nothing in it said which version the lines
  came from - an error report carried no way to tell an old build's
  noise from a new build's defect. The startup record now reads the
  version the run is (issue #132).

- **The deliverables board's Assign Tasks window opens filled again.**
  The checklist it draws lost its drawing routine to a refactor, so the
  window came up empty with a NameError and no task could be assigned
  from it. The routine is restored, and the window's rows, ticking,
  filtering and Assign now carry tests (issue #129).

- **A finished task is never late.** Late Tasks reads two doors into
  lateness - a deadline or constraint in trouble, and a finish already
  past with the work undone - but only the second spared a completed
  row, so a done task with a missed deadline still painted. Both doors
  now agree with the function's own word: a done row is never late
  (issue #130).

- **Filter names are unique in any letter case.** The guards that keep
  two filters from sharing a name compared exactly as typed, so "late
  tasks" saved happily beside the built-in "Late Tasks" - two menu rows
  for one name, only the first answering. The taken-names check now
  reads caselessly at save time, at copy time, and when old files are
  loaded (issue #131).

## 1.72.9 - 2026-12-30


- **Dependency refresh.** Plotly moves to 7.3 for the charts, holidays
  to 0.111 behind the EU holiday calendar, and narwhals to 2.31 with
  them. These are compatible same-major updates; the remainder of the
  runtime set stays on its current supported lines.

## 1.72.8 - 2026-12-04


- **Dependency refresh.** Plotly moves to 7.2 for the charts, certifi
  to 2026.11.20 for the update check's certificate bundle, and packaging
  to 26.4. These are compatible same-major updates; the remainder of the
  runtime set stays on its current supported lines.

- **The footer view tabs stay centred.** The status line and the zoom
  controls flank the tab bar in columns whose widths followed their
  contents, so the centred strip wandered sideways with every view that
  changed either neighbour. The side columns now share a uniform width,
  and the tabs sit still.

- **SonarLint maintenance clears 361 findings.** The cleanup
  removes redundant collection copies, constructor-call noise, duplicated
  literals, regex verbosity and dead stores, flattens nested conditional
  control flow, uses modern iteration, dictionary-literal and logging
  idioms, aligns a handful of type hints and private helper names with
  the interfaces they already implement, and rewrites composite or
  self-defeating test assertions so failures name the condition that
  actually failed. Window constants no longer sit under names such as
  `title` and `geometry` that Tk already uses, the Xlsx and Mermaid
  importers read dependency references linearly instead of through
  backtracking expressions, and the first layer of oversized scheduling, importer,
  baseline, chart, ribbon and export routines is separated into named
  helpers. No application behavior is meant to change; the value is a
  smaller, more honest static-analysis baseline for the rest of the
  1.72.8 work.

## 1.72.7 - 2026-11-12

- **Restoring from an overgrown panel brings the panels back.** The
  canvas does not re-clamp where it is scrolled to when the scroll
  region shrinks, so a reader who had panned deep into a maximized
  panel and clicked restore got back an empty board - the grid was
  drawn, just off the edge of where the view still pointed. The view
  now goes home when the scroll region goes.

- **An overgrown dashboard panel can always be closed.** The restore
  glyph rode the panel out to the far end of the scrollable drawing -
  an enlarged chart nobody could reach a handle on - and a double-click
  on it restored the grid then promptly re-maximized the panel under
  it, because the double answers a panel the single click had already
  dismissed. The glyph now stays pinned to the edge of the screen while
  the content scrolls beneath it, and a double-click on a glyph is left
  to the click that already acted on it.

- **Milestones show on the Duration-per-Item panel.** A milestone holds
  no duration, so the bar chart gave it a name over empty air where
  every other row had a bar. It now stands on the axis as the same
  diamond the Gantt chart gives it.

## 1.72.6 - 2026-11-12

- **Binary .mpp imports keep the file's own hierarchy.** A generated .mpp
  can store its rows out of outline order and jump outline levels - a
  level-7 task parked under a level-5 it does not belong to, or children
  rows away from their summary. The outline-level stack read those as
  parent-child edges the file never made, and one imported a task under a
  same-named row in another phase, so its ordinary link became one
  against its own parent - a knot the rescheduler pulled on forever,
  drifting dates years into the future and never settling. The import
  now wires each row to the parent the file itself names, walking up to
  the nearest ancestor that made it into the plan, and lays the tasks
  out in the order that outline describes.

- **A saved plan's own start and end dates are read back.** The file
  reader had already turned them into datetimes by the time the project
  was rebuilt, so every load warned they were unreadable and dropped
  them - harmless noise on a plan with tasks, whose dates are recomputed
  anyway, but a blank plan quietly lost the window it was saved with.
  They are now taken as they stand.

- **An enlarged Duration-per-Item panel scrolls instead of smearing.**
  Double-clicking the dashboard's Duration per Item panel on a long plan
  used to stretch the same unreadable chart over the whole board -
  hundreds of bars a pixel wide each, labels lying on each other. The
  maximized panel is now drawn at a width worth reading - a minimum band
  per task - and a horizontal scrollbar appears to take the board to the
  parts the viewport cannot show, with the wheel panning sideways too.
  The names under the bars alternate between two steps, so the labels of
  neighbouring tasks stop lying on top of each other. The grid view is
  untouched: compact is still what an overview is for.

- **The Gantt chart keeps up with a scrolled task list.** The list ends
  in a tail of empty placeholder rows, and the tree counts them into its
  scroll fraction - but the chart matched the fraction against task rows
  alone, so it trailed the list by the tail's share: level at the top,
  about two rows behind by the middle of a large plan. The chart now
  counts the same rows the tree does, down to a part-row, so bars stay
  on their lines however far down the plan goes.

## 1.72.5 - 2026-11-11

- **Dependency refresh.** The bundled libraries move to their current
  releases: Plotly 7.1 for the charts, Pillow 13 for the PNG and PDF
  exports, tkinterweb 4.25.5 with Tkhtml 2.3, holidays 0.108, narwhals
  2.28, certifi 2026-10-23 and PyInstaller 6.22.3 for the builds. The
  test stack moves with them - pytest 9.2 paired with pytest-bdd 9, the
  combination pytest-bdd is written for, after pytest-bdd 8 on pytest 9
  broke a release run mid-build. Nothing in the application itself
  changed; this is maintenance that keeps the packaged build on
  supported library lines.

## 1.72.4 - 2026-11-11

- **Binary .mpp files import directly.** File > Import > MS Project used
  to meet a binary .mpp with an information box telling you to open it in
  Project and Save As XML - the only complete reader was a large Java
  library that cannot go inside a self-contained package. The reader now
  bundled is pymppwriter, a small pure-Python package that reads the
  MPP14 format every Project since 2010 writes, taking each field's
  offset from the field maps the file itself carries rather than a
  guessed record layout. The plan that comes back is the same one the
  XML path produces - the outline, dates, durations, links with types
  and lags, progress, milestones, priorities, notes and SNET
  constraints. An .mpp it cannot take - older than Project 2010,
  password-protected, or damaged - still gets the Save-As-XML guidance,
  and still as an information box rather than an error, because the file
  is intact and its owner did nothing wrong. Resources, assignments and
  baselines are not mapped yet, the same as on the XML path.

## 1.72.3 - 2026-10-26

- **Right-click "Create &gt; Task" now inserts a blank row like every other
  new-task gesture.** The context menu still opened the old create task
  dialog - a pop-up you had to close - while the Edit menu and the
  keyboard shortcut had moved on to the inline blank row (issue #128).
  The Task entry now drops the same empty line below the row you opened
  the menu on, ready to type into. Phase and Milestone keep their
  dialogs, and right-clicking the blank tail behaves like the empty
  space instead of failing.

## 1.72.2 - 2026-10-08

- **Left and Right arrow keys now scroll the task list horizontally.**
  The task grid used to let the arrow keys expand and collapse task
  hierarchies. They now scroll the visible columns left and right, which
  is what people expect from the arrows in a focused list (issue #112).
- **A keyboard shortcut for Delete.**
  Command+Backspace on a Mac, Ctrl+Backspace everywhere else, deletes the
  selected rows - the same command the ribbon's Delete runs, on whichever
  of the three views is on top. While a text field has the focus the keys
  keep editing text (issue #114).
- **Menus, buttons and keys follow the view on top.**
  Commands used to reach the task list no matter which footer tab was
  showing, and switching views left the keyboard behind: on Deliverables
  the arrow keys only worked after a click, and coming back to Task
  Planning they stopped answering at all. Now the keyboard moves to the
  view's own list the moment the tab changes, the ribbon greys out what
  does not apply there - New Task, linking, the chart views, the grid
  filters on the other views; Copy, Cut, Paste, Delete and the outline
  commands on Resource Planning - and a key press that reaches a command
  anyway says on the status bar where it belongs instead of acting on a
  grid nobody is looking at (issue #116).
- **Clearing a progress cell no longer raises an error.**
  Deleting the 0 from the grid's Progress box and then pressing a preset
  button used to pop up an error before the button's answer arrived. An
  empty box - or the "N/A" a derived cell shows - now simply commits
  nothing, and the preset lands as expected. The Deliverables grid's
  Progress cell treats empty input the same way (issue #117).
- **The active ribbon tab is now unmistakable.**
  The tab of the page showing used to pick up only a faint hover-grey,
  easy to miss. It now wears the app's accent colour with bold white
  text - the same treatment the File button beside it has - while the
  other tabs stay quiet (issue #118).
- **Deliverable health colours finally show.**
  Rows on the Deliverables grid could still come out in the plain text
  colour: the row's striping tag and its health tag both set the text
  colour, and which one wins is left to tag priority. Now each tag sets
  a different option - the band owns the background, the health colour
  owns the text - so green, blue, grey, amber and red always reach the
  screen. The Deliverable Status Report's rows get the same striping and
  colours, and a drag's drop-target highlight can no longer be hidden
  the same way (issue #121).
- **New rows insert as blank placeholders.**
  The new-task shortcut and button used to open a dialog before a row
  existed. They now put a totally empty row above the cursor - no name,
  no type, its cells reading N/A - with the name cell open for typing.
  The first field filled - a name, a duration, a start, a type, a link
  or a percentage - turns the row into a one-day Task from the project
  start and defaults the rest, so a row can never come out half-made.
  A placeholder draws nothing on the chart and writes nothing extra to
  the file; deleting it or undoing the insert removes the line as it
  was (issue #115).
- **The Gantt chart marks the selected rows.**
  The rows picked in the task list are now banded across the chart, so
  a selected task stays visible however far the chart is scrolled.
  The band is drawn into the chart itself and scrolls with it; exported
  charts carry no selection, so none is drawn there (issue #119).
- **The dashboard gains a Deliverables panel.**
  A fifth panel lists the plan's top-level deliverables as progress
  bars, each filled in the colour its health wears on the Deliverables
  grid - green done, blue on track, grey not started, amber at risk,
  red overdue - with the percentage written in the same colour so a 0%
  overdue bar still reads red. The panel checklist and exports include
  it, and the board now allows six panels so all five can show at once
  (issue #120).
- **Dashboard is a footer view of its own.**
  The dashboard used to stand in for the chart in the right-hand pane.
  It is now a fourth tab in the footer bar beside Task Planning,
  Resource Planning and Deliverables - a full-window view the ribbon
  button, the View > Charts entry and the footer tab all land on, with
  the task-only ribbon commands greyed out while it is on top
  (issue #122).
- **The deliverable editor assigns tasks in a tab, not a pop-up.**
  Edit Deliverable is now tabbed like the task editor: General keeps
  the row's fields, and a Tasks tab lists every task in the plan as a
  checklist, ticked where the task counts toward the deliverable - the
  task editor's Deliverables tab turned around. The ticks land in the
  same single undoable Save as the rest of the form, and Cancel takes
  them back like any other field. The right-click menu's Assign Tasks
  checklist stays, since it is how several marked rows are assigned at
  once (issue #123).
- **The task grid ends with blank rows you can type into.**
  An empty plan used to open on a bare canvas, with no hint that the way
  to start was a keystroke. The grid now always ends with a block of
  uncommitted blank rows - twenty-five, or enough to fill the window
  plus one when it is taller - that look and edit like any other row but
  hold nothing: no task, no number, nothing a save or an export would
  write. Typing into one is the decision that makes it real: it becomes
  a row of the plan, every blank drawn above it comes with it as an
  undecided placeholder row so the one filled keeps its place, and the
  tail refills so there is always somewhere left to type. Opening a
  cell and clicking away commits nothing - an untouched blank is never
  part of the plan, never shows on the chart, and never enters the undo
  history (issue #111).
- **Show and hide indented rows from the View menu.**
  Two new entries - Show Indent Tasks and Hide Indent Tasks - do from
  the menu what clicking each row's fold arrow would: Hide folds the
  selected rows' children away, and Show opens every folded level
  beneath them again at once, the pair Microsoft Project calls Hide
  and Show Subtasks named for what the plan actually has - indented
  rows, not a sub-task type. A selection with nothing under it is
  answered in the status bar rather than in silence, and both commands
  belong to the Task Planning view, saying so on another tab (issue
  #113).
- **The Resource Planner sees pool changes as they happen.** A
  resource added or removed in Resource Information used to reach the
  board only when the reader switched away and back: the window wrote
  the repository, and the app refresh never included the board. Every
  apply and delete now tells the app the pool moved, and update_all
  redraws the Resource Planning view like the other tabs (issue #125).
- **The pool's type filter answers for the heat map too.** Filtering
  the resource pool to Named, Generic, Team or Cost now shows the same
  set of rows in the heat map - the two lists answer one question.
  Cost resources hold a row in each, their heat-map cells blank since
  they commit money rather than hours, and picking a task or a
  resource repaints the projected-load overlay straight away rather
  than on the next refresh (issue #127).
- **The board's task list stops hiding indented rows.** Parents
  arrived folded, and - because the fold bookkeeping read an option
  that does not exist - every refresh folded them again, so assigning
  a task made its indented children vanish. Rows now open by default
  and stay open; a branch the reader folds is the one thing
  remembered as closed (issue #124).
- **The resource matrix is three panels wide.** The Task Inspector
  used to take a quarter of the width to repeat what the selected row
  already said plus two buttons. Its fields are columns in the task
  list now - cost and priority join effort, duration and status -
  its Assign Task and De-assign buttons sit under the list they act
  on, and the assignee preview moved under the resource pool, which
  is the pick it reads. What is left is the task list, the pool and
  the heat map, in the same draggable split (issue #126).

## 1.72.1 - 2026-10-07

- **Project name and file name are now clearly separated.**
  The window title shows the file name so you always know which file is
  open. The Title field in Project Info is kept for friendly display
  names and is used on exported charts and PDFs; if you leave it alone,
  exports use the file name. Renaming the file is done with Save As
  (issue #86).
- **Task grid gains a Resource column.**
  The grid now shows assigned resources by name; the column is listed in
  the Task Grid settings alongside the others and can be hidden or
  rearranged (issue #97).
- **Deliverables right-click menu now mirrors the Task List layout.**
  Copy, Cut, Paste and Paste as Sub-deliverable sit right after Edit and
  Delete, in the same order as the task list uses, so muscle memory works
  across both grids.
- **Deliverables Delete from the toolbar/menu now targets the front view.**
  When the Deliverables tab is active, the keyboard, ribbon and menu Delete
  commands remove selected deliverables instead of deleting from the task
  list (issue #109).
- **Deliverable progress and health colour refresh with task edits.**
  The Deliverables board re-rolls derived progress before redrawing, and
  the health tag is applied last so its colour is no longer hidden by the
  banding foreground (issue #110).

## 1.72.0 - 2026-09-30

- **Logging covers the gaps the recent features left.** The dashboard's
  panel ticks and maximize, the timeline's style picker, clearing the
  grid's sort and filters, and a sort that fails mid-rebuild all write
  to the log now. So do the quiet corners that ate trouble before: a
  date or weight a saved file holds but the reader cannot parse warns
  rather than silently defaulting, a corrupt settings.json is said
  rather than read as empty, a backup that could not be made on save is
  noted, and import fields that arrive malformed (a completion, a
  duration, a link's lag, an outline level) warn with the task they
  belong to instead of landing as zero unexplained.
- **A leak plugged, dead code out, and copies made one.** An AutoFilter
  dropdown stayed referenced by the window's click watcher after it
  closed, pinning the dead popup in memory - it unregisters on destroy
  now, the way the toolbar's own menus do. Five never-called helpers
  and their unused imports left the files that carried them, the four
  exporters and the project save share one atomic-write helper instead
  of five copies of the same temp-file dance, and the dashboard and the
  timeline share their resize-and-redraw skeleton through a small mixin
  rather than two copies free to drift.
- **The task list sorts, and its headings can carry filters.** A click
  on a column heading sorts the rows by that column - ascending, then
  descending, then back to plan order, with the arrow the sorted column
  wears in its heading (issue #46). View > Sort By... opens the
  three-level sort dialog for "Duration descending, then Start Date
  ascending, then Progress ascending" (issue #45). Every sort arranges
  siblings inside their own level of the outline - a sub-task is never
  pulled out from under its summary - and the plan's own order is what
  clearing the sort returns to. View > AutoFilter turns MS Project's
  heading dropdowns on and off (issue #81): while it is on, a heading
  opens its column's sort rows plus the checklist of values the cells
  actually show, where unticking hides the rows carrying them - a match
  keeping its ancestors, as the other filters do. Switching AutoFilter
  off clears the checklists with the arrows.
- **Assigning a resource asks for its share, and a click picks it.**
  "Assign Task" on the Resource Planning board used to land every
  person and team at 100% of their week, with the only way to say less
  buried in the task editor - so "Szefi at 30%" could not be done from
  the board at all (issue #99). Assigning now asks how much of the
  resource's time the task takes first - the Units figure, 30 for a
  third, 100 for all - and cancelling asks nothing and changes nothing.
  In the task editor's Resource tab, a single click on a dropdown row
  now adds it (only a double-click or Enter did before, with nothing on
  screen saying so), and the assignment column is labelled "Units (%)"
  rather than the ambiguous "Split (%)".
- **A dashboard you arrange, and a timeline you choose.** View > Charts
  now holds three views - Gantt Chart, Dashboard and the new Timeline -
  and both boards export to PNG and PDF through the Actions > Export and
  Share gallery entries, in the appearance the screen is showing (issues
  #66, #83). The dashboard gains a Panels checklist on its header strip:
  untick a chart to hide it and tick it back, four at most, laid out two
  to a row; double-click a panel - or its title glyph - to enlarge it to
  the whole board, and Escape or "All panels" brings the grid back. The
  selection is kept in the application settings, so it is your dashboard
  rather than something a project file carries. The timeline draws the
  rows whose "Show in timeline" switch is on - the checkbox finally means
  what its name says - in one of five clickable styles taken from the
  issue's examples: Lanes, Roadmap, Callouts, Chevrons or Phases. The
  Style button on its header swaps them, exports write the one on show,
  and the pick is remembered in settings. The MS Project style the issue
  called useless is deliberately not among them.
- **The project name and the file name keep up with each other.** Save
  As suggests the project name as the file name - spaces and unsafe
  characters written as underscores - and while the name is still
  suggested rather than chosen, renaming the plan under Settings >
  Project Info moves the save to a file of the new name, leaving the
  old one on disk. A file name picked by hand, or the file a plan was
  opened from, is locked: renaming the plan does not rename it. And a
  plan still carrying its placeholder name takes the first file name
  it is saved to as its name, which Project Info can still change
  afterwards (issue #91). The card and dialog are titled "Project
  Info" now, matching the "Resource Information" naming.
- **Filter names are one-of-a-kind, even in old files.** Files saved
  before the name guards could carry two filters of a name - or one
  named like a built-in - which drew as identical menu rows where only
  the first answered (issue #80). Loading now renames the repeats
  ("X (2)", "X (3)"), so every row in the Highlight and Filter menus
  names exactly one filter.
- **The resource editor's Assigned Teams tab works.** A redraw was
  rebuilding the pending assignments from the saved memberships on
  every draw, so Add, Remove and the double-click each applied and were
  immediately thrown away (issue #96). The box now lists only the teams
  the resource actually belongs to - everything else sits in the Add
  dropdown - Add lands a team at the typed split (one person can split
  across teams, 50/50 included), Remove drops the selected row, and a
  double-click re-asks a row's split.
- **Show in timeline is off by default everywhere.** The checkbox was
  only off for tasks the create dialog made; a task built any other
  way opened its editor with the box ticked (issue #72). The model
  default is off now; imports and plans written before the field
  existed still arrive drawn, because their rows were already showing.
- **Saving no longer pops a dialog.** The star leaving the title bar is
  the confirmation; the "saved successfully" popup is gone (issue #87).
- **Copying rows does not copy their wiring.** A pasted task used to
  carry its predecessor links - re-pointed at the other copies when
  they came along - plus its resource assignments and progress. Only
  the row's own fields travel now: name, dates and duration (issue
  #62). Cut is untouched - that is a move, and a move keeps everything.

- **The task form shows everything without scrolling.** The General tab
  needed seventy pixels more than the window gave it, and the deadline
  sat at the foot of a scrolled Advanced tab (issue #75). The rows now
  pack closer - a heading is 13 rather than 15 points, the air between
  fields is halved, and "Show in timeline" and "Bar shape" share a row -
  while the calendar dropdown joins the dates under Schedule instead of
  heading a section of its own. On the Advanced tab the Deadline section
  is first, the order Microsoft Project opens with, rather than the last
  thing a scrollbar hid. Every field stays readable and full-sized; only
  the space around them tightened.

- **Update Project reschedules work behind the status date.** The status
  date was only a marker - reaching it changed nothing on its own. The
  Project tab's new Status group, and Actions > Update Project..., open
  the window Microsoft Project names: unstarted tasks and milestones
  move to begin on or after the date, a task underway whose finish is
  already behind it keeps its start while the work still to do resumes
  on the date, and linked successors settle after both. Completed,
  inactive and must-on-a-date rows are left alone - a pin cannot move
  without breaking what it promises. One press is one undoable change
  (issue #89).

- **The Advanced filter speaks SQL.** The query language takes the
  spellings a reader already knows - like and not like with the % and _
  wildcards, <>, in and not in, between a and b, is null and is not
  null, and strings quoted single or double - while ~, !~, within and
  is empty keep parsing so saved queries still run (issue #82). The
  autocomplete offers the SQL forms. And the Basic tab's text boxes
  filter on whatever is typed: the three-letter minimum is gone, so a
  single character narrows the list the way LIKE '%a%' would.

- **Set and Clear Baseline act on the whole project.** The Scope
  section - Entire Project or Selected Tasks Only - is off both
  dialogs, the way the feature underneath already worked: every
  baseline captures and clears the entire plan (issue #84).

- **Two more built-in highlight filters.** "Tasks With a Named
  Calendar" paints every row carrying its own calendar override rather
  than the project's default, and "Tasks With No Resources" paints the
  work nobody owns - a dangling assignment counting as unassigned, the
  way an empty Resources cell does (issue #98). Both sit in the
  Highlight menu's Built-in section and, like every built-in, copy into
  editable rules - the new Resources field answers the second and is
  available to custom filters and queries too.

- **The Highlight filters behave like a managed set.** An active
  highlight recomputes on every change, so a task edited out of
  "Unstarted Tasks" loses its yellow without the filter being picked
  again (issue #67). Late Tasks now also paints work whose finish is
  already behind the status date - or behind today where the plan
  carries none - rather than only constraint and deadline conflicts,
  and Summary Tasks catches every row that holds children, not only
  phases (issues #76, #68). The dropdown marks its two halves Built-in
  and Custom (issue #78), and the More Filters window is larger, marks
  its built-in rows, opens with the active filter already selected,
  lets built-ins be copied into editable rules, refuses duplicate
  names, and shows copies and deletions the moment they happen
  (issue #79). Filter definitions gain the Summary, Late and Deadline
  fields - "is empty"/"is not empty" included - and the Type choice
  offers every type the vocabulary knows, Phase included, whether or
  not the plan currently uses it (issue #77).

- **The Deliverables view works like the task list.** The rows are
  numbered D-001 so they cannot be read as task numbers, assigned tasks
  sit under their deliverable in muted text, and the column that owns a
  deliverable is called Responsible (issue #105, #106, #107). A row's
  text takes its health colour - grey unstarted, blue on track, red
  past due, green done - and the header's Overall chip answers for the
  whole list, amber while a late row can still catch the final deadline
  and red once it cannot (issue #102). Double-clicking a deliverable
  opens a full editor - every field plus the description and acceptance
  criteria, saved as one undoable change and guarded against closing
  with edits unsaved - and double-clicking an assigned task opens that
  task's own editor (issues #101, #103, #104). The task picker selects
  the way every list does - Shift for a range, Ctrl/Cmd to add - and
  Add/Remove apply to the whole selection at once (issue #100). The
  right-click menu follows the task list's order and Copy, Cut, Paste
  and Paste as Sub-deliverable work on branches there - including the
  ribbon's clipboard buttons and the keyboard shortcuts, which used to
  reach the task list underneath whatever view was showing - and the
  View ribbon gains a Deliverables group whose Reports button opens the
  RAG summary, the status distribution and the Deliverable Status
  Report (issues #108, #109).

- **A new task lands where the cursor is.** Choosing Task from the New
  Task menu appended the row to the end of the plan no matter what was
  selected, and the keyboard route dropped it below the cursor retyped
  as a Subtask. Both now take the selected row's place and push it down,
  the way the reference tool's insert and this application's own paste
  already behave - and the type follows the level it lands at, so a row
  made beside a phase's task is a Task, not a sub-task (issue #59).

- **A Subtask can hold rows of its own.** Plans, imports and indents
  could all build a grouping row typed Subtask, yet the paste rules
  refused to place anything inside one - which read as the empty-named
  row refusing pastes (issue #56). A milestone is now the only true
  leaf: pastes, Paste as Sub-Task and the toolbar's parent pickers all
  agree that a sub-task group is a container, so pasted rows land inside
  it rather than being refused.

- **Retyping a grouping row to Milestone no longer scatters its rows.**
  A milestone cannot hold children, but converting one used to dump
  every sub-task at the top of the plan - and because the reparenting
  ran inside the refresh, outside the save's undo record, Undo could not
  put them back. The rows now move up exactly one level to the
  milestone's own, a nested group keeps the rows under it, and the whole
  change is one undoable step (issue #58).

- **The Progress column is editable in the task list.** Completion used
  to be reachable only through the editor or the ribbon's preset
  buttons; a double-click on the cell now opens a typing box like the
  schedule columns take. A figure off the ends is clamped to 0-100, a
  non-number is refused with a reason, the write is one step in the undo
  history, and the summaries above re-roll the moment it lands. A
  summary row's cell still opens the editor - its figure is rolled up
  from the work beneath it, not typed (issue #61).

- **Mark on Track is two named presses, not a guessing game.** The
  control used to be an unmarked icon beside a chevron whose menu
  offered the selected tasks and the entire project - so the button
  and the menu's first item did the same thing, and nothing said which
  rows a press would move. The chevron is gone; the group now carries a
  Selected button and a Project button, each doing exactly what its
  label says, and the project press still needs nothing selected
  (issue #60).

- **A group row's Progress box no longer pretends to be editable.** A
  phase's percentage box was greyed, but a task or sub-task holding
  children was not - so the box took a number, the save kept it, and
  the roll-up quietly put the old figure back (issue #65). Any row
  with children now greys the box, as a phase always did; marking the
  work beneath it stays the percentage buttons' job.

- **The task editor says what its display settings set.** The Display
  section is now headed Gantt Chart Display, and its fields are named
  Bar color and Bar shape so it is plain they paint the chart's bars
  and nothing else. Bar shape finally does something, too: the choice
  was stored on the task but no renderer read it. Rectangle draws
  square-ended bars, Rounded draws pills, and Default keeps the chart's
  own slight round, on screen and in the static exports (issue #69).

- **A new task runs one day, not a week.** The create dialog used to
  seed a seven-day task; it now offers the reference tool's own one
  working day, through the plan's calendar as before (issue #74).

- **The Subtask type is gone; indentation is the hierarchy.** A task
  nested under another used to be retyped Subtask, which meant the
  ribbon, the editor and the context menus each offered a type that
  was really just a parent link in disguise. Indenting now keeps a
  task a Task - only the parent link changes - and every place that
  offered Subtask (the New Task menu, the editor's type list, the
  toolbar and context menus) offers the real types instead. Saved
  plans and imports carrying the old type load unchanged, their
  Subtask rows reading in as Tasks under their parents (issue #63).

- **A milestone is a switch on a task, not a type of its own.** The
  Milestone entry is gone from the Type lists - what remains is the
  Is Milestone switch, kept exactly where it was. A milestone now has
  a finish: the same day it starts, where a type-based one carried no
  end date and read N/A in the grid and the exports. Its duration box
  is editable again, and the two say the same thing - a nought typed
  into Duration switches the flag on, a real length typed on a
  milestone switches it back off and makes it a task, and un-ticking
  the switch hands the row a day again. Every conversion is one
  undoable step, saved plans and imports carrying the old type read
  in as flagged Tasks, and filters asking type = Milestone still find
  them (issue #73).

- **The welcome screen can open an existing project.** The startup
  dialog offered a new plan, the sample and the recent list, but no
  way at a project file it had not met before. Open Existing
  Project... now sits under New Empty Project, opening the same file
  chooser the toolbar's Open uses (issue #71).

- **The stray "Source..." menu on macOS is gone.** A Tk application that
  builds no menubar of its own is handed a default one, and its File
  menu carries an item that opens a file dialog waiting for a Tcl script
  to run. The window now owns its menubar - the Aqua-provided Apple and
  application menus plus a Help cascade pointing at the user guide - so
  the default, and the script prompt with it, no longer appears
  (issue #55).

- **The chart's rows sit level with the list's, top to bottom.** The
  zoom strip used to ride inside the chart's pane, taking a row or two
  of height, so the last bar could never reach the last row of the
  grid - and editing a task measured the list mid-rebuild or left the
  rebuilt canvas at the top, scattering the rest. The controls now live
  in the status bar beside Close, where the reference tool keeps them,
  and zoom widens the chart's days without ever touching a row height.
  Where the rows start is measured once and kept until the panes move,
  a redraw hands the chart back the row the list is scrolled to, and
  the wheel and scrollbar on either side move the pair together
  (issue #70).

- **The footer's Close button is gone.** A bare Close sitting in the
  status bar read as if it closed something in particular, yet it quit
  the whole window - the job the window's own close control already
  does. Closing still runs the save-first prompt; the zoom controls
  now own the right of the status bar (issue #85).

- **The calendar menu entry says Calendar, not Working Week.** The
  Project ribbon's Calendar group opened Calendar Settings from a
  button labelled Working Week - one tab's name standing in for the
  whole dialog. The button is now Calendar, its tip Calendar
  Settings..., matching the window that opens (issue #94).

- **The test suite finishes its migration to pytest-bdd.** Every
  pure-logic and domain unittest module is now a feature file and step
  definitions, one scenario per test; modules that mixed both were
  split so the parts that drive a real window stay in unittest and the
  rest moved across. The CI log names each scenario instead of
  counting percentages, and the test job measures branch coverage over
  the whole suite - both halves, not only the one pytest sees. Tk
  teardowns across the suite destroy children before their root,
  ending the `ttk::ThemeChanged` floods that surfaced file by file on
  CI.

- **The stored plan order is the order on screen.** The No. column is
  what the user edits and what dependencies refer to, but the project's
  own task list could drift from it: a task added under a parent landed
  at the flat list's end while the grid drew it under its parent, and
  cut-and-paste, milestone promotion and project load could do the
  same. Anything walking the stored list - the exported chart, the
  saved file, some import paths - then presented a sequence the screen
  never showed. The flat list is now kept in the grid's order at every
  mutation point, so the "No." sequence the user sees is the plan
  itself (issue #64).

- **The compared baseline is drawn bold in its menu.** The Compare
  Baseline list marked the row being compared against with an "[Active]"
  suffix and nothing more - a quiet answer to a question asked at a
  glance. That row, or None (Current Only) while nothing is compared,
  now draws in the menu's heavier weight on both surfaces that offer it
  - the ribbon's Compare Baseline button and the Actions > Baseline
  sub-menu (issue #88).

- **The resource window is called Resource Information.** The Settings
  hub's Resource card offered an "Open Resource Settings" button under
  a "Resource Settings" heading, and the window it opened titled itself
  "Resource Settings - Manage Resources, Teams, Materials & Costs".
  All three now say Resource Information - the name the reference tool
  gives the same dialog - and the ribbon's Resources button tip and the
  user guide follow (issue #90).

- **Opening a file brings back everything that was saved.** The loader
  copied the plan's name, tasks and dates field by field, and the list
  was short - the status date, schedule direction, deadline, priority,
  working hours, calendars and the grid layout were all left behind, so
  a saved plan reopened with its Project Status blank and half its
  settings back at the defaults. New Project, Close Project and the
  importers kept the same partial set in the other direction, leaking
  the old plan's rules into a plan that had never seen them. The whole
  persisted state is now taken on or cleared as one set at every one of
  those points (issue #93).

- **The plan itself can follow a named calendar.** Project Settings
  offered a Calendar menu that was built, shown and never read -
  picking a named calendar there did nothing at all. The choice is now
  stored on the plan, survives the file, and is what tasks that name no
  calendar of their own are scheduled on; the working-day axes, the
  baseline maths and the exports all read it. The calendar the plan
  names is still editable in Calendar Settings alongside its own
  (issue #93).

- **Calendar and baseline preferences outlive the file.** The named
  calendars and the baseline slots' names and colours used to live only
  inside the project file, so they were rebuilt for every project and
  lost the moment the program closed without a save. Both are now kept
  in the application's own settings - a calendar built in one plan is
  offered to the next, and a slot's name and colour read the same
  whichever plan is open - while the file's own values still travel
  with it and are folded into the library on open (issue #92).

## 1.71.6 - 2026-09-15

- **A deep dependency chain can no longer break a Mermaid export.** The
  export walked the links recursively, so a chain past the interpreter's
  limit ended in a RecursionError instead of a file, and a loop in the
  links could not return. The walk is an explicit stack now - the same
  shape the scheduler's own ordering takes - and both cases are covered
  by new scenarios.

- **The task list finds every parent in one pass.** Rows used to be
  placed by sweeping the whole plan once per level of nesting - deep
  imported hierarchies made that quadratic. The tree now groups children
  by parent once and walks each subtree directly, so any depth populates
  in a single pass; a row whose parent is missing or filtered out still
  lands at the top level, and a parent-child loop cannot hang the
  refresh.

- **Rescheduling no longer rebuilds its own order every pass.** The
  settling loop re-ran the full topological sort and summary scan on
  each of its passes, though only dates can move inside it. Both are
  worked out once up front now, and the dependency analysis builds its
  child map once rather than once per link.

- **Undo snapshots skip a copy of nothing.** Each snapshot used to
  deep-copy the resource pool's serialised form - already a fresh tree
  with nothing shared. The copy is gone; the restore still guards the
  stored snapshot the way it always did.

- **A refresh cannot stack inside itself.** A change raised while the
  window was mid-rebuild used to be able to nest a second full rebuild
  inside the first; it is marked and run once more after the refresh
  finishes instead.

- **Housekeeping, verified not decorative.** A static-analysis pass
  cleared unused imports, dead locals and a duplicated test class that
  was silently shadowing its own tests - each removal checked for
  re-exports and call sites first. A flake8 configuration matching the
  codebase's own style now keeps the findings usable.

## 1.71.5 - 2026-09-15

- **The status bar follows whatever is selected.** The line at the foot
  of the window now answers for the view on top: a task in the task
  list reads the same dates-progress-dependencies line it always did,
  a resource picked on the Resource Planning board names its kind,
  capacity and task count (a member seen under its team says so), a
  deliverable shows status, progress, due date and task count, and a
  task row under either board describes the task. Switching views
  restores the incoming view's own selection, a view sitting underneath
  can no longer overwrite the bar, and the project summary shows only
  while nothing is selected.

- **No more black flash between ribbon tabs.** The pages were packed
  and unpacked on every switch, which left the band's dark canvas
  showing for a frame; they are stacked once now and the active one is
  raised, so a switch never unmaps a widget.

- **Priority pickers run highest to lowest.** The task editor's
  dropdown and the deliverables' Set Priority menus now list Critical
  down to Minimal, the way MS Project presents its own. The ladder
  itself still runs ascending - the leveller's rank reads it - so only
  the presentation changed.

- **One levelling preview at a time.** A second Level... press now
  raises and re-runs the window already open instead of stacking
  another - one that could still apply against a stale plan. Reopening
  rebinds the project and options first, so a plan reloaded while the
  preview sat open is previewed as it now stands.

## 1.71.4 - 2026-09-15

- **Resource levelling, with a preview.** The Project tab gained a
  Leveling group: **Level...** opens a window that runs the leveller on
  a scratch copy and shows what would change - each task's was/becomes
  dates and delay in working days, the days that would stay
  overallocated with advice, and whether the finish slips. Apply replays
  the run as a single undoable step; **Level All** skips the window.
  Tasks move only inside free float, so no successor is dragged and the
  project finish cannot slip; Must Start/Finish On tasks are skipped,
  deadlines cap the slide, and lower priorities move first.

- **Task priority is a ten-step scale.** Minimal, Very Low, Low,
  Medium-Low, Medium, Medium-High, High, Very High, Urgent, Critical -
  the finer ladder the leveller ranks by. Plans saved with the old five
  names land on their rungs ('Normal' reads 'Medium', 'Highest' reads
  'Critical'), and both exporters map the scale onto their own codes.

- **Tasks know their free float.** The schedule analysis now reports
  how far each task can slip before any successor's dates move, beside
  the total float it always had - the measure levelling spends.

## 1.71.3 - 2026-09-15

- **Resource Planning gained a Usage Grid.** A context-sensitive View
  ribbon toggle - offered only while the Resource Planning tab is on
  top - swaps the allocation matrix for a tree of the whole pool: teams
  first, then generic, named, material and cost resources, with team
  members mirrored under their team in italic. Assigned tasks nest
  beneath each resource as read-only rows; a New menu creates resources
  through the existing editors, the picker assigns tasks to a resource,
  and every change - create, edit, delete, assign, remove - rides undo.
  The same button drops back to the matrix with its sashes intact.

- **Cost resources.** A fourth resource kind for fixed task expenses -
  flights, permits, fees - with no rate, units or calendar. The amount
  is entered per assignment, so one resource can cost differently on
  each task, and the same resource may appear twice on a task as
  independent expense lines. Costs feed the baseline's Cost and Cost
  Variance fields, roll up into the dashboard's committed-cost total,
  and can be dragged or clicked onto tasks from the pool.

- **Named resources carry initials.** A text field under the name in
  the resource editor, shown only for named resources, kept through
  save and load.

## 1.71.2 - 2026-09-15

- **The Assign Tasks dialog opens with its list now.** A misspelled
  argument to the grid's styling helper raised before a single row was
  drawn, leaving an empty window under the filter box - the picker opens
  populated again, and now wears the grid's full look: banded rows and
  parents drawn bold, the way the task list shows them.

## 1.71.1 - 2026-09-15

- **The Assign Tasks dialog is a grid now.** The deliverable's task
  picker grew from a flat list of checkboxes into a small copy of the
  Deliverables grid itself: the task list's own indent and expanders, a
  [ ] / [x] mark column like the board's gutter, No / Type / Progress
  columns, and the same row styling. Clicking anywhere on a row toggles
  its mark, Space and Return do the same for the focused row, the filter
  keeps a match's ancestors on screen, and All / None buttons tick or
  clear the whole list at once.

## 1.71.0 - 2026-09-15

- **Tasks now feed deliverables.** Any task, subtask or milestone can be
  assigned to a deliverable or sub-deliverable - many-to-many, so one
  task can count toward several rows and a row can collect several
  tasks. The task editor gained a Deliverables tab that ticks the rows
  the task belongs to, and the Deliverables grid gained a Tasks submenu:
  Assign Tasks opens a searchable checklist of the whole task list that
  works on one row or every marked row at once, while the ticked entries
  beneath it remove a task with a single click.
- **Assigned work counts toward the total.** A deliverable's progress is
  the weighted average of its inputs - each sub-deliverable at its own
  Weight, each assigned task at one share - so a row with work attached
  derives its percentage and status like a parent does, marks it with a
  Σ, and hands the cell back to typing when the last assignment is
  removed. Editing a task's progress re-rolls every deliverable it feeds
  in the same pass, and undoing brings the derived number back with it.
- **The link survives the file and the delete key.** Memberships save
  inside the project JSON, ids naming tasks that are not in the plan are
  dropped on load, and removing a task prunes it out of every row that
  held it - all of it undoable, with a task deletion restoring the
  memberships it took away. A new Tasks column lists what each row
  holds, and the same list appears in the Details window with one-click
  removal and in CSV exports.

## 1.70.0 - 2026-09-15

- **The Deliverables tab is live.** The footer's third tab - reserved
  since the tab bar was added - now opens a spreadsheet-style checklist
  of what the plan owes: deliverables and the sub-deliverables nested
  under them, kept apart from the task list so a deliverable never lands
  on the chart or in the scheduler. Rows indent and outdent with
  Tab/Shift+Tab (or the platform's bracket shortcuts), drag onto a row's
  middle to re-parent or onto its edge to reorder, and fold with the
  outline arrows - the same gestures the task list already taught.
- **Progress rolls itself up.** A leaf is Done at 100% and To Do at 0%,
  takes any percentage typed into its Progress cell, and derives its
  status from the number; a parent's progress is the average of its
  children, weighted by each row's Weight column when the default of 1
  will not do - Σ(progress x weight) / Σweights - and it recalculates
  the moment a child changes.
- **Mark boxes drive the bulk actions.** Every row has a mark box in the
  number gutter; ticking a parent ticks its whole branch, a part-marked
  parent shows [~], and the right-click menu's Set Status, Set Priority,
  Move, Duplicate, Delete and Export act on the marks - or on the
  selection when nothing is marked. Double-click edits cells in place
  with pick lists for status, priority and assignee, column headings
  sort within each group, the filter box and status dropdown narrow the
  list while keeping the parents of a match on screen, overdue rows go
  red and Done rows green, and the whole list or the marked rows export
  to CSV or JSON. Every change lands as a single undoable step.
- **Deliverables travel with the file.** The list is saved inside the
  project JSON alongside the tasks - old files simply open with none
  owed - and loading, importing, creating or closing a plan brings the
  matching deliverables (or none) with it.

## 1.69.7 - 2026-09-15

- **Picking a filter suggestion no longer crashes on an empty query
  box.** The suggestion list's pick handler read the caret position and
  scanned back for the word being typed - but the entry box draws its
  grey placeholder as real text inside the widget while reporting an
  empty string, so with the box untouched the caret could sit far past
  the end of the reported text, and every release on the list logged an
  IndexError instead of taking the pick. The scan now clamps the caret
  to the text's length, the same guard the suggestion offer already
  had.

## 1.69.6 - 2026-09-15

- **Material resources join the pool - and the tasks.** Resource
  Settings gains a Material tab beside Teams for the consumables:
  things used up or installed rather than worked, with a Material
  Label for the unit they are counted in, a Std. Rate per unit,
  Accrue At, Group, Initials and Code - and none of the capacity,
  overtime or calendar machinery, because materials are measured,
  not clocked. Materials can be assigned to tasks from the same
  Resource tab that takes people and teams: a bare Units figure like
  20 is a fixed quantity whatever the duration, while a rate like
  5/d (or /h, /w) consumes that many units per working day, so a
  longer task consumes - and costs - more. The row shows the consumed
  quantity and cost live, and the cost a task reports now includes
  quantity x Standard Rate.
- **Work resources carry the sheet's cost fields.** A named or
  generic resource now holds an Overtime Rate for hours booked as
  overtime, a Cost per Use charged once per assignment, and an
  Accrue At choice, with the capacity summary reading Max Units as
  a percentage the way MS Project does. Both rates appear in the
  resource sheet, and the task assignment grid gains an OT (hrs)
  column: standard hours pay the standard rate, overtime hours pay
  the overtime rate, and the use fee lands once per assignment -
  (Work - Overtime) x Std. Rate + Overtime x Ovt. Rate + Cost per
  Use, which is also what baselines and cost variance now see.
- **The Advanced filter's suggestion list actually takes the click.**
  The dropdown anchored correctly but a modal dialog's grab still
  redirected the press to the dialog, so the outside-click handler
  closed the list before the release could pick a row - it lit up
  on hover and ignored the click. The handler now reads where the
  pointer actually is and picks the row under it, whichever widget
  the press was delivered to.
- **The guide covers the new filtering and highlighting.** The in-app
  user guide documents the Filter and Highlight ribbons, the Basic
  and Advanced tabs, saved filters, and the Material tab.

## 1.69.5 - 2026-09-15

- **The Advanced filter's suggestions are a proper dropdown.** The list
  was a floating window of its own, and a floating window sits outside
  the grab a modal dialog holds - so its rows lit up on hover and took
  no clicks, and the window manager chose where it opened, which is why
  it wandered to a different corner of the screen each time. It is now
  part of the window itself, anchored under the query box the way Jira's
  is: click a row to take it, Down moves the selection into the list and
  Up past the first row climbs back into the box, typing there carries
  on typing the query, Enter takes the pick, Escape puts the list away,
  and a click anywhere else does the same.
- **Filter Definition opens wide enough for every field.** The window
  sized itself for the name row and never saw how wide the rule grid
  needed to be - a date field with an "is within" test draws a calendar
  box on each side of its "and", and the second box and the row's delete
  button sat past the edge where the scrolling canvas clips what it
  cannot show. The window now opens wide enough for the rows and grows
  again whenever a row is rebuilt wider. It only ever grows.

## 1.69.4 - 2026-09-15

- **Filters can be named, saved and written as a query.** The Filter
  window now has two tabs. **Basic** keeps the per-column rules - a
  contains-box for text, a from/to pair for numbers and dates, a tick per
  value for the fixed-set columns. **Advanced** takes a query the way
  Jira's JQL asks questions: `name ~ "art" AND progress < 50`, `type in
  (...)`, `start within 2026-09-01, 2026-09-30`, empty checks, AND/OR/NOT
  and parentheses, with dates read dashed, dotted or slashed. The entry is
  checked as it is typed - the verdict line names the error and where it
  sits, or counts the rows the query matches - a suggestion list offers
  fields and values for the cursor's spot, and recent queries are kept.
  What the Basic tab can say converts into a query, and a simple query
  converts back. **More Filters** lists the standard and saved filters
  with Apply, Highlight, New, Edit, Copy and Delete - one definition, both
  uses - and the builder is MS Project's Filter Definition grid: And/Or
  joins that start new groups, a test list that follows the field's kind,
  and a value box that adapts to it. Saved definitions live in the project
  file; a show-in-menu filter appears in the Highlight gallery and the
  Filter button's new dropdown, and picking the active one again turns it
  off.
- **Reset Task List Visibility.** A button beside Reset Task List Layout
  in Project Settings → Task Grid puts the columns back to the
  application's default - Label hidden, everything else shown - repaints
  the grid and marks the plan changed in one press.
- **Check for Updates works in the packaged build.** The frozen
  interpreter carried no CA certificates, so every HTTPS call to GitHub
  failed certificate verification and the About window could only say it
  could not check. certifi is now bundled, and both the check and the
  download open their connections against it.
- **The code is organised into packages.** gantt_app/ was a flat list of
  modules; it now separates the domain and scheduling logic (`core/`) from
  the windows and their furniture (`views/`) and the file-format and
  platform machinery (`utils/`). No behaviour changes.

## 1.69.2 - 2026-09-15

- **The View tab grew a column Filter.** A new Filter group opens a window
  with one rule per visible grid column: a contains-box for the text
  columns (which reads from the third letter, so "art" finds Draft
  artwork), a from/to pair for the number and date columns with either end
  openable, and a tick per value for the fixed-set columns - Type, Status,
  Milestone, Alert and Task Calendar. Apply shows only the rows every set
  rule passes, keeping a match's phase above it for context; the columns
  combine with AND the way MS Project's AutoFilter does. A separate Clear
  button and the window's own Clear All put every row back. The filters
  are a view, not data - nothing is written to the plan, and opening,
  closing or replacing the plan clears them.
- **Date boxes accept dots and slashes.** Typing 2026.09.01 or 2026/09/01
  into any date field now parses as the date it plainly is, alongside the
  displayed 2026-09-01 form.
- **Ribbon groups no longer clip their buttons.** The band is taller, so
  large-button captions like Critical Path Analysis and New Task fit inside
  their frames, and small buttons wrap after three to a column - Unlink no
  longer spills past the Outline group's edge.
- **Task-grid settings dropdowns open again.** The cell editor committed on
  focus loss, and opening a Hidden/Viewable list moved focus into the
  popup - firing the commit and destroying the list the instant it
  appeared. The editor now waits for focus to settle, the way the task
  list's own in-place editor does.
- **Dark-mode leftovers repainted.** The black band under the Gantt chart
  after a night-to-day switch was the chart frame's own canvas, shadowed by
  a name collision - renamed, and given an explicit colour where its paned
  parent hid it from the theme. The dark gaps between Resource Pool cards
  had the same cause in the scroll frame's content, which now resamples its
  transparent background on a theme change.
- **Checking for updates is more forgiving.** A look at the latest release
  now falls back to the releases list when GitHub answers "latest" with a
  404 - which is what it does while a release is still publishing - and the
  request gets a longer timeout.

## 1.69.1 - 2026-09-14

- **The Event Log now records everything you do.** Every ribbon, backstage,
  quick-access and split-button press is logged under the caption the
  button carries, and every gallery pick - each import and export format,
  baseline compares, recent projects - logs as `Menu: Export: PNG...`.
  Silent paths got lines of their own: file-chooser cancels on every open,
  save, import and export; critical-path report and highlight toggles with
  the row count; Gantt zoom in/out/fit/reset; the task search with its
  match count; ribbon tab switches, ribbon folding and the File backstage
  opening and closing; declined delete confirmations and cancelled task
  dialogs; link and unlink results including the already-linked and
  nothing-to-remove cases; branch folding in the task list; and the Log
  window's own Copy, Save As, level filter and close. Custom-preset saves
  and resource assignments made in the task editor are logged too.
- **The year header can no longer go blank on wide fonts.** On the
  coarsest chart header every band carries a name - a band too narrow for
  "2026" or "'26" falls back to the two-digit year rather than showing
  nothing. Which face the chart text uses is the platform's business, and
  DejaVu measures wider than Helvetica at the same size, which is how the
  strip could empty out on Linux while looking fine elsewhere.

## 1.69.0 - 2026-09-14

- **The window grew a ribbon.** The two stacked rows it opened with - a text
  menu bar over a long row of icon buttons - are now the arrangement
  LibreOffice and Microsoft Project use: a strip of tabs along the top, and
  under it a band of captioned groups, each holding the commands that belong
  together. The group caption says what the buttons are for before the
  pointer arrives. Three tabbed pages: **Task** (Clipboard, Insert, Tasks,
  Outline, Font, Progress), **View** (Views, Analysis, Appearance, Window)
  and **Project** (Properties, Baseline, Calendar, Resources). The File tab
  opens a backstage panel over the whole window - New/Open/Save/Save As/
  Close Project, the Import and Export galleries, the recent-projects list,
  Project Settings, and User Guide / About / Changelog. Save, Save As, Undo
  and Redo sit as quick-access icons on the strip; help, day/night and
  search at its right edge. Every button runs exactly what the old menu
  entry ran - it is wiring, not behaviour.
- **The task grid's columns are the plan's to arrange.** Every data column
  can be hidden from the new **Task Grid** tab in Project Settings - a
  checklist styled like the grid itself - and the column headers drag into
  whatever order suits the plan; the layout is saved with the project file.
  The **Alert** column is pinned at the front while it is on show, where MS
  Project keeps Indicators: it cannot be dragged and nothing may be dropped
  before it. While a baseline compare runs, its ten columns stand as a block
  after the reader's own columns rather than splitting the grid, and
  switching the compare off puts back exactly the layout that was there.
- **The warning flag got its own column, and slack now counts to the
  deadline** (fixes #39). The flag for a finish past its deadline rode in
  front of the Status letter, where it read as a status that never cleared;
  it now stands alone in the pinned Alert column and the Status cell is just
  the letter again. The backward pass honours the deadline too: a task's
  slack is measured against its deadline rather than the plan's end, so a
  finish past it reports the negative float it is - and counts as critical,
  as it does in Project.
- **Resource calendars now drive the schedule** (fixes #38). A resourced
  task is read against the intersection of its own calendar and its
  resources' - a member's empty weekday or booked days off are days the task
  cannot spend, so the finish stretches rather than spending effort nobody
  has. Several resources work in parallel (a day counts when any of them can
  work it), and a resource that never works at all is left out rather than
  leaving the task no working day. The Advanced tab gains **Scheduling
  ignores resource calendars**, MS Project's escape: unticked by default,
  enabled while the task follows a named calendar, saved with the plan and
  carried through undo.
- **The chart header steps down through the calendar** (fixes #48). Fitting
  a long plan into the window left the header either drawing labels it had
  no room for or falling back to one bare month band. The strip now picks
  the finest unit its cells can still label - day, week, month, quarter,
  half-year, year - with the band above naming what contains them. A band
  too narrow for "SEPTEMBER 2026" shortens through "SEP 2026" to "SEP"
  rather than colliding, and the coarsest header of all is a row of years,
  so even a decade-deep fit still says where it is.
- **The critical-path highlight paints the chart too.** The chart always
  drew its critical tasks in an orange nobody had asked for, whether the
  highlight was on or not. Bars, milestone diamonds and phase brackets now
  go the red the highlight already means - on screen and in the exports -
  and only while it is on.
- **Mermaid export asks first.** File → Share → Export → Mermaid opens an
  options sheet - text size and theme seeded from what the chart is drawn
  with, destination through the native save box - and the picks are written
  into the file's init directive so a renderer draws the chart in them. The
  Gantt tab left the Settings hub (its editors were the chart's own, not the
  project's), and rows created now take their type's colour: tasks the
  button blue, phases green, milestones orange - the names the palette
  already gives them, and what the chart's milestone marker, the Default
  theme and every importer's fallback now agree on.
- **Effort-Driven is honoured when the roster changes** (fixes #30). The
  add/remove rules now run on a changed roster as well as on edited numbers:
  with the toggle on, a removed resource's hours pass to those left and the
  duration (or Fixed Duration's units) follows; off, the duration holds and
  the work moves with the roster. The Resource Planning board's quick assign
  reconciles the same way - it commits through the undo tracker and reschedules,
  where before it ran none of it.
- **Dependency loops through summary roll-up are caught** (fixes #47). A
  child linking to anything that waits on one of its ancestors closed a loop
  the link-walk alone could not see - each reschedule pass moved the child
  past the end the summary had just rolled up until durations read in the
  thousands. The cycle check now follows roll-up edges too, and both the
  Dependencies column and the editor's Add refuse ancestor/descendant links.
  A link typed into the Dependencies column is a deliberate edit, so it
  schedules without the forward-only licence - a Start-Start or Start-Finish
  link may now pull its task earlier instead of looking unapplied.
- **A Label field** (fixes #52): a short free-text tag on every task - its
  own grid column with in-place editing, a box under the title in the task
  editor, saved with the plan, undoable, and searchable.
- **A Task Calendar column** (fixes #37) at the end of the grid names the
  calendar each task follows.
- **Link Tasks chains the whole selection** (fixes #18), not just its top
  level - a branch and the rows inside it chain in reading order, with the
  descendant guard refusing the parent/child pairs that would contradict.
  A successor that already waits for a listed predecessor keeps that link
  rather than gaining a second one.
- **Row numbers are a fixed grey "No" gutter** in the list's first column,
  like MS Project's: read-only, flush for every row whatever its type or
  depth, following every insert, delete, drag and indent - while the Task
  Name keeps its fold triangles and indentation in the tree column beside it.
- **As Late As Possible tasks are scheduled** (refs #26) instead of ignored:
  an ALAP task is pushed as late as its summary and its successors allow, so
  a row set that way ends level with the phase it sits in.
- **Start, End and Duration are all editable**, in the task editor and
  inline in the grid, with no scheduling-options mode to set first
  (refs #23, #24, #31): a new Duration moves the End (Start held), a new End
  moves the Start (Duration held), and a new Start sets a Start No Earlier
  Than so auto-scheduling cannot drag it back.
- **A collection's link-less children are driven by its predecessor**
  (refs #25): a link on a collection reaches the work inside it, so a child
  with no link of its own begins when the collection can. Task- and
  Subtask-typed rows that grew children now settle instead of alternating
  with the roll-up forever.
- **Start/Finish No Later Than conflicts are detected wherever they come
  from** (refs #28) - a task held past its date by its parent summary now
  raises the conflict dialog just as a direct link does. The dialog gains a
  **Remove Predecessors** choice: it clears the links holding the task late
  and pulls it onto the working day on or before its date, keeping the
  constraint.
- **The Earliest begin field is gone**, kept as the ordinary Start No
  Earlier Than constraint (refs #32) - one way to say the same thing, with
  old files migrated on load.
- **Status is two checkboxes**, Estimated and Inactive (refs #36): neither
  ticked means Active, both ticked reads as Inactive while the Estimated
  intent is remembered, so clearing Inactive returns the row to Estimated.
- **System UI mode moved into Project Settings** as its own tab (refs #35),
  beside the new Task Grid tab.
- **Copy puts a readable table on the desktop clipboard** (refs #16): the
  task name indented to show nesting, then Type, Start, End, Duration and
  Status - it pastes straight into a spreadsheet or a note. The plan's own
  paste never reads the desktop clipboard, so copying rows in another
  program cannot land them in the plan.
- **The About window checks for updates** (refs #41): it asks GitHub whether
  the running release is the latest and says so. **Download & Install...**
  fetches this platform's installer from the release, verifies it against
  the release's published SHA256SUMS - a failed check is never opened - and
  only then hands it to the operating system to open.
- **Delete removes the whole selection** (refs #17): right-click Delete, the
  ribbon's Delete and the Delete key all delete every selected row - reduced
  to its topmost so a parent never takes an already-deleted child twice - as
  one confirmed, undoable step.
- **File → Close Project** (refs #21) puts the current plan down and leaves
  a fresh blank one open, offering to save unsaved work first; closing the
  window now asks the same rather than quitting on a stray click.
- **Add to Timeline** (refs #34) on the right-click menu turns
  Show-in-timeline on for every selected row as one undoable step - the
  companion to a newly created task starting off the timeline (refs #33), so
  the chart shows only the rows the planner puts on it.
- Fixed the resource grids' columns sitting one place left of their headings
  (fixes #54) - the tree column's '#0' name collided with a data column of
  the same name.
- Fixed scrollbars staying light in a dark window on Tk 8.5 builds, where
  `ttk.Scrollbar` constructs a classic scrollbar that takes no style: the
  theme now configures the widget options directly at each scrollbar's
  construction, and a live theme flip re-colours the existing ones.
- README updated throughout for the ribbon, the column layout and the new
  fields; the in-app help covers the same changes.

## 1.68.2 - 2026-09-09

- Restyled the task editor's **Resource** tab so the assignment table reads
  as one grid, like the task list, instead of white header and cell tiles
  floating on the tab. The header is now a continuous heading bar over a
  bordered card of contiguous, alternating rows, in the grid's own colours
  and dark-mode aware. Only the look changed - adding, removing and editing
  assignments (Effort and Split) works exactly as before.

## 1.68.1 - 2026-09-09

- New top-level **About** menu, beside View, holding **About PySimplePMT**
  (moved out of the View menu) and a new **Changelog** item that opens the
  release history in a scrolling, searchable window read the same way as the
  Help guide.
- On macOS the built-in **Help > PySimplePMT Help** item now opens the user
  guide instead of reporting no help, and the application menu's **About
  PySimplePMT** opens the About window - both wired through the Tk Aqua menu
  commands. The changelog file is bundled into the packaged app so the
  Changelog window finds it when frozen.
- Fixed the task list's inline **Type** dropdown staying open and editable
  when clicked away from without a choice; it now closes and keeps the
  original type. The decision is made on where focus comes to rest, so the
  dropdown list opening no longer tears the editor down.
- Added **Task Type (Effort Behavior)** and **Effort-Driven** to the task
  editor's Advanced tab, following MS Project / PMP (Task_Type_FRS). Task
  Type fixes one of the three quantities in `Work = Duration × Units` (in the
  project's working hours per day): Fixed Units (default) holds each
  resource's allocation, Fixed Work holds the total hours, Fixed Duration
  holds the length. Effort-Driven decides whether adding or removing a
  resource keeps the total work (shortening the duration) or changes it;
  Fixed Work is always effort-driven and its checkbox is locked on.
- The effort maths applies only to a leaf task with at least one resource
  assigned above 0%. An unresourced task stays purely duration-driven,
  exactly as before, and milestones, summaries and manually scheduled tasks
  have both controls disabled - so existing plans are unaffected.
- Editing a resourced task's duration, work or resource units recomputes the
  others per the Task Type. When a single Save changes two of the three at
  once, the editor asks which to keep and recomputes the other rather than
  guessing; a resource pushed over 100% is allowed but flagged.
- New project setting **hours per day** (default 8) for the day-to-hours
  conversion; the effort engine lives in `gantt_app/effort.py`. All new
  fields save and load with backward-compatible defaults and are carried
  through undo/redo.
- Documented the feature in the in-app help and the README.

## 1.68.0 - 2026-09-09

- Gave the application a real logo. The hexagonal "P / IT-Space" mark now
  drives the window icon, the macOS `.app`/Dock icon, and the Linux desktop
  and pixmap icons, all built from the one image (`gantt_app/resources/
  logo_source.png`) so they cannot drift apart. A Windows `.ico` builder is
  in place for the Windows package to come.
- Added an **About PySimplePMT** window showing the logo, version, author and
  MIT licence. On macOS the built-in **About PySimplePMT** item in the
  application menu now opens it; on every platform it is also reachable from
  the in-window **View > About PySimplePMT** menu.

## 1.67.0 - 2026-09-08

- Added an **Advanced** tab to the task editor (between General and Notes, in
  `gantt_app/views/advanced_tab.py`) holding a **Deadline** and a scheduling
  **Constraint**. Both are saved with the project and drawn on the Gantt
  chart.
- Deadline: a target finish that does not move the schedule, but a forecast
  finish past it flags the task with a red downward arrow, a dashed guide
  line, a red bar outline, a variance in the hover text and a warning sign in
  the task list's Status column. "Reset to N/A" clears it.
- Constraints now **drive the schedule** (PMP/CPM): Must Start On and Must
  Finish On hard-lock the start/finish to the constraint date and override
  predecessor delays; Start/Finish No Earlier Than floor the start/finish and
  push the task later. Start/Finish No Later Than bound the late dates. A task
  left at N/A - every task until a planner sets one - stays purely
  dependency-driven, so unconstrained plans schedule exactly as before.
- Gantt markers per constraint: a blue bracket for the semi-flexible
  constraints and As Late As Possible, a red lock for Must Start/Finish On.
- Conflict resolution: saving a constraint that contradicts the network - a
  Must Finish On earlier than a predecessor allows, a No-Later date the links
  cannot meet - raises a dialog naming the impacted predecessor, with Keep
  Constraint (force it and flag the negative float) or Cancel Constraint
  (revert to N/A). Constraint and deadline changes are single undo/redo steps
  and are logged like every other task edit.
- Resource Planning view: the four panels now sit in a draggable split kept
  at their default proportions, the task list scrolls with the wheel, and the
  heatmap opens left-aligned.
- README: refreshed the project-structure file list, and documented the
  Resource Planning view and the Advanced tab.

## 1.66.10 - 2026-09-08

- Re-release of the 1.66.9 changes after that release build failed on the
  test suite. No change to the application itself; the fixes are in the
  tests.
- Fixed a headless-CI failure in the baseline Save-footer test: it now
  asserts the button and its status message by pack order rather than by
  pixel coordinates, which are 0 when the window is never mapped on screen.
- Routed the image-pixel tests through a Pillow-version-tolerant helper, so
  Pillow's `getdata()` deprecation no longer warns on the newer Pillow while
  the older one keeps working.

## 1.66.9 - 2026-09-08

- Replaced the task editor's footer view tabs (Task Planning, Resource
  Planning, Deliverables) with a segmented control matching the Settings
  window's tabs, so the bar looks like the rest of the app. Deliverables
  stays visible but is not interactive yet - selecting it snaps the choice
  back to the active tab.
- Moved Save Settings in `Settings > Baseline` into a fixed footer so it is
  always in view without scrolling past the ten slots, with the status
  message ("Settings saved." or a duplicate-name error) beside it on the
  right instead of stacked above it.

## 1.66.8 - 2026-09-08

- Centred Gantt milestone diamonds on their day cell, in line with where a
  one-day task on the same day sits, and pointed a dependency arrow into a
  milestone at the diamond itself rather than half a day short of it.
- Stopped a saved baseline appearing on the Gantt chart automatically. A
  baseline is now stored without turning comparison on and stays off the
  chart until it is picked from `Actions > Baseline > Compare Baseline`;
  choosing a slot there also moves the [Active] marker in the menu.

## 1.66.7 - 2026-09-08

- Fixed Gantt bar alignment for tasks whose start/end dates carry a time of day
  (e.g. imported schedules using 12:00). Bars are now positioned by calendar
  date, so a one-day task occupies exactly one day column and the first and last
  days are drawn full width.

## 1.66.6 - 2026-09-08

- Added Shift+Up/Down range selection to the task list. Click a task and then
  press Shift+Down or Shift+Up to extend the selection to the next or previous
  visible row, including the originally clicked task.

## 1.66.5 - 2026-09-08

- Fixed the Gantt baseline overlay so the baseline and current bars do not hide
  one another when they overlap. Baseline bars now sit in the top half of each
  row and current bars in the bottom half, so both schedule changes are visible
  (for example, a task that grew from 5 to 10 days shows both the original and
  the new bar).
- Clarified day boundaries in the Gantt chart by drawing the weekend shading and
  vertical day rules on top of the bars. A one-day task now ends at the day
  boundary and no longer looks like it extends into the next day or the weekend.
- Added regression tests for the split baseline overlay rendering.

## 1.66.4 - 2026-09-08

- Fixed the task editor so it captures the pre-edit task snapshot *before*
  mutating the live task, making Undo/Redo restore the real previous duration,
  dates and dependent-task positions.
- Added a pytest-bdd scenario that exercises the actual task-editor save path
  for duration changes and verifies Undo pulls the dependent task back.

## 1.66.3 - 2026-09-08

- Fixed undo/redo for task duration edits so dependent tasks reschedule in both directions: shortening a predecessor now pulls successors earlier, and undo/redo restores the original schedule.
- Added command-name logging to `UndoRedoManager` so Undo and Redo actions are visible in the Log window.
- Added a color picker for each baseline slot in `Settings > Baseline`; the chosen color is saved per slot and used for the Gantt baseline overlay.
- Updated the `Actions > Baseline > Compare Baseline` menu to show each slot's saved/empty status and timestamp, and to refresh automatically when slots are renamed or changed.
- Persisted baseline slot names, colors, snapshots and active slot with the project JSON file.
- Extended pytest-bdd coverage for duration undo/redo, dependent-task rescheduling, undo/redo logging, baseline color picker, dynamic compare menu labels, Gantt overlay color, and baseline persistence across save/load.

## 1.66.2 - 2026-09-08

- Moved the "Compare with Baseline" control from the toolbar into the
  `Actions > Baseline > Compare Baseline` cascading sub-menu, with a list of
  ten slots and `None (Current Only)`.
- Restored the Log button to the far right of the menu row.
- Fixed `Toolbar._refresh_baseline_views()` so that setting or clearing a
  baseline propagates the active baseline to the task list and Gantt chart
  immediately, ensuring variances are computed for the changed task itself.
- Updated baseline and toolbar menu tests for the new location and cascading
  menu.

## 1.66.1 - 2026-09-08

- Fixed settings-window BDD test to expect the new Baseline tab.
- Fixed toolbar menu tests to expect the new Actions > Baseline submenu.
- Full test suite now passes with the baseline and resource-planning changes.

## 1.66.0 - 2026-09-08

- Added the Baseline Management engine in `gantt_app/baselines.py` with ten slots, capture, clear, rename, active comparison and variance analysis.
- Added `Actions > Baseline > Set Baseline...` and `Clear Baseline...` dialogs with full-project, selected-task and roll-up scope.
- Added `Settings > Baseline` tab for renaming slots, validating uniqueness and clearing individual slots.
- Added a `Compare with Baseline` dropdown on the toolbar that activates task-list variance columns and a grey Gantt baseline overlay.
- Added baseline and variance columns to the task list: Baseline Start, Start Variance, Baseline Finish, Finish Variance, Baseline Duration, Duration Variance, Baseline Work, Work Variance, Baseline Cost and Cost Variance.
- Added a grey baseline bar behind the current bar in the Gantt chart for visual comparison.
- Added comprehensive pytest-bdd coverage for baselines, including end-to-end UI scenarios.
- Added Resource Planning view documentation to the in-app help guide.
- Updated README.md with baseline and resource planning features.

## 1.65.13 - 2026-09-07

- Made Resource Pool booking badges use existing team allocations and task-assignment hours, matching the inspector preview and heatmap.
- Showed overbooked resources as red in the Resource Pool with accurate booked hours and percentages.
- Added direct task assignment to teams and refreshed team booking hours, percentages, preview, and heatmap immediately after assignment.
- Combined direct team task assignments with applicable member workload in team heatmap rows.
- Prevented the assignee preview from counting an already-assigned task twice.
- Added pytest-bdd scenarios for overbooked resource cards and team booking updates after assignment.

## 1.65.12 - 2026-09-07

- Reduced the Task Inspector and Resource Pool panels to half their previous width while preserving the Task List width.
- Reallocated the freed space to the heatmap, producing a 2:1:1:4 panel ratio.
- Kept long resource and assignee text wrapped inside the narrower panels.
- Added regression coverage that enforces the compact panel proportions after selecting a long-named resource.

## 1.65.11 - 2026-09-07

- Kept all four Resource Planning panels equal in width when long resource names are selected.
- Wrapped long resource names and assignee preview text within their panels.
- Made the Resource Planning task list, resource canvas, cards, preview, and heatmap repaint immediately when switching between day and night modes.
- Extended the heatmap from a fixed week to the complete project timeline, with month-aware date headers and horizontal scrolling.
- Included existing team allocations in daily resource load so already-overbooked resources are shown in red.
- Added regression coverage for stable panel sizing, wrapped text, live day/night changes, multi-week timelines, and resource-and-date-specific overbooking.
- Made the theme preference test independent of the user's saved appearance mode.

## 1.65.10 - 2026-09-07

- Made the Resource Planning selection regression test portable to Linux by avoiding nested Tk event-loop processing.
- Includes the Resource Planning interaction fixes and cumulative changelog introduced for 1.65.9, whose package workflow did not complete.

## 1.65.9 - 2026-09-07

- Prevented the Resource Planning task list from freezing when a task is selected by removing the recursive tree rebuild from the selection callback.
- Added a regression scenario that exercises the real Treeview selection event and fails if task selection rebuilds the tree.
- Added a drag threshold so clicking a task or its expansion arrow no longer starts drag-and-drop or creates a drag preview.
- Limited resource assignment drops to actual drag operations.
- Corrected the drag preview position to follow coordinates relative to the task tree.
- Reduced the Resource Planning switch width so its label sits closer to the control.

## 1.65.8 - 2026-09-07

- Rebalanced the four Resource Planning panels to use equal-width columns.
- Improved the task hierarchy with expandable rows and Task, Effort, Duration, and Status columns.
- Added live task search while preserving hierarchy and expansion state.
- Added resource-pool filtering for named, generic, and team resources.
- Improved capacity badges and the scrollable workload heatmap.
- Refined the Task Planning and Resource Planning footer toggle layout.
- Updated Resource Planning BDD coverage for the revised layout and behavior.

## 1.65.7 - 2026-09-07

- Hardened the scaled-desktop startup test to verify requested window geometry reliably.

## 1.65.6 - 2026-09-07

- Released the accumulated Resource Planning changes without additional user-facing changes.

## 1.65.5 - 2026-09-07

- Added the four-panel Resource Planning Matrix with Task List, Task Inspector, Resource Pool, and Live Stacking and Heatmap panels.
- Added the footer switch between Task Planning and Resource Planning views.
- Added task search, task and resource selection, assignment, de-assignment, resource-type filtering, capacity indicators, and heatmap rendering.
- Added pytest-bdd coverage for the Resource Planning workflow.
- Fixed task-type filtering, date-based workload lookup, heatmap date range selection, and assignee preview behavior found by the new tests.
- Documented recursive task-branch copying and marked it complete.
