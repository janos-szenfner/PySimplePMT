Feature: The toolbar's action handlers
  The buttons and menu entries past the menu tree's shape: what each one
  does when it is pressed. These scenarios drive the handlers with the
  dialogs answered the way a hand would answer them.

  Scenario: The critical path rows paint and clear
    Given a toolbar over a scheduled plan
    When the critical path rows are toggled on
    And the critical path rows are toggled off
    Then no error is raised in the toolbar

  Scenario: The grid filter window opens over the task list
    Given a toolbar with a listening task list
    When the grid filter is opened
    Then the grid filter window exists

  Scenario: The filter specs are saved under a asked name
    Given a toolbar with a listening task list
    When the filter specs are saved as "Mine"
    Then the plan carries a filter named "Mine"

  Scenario: The SVG export writes the file it is asked for
    Given a toolbar with a chart
    When the svg export is answered with a real path
    Then the exported file exists

  Scenario: The HTML export writes the file it is asked for
    Given a toolbar with a chart
    When the html export is answered with a real path
    Then the exported file exists

  Scenario: The XLSX export writes the file it is asked for
    Given a toolbar with a chart
    When the xlsx export is answered with a real path
    Then the exported file exists

  Scenario: The PNG export writes the file it is asked for
    Given a toolbar with a chart
    When the png export is answered with a real path
    Then the exported file exists

  Scenario: The cancelled export writes nothing
    Given a toolbar with a chart
    When the svg export is cancelled
    Then no export file was written

  Scenario: Edit with nothing selected is answered, not raised
    Given a toolbar with a listening task list
    When edit is pressed with no selection
    Then the toolbar answered with a message

  Scenario: Edit with one selection opens the task's editor
    Given a toolbar with a listening task list
    When edit is pressed with "001" selected
    Then the task list edited "001"

  Scenario: Edit with several selected is answered, not raised
    Given a toolbar with a listening task list
    When edit is pressed with both tasks selected
    Then the toolbar answered with a message

  Scenario: Indent and outdent reach the task list
    Given a toolbar with a listening task list
    When indent and outdent are pressed with "002" selected
    Then no error is raised in the toolbar

  Scenario: The timeline view is built and shown
    Given a toolbar with a listening task list
    When the timeline is shown
    Then the timeline frame exists

  Scenario: The MS Project export writes the file it is asked for
    Given a toolbar with a chart
    When the msproject export is answered with a real path
    Then the exported file exists

  Scenario: The GAN export writes the file it is asked for
    Given a toolbar with a chart
    When the gan export is answered with a real path
    Then the exported file exists

  Scenario: The MS Project import reads a real file back
    Given a toolbar with a chart
    When the msproject import is answered with a real export
    Then the import is answered with a message

  Scenario: Copy and cut reach the clipboard manager
    Given a toolbar with a clipboard
    When copy and cut are pressed with "001" selected
    Then the clipboard heard both

  Scenario: Paste reaches the task list
    Given a toolbar with a clipboard
    When paste is pressed
    Then the task list pasted

  Scenario: Undo and redo reach their manager
    Given a toolbar with an undo manager
    When undo and redo are pressed
    Then no error is raised in the toolbar

  Scenario: Copy with nothing selected copies nothing
    Given a toolbar with a clipboard
    When copy is pressed with no selection
    Then the clipboard heard nothing

  Scenario: Levelling runs on the live plan and reports
    Given a toolbar with a listening task list
    When level all is pressed
    Then no error is raised in the toolbar

  Scenario: The levelling preview window opens
    Given a toolbar with a listening task list
    When the levelling preview is opened
    Then no error is raised in the toolbar

  Scenario: Update Project reschedules the uncompleted work
    Given a toolbar with a listening task list
    When update project is applied
    Then no error is raised in the toolbar

  Scenario: The baseline dialogs open and close
    Given a toolbar with a listening task list
    When the baseline dialogs are opened
    Then no error is raised in the toolbar

  Scenario: The filter manager opens over the saved filters
    Given a toolbar with a listening task list
    When the filter manager is opened
    Then no error is raised in the toolbar

  Scenario: A built-in filter applies its rows to the grid
    Given a toolbar with a listening task list
    When the manager applies a built-in filter
    Then the task list filtered rows

  Scenario: The query editor opens for a saved query
    Given a toolbar with a listening task list
    When the query editor opens for a saved query
    Then no error is raised in the toolbar

  Scenario: Importing xlsx reads a real export back
    Given a toolbar with a chart
    When the xlsx import is answered with a real export
    Then no error is raised in the toolbar

  Scenario: Delete reaches the task list
    Given a toolbar with a listening task list
    When delete is pressed with "001" selected
    Then the task list deleted "001"

  Scenario: The dashboard is shown through the window's view switch
    Given a toolbar with a listening task list
    When the dashboard is shown
    Then no error is raised in the toolbar

  Scenario: A named filter applies and re-picking clears it
    Given a toolbar with a listening task list
    When the named filter "Mine" is applied twice
    Then no error is raised in the toolbar

  Scenario: The gantt chart view is shown
    Given a toolbar with a listening task list
    When the chart view is shown
    Then no error is raised in the toolbar

  Scenario: The autofilter toggle reaches the task list
    Given a toolbar with a listening task list
    When the autofilter is toggled
    Then no error is raised in the toolbar

  Scenario: Clearing the grid filter reaches the task list
    Given a toolbar with a listening task list
    When the grid filter is cleared
    Then the task list cleared its filters

  Scenario: The grid filter apply reaches the task list
    Given a toolbar with a listening task list
    When a basic filter payload is applied
    Then the task list applied the specs

  Scenario: The advanced query payload applies as a query
    Given a toolbar with a listening task list
    When an advanced filter payload is applied
    Then no error is raised in the toolbar

  Scenario: Save As writes the plan to the chosen file
    Given a toolbar with a listening task list
    When save as is answered with a real path
    Then the project file exists

  Scenario: Save writes back to the file the plan came from
    Given a toolbar with a listening task list
    When the plan is saved twice
    Then the project file exists

  Scenario: A new project is confirmed before it replaces
    Given a toolbar with a listening task list
    When new project is confirmed
    Then no error is raised in the toolbar

  Scenario: The settings window opens
    Given a toolbar with a listening task list
    When settings are opened
    Then no error is raised in the toolbar

  Scenario: Copying a saved filter lands under a free copy name
    Given a toolbar with a listening task list
    When the saved filter "Mine" is copied
    Then the plan carries a copy of "Mine"

  Scenario: Deleting a saved filter takes it out
    Given a toolbar with a listening task list
    When the saved filter "Mine" is deleted
    Then the plan carries no filter named "Mine"

  Scenario: The mermaid import reads a real file
    Given a toolbar with a chart
    When the mermaid import is answered with a real file
    Then no error is raised in the toolbar

  Scenario: The mermaid export sheet opens
    Given a toolbar with a chart
    When the mermaid export is pressed
    Then no error is raised in the toolbar

  Scenario: The dropdown menu opens with a row per item
    Given a fresh root window
    When a dropdown menu opens over it
    Then the menu has a row per item

  Scenario: A menu row's invoke runs its command
    Given a fresh root window
    When a dropdown menu opens over it
    And the first row is invoked
    Then the item's command ran

  Scenario: A submenu row opens the submenu
    Given a fresh root window
    When a dropdown menu opens over it
    And the submenu row is invoked
    Then a second menu exists

  Scenario: Close project is confirmed before it closes
    Given a toolbar with a listening task list
    When close project is confirmed
    Then no error is raised in the toolbar

  Scenario: The gan import reads a real export back
    Given a toolbar with a chart
    When the gan import is answered with a real export
    Then no error is raised in the toolbar

  Scenario: Opening a project file adopts it
    Given a toolbar with a listening task list
    When open is answered with a real saved plan
    Then the opened plan's tasks arrive

  Scenario: The highlight gallery lists built-ins and customs apart
    Given a toolbar with a listening task list
    When the highlight gallery is read
    Then the gallery has both sections

  Scenario: A toggle row ticks and unticks
    Given a fresh root window
    When a dropdown menu with a toggle opens
    And the toggle row is invoked
    Then the toggle's variable flipped

  Scenario: Clearing the highlight reaches the task list
    Given a toolbar with a listening task list
    When the highlight is cleared
    Then the task list cleared its highlight

  Scenario: A valid query filter narrows the grid
    Given a toolbar with a listening task list
    When the query "name ~ 'First'" is applied
    Then the task list heard the query rows

  Scenario: A broken query is answered, not raised
    Given a toolbar with a listening task list
    When the query "(((" is applied
    Then no error is raised in the toolbar

  Scenario: The project info panel opens
    Given a toolbar with a listening task list
    When project info is opened
    Then no error is raised in the toolbar

  Scenario: The old-format menu items convert to the new
    Given a toolbar with a listening task list
    When old-format items are converted
    Then the conversion keeps the submenu and the toggle

  Scenario: Commands aimed at the task grid are answered off-view
    Given a toolbar with a listening task list
    When the front view is not the task planning
    Then the task-grid commands answer instead of acting

  Scenario: Commands on the deliverables view reach the board
    Given a toolbar with a listening task list
    When the deliverables view is on top
    Then the shared commands reach the deliverables board

  Scenario: Marking on track brings the behind rows forward
    Given a toolbar with a listening task list
    When the status date is past the work and the rows are marked on track
    Then the behind rows are brought forward

  Scenario: Rows ahead of the calendar keep their reported figure
    Given a toolbar with a listening task list
    When a row ahead of the calendar is marked on track
    Then its reported figure is left alone

  Scenario: A summary's press reaches the work beneath it
    Given a toolbar with a listening task list
    When a summary row is among the progress targets
    Then its work children are the targets instead

  Scenario: Nothing selected means nothing to mark
    Given a toolbar with a listening task list
    When nothing is selected and the rows are marked on track
    Then the answer says there is no work to mark

  Scenario: The percent buttons set the selected rows in one step
    Given a toolbar with a listening task list
    When the selection is set to three quarters done
    Then every selected row carries that figure

  Scenario: Pressing the same percent twice costs no second step
    Given a toolbar with a listening task list
    When the selection is set to three quarters done
    And the selection is set to three quarters done again
    Then the figure stays without complaint

  Scenario: Replacing the plan forgets everything the old one left behind
    Given a toolbar with a listening task list
    When a new plan replaces the old one
    Then the old plan's history filters and highlights are gone

  Scenario: Undo and redo follow their manager
    Given a toolbar with a listening task list
    When the undo manager is attached and an undoable step exists
    Then undo and redo both reach it

  Scenario: Copy and cut fill the clipboard with the selection
    Given a toolbar with a listening task list
    When rows are selected and copied then cut
    Then the clipboard carries them both times

  Scenario: Editing with nothing selected is answered
    Given a toolbar with a listening task list
    When edit is pressed with an empty selection
    Then the answer asks for a row first

  Scenario: Indent and outdent reach the task list
    Given a toolbar with a listening task list
    When rows are indented and outdented
    Then the task list is told both times

  Scenario: File names are written the way a file system can bear
    Given a toolbar with a listening task list
    When project names are turned into file names
    Then unsafe characters are underscores and blank is untitled

  Scenario: The compare list states what the chart is compared against
    Given a toolbar with a listening task list
    When the compare entries are built around a baseline manager
    Then the active slot is the bold row

  Scenario: A copied filter never takes a name already in use
    Given a toolbar with a listening task list
    When copies are named where the plain copy name is taken
    Then the counter climbs until the name is free

  Scenario: The critical path rows are painted and cleared again
    Given a toolbar with a listening task list
    When the critical path is toggled on and off
    Then the task list paints and clears its rows

  Scenario: Levelling answers when nothing is overallocated
    Given a toolbar with a listening task list
    When resources are levelled on a quiet plan
    Then the answer says there was nothing to level

  Scenario: A blank project takes on a fresh plan's fields
    Given a toolbar with a listening task list
    When the plan is blanked
    Then the project carries a fresh plan's shape

  Scenario: A highlight paints its rows and a second press clears them
    Given a toolbar with a listening task list
    When a highlight is applied twice
    Then the rows are painted then cleared again

  Scenario: An unknown highlight is ignored
    Given a toolbar with a listening task list
    When a highlight that does not exist is applied
    Then nothing is painted

  Scenario: Bold is applied to the selected rows from the keyboard
    Given a toolbar with a listening task list
    When the bold hotkey lands with a selection
    Then every selected row carries the emphasis

  Scenario: The style hotkeys answer break whether they act or not
    Given a toolbar with a listening task list
    When the style bar is missing and a hotkey lands
    Then the key is still consumed

  Scenario: The shared style of a mixed selection is common ground
    Given a toolbar with a listening task list
    When one selected row is bold and the other is not
    Then the shared style shows no bold

  Scenario: The link and unlink hotkeys reach their actions
    Given a toolbar with a listening task list
    When the link hotkeys land
    Then the link actions run and the keys are consumed

  Scenario: A milestone is added as a row of its own kind
    Given a toolbar with a listening task list
    When a milestone is added
    Then the new row is a milestone

  Scenario: Copying a built-in filter saves a renamed clone
    Given a toolbar with a listening task list
    When a built-in filter is copied
    Then a clone with a fresh name is saved

  Scenario: Deleting a saved filter takes it out of the project
    Given a toolbar with a listening task list
    When a saved filter is deleted
    Then the project no longer carries it

  Scenario: The settings window opens once and is focused the second time
    Given a toolbar with a listening task list
    When settings are opened twice
    Then one window exists and it was lifted

  Scenario: A failed MS Project export is answered with the error
    Given a toolbar with a listening task list
    When the msproject export cannot write its file
    Then the failure is announced rather than the success

  Scenario: Holiday rulings are applied through the project setters
    Given a toolbar with a listening task list
    When the holiday dialog hands back its answers
    Then the project carries them all

  Scenario: The baseline views are refreshed onto every surface
    Given a toolbar with a listening task list
    When the active baseline is refreshed
    Then the task list carries the active slot

  Scenario: The menus rebuild when asked
    Given a toolbar with a listening task list
    When the menus are refreshed
    Then a menu bar is still there

  Scenario: The board choices answer from saved settings
    Given a toolbar with a listening task list
    When the board choices are read with no panes
    Then the saved answers come back

  Scenario: Save As writes the file and adopts its stem as the name
    Given a toolbar with a listening task list
    When save-as is answered with a path
    Then the file exists and the project carries its stem

  Scenario: Save writes back to the file the plan came from
    Given a toolbar with a listening task list
    When the plan already has a file and save is pressed
    Then that file is written without any question

  Scenario: A cancelled save-as writes nothing
    Given a toolbar with a listening task list
    When save-as is cancelled
    Then the project keeps having no file

  Scenario: The style hotkeys bind to the window without error
    Given a toolbar with a listening task list
    When the style hotkeys are bound
    Then the binding completes

  Scenario: The search box and progress group can be built
    Given a toolbar with a listening task list
    When the missing construction methods are run
    Then they complete without error

  Scenario: A loaded project is adopted with its file remembered
    Given a toolbar with a listening task list
    When a project file is adopted
    Then the plan and the recent list both carry it

  Scenario: A menu button opens its popup and closes it again
    Given a toolbar with a listening task list
    When a menu button is pressed and pressed again
    Then the popup appeared and went away

  Scenario: The escape key closes an open menu
    Given a toolbar with a listening task list
    When a menu is open and escape arrives
    Then the menu is gone

  Scenario: Every menu opens with its rows built
    Given a toolbar with a listening task list
    When every menu button is pressed in turn
    Then every dropdown builds without error

  Scenario: A submenu row opens the nested menu beside it
    Given a toolbar with a listening task list
    When a submenu row is opened in a menu
    Then the nested popup exists beside the parent

  Scenario: Link and unlink hand the selection to the task list
    Given a toolbar with a listening task list
    When rows are linked and unlinked
    Then the task list receives both with the selection

  Scenario: Delete hands the selection to the front grid
    Given a toolbar with a listening task list
    When delete is pressed with rows selected
    Then the task list is asked to delete them

  Scenario: Choosing a baseline to compare refreshes the views
    Given a toolbar with a listening task list
    When a baseline slot is chosen for comparison
    Then the manager and the task list carry the slot

  Scenario: The board export writes through the shared helper
    Given a toolbar with a listening task list
    When a board export is answered with a path
    Then the exporter runs with the project and palette

  Scenario: The grid-only view hides and restores the panes
    Given a toolbar with a listening task list
    When grid-only is toggled on and off
    Then the panes hide and the gantt chart returns

  Scenario: A new task is saved as one undoable step
    Given a toolbar with a listening task list
    When a new task is saved with undo available
    Then the plan carries it as one step

  Scenario: A new task is added directly without an undo manager
    Given a toolbar with a listening task list
    When a new task is saved with no undo manager
    Then the plan carries it all the same

  Scenario: The log window opens over the toolbar's window
    Given a toolbar with a listening task list
    When the log window is asked for
    Then it is shown

  Scenario: The sort dialog's answer reaches the task list and the bar
    Given a toolbar with a listening task list
    When sort keys are applied
    Then the list is sorted and the answer told

  Scenario: Clearing the sort is told as plan order
    Given a toolbar with a listening task list
    When empty sort keys are applied
    Then the answer says the rows are in plan order

  Scenario: Panes report whether they are showing
    Given a toolbar with a listening task list
    When a pane is hidden and asked about
    Then the pane is taken off and reports not showing

  Scenario: Refreshing the highlight repaints against the plan as it stands
    Given a toolbar with a listening task list
    When an active highlight is refreshed
    Then the rows are repainted from the recomputed set

  Scenario: Refreshing a highlight whose filter is gone clears it
    Given a toolbar with a listening task list
    When a stale custom highlight is refreshed
    Then the highlight is taken off

  Scenario: Saving a custom filter puts it into the plan
    Given a toolbar with a listening task list
    When a custom filter definition is saved
    Then the plan's saved filters carry it

  Scenario: Clearing the grid filter empties every active filter
    Given a toolbar with a listening task list
    When every kind of grid filter is cleared at once
    Then no filter of any kind stays active

  Scenario: A query edit replaces the saved filter's rules
    Given a toolbar with a listening task list
    When an advanced query is saved over a filter
    Then the filter carries the query instead of rules

  Scenario: A blank query edit changes nothing
    Given a toolbar with a listening task list
    When an empty query is saved over a filter
    Then the filter keeps its rules

  Scenario: A query filter narrows the grid and joins the history
    Given a toolbar with a listening task list
    When a valid query is applied
    Then the matching rows are shown and the query remembered

  Scenario: An unparseable query applies nothing and says why
    Given a toolbar with a listening task list
    When an invalid query is applied
    Then nothing is filtered and the error is told

  Scenario: A named filter applies and re-picking it clears
    Given a toolbar with a listening task list
    When a saved named filter is applied twice
    Then the grid narrows then opens again

  Scenario: The icon toolbar builds with every control in place
    Given a toolbar with a listening task list
    When an icon toolbar is built on its own
    Then the construction completes with its buttons

  Scenario: An icon press runs the connected handler
    Given a toolbar with a listening task list
    When an icon action is performed with a handler connected
    Then the handler runs

  Scenario: The icon search narrows rows and reports the count
    Given a toolbar with a listening task list
    When a search text is applied through the icon bar
    Then the count is reported

  Scenario: The theme toggle and sync reach their controller
    Given a toolbar with a listening task list
    When the theme is toggled and synced
    Then the controller is flipped and resynced

  Scenario: The help button opens the user guide
    Given a toolbar with a listening task list
    When help is asked for
    Then the guide is shown

  Scenario: Showing and hiding indented rows reaches the task list
    Given a toolbar with a listening task list
    When indent rows are shown and hidden
    Then the task list answers both

  Scenario: The view context is handed to the icon bar
    Given a toolbar with a listening task list
    When the view context changes
    Then the icon bar is told

  Scenario: The deliverable reports open through the board
    Given a toolbar with a listening task list
    When the deliverable reports are asked for
    Then the board opens them

  Scenario: The PDF export writes through the chart
    Given a toolbar with a listening task list
    When the pdf export is answered with a path and a chart exists
    Then the chart is asked to write the pdf

  Scenario: A failing PNG export is explained
    Given a toolbar with a listening task list
    When the png export cannot write
    Then the failure explanation is shown

  Scenario: Update Project reschedules the uncompleted work
    Given a toolbar with a listening task list
    When update-project is applied to a date
    Then the project is asked to reschedule

  Scenario: The about and changelog windows open
    Given a toolbar with a listening task list
    When about and changelog are asked for
    Then both windows are shown

  Scenario: A query that does not parse is answered and not saved
    Given a toolbar with a listening task list
    When a broken query is offered for saving
    Then the answer names the position and nothing is built

  Scenario: A good query is built into a filter definition
    Given a toolbar with a listening task list
    When a valid query is offered for saving
    Then a query definition comes back

  Scenario: Close project asks before dropping unsaved work
    Given a toolbar with a listening task list
    When close is pressed and the answer is cancel
    Then nothing is closed

  Scenario: The option-key net answers only the new-task key
    Given a toolbar with a listening task list
    When the period key and another key arrive with option held
    Then only the period reaches the new-task action

  Scenario: Every icon action connects to a real handler
    Given a toolbar with a listening task list
    When the icon toolbar is connected
    Then every action in the row has a callable behind it

  Scenario: A second filter of the same name is refused
    Given a toolbar with a listening task list
    When a filter is saved under a name already taken
    Then the write is refused with the reason

  Scenario: The gantt chart pane is shown on demand
    Given a toolbar with a listening task list
    When the gantt chart is asked to show
    Then it is added to the panes

  Scenario: Imported filter names never collide with built-ins or each other
    Given a toolbar with a listening task list
    When clashing filter names are made unique
    Then each is renamed apart and non-names pass through

  Scenario: A menu action runs its command and closes the menus
    Given a toolbar with a listening task list
    When a menu item's action is fired
    Then the command ran and the menus closed

  Scenario: A failing menu command is answered not fatal
    Given a toolbar with a listening task list
    When a menu item's command raises
    Then the error is answered and the menus still close

  Scenario: A menu toggle flips its variable and runs
    Given a toolbar with a listening task list
    When a toggle item is fired
    Then the variable flipped and the command heard it

  Scenario: A click outside the open menu dismisses it
    Given a toolbar with a listening task list
    When a click lands outside the open dropdown
    Then the dropdown is gone

  Scenario: A click inside the open menu leaves it alone
    Given a toolbar with a listening task list
    When a click lands inside the open dropdown
    Then the dropdown is still there

  Scenario: The resource grid toggle flips the board's mode
    Given a toolbar with a listening task list
    When the resource grid is toggled
    Then the board changes mode

  Scenario: The critical path report opens over the plan
    Given a toolbar with a listening task list
    When the critical path report is asked for
    Then it is shown with the project

  Scenario: The new-task hotkey creates at the cursor
    Given a toolbar with a listening task list
    When the new-task key lands
    Then a task is created at the cursor and the key consumed

  Scenario: Add task falls back to the dialog without a cursor list
    Given a toolbar with a listening task list
    When add task is pressed without a cursor-capable list
    Then the create dialog path is taken

  Scenario: New project blank the plan when the naming is answered
    Given a toolbar with a listening task list
    When new project is pressed and a name is given
    Then the plan is blanked under that name

  Scenario: A failed project write is answered with the error
    Given a toolbar with a listening task list
    When the write cannot complete
    Then the failure is answered

  Scenario: The sort dialog opens with the list's columns
    Given a toolbar with a listening task list
    When sorting is asked for
    Then the dialog is offered the sortable columns

  Scenario: Baselines saved in the file come back with it
    Given a toolbar with a listening task list
    When a file carrying baselines is restored
    Then the manager holds the slots again

  Scenario: The merge takes the file's own calendars into the library
    Given a toolbar with a listening task list
    When a file with its own calendars is merged
    Then the library adopts them

  Scenario: The filter gallery lists customs then the window entries
    Given a toolbar with a listening task list
    When the gallery items are built with a saved filter
    Then the custom leads and the windows follow

  Scenario: The progress group hands its percent to the connected handler
    Given a toolbar with a listening task list
    When the progress group fires
    Then the connected handler hears the percent

  Scenario: The grid filter dialog is closed with the plan
    Given a toolbar with a listening task list
    When the filter dialog is closed
    Then the toolbar forgets it

  Scenario: An accent dropdown opens and closes its popup
    Given a toolbar with a listening task list
    When an accent dropdown button is built and pressed
    Then its popup opens and its close works

  Scenario: An edited calendar set settles onto the plan and the library
    Given a toolbar with a listening task list
    When a changed calendar set is applied
    Then the plan holds it and the change is marked

  Scenario: The status line prefers the window's own bar
    Given a toolbar with a listening task list
    When a message is said with the window listening
    Then the window's bar hears it rather than the list

  Scenario: Every action copes with a toolbar that has no task list
    Given a toolbar with a listening task list
    When the task list is taken away and the actions are pressed
    Then nothing raises and nothing acts

  Scenario: Every action copes with missing boards and panes
    Given a toolbar with a listening task list
    When the boards are taken away and the view actions are pressed
    Then nothing raises there either

  Scenario: The dropdown dismisses itself for a click truly outside
    Given a toolbar with a listening task list
    When the dropdown's own watcher sees a foreign click
    Then the dropdown destroys itself

  Scenario: Focus leaving the menu closes it
    Given a toolbar with a listening task list
    When focus leaves the open menu
    Then the menu closes itself

  Scenario: Selecting a menu entry runs it and closes the menu
    Given a toolbar with a listening task list
    When a dropdown entry is selected
    Then its command runs and the popup closes

  Scenario: The escape key closes the whole dropdown stack
    Given a toolbar with a listening task list
    When the dropdown's close is invoked directly
    Then every popup level is destroyed

  Scenario: A watched window hands the click to every watcher
    Given a toolbar with a listening task list
    When two watchers are registered and a click arrives
    Then both hear it and unregistering is safe

  Scenario: Setting the task list wires the selection follower
    Given a toolbar with a listening task list
    When the task list is set through the setter
    Then the icon bar carries it too

  Scenario: The theme wrapper methods reach the controller
    Given a toolbar with a listening task list
    When the theme is toggled and set through the toolbar
    Then the controller hears both

  Scenario: The update project window opens
    Given a toolbar with a listening task list
    When update project is asked for
    Then the dialog is built with the project

  Scenario: The style group hands its change to the connected handler
    Given a toolbar with a listening task list
    When the style group fires
    Then the connected style handler hears it

  Scenario: The board export wrappers all reach the shared helper
    Given a toolbar with a listening task list
    When all four board export wrappers are pressed
    Then the helper runs for each board

  Scenario: A binary mpp is answered with the save-as-xml message
    Given a toolbar with a listening task list
    When a binary mpp import is attempted
    Then the answer explains the xml route

  Scenario: A failed load is answered with the error
    Given a toolbar with a listening task list
    When a project file cannot be read
    Then the load failure is answered

  Scenario: Editing a query filter opens the query editor
    Given a toolbar with a listening task list
    When a query filter is edited
    Then the query editor opens for it

  Scenario: Editing a rules filter opens the builder
    Given a toolbar with a listening task list
    When a rules filter is edited
    Then the definition builder opens for it

  Scenario: The mark-on-track group hands its scope to the handler
    Given a toolbar with a listening task list
    When the mark-on-track group fires
    Then the connected handler hears the scope

  Scenario: Resource settings opens over the project
    Given a toolbar with a listening task list
    When resource settings is asked for
    Then the window is built

  Scenario: The filter manager reloads when it is open
    Given a toolbar with a listening task list
    When the manager is reloaded while open
    Then its entries are refreshed

  Scenario: A custom highlight paints through its definition
    Given a toolbar with a listening task list
    When a custom filter highlight is applied
    Then the rows matching its rules are painted

  Scenario: Close project saves first when asked to
    Given a toolbar with a listening task list
    When close is pressed and the answer is save
    Then the save runs before the close

  Scenario: A second grid-filter press lifts the window already open
    Given a toolbar with a listening task list
    When the filter window is opened twice
    Then the first window is lifted not duplicated

  Scenario: Deleting the active filter takes its rules off the grid
    Given a toolbar with a listening task list
    When the ruling filter is deleted
    Then the grid is opened again

  Scenario: A basic-mode edit saves rules instead of a query
    Given a toolbar with a listening task list
    When a basic edit is saved over a filter
    Then the filter carries rules

  Scenario: The manager's highlight applies built-ins and customs apart
    Given a toolbar with a listening task list
    When the manager highlights a built-in and a custom
    Then each reaches apply with its own spelling

  Scenario: Add phase opens the create dialog as a phase
    Given a toolbar with a listening task list
    When add phase is pressed
    Then the create dialog is asked for a phase

  Scenario: The recent gallery lists what the startup settings remember
    Given a toolbar with a listening task list
    When the recent items are built
    Then the remembered files lead

  Scenario: Close project stops when the save fails
    Given a toolbar with a listening task list
    When close is pressed the answer is save and the save fails
    Then nothing is closed there either

  Scenario: Help opens through the toolbar as well
    Given a toolbar with a listening task list
    When help is asked of the toolbar
    Then the guide is shown from there too

  Scenario: The theme control refresh dresses the button
    Given a toolbar with a listening task list
    When the theme control is refreshed
    Then the button carries the controller's caption
