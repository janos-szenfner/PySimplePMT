Feature: The task list, deeply driven

  Scenario: The list constructs and populates
    Given a populated task list
    Then the tree holds the rows

  Scenario: Renaming a task through the cell machinery
    Given a populated task list
    When the first task is renamed
    Then the task carries the new name

  Scenario: The label and type cells write through
    Given a populated task list
    When the label and type are set
    Then the task carries them

  Scenario: The progress cell writes through
    Given a populated task list
    When progress is set to forty
    Then the task carries the progress

  Scenario: Indent and outdent reparent
    Given a populated task list
    When the second task is indented under the first
    Then the second is a child of the first
    When the second task is outdented
    Then the second is a child of nothing

  Scenario: Move up and down reorder
    Given a populated task list
    When the second task is moved up
    Then the second sits first

  Scenario: Reparenting moves the subtree
    Given a populated task list
    When the third task is reparented under the first
    Then the first is its parent

  Scenario: Creating a task inserts it
    Given a populated task list
    When a task is created above the first
    Then the project holds one more task

  Scenario: Deleting a task removes it
    Given a populated task list
    When the third task is deleted
    Then the project holds one less task

  Scenario: Sorting by a column orders the rows
    Given a populated task list
    When the list is sorted by name descending
    Then the rows are reverse-alphabetical
    When the sort is cleared
    Then the sort keys are empty

  Scenario: Searching hides non-matching rows
    Given a populated task list
    When the search is applied
    Then some rows are hidden

  Scenario: Grid filters hide rows
    Given a populated task list
    When a name filter is applied
    Then the filter is active
    When the filters are cleared
    Then the filter is inactive

  Scenario: Linking two tasks writes the dependency
    Given a populated task list
    When the first two tasks are linked
    Then the second depends on the first
    When the two tasks are unlinked
    Then the dependency is gone

  Scenario: The clipboard round trip duplicates
    Given a populated task list
    When the first task is copied and pasted
    Then the project holds one more task

  Scenario: Cutting then pasting moves
    Given a populated task list
    When the third task is cut and pasted
    Then the project holds the same count

  Scenario: Copy-paste availability answers
    Given a populated task list
    Then copy availability answers correctly

  Scenario: Critical path rows paint and clear
    Given a populated task list
    When critical rows are shown and cleared
    Then the tree still stands

  Scenario: Highlighted rows paint and clear
    Given a populated task list
    When highlights are shown and cleared
    Then the tree still stands

  Scenario: Hiding and showing indented rows
    Given a populated task list
    When the second task is indented under the first
    And the branch is hidden and shown
    Then the tree still stands

  Scenario: Timeline membership is added
    Given a populated task list
    When the first task joins the timeline
    Then the tree still stands

  Scenario: Undo and redo answer availability
    Given a populated task list
    Then undo availability answers

  Scenario: Column order moves and resets
    Given a populated task list
    When a column moves and the order resets
    Then the tree still stands

  Scenario: The visible rows walk in order
    Given a populated task list
    Then the visible rows walk

  Scenario: Selection answers the focused row
    Given a populated task list
    When the first row is focused
    Then the focused id answers

  Scenario: The update redraws the rows
    Given a populated task list
    When the list updates
    Then the tree still stands

  Scenario: Deleting several tasks at once
    Given a populated task list
    When two tasks are deleted together
    Then the project holds two less tasks

  Scenario: The name cell editor opens and commits
    Given a populated task list
    When the name editor opens types and commits
    Then the task carries an edited name

  Scenario: The schedule cell editor opens and commits
    Given a populated task list
    When the schedule editor opens and commits
    Then the tree still stands

  Scenario: The dependencies editor opens and closes
    Given a populated task list
    When the dependencies editor opens and closes
    Then the tree still stands

  Scenario: The autofilter opens for a column
    Given a populated task list
    When the autofilter is opened and closed
    Then the tree still stands

  Scenario: The heading press sorts
    Given a populated task list
    When a heading is pressed
    Then the tree still stands

  Scenario: Keyboard indent hotkeys fire
    Given a populated task list
    When the indent hotkey fires
    Then the tree still stands

  Scenario: Horizontal scrolling fires
    Given a populated task list
    When the list scrolls horizontally
    Then the tree still stands

  Scenario: The drag machinery answers invalid drops
    Given a populated task list
    When a drop on itself is tested
    Then the drop is invalid

  Scenario: The grid resizes fill the blank tail
    Given a populated task list
    When the grid resize fires
    Then the tree still stands

  Scenario: The baseline strings answer
    Given a populated task list
    Then the baseline strings answer

  Scenario: Column visibility applies
    Given a populated task list
    When column visibility is applied
    Then the tree still stands

  Scenario: Scroll keys answer
    Given a populated task list
    When shift-scroll fires
    Then the tree still stands

  Scenario: Press drag and release complete a no-op drag
    Given a populated task list
    When a press drag release cycle fires
    Then the tree still stands

  Scenario: The cell chooser opens and drops
    Given a populated task list
    When the type chooser opens and drops
    Then the tree still stands

  Scenario: Creating at the cursor inserts a placeholder
    Given a populated task list
    When creation at the cursor fires
    Then the tree still stands

  Scenario: The populate machinery runs
    Given a populated task list
    When the tree repopulates
    Then the tree still stands

  Scenario: A restructure applies and undoes
    Given a populated task list
    When a restructure applies
    Then the tree still stands

  Scenario: Focus and scroll methods fire
    Given a populated task list
    When focus and scroll methods fire
    Then the tree still stands

  Scenario: The blank rows materialize
    Given a populated task list
    When the blank tail is materialized
    Then the tree still stands

  Scenario: Double-click opens the name editor
    Given a populated task list
    When a double-click fires on a row
    Then the tree still stands

  Scenario: The editable-cell guards answer
    Given a populated task list
    Then the editable guards answer

  Scenario: The column move machinery reorders
    Given a populated task list
    When a column is moved before another
    Then the tree still stands

  Scenario: The blank rows sync to the height
    Given a populated task list
    When the blank rows sync
    Then the tree still stands

  Scenario: The heading drag machinery fires
    Given a populated task list
    When a heading drag cycle fires
    Then the tree still stands

  Scenario: The variance strings answer empty
    Given a populated task list
    Then variance strings answer empties

  Scenario: The paste validation answers
    Given a populated task list
    Then paste validation answers

  Scenario: Search context and row tags answer
    Given a populated task list
    Then row presentation answers

  Scenario: The grid style applies
    Given a populated task list
    When the grid style is applied
    Then the tree still stands

  Scenario: The duration cell commits a new length
    Given a populated task list
    When the duration cell is edited to six
    Then the task duration changed

  Scenario: A broken duration is refused
    Given a populated task list
    When the duration cell is edited to nonsense
    Then the tree still stands

  Scenario: The start cell commits a new date
    Given a populated task list
    When the start cell is edited to a date
    Then the tree still stands

  Scenario: The schedule commit on an empty box is a no-op
    Given a populated task list
    When the duration cell is edited to nothing
    Then the tree still stands

  Scenario: The label editor commits
    Given a populated task list
    When the label cell is edited to urgent
    Then the tree still stands

  Scenario: The progress editor commits
    Given a populated task list
    When the progress cell is edited to sixty
    Then the tree still stands

  Scenario: The rename machinery opens and cancels
    Given a populated task list
    When a rename is pencilled and cancelled
    Then the tree still stands

  Scenario: The schedule editable guards answer per row kind
    Given a populated task list
    Then the schedule guards answer

  Scenario: The cell box answers a placement
    Given a populated task list
    Then the cell box answers

  Scenario: The drop line paints and hides
    Given a populated task list
    When the drop line is shown and hidden
    Then the tree still stands

  Scenario: The parent drop target highlights and clears
    Given a populated task list
    When a parent drop target is shown and cleared
    Then the tree still stands

  Scenario: The heading drop line paints and hides
    Given a populated task list
    When the heading drop line is shown and hidden
    Then the tree still stands

  Scenario: The full drag-drop cycle runs
    Given a populated task list
    When a full drag-drop cycle runs
    Then the tree still stands

  Scenario: The heading drag validates edges
    Given a populated task list
    When the heading machinery is probed
    Then the tree still stands

  Scenario: The paste selects the pasted rows
    Given a populated task list
    When paste completes with rows
    Then the tree still stands

  Scenario: Variance strings answer with a baseline context
    Given a populated task list
    When variances are planted
    Then the variance strings answer

  Scenario: The blank tail shrinks and grows
    Given a populated task list
    When the blank tail is exercised
    Then the tree still stands

  Scenario: The choice editor opens over a cell
    Given a populated task list
    When the choice editor is opened on a visible row
    Then the editor machinery answered

  Scenario: The drop feedback tracks a dragged row
    Given a populated task list
    When the drop feedback is driven over the rows
    Then the tree still stands

  Scenario: The cell box is measured for a real row
    Given a populated task list
    When the cell geometry is queried
    Then the editor machinery answered

  Scenario: A drag finishes as a reparent drop
    Given a populated task list
    When a parent drop is completed on the second row
    Then the tree still stands

  Scenario: A drag finishes as an ordering drop
    Given a populated task list
    When an ordering drop is completed on the last row
    Then the tree still stands

  Scenario: The rename timer is armed and cancelled
    Given a populated task list
    When the release arms the rename machinery
    Then the tree still stands

  Scenario: Dropped links are reported in a dialog
    Given a populated task list
    When the dropped-link report runs with two links
    Then the tree still stands

  Scenario: The heading drag passes the threshold
    Given a populated task list
    When the heading drag moves beyond the threshold
    Then the tree still stands

  Scenario: The chooser settle machinery runs
    Given a populated task list
    When a cell chooser opens and settles
    Then the tree still stands

  Scenario: A paste with nowhere to go says why
    Given a populated task list
    When a paste is attempted with no row focused
    Then the refusal explains itself

  Scenario: A paste at a missing row says why
    Given a populated task list
    When a paste is attempted at a row that is gone
    Then the refusal asks for a selection

  Scenario: A failing edit callback is reported
    Given a populated task list
    When the edit callback raises
    Then the failure dialog appears

  Scenario: Grid filters narrow the rows
    Given a populated task list
    When grid filters match one row
    Then only matching rows show

  Scenario: The heading press machinery reads the region
    Given a populated task list
    When a press lands in the heading region
    Then the tree still stands

  Scenario: The blank tail grows and trims
    Given a populated task list
    When the blank tail sync is driven both ways
    Then the tree still stands

  Scenario: The cell chooser builds a real combobox
    Given a populated task list
    When the chooser opens over a real cell
    Then the tree still stands

  Scenario: The drop target reads the pointer thirds
    Given a populated task list
    When the drag target update runs at several heights
    Then the tree still stands

  Scenario: Copying then pasting rows duplicates them
    Given a populated task list
    When a row is copied and pasted beside another
    Then the plan holds the copy

  Scenario: A paste with nothing focused is announced
    Given a populated task list
    When a paste runs with nothing focused
    Then the tree still stands

  Scenario: Dependencies commit through the cell machinery
    Given a populated task list
    When dependency links commit onto a task
    Then the task carries the link

  Scenario: The resource label reads assignments
    Given a populated task list
    When the resource label is asked for assignments
    Then it answers text

  Scenario: The drag release completes a reparent
    Given a populated task list
    When the drag release runs with a parent target
    Then the tree still stands

  Scenario: The chooser focus-left machinery settles
    Given a populated task list
    When the chooser opens and focus leaves it
    Then the tree still stands

  Scenario: A real clipboard pastes copies of rows
    Given a populated task list with a clipboard
    When a row is copied and pasted for real
    Then the plan grows

  Scenario: A paste with no focus announces the selection
    Given a populated task list with a clipboard
    When a copy then paste runs at nothing
    Then the tree still stands

  Scenario: The focus-within probe reads paths
    Given a populated task list
    When the focus-within probe answers for several paths
    Then it answers booleans

  Scenario: A type change commits through the machinery
    Given a populated task list
    When the type is set through the setter
    Then the tree still stands

  Scenario: Folding hides the indented rows
    Given a populated task list with a folded hierarchy
    When the fold machinery runs
    Then the tree still stands

  Scenario: The autofilter machinery applies ticks
    Given a populated task list
    When the autofilter is set and cleared
    Then the tree still stands

  Scenario: The blank-tail settle runs on configure
    Given a populated task list
    When the configure handler fires
    Then the tree still stands

  Scenario: The row drag motion passes its threshold
    Given a populated task list
    When the row drag moves beyond the threshold
    Then the tree still stands

  Scenario: The say machinery queues and delivers
    Given a populated task list
    When a status message is said
    Then the tree still stands

  Scenario: The can-paste probe answers both ways
    Given a populated task list with a clipboard
    When the probe is asked at the cursor and at a row
    Then it answers

  Scenario: The editor text machinery reads blank rows
    Given a populated task list
    When the editor text is read for a blank row
    Then the tree still stands

  Scenario: The blank tail grows when the grid grows
    Given a populated task list
    When the grid is made taller and synced
    Then the tree still stands

  Scenario: The label commit stores through the editor
    Given a populated task list
    When a label commits through the editor machinery
    Then the tree still stands

  Scenario: Paste refusals explain themselves with a full clipboard
    Given a populated task list with a clipboard
    When paste refusals are asked with rows copied
    Then the answers explain

  Scenario: A grid filter drives the match machinery
    Given a populated task list
    When a text grid filter applies
    Then the tree still stands

  Scenario: The heading press arms the column drag
    Given a populated task list
    When a press lands on a column title
    Then the tree still stands

  Scenario: The row drag completes a move to line
    Given a populated task list
    When the release runs with an ordering target
    Then the tree still stands

  Scenario: Matching ids filter the grid
    Given a populated task list
    When matching ids apply directly
    Then the tree still stands

  Scenario: The drag release completes while dragging
    Given a populated task list
    When the release fires mid-drag with a parent target
    Then the tree still stands

  Scenario: The indent rows hide through the fold
    Given a populated task list with a folded hierarchy
    When the indent hiding runs
    Then the tree still stands

  Scenario: The autofilter applies through its own driver
    Given a populated task list
    When the autofilter driver ticks and clears
    Then the tree still stands

  Scenario: The drag motion arms the drag
    Given a populated task list
    When on_drag travels past the threshold
    Then the tree still stands

  Scenario: Selecting a row notifies the listener
    Given a populated task list
    When a row is selected and the selection fires
    Then the listener hears

  Scenario: Hiding and showing the indent rows
    Given a populated task list with a folded hierarchy
    When the hiding and showing run in turn
    Then the tree still stands

  Scenario: Removing a task through the tracker
    Given a populated task list with undo tracking
    When a row is removed
    Then the plan shrinks

  Scenario: The double-click dispatch reads the column
    Given a populated task list
    When double-clicks land on each editable column
    Then the tree still stands

  Scenario: The rename cancellation disarms the timer
    Given a populated task list
    When a rename is armed and cancelled
    Then the tree still stands

  Scenario: The column-name probe answers junk
    Given a populated task list
    When the probe reads odd references
    Then it answers

  Scenario: The type cell editor opens
    Given a populated task list
    When the type cell editor opens for a row
    Then the tree still stands

  Scenario: The placeholder defaults answer
    Given a populated task list
    When the placeholder defaults are asked
    Then they answer a mapping

  Scenario: The row watchers are told
    Given a populated task list
    When a watcher registers and the rows are told
    Then the watcher hears

  Scenario: The scroll probes answer numbers
    Given a populated task list
    When the scroll probes are asked
    Then numbers come back

  Scenario: The pending say is cancelled
    Given a populated task list
    When a say is armed and cancelled
    Then the tree still stands

  Scenario: The column reference probe reads odd input
    Given a populated task list
    When odd references are read
    Then answers come back

  Scenario: A blank row materializes through the schedule commit
    Given a populated task list
    When a schedule commits onto a blank row
    Then the tree still stands

  Scenario: Undo and redo run through the list
    Given a populated task list with undo tracking
    When undo and redo fire
    Then the tree still stands

  Scenario: The autofilter toggles off with its popup
    Given a populated task list
    When the autofilter toggles on then off
    Then the tree still stands

  Scenario: Rows are added and removed through the list api
    Given a populated task list
    When rows come and go through the api
    Then the plan answers in kind

  Scenario: The autofilter popup opens over a column
    Given a populated task list
    When the autofilter popup opens
    Then the tree still stands

  Scenario: A row update refreshes through the api
    Given a populated task list
    When update_task is called directly
    Then the tree still stands

  Scenario: The column reference helper reads odd input directly
    Given a populated task list
    When the reference helper is asked directly
    Then answers come back

  Scenario: A start typed on a blank row makes a real task
    Given a populated task list
    When a start date commits onto a blank row
    Then the tree still stands

  Scenario: A duration typed on a blank row makes a real task
    Given a populated task list
    When a duration commits onto a blank row
    Then the tree still stands

  Scenario: Junk in a schedule cell is refused
    Given a populated task list
    When junk commits through the schedule cell
    Then the tree still stands

  Scenario: The chooser pick commits through the event
    Given a populated task list
    When the chooser pick event fires
    Then the tree still stands

  Scenario: Junk progress is refused with the wording
    Given a populated task list
    When junk progress commits
    Then the tree still stands

  Scenario: Cut rows go through the clipboard
    Given a populated task list with a clipboard
    When rows are cut
    Then the tree still stands

  Scenario: A press in empty space cancels the rename
    Given a populated task list
    When the press lands below the rows
    Then the tree still stands

  Scenario: The rename arms on a slow second press
    Given a populated task list
    When the release fires on a selected row name
    Then the tree still stands

  Scenario: Linking fewer than two rows says so
    Given a populated task list
    When one row is asked to link
    Then the tree still stands

  Scenario: A failing conflict probe falls back quietly
    Given a populated task list
    When the conflict probe raises
    Then the tree still stands

  Scenario: Retyping a blank row materializes it
    Given a populated task list
    When a type is chosen on a blank row
    Then the tree still stands

  Scenario: Linking already-linked rows says so
    Given a populated task list with a clipboard
    When rows are linked twice
    Then the tree still stands

  Scenario: Unlinking nothing says so
    Given a populated task list with a clipboard
    When unlink is asked with nothing selected
    Then the tree still stands

  Scenario: Unlinking unlinked rows says so
    Given a populated task list with a clipboard
    When unlink is asked on unlinked rows
    Then the tree still stands

  Scenario: A sort failure leaves the rows in order
    Given a populated task list
    When the sort machinery raises
    Then the tree still stands

  Scenario: The conflict refresh survives a broken probe
    Given a populated task list
    When the conflict refresh runs with a broken project
    Then the tree still stands

  Scenario: The name cell editor opens on a double click
    Given a populated task list
    When the rename-if-wanted fires
    Then the tree still stands

  Scenario: Selecting a task through the api marks the row
    Given a populated task list
    When select_task is called for a row
    Then the tree still stands

  Scenario: The autofilter popup dies with the toggle
    Given a populated task list
    When the popup is open as the filter toggles off
    Then the tree still stands

  Scenario: The rename fires when the selection held
    Given a populated task list
    When the rename timer fires with the row still selected
    Then the tree still stands

  Scenario: The editable probes answer for containers
    Given a populated task list with a folded hierarchy
    When the editable probes run for each row
    Then the tree still stands
