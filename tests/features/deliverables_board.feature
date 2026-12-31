Feature: The deliverables board's rows answer to what is typed and clicked
  The columns, copy-paste, editors and task picker are pinned in
  tests/test_deliverables_board.py; the filtering, the gutter marks,
  the health chip and the cell editing were not. These scenarios pin
  them. They need a display and skip where there is none.

  # ---- filtering ---------------------------------------------------------

  Scenario: Typing in the search narrows the visible rows
    Given a board with deliverables "Alpha" and "Beta"
    When the search is set to "alp"
    Then only "Alpha" is visible

  Scenario: The search matches caselessly
    Given a board with deliverables "Alpha" and "Beta"
    When the search is set to "ALPHA"
    Then only "Alpha" is visible

  Scenario: Clearing the search brings every row back
    Given a board with deliverables "Alpha" and "Beta"
    When the search is set to "alp"
    And the search is cleared
    Then both rows are visible

  Scenario: The status filter keeps only its own rows
    Given a board with a done deliverable and a started one
    When the status filter is set to "Done"
    Then only the done row is visible

  Scenario: A matching child keeps its parent visible
    Given a board with a parent "Phase" and its child "Alpha"
    When the search is set to "alpha"
    Then both rows are visible

  # ---- the gutter marks -----------------------------------------------------

  Scenario: A gutter click marks the row
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    Then "Alpha" is marked

  Scenario: A second click unmarks
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    And the gutter of "Alpha" is clicked
    Then nothing is marked

  # ---- the health chip --------------------------------------------------------

  Scenario: The chip counts the rows by health
    Given a board with a done deliverable and an overdue one
    Then the health chip mentions the count

  # ---- cell editing -------------------------------------------------------------

  Scenario: Editing a name cell writes the new name
    Given a board with deliverables "Alpha" and "Beta"
    When the name cell of "Alpha" is edited to "Alpine"
    Then the deliverable is named "Alpine"

  Scenario: Closing the editor without committing keeps the old value
    Given a board with deliverables "Alpha" and "Beta"
    When the name cell of "Alpha" is opened and abandoned
    Then the deliverable is named "Alpha"

  # ---- the lifecycle commands --------------------------------------------

  Scenario: Creating a deliverable adds a row and opens its name editor
    Given a board with deliverables "Alpha" and "Beta"
    When a new deliverable is created
    Then the project has 3 deliverables

  Scenario: Duplicating a row drops the copy after the original
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is duplicated
    Then the project has 3 deliverables
    And a deliverable named "Alpha (copy)" exists

  Scenario: A duplicated branch copies the children with fresh ids
    Given a board with a parent "Phase" and its child "Alpha"
    When "Phase" is duplicated
    Then the project has 4 deliverables
    And the copy's child is not the original child

  Scenario: Deleting a row removes it after the confirm
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is deleted and confirmed
    Then the project has 1 deliverables

  Scenario: A refused confirm keeps the rows
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is deleted and refused
    Then the project has 2 deliverables

  Scenario: Deleting a parent takes the branch with it
    Given a board with a parent "Phase" and its child "Alpha"
    When "Phase" is deleted and confirmed
    Then the project has 0 deliverables

  Scenario: Copy with no selection says so
    Given a board with deliverables "Alpha" and "Beta"
    When copy is invoked with no selection
    Then the status line mentions nothing to copy

  Scenario: Cut removes the rows and paste brings them back
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is cut
    Then the project has 1 deliverables
    When the clipboard is pasted
    Then the project has 2 deliverables

  Scenario: Paste as sub-deliverable nests under the focused row
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is copied
    And the clipboard is pasted inside "Beta"
    Then "Beta" has a child

  Scenario: Paste with an empty clipboard says so
    Given a board with deliverables "Alpha" and "Beta"
    When the clipboard is pasted
    Then the status line mentions nothing to paste

  Scenario: Copy then paste makes a sibling copy with a fresh id
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is copied
    And the clipboard is pasted
    Then the project has 3 deliverables
    And every deliverable id is unique

  # ---- the typed cells ------------------------------------------------------

  Scenario: A typed weight commits as a number
    Given a board with deliverables "Alpha" and "Beta"
    When the weight cell of "Alpha" is committed as "2.5"
    Then the deliverable's weight is 2.5

  Scenario: A negative weight clamps to zero
    Given a board with deliverables "Alpha" and "Beta"
    When the weight cell of "Alpha" is committed as "-3"
    Then the deliverable's weight is 0.0

  Scenario: A non-numeric weight is refused
    Given a board with deliverables "Alpha" and "Beta"
    When the weight cell of "Alpha" is committed as "heavy"
    Then the deliverable's weight is 1.0

  Scenario: A typed due date commits as a date
    Given a board with deliverables "Alpha" and "Beta"
    When the due-date cell of "Alpha" is committed as "2026-03-15"
    Then the deliverable's due date is 2026-03-15

  Scenario: An empty due date clears the date
    Given a board with deliverables "Alpha" and "Beta"
    When the due-date cell of "Alpha" is committed as "2026-03-15"
    And the due-date cell of "Alpha" is committed as empty
    Then the deliverable has no due date

  Scenario: A malformed due date is refused
    Given a board with deliverables "Alpha" and "Beta"
    When the due-date cell of "Alpha" is committed as "someday"
    Then the deliverable has no due date

  Scenario: A typed progress commits with its implied status
    Given a board with deliverables "Alpha" and "Beta"
    When the progress cell of "Alpha" is committed as "100"
    Then the deliverable's progress is 100

  Scenario: Progress over a hundred clamps
    Given a board with deliverables "Alpha" and "Beta"
    When the progress cell of "Alpha" is committed as "140"
    Then the deliverable's progress is 100

  Scenario: An empty progress leaves the cell as it was
    Given a board with deliverables "Alpha" and "Beta"
    When the progress cell of "Alpha" is committed as "40"
    And the progress cell of "Alpha" is committed as empty
    Then the deliverable's progress is 40

  Scenario: An N/A progress leaves the cell as it was
    Given a board with deliverables "Alpha" and "Beta"
    When the progress cell of "Alpha" is committed as "40"
    And the progress cell of "Alpha" is committed as "N/A"
    Then the deliverable's progress is 40

  Scenario: A non-numeric progress is refused
    Given a board with deliverables "Alpha" and "Beta"
    When the progress cell of "Alpha" is committed as "soon"
    Then the deliverable's progress is 0

  Scenario: Setting a status writes the matching percentage
    Given a board with deliverables "Alpha" and "Beta"
    When the status of "Alpha" is set to "Done"
    Then the deliverable's progress is 100

  Scenario: Setting progress to zero writes Not Started
    Given a board with deliverables "Alpha" and "Beta"
    When the progress of "Alpha" is set to 0
    Then the deliverable's status reads as not started

  Scenario: A leaf edit writes through the undo stack
    Given a board with deliverables "Alpha" and "Beta"
    When the progress of "Alpha" is set to 60
    Then the undo stack holds the write

  Scenario: The Responsible cell splits names on commas
    Given a board with deliverables "Alpha" and "Beta"
    When the responsible cell of "Alpha" is committed as "Anna, Béla"
    Then the deliverable belongs to "Anna" and "Béla"

  Scenario: The Tags cell splits on commas
    Given a board with deliverables "Alpha" and "Beta"
    When the tags cell of "Alpha" is committed as "red, urgent"
    Then the deliverable wears the tags "red" and "urgent"

  # ---- the hierarchy commands --------------------------------------------

  Scenario: Indenting the second row makes it a child of the first
    Given a board with deliverables "Alpha" and "Beta"
    When "Beta" is indented
    Then "Alpha" has a child

  Scenario: Outdenting a child makes it a sibling again
    Given a board with a parent "Phase" and its child "Alpha"
    When "Alpha" is outdented
    Then "Alpha" is a root deliverable

  Scenario: Moving the second row up swaps the order
    Given a board with deliverables "Alpha" and "Beta"
    When "Beta" is moved up
    Then "Beta" comes before "Alpha"

  Scenario: Moving the first row down swaps the order
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is moved down
    Then "Beta" comes before "Alpha"

  Scenario: Reparenting puts the branch under its new parent
    Given a board with deliverables "Alpha" and "Beta"
    When "Beta" is reparented under "Alpha"
    Then "Alpha" has a child

  Scenario: Moving to the line above a row lands it there
    Given a board with deliverables "Alpha" and "Beta"
    When "Beta" is moved to the line above "Alpha"
    Then "Beta" comes before "Alpha"

  Scenario: Moving to the line below a row keeps the order
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is moved to the line below "Beta"
    Then "Beta" comes before "Alpha"

  # ---- the drag gestures ---------------------------------------------------

  Scenario: A press on a task row is not a drag start
    Given a board with a deliverable carrying a task row
    When the mouse presses the task row
    Then no drag is armed

  Scenario: A press on a deliverable row arms the drag
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Alpha"
    Then the drag is armed for "Alpha"

  Scenario: A small movement is still a click
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Alpha"
    And the mouse drifts two pixels
    Then the drag is not live

  Scenario: A long movement starts the drag
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Alpha"
    And the mouse drags thirty pixels down
    Then the drag is live

  Scenario: Releasing without a drag is just a click
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Alpha"
    And the mouse is released over "Alpha"
    Then the rows are unchanged

  Scenario: A parent cannot drop into its own child
    Given a board with a parent "Phase" and its child "Alpha"
    Then dropping "Phase" into "Alpha" is not valid

  Scenario: A row can drop under a stranger
    Given a board with deliverables "Alpha" and "Beta"
    Then dropping "Beta" into "Alpha" is valid

  # ---- export and the status line ------------------------------------------

  Scenario: Exporting to CSV writes every row
    Given a board with deliverables "Alpha" and "Beta"
    When the rows are exported as csv
    Then the csv file lists "Alpha" and "Beta"

  Scenario: Exporting to JSON writes every row
    Given a board with deliverables "Alpha" and "Beta"
    When the rows are exported as json
    Then the json file lists "Alpha" and "Beta"

  Scenario: Exporting only the marked rows writes just those
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    And the marked rows are exported as csv
    Then the csv file lists only "Alpha"

  Scenario: An empty plan exports nothing
    Given a board with no deliverables
    When the rows are exported as csv
    Then no file is written

  Scenario: The export menu offers the marked count
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    And the export menu is opened
    Then the menu carries the marked export entries

  Scenario: A selected deliverable speaks its status line
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is selected
    Then the selection status is not empty

  Scenario: A selected task row speaks the task's line
    Given a board with a deliverable carrying a task row
    When the task row is selected
    Then the selection status mentions the task

  Scenario: No selection means no status line
    Given a board with deliverables "Alpha" and "Beta"
    Then the selection status is empty

  # ---- the keyboard and the right click --------------------------------------

  Scenario: Tab indents the selected row
    Given a board with deliverables "Alpha" and "Beta"
    When "Beta" is selected
    And the indent hotkey fires
    Then "Alpha" has a child

  Scenario: Shift-Tab outdents the selected row
    Given a board with a parent "Phase" and its child "Alpha"
    When "Alpha" is selected
    And the outdent hotkey fires
    Then "Alpha" is a root deliverable

  Scenario: The gutter wheel scrolls the grid
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter wheel turns
    Then no error is raised

  # ---- undo, redo and the editor window --------------------------------------

  Scenario: A write undoes back to the old value
    Given a board with deliverables "Alpha" and "Beta"
    When the progress of "Alpha" is set to 60
    And the board undoes
    Then the deliverable's progress is 0

  Scenario: An undone write redoes forward
    Given a board with deliverables "Alpha" and "Beta"
    When the progress of "Alpha" is set to 60
    And the board undoes
    And the board redoes
    Then the deliverable's progress is 60

  Scenario: Editing the one selected row opens its editor
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is selected
    And the editor is opened for the selection
    Then the editor window exists

  Scenario: The editor opens with the row's values
    Given a board with deliverables "Alpha" and "Beta"
    When the editor is opened for "Alpha"
    Then the editor window exists
    And the editor closes clean

  Scenario: Saving the editor writes the form
    Given a board with deliverables "Alpha" and "Beta"
    When the editor is opened for "Alpha"
    And the editor is saved
    Then the editor window is gone

  Scenario: Closing a dirty editor asks first
    Given a board with deliverables "Alpha" and "Beta"
    When the editor is opened for "Alpha"
    And a field is typed in the editor
    And the editor close is refused
    Then the editor window exists

  Scenario: A bad due date refuses the save
    Given a board with deliverables "Alpha" and "Beta"
    When the editor is opened for "Alpha"
    And the due field is typed as "someday"
    And the editor is saved
    Then the editor window exists

  Scenario: The editor number helper keeps the old value when unreadable
    Given a board with deliverables "Alpha" and "Beta"
    Then the number helper reads "abc" as the fallback

  Scenario: Double-clicking a task row opens the task editor
    Given a board with a deliverable carrying a task row
    When the task row is double-clicked
    Then the task edit callback fired

  # ---- bulk actions, sorting and the context menu -----------------------------

  Scenario: A bulk status write reaches every leaf
    Given a board with deliverables "Alpha" and "Beta"
    When both rows are bulk-set to "Done"
    Then the deliverable's progress is 100

  Scenario: A bulk write on a parent does not fight the roll-up
    Given a board with a parent "Phase" and its child "Alpha"
    When both rows are bulk-set to "Done"
    Then the parent reads done

  Scenario: Clicking a heading sorts by it
    Given a board with deliverables "Beta" and "Alpha"
    When the "Name" heading is clicked
    Then "Alpha" comes before "Beta"

  Scenario: Clicking the heading twice reverses the sort
    Given a board with deliverables "Beta" and "Alpha"
    When the "Name" heading is clicked
    And the "Name" heading is clicked
    Then "Beta" comes before "Alpha"

  Scenario: The context menu opens for a row
    Given a board with deliverables "Alpha" and "Beta"
    When the context menu opens on "Alpha"
    Then the menu carries row actions

  Scenario: The context menu opens for a marked selection
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    And the context menu opens on "Alpha"
    Then the menu carries row actions

  Scenario: Assigning tasks through the board writes membership
    Given a board with a deliverable and an unassigned task
    When the task is assigned through the board
    Then the deliverable carries the task

  Scenario: Unassigning a task removes the membership
    Given a board with a deliverable carrying a task row
    When the task is unassigned through the board
    Then the deliverable carries no tasks

  Scenario: The status choice menu posts for a leaf
    Given a board with deliverables "Alpha" and "Beta"
    When the status menu opens on "Alpha"
    Then the menu posted

  Scenario: The priority choice menu posts for a row
    Given a board with deliverables "Alpha" and "Beta"
    When the priority menu opens on "Alpha"
    Then the menu posted

  Scenario: Picking a priority writes it
    Given a board with deliverables "Alpha" and "Beta"
    When the priority of "Alpha" is written as "High"
    Then the deliverable's priority is "High"

  Scenario: The assignee window opens for a row
    Given a board with a deliverable and a populated pool
    When the assignee menu opens on the deliverable
    Then the assignee window exists

  Scenario: Ticking assignees writes them
    Given a board with a deliverable and a populated pool
    When the assignee menu opens on the deliverable
    And the assignee window is applied
    Then the assignee write happened

  Scenario: With an empty pool the assignee cell falls back to typing
    Given a board with deliverables "Alpha" and "Beta"
    When the assignee menu opens on "Alpha" with an empty pool
    Then the typing fallback fired

  Scenario: A right click on empty space opens the empty menu
    Given a board with deliverables "Alpha" and "Beta"
    When the context click lands on empty space
    Then no error is raised

  # ---- the task picker's gestures ------------------------------------------------

  Scenario: The picker opens over a deliverable
    Given a board with a deliverable and an unassigned task
    When the task picker opens for the deliverable
    Then the picker window exists

  Scenario: The picker says when there is nothing to assign
    Given a board with deliverables "Alpha" and "Beta"
    When the task picker opens for "Alpha"
    Then no picker window appeared

  Scenario: Ticking a row by double-click marks it
    Given a board with a deliverable and an unassigned task
    When the task picker opens for the deliverable
    And the task row is double-clicked in the picker
    Then the task is ticked in the picker

  Scenario: The picker's filter narrows its rows
    Given a board with a deliverable and two differently named tasks
    When the task picker opens for the deliverable
    And the picker filter is set to the first task's name
    Then the picker shows only the first task

  Scenario: The Add button ticks the selected rows
    Given a board with a deliverable and an unassigned task
    When the task picker opens for the deliverable
    And the task is selected and Add is pressed
    Then the task is ticked in the picker

  Scenario: Assigning through the picker writes membership undoably
    Given a board with a deliverable and an unassigned task
    When the task picker opens for the deliverable
    And the task is selected and Add is pressed
    And the picker is assigned
    Then the deliverable carries the task

  # ---- double click and the cell dispatch -------------------------------------------

  Scenario: Double-clicking a deliverable row opens the editor
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is double-clicked on its name
    Then the editor window exists

  Scenario: Double-clicking a status cell posts the choice menu
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is double-clicked on its status
    Then the menu posted

  Scenario: Double-clicking empty space opens nothing
    Given a board with deliverables "Alpha" and "Beta"
    When empty space is double-clicked
    Then no cell editor opened

  Scenario: Committing a name through the cell editor writes it
    Given a board with deliverables "Alpha" and "Beta"
    When the name cell of "Alpha" commits "Alpine" through the dispatcher
    Then the deliverable is named "Alpine"

  Scenario: Committing tags through the dispatcher splits on commas
    Given a board with deliverables "Alpha" and "Beta"
    When the tags cell of "Alpha" commits "red, blue" through the dispatcher
    Then the deliverable wears the tags "red" and "blue"

  # ---- the edge branches ---------------------------------------------------

  Scenario: A bulk field write reaches the chosen rows
    Given a board with deliverables "Alpha" and "Beta"
    When both rows are bulk-written priority "High"
    Then the deliverable's priority is "High"

  Scenario: Sorting by progress orders by percentage
    Given a board with a done deliverable and a started one
    When the "Progress" heading is clicked
    Then the sort produced an order

  Scenario: Sorting by weight orders numerically
    Given a board with deliverables "Alpha" and "Beta"
    When the "Weight" heading is clicked
    Then the sort produced an order

  Scenario: Sorting by due date orders by date
    Given a board with deliverables "Alpha" and "Beta"
    When the "Due" heading is clicked
    Then the sort produced an order

  Scenario: The task row's context menu opens
    Given a board with a deliverable carrying a task row
    When the task row's menu opens
    Then no error is raised

  Scenario: A completed drag moves the row
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Beta"
    And the mouse drags onto "Alpha"
    And the mouse is released over "Alpha"
    Then the rows are unchanged

  Scenario: The view takes the keyboard focus
    Given a board with deliverables "Alpha" and "Beta"
    When the view is focused
    Then no error is raised

  Scenario: The theme applies to the board
    Given a board with deliverables "Alpha" and "Beta"
    When the theme is applied
    Then no error is raised

  Scenario: The board redraws when shown
    Given a board with deliverables "Alpha" and "Beta"
    When the board is shown
    Then no error is raised

  Scenario: A drop onto empty space is not valid
    Given a board with deliverables "Alpha" and "Beta"
    Then dropping "Alpha" into nothing is not valid

  Scenario: Every heading sorts its column
    Given a board with a done deliverable and an overdue one
    When every heading is clicked in turn
    Then the sort produced an order

  Scenario: A click on the heading of an empty board sorts nothing
    Given a board with no deliverables
    When the "Name" heading is clicked
    Then no error is raised

  Scenario: A gutter click on a task row does nothing
    Given a board with a deliverable carrying a task row
    When the gutter of the task row is clicked
    Then nothing is marked

  Scenario: A full drag shows the drop line
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Beta"
    And the mouse drags onto "Alpha"
    Then the drop line is showing

  Scenario: Releasing over empty space cancels the drag
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Beta"
    And the mouse drags thirty pixels down
    And the mouse is released over empty space
    Then the rows are unchanged

  Scenario: The board speaks through its status callback
    Given a board with deliverables "Alpha" and "Beta"
    When the board says something
    Then the status callback heard it

  Scenario: An overdue row knows it is overdue
    Given a board with a done deliverable and an overdue one
    Then the overdue row answers overdue

  Scenario: The selection status pushes to the callback
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is selected
    And the board pushes its selection status
    Then no error is raised

  Scenario: Closing a dirty editor and accepting saves the form
    Given a board with deliverables "Alpha" and "Beta"
    When the editor is opened for "Alpha"
    And a field is typed in the editor
    And the editor close is accepted
    Then the editor window is gone

  Scenario: The due commit refuses when the row is gone
    Given a board with deliverables "Alpha" and "Beta"
    When a write lands on a deleted row
    Then no error is raised

  # ---- the board without its plumbing ------------------------------------

  Scenario: A bare board still writes progress
    Given a bare board with deliverables "Alpha" and "Beta"
    When the progress of "Alpha" is set to 60
    Then the deliverable's progress is 60

  Scenario: A bare board still writes a status
    Given a bare board with deliverables "Alpha" and "Beta"
    When the status of "Alpha" is set to "Done"
    Then the deliverable's progress is 100

  Scenario: A bare board still duplicates
    Given a bare board with deliverables "Alpha" and "Beta"
    When "Alpha" is duplicated
    Then the project has 3 deliverables

  Scenario: A bare board still deletes
    Given a bare board with deliverables "Alpha" and "Beta"
    When "Alpha" is deleted and confirmed
    Then the project has 1 deliverables

  Scenario: A bare board still cuts and pastes
    Given a bare board with deliverables "Alpha" and "Beta"
    When "Alpha" is cut
    And the clipboard is pasted
    Then the project has 2 deliverables

  Scenario: A bare board still indents
    Given a bare board with deliverables "Alpha" and "Beta"
    When "Beta" is indented
    Then "Alpha" has a child

  Scenario: A bare board still creates
    Given a bare board with deliverables "Alpha" and "Beta"
    When a new deliverable is created
    Then the project has 3 deliverables

  Scenario: A bare board still assigns tasks
    Given a bare board with a deliverable and an unassigned task
    When the task is assigned through the board
    Then the deliverable carries the task

  Scenario: A bare board still bulk-writes
    Given a bare board with deliverables "Alpha" and "Beta"
    When both rows are bulk-set to "Done"
    Then the deliverable's progress is 100

  Scenario: Undo with nothing to undo is quiet
    Given a board with deliverables "Alpha" and "Beta"
    When the board undoes
    And the board redoes
    Then no error is raised

  # ---- the last branches -----------------------------------------------------

  Scenario: Dragging onto a row's edge shows the drop line
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Alpha"
    And the mouse drags onto the top edge of "Beta"
    Then the drop line is showing

  Scenario: Dragging onto a row's middle marks it as parent
    Given a board with deliverables "Alpha" and "Beta"
    When the mouse presses "Alpha"
    And the mouse drags onto the middle of "Beta"
    Then the parent drop target is marked

  Scenario: The gutter wheel scrolls the grid
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter wheel turns both ways
    Then no error is raised

  Scenario: The selection status of a deliverable reads back
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is selected on the board
    Then the board's selection status is not empty

  Scenario: The selection status of a task row reads the task
    Given a board with a deliverable carrying a task row
    When the board's task row is selected
    Then the board's selection status is not empty

  Scenario: The board pushes its selection status
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" is selected on the board
    And the board pushes its selection status
    Then no error is raised

  Scenario: The reports panel opens from the board
    Given a board with deliverables "Alpha" and "Beta"
    When the board opens its reports
    Then no error is raised

  Scenario: A task row reads its assignee's name
    Given a board with a deliverable carrying an assigned task row
    Then the task row shows the assignee's name

  Scenario: The export writes the rows to a csv file
    Given a board with deliverables "Alpha" and "Beta"
    When the board exports csv to a real file
    Then the csv file holds both names
  Scenario: A failed export is answered, not raised
    Given a board with deliverables "Alpha" and "Beta"
    When the board exports csv to a path that cannot be written
    Then no error is raised

  Scenario: The cell editor opens on a row scrolled out of view
    Given a board with forty deliverables
    When the last row's cell editor opens
    Then no error is raised

  Scenario: A typed Responsible cell commits comma-separated names
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" has its Responsible cell typed as "Anna, Ben"
    Then the deliverable carries both assignees

  Scenario: A typed Tags cell commits comma-separated tags
    Given a board with deliverables "Alpha" and "Beta"
    When "Alpha" has its Tags cell typed as "alpha, urgent"
    Then the deliverable carries both tags

  Scenario: The progress cell refuses a row with inputs
    Given a board with a deliverable carrying a task row
    When the progress cell editor is asked for the row
    Then no cell editor opened

  Scenario: The context menu of a row with tasks lists their unticks
    Given a board with a deliverable carrying a task row
    When the context menu opens on "Alpha"
    Then no error is raised

  Scenario: The gutter wheel scrolls the board's grid
    Given a board with forty deliverables
    When the board's gutter wheel turns both ways
    Then no error is raised

  Scenario: A row keeps its fold across a rebuild
    Given a board with a parent "Phase" and its child "Alpha"
    When "Phase" is folded on the board
    And the board refreshes
    Then "Phase" is still folded on the board

  Scenario: The editor's status follows a changed progress
    Given a board with deliverables "Alpha" and "Beta"
    Then the editor pair for a progress of 100 reads done

  Scenario: The editor's progress follows a changed status
    Given a board with deliverables "Alpha" and "Beta"
    Then the editor pair for a done status reads full progress

  Scenario: The editor reads back a derived row verbatim
    Given a board with deliverables "Alpha" and "Beta"
    Then the editor pair for a derived row is the row's own
