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

  Scenario: A failed gan export is answered with the error
    Given a toolbar over a scheduled plan
    When the gan export is answered but the writer fails
    Then the failure error is shown

  Scenario: A failed svg export is answered with the error
    Given a toolbar over a scheduled plan
    When the svg export is answered but the writer fails
    Then the failure error is shown

  Scenario: A failed xlsx export is answered with the error
    Given a toolbar over a scheduled plan
    When the xlsx export is answered but the writer fails
    Then the failure error is shown

  Scenario: A failed xlsx import is answered with the error
    Given a toolbar over a scheduled plan
    When the xlsx import is answered but the reader fails
    Then the failure error is shown

  Scenario: A failed board export is answered with the error
    Given a toolbar over a scheduled plan
    When the dashboard export is answered but the writer fails
    Then the failure error is shown

  Scenario: An image failure without Pillow warns instead of erroring
    Given a toolbar over a scheduled plan
    When the png export fails while Pillow is missing
    Then the Pillow warning is shown

  Scenario: The log window failing to open is answered with the error
    Given a toolbar over a scheduled plan
    When the log window is asked but raising
    Then the failure error is shown

  Scenario: A header item renders in the menu as a muted label
    Given a fresh root window
    When a dropdown menu with a header row opens
    Then the header text is present as a label

  Scenario: A toggle whose command fails is answered with the error
    Given a fresh root window
    When a failing toggle is handled
    Then the action failure error is shown

  Scenario: A menu command that fails is answered with the error
    Given a fresh root window
    When a failing menu command is selected
    Then the action failure error is shown

  Scenario: The legacy add-menu helper still builds a dropdown button
    Given a toolbar over a scheduled plan
    When a menu is added through the legacy helper
    Then the button is packed into the toolbar

  Scenario: Rescheduling nothing reports there is nothing to move
    Given a toolbar over a scheduled plan
    When uncompleted work is rescheduled from long ago
    Then the report says nothing sits before it

  Scenario: Saving a filter with nothing set is declined
    Given a toolbar over a scheduled plan
    When an empty payload is saved as a filter
    Then nothing was saved

  Scenario: Saving a filter under a taken name is declined
    Given a toolbar over a scheduled plan
    When a filter payload is saved under a taken name
    Then the taken-name message is shown

  Scenario: The filter definition builder opens empty for a new filter
    Given a toolbar over a scheduled plan
    When the filter definition builder is opened
    Then the builder window is constructed

  Scenario: The query definition builder opens for editing
    Given a toolbar over a scheduled plan
    When a query filter is opened in the definition builder
    Then the builder window is constructed

  Scenario: The reschedule moves work and reports the count
    Given a toolbar over a scheduled plan
    When uncompleted work is rescheduled with work before it
    Then the report counts the moved work

  Scenario: Edit pressed on the deliverables tab edits the deliverable
    Given a toolbar over a scheduled plan
    When edit is pressed while deliverables are on top
    Then the board edits its selection

  Scenario: Indent pressed on the deliverables tab indents the deliverable
    Given a toolbar over a scheduled plan
    When indent is pressed while deliverables are on top
    Then the board indents its selection

  Scenario: Outdent pressed on the deliverables tab outdents the deliverable
    Given a toolbar over a scheduled plan
    When outdent is pressed while deliverables are on top
    Then the board outdents its selection

  Scenario: The sort dialog opens over the grid columns
    Given a toolbar over a scheduled plan
    When sort is asked
    Then the sort window is constructed

  Scenario: AutoFilter on dresses the grid and reports
    Given a toolbar over a scheduled plan
    When autofilter is switched on
    Then the grid is asked to show its dropdowns

  Scenario: Showing indented rows without a selection says so
    Given a toolbar over a scheduled plan
    When indent rows are asked with no selection
    Then the report asks for the task first

  Scenario: Showing indented rows opens the folded branches
    Given a toolbar over a scheduled plan
    When indent rows are asked with a selection
    Then the report says they are on show

  Scenario: Hiding indented rows folds the branches away
    Given a toolbar over a scheduled plan
    When indent rows are hidden with a selection
    Then the report counts what folded

  Scenario: A failed gan import is answered with the error
    Given a toolbar over a scheduled plan
    When the gan import is answered but the reader fails
    Then the failure error is shown

  Scenario: A failed msproject import is answered with the error
    Given a toolbar over a scheduled plan
    When the msproject import is answered but the reader fails
    Then the failure error is shown

  Scenario: The resource grid toggle swaps the board's mode
    Given a toolbar over a scheduled plan
    When the resource grid is switched on
    Then the board shows its grid

  Scenario: The levelling preview opening nothing is reported
    Given a toolbar over a scheduled plan
    When the levelling preview declines to open
    Then the report says it could not open

  Scenario: The deliverable reports open through the board
    Given a toolbar over a scheduled plan
    When deliverable reports are asked
    Then the board opens its reports

  Scenario: The view context passes through to the icon row
    Given a toolbar over a scheduled plan
    When the view context is set to Resources
    Then the icon row is told

  Scenario: A changed working week marks the plan moved
    Given a toolbar over a scheduled plan
    When a different working week is applied
    Then the change is marked

  Scenario: The same working week marks nothing
    Given a toolbar over a scheduled plan
    When the current working week is applied again
    Then nothing is marked

  Scenario: New holiday countries mark the plan moved
    Given a toolbar over a scheduled plan
    When different holiday countries are applied
    Then the change is marked

  Scenario: New date overrides mark the plan moved
    Given a toolbar over a scheduled plan
    When different date overrides are applied
    Then the change is marked

  Scenario: An edited calendar library marks the plan moved
    Given a toolbar over a scheduled plan
    When a different calendar library is applied
    Then the change is marked

  Scenario: Saving a filter under a built-in name is refused
    Given a toolbar over a scheduled plan
    When a custom filter is saved under a built-in label
    Then the refusal names the clash

  Scenario: Editing a saved filter replaces it in place
    Given a toolbar over a scheduled plan
    When a saved filter is edited under its own name
    Then the definition is replaced not duplicated

  Scenario: Editing a filter that is gone appends instead
    Given a toolbar over a scheduled plan
    When a saved filter is edited under a missing name
    Then the definition is appended

  Scenario: Clearing a highlight that is on reports it off
    Given a toolbar over a scheduled plan
    When the active highlight is cleared
    Then the report says the highlight is off

  Scenario: Highlighting an unknown key does nothing
    Given a toolbar over a scheduled plan
    When an unknown highlight is applied
    Then nothing is painted at all

  Scenario: Highlighting a custom filter that is gone does nothing
    Given a toolbar over a scheduled plan
    When a missing custom highlight is applied
    Then nothing is painted at all

  Scenario: A critical path with no rows says every task has float
    Given a toolbar over a scheduled plan
    When the critical highlight paints nothing
    Then the report says every task has float

  Scenario: Unregistering a watcher never registered is quiet
    Given a toolbar over a scheduled plan
    When a watcher that was never registered is stopped on it
    Then nothing complains

  Scenario: The dropdown destroy unwatches cleanly
    Given a fresh root window
    When a dropdown menu is destroyed after opening
    Then the destroy does not raise

  Scenario: Hovering a submenu row opens the submenu
    Given a fresh root window
    When the submenu hover fires with items
    Then a second menu exists

  Scenario: Closing from a level drops the deeper popups
    Given a fresh root window
    When a two-level menu closes from the top level
    Then every popup is gone

  Scenario: The within test answers for nested widgets
    Given a fresh root window
    When a widget inside and outside are asked about
    Then the inside one answers true

  Scenario: A progress press with no work under the rows says so
    Given a toolbar over a scheduled plan
    When progress is pressed over rows without work
    Then the no-work message is shown

  Scenario: The hotkey creates a task at the cursor
    Given a toolbar over a scheduled plan
    When the new-task hotkey fires
    Then the list creates at its cursor

  Scenario: The theme toggle hands the flip to the controller
    Given a toolbar over a scheduled plan
    When the theme toggle is pressed
    Then the controller toggles

  Scenario: The theme sync hands the decision back
    Given a toolbar over a scheduled plan
    When the theme sync is pressed
    Then the controller syncs

  Scenario: A search that fails is logged not raised
    Given a toolbar over a scheduled plan
    When the search apply raises
    Then nothing complains either

  Scenario: Copying a custom filter clones its definition
    Given a toolbar over a scheduled plan
    When a custom filter is copied
    Then the clone is a twin under a free name

  Scenario: Copying a filter that is gone answers nothing
    Given a toolbar over a scheduled plan
    When a missing filter is copied
    Then the copy answers nothing

  Scenario: Deleting the active named filter clears the grid
    Given a toolbar over a scheduled plan
    When the active named filter is deleted
    Then the grid filters are cleared with it

  Scenario: Applying a named filter filters the grid
    Given a toolbar over a scheduled plan
    When a named filter is applied
    Then the grid is asked with the definition

  Scenario: Re-picking the active named filter clears it
    Given a toolbar over a scheduled plan
    When the active named filter is picked again
    Then the grid filter is cleared instead

  Scenario: The manager's highlight of a custom goes through the prefix
    Given a toolbar over a scheduled plan
    When the manager highlights a custom filter
    Then the highlight is asked with the custom prefix

  Scenario: An advanced edit saves the query back
    Given a toolbar over a scheduled plan
    When an advanced payload is saved over a rules filter
    Then the filter becomes a query

  Scenario: A basic edit saves the rules back
    Given a toolbar over a scheduled plan
    When a basic payload is saved over a query filter
    Then the filter becomes rules

  Scenario: Mark on track with no work says there is nothing to mark
    Given a toolbar over a scheduled plan
    When mark on track is pressed with no targets
    Then the no-work-to-mark message is shown

  Scenario: Mark on track brings the behind rows forward
    Given a toolbar over a scheduled plan
    When mark on track is pressed over behind work
    Then the rows move to the expected figure

  Scenario: Mark on track over work already ahead lowers nothing
    Given a toolbar over a scheduled plan
    When mark on track is pressed over ahead work
    Then the ahead message is shown

  Scenario: The progress targets reach under a summary
    Given a toolbar over a scheduled plan
    When the targets of a summary are asked
    Then the work beneath it answers

  Scenario: Formatting applies through the batch update
    Given a toolbar over a scheduled plan
    When bold is applied to the selection
    Then the tasks carry the bold style

  Scenario: Formatting a row already carrying it writes nothing
    Given a toolbar over a scheduled plan
    When bold is applied to an already bold row
    Then no update is written

  Scenario: Reset formatting clears the row's style
    Given a toolbar over a scheduled plan
    When reset is applied to a styled row
    Then the row carries the plain style

  Scenario: The style targets answer what every row agrees on
    Given a toolbar over a scheduled plan
    When the shared style of agreeing rows is asked
    Then the agreed value answers

  Scenario: The undoable update runs through the tracker when there is one
    Given a toolbar over a scheduled plan
    When updates are applied with a tracker present
    Then the tracker runs them as one command

  Scenario: The undoable update writes directly without a tracker
    Given a toolbar over a scheduled plan
    When updates are applied with no tracker
    Then the tasks change directly

  Scenario: Save with nowhere to write asks instead
    Given a toolbar over a scheduled plan
    When save is pressed with no current file
    Then the save-as question is asked

  Scenario: Save with a current file writes back to it
    Given a toolbar over a scheduled plan
    When save is pressed with a current file
    Then the file carries the plan

  Scenario: Save as adopts the file stem for an unnamed plan
    Given a toolbar over a scheduled plan
    When save as is answered with a path
    Then the plan takes the file stem as its name

  Scenario: Save as leaves a deliberate title alone
    Given a toolbar over a scheduled plan
    When save as is answered for a titled plan
    Then the plan keeps its own name

  Scenario: Save as cancelled writes nothing
    Given a toolbar over a scheduled plan
    When save as is cancelled
    Then no file is written anywhere

  Scenario: The loaded calendars are adopted into the library
    Given a toolbar over a scheduled plan
    When a project with a custom calendar is merged
    Then the library adopts the unknown calendar

  Scenario: The taken-on fields replace the plan's own
    Given a toolbar over a scheduled plan
    When a loaded project's fields are taken on
    Then the live project holds them

  Scenario: Showing the chart puts it back in the panes
    Given a toolbar over a scheduled plan
    When the chart is shown over real panes
    Then the chart is one of the panes

  Scenario: Showing the timeline builds it the first time
    Given a toolbar over a scheduled plan
    When the timeline is shown over real panes
    Then the factory builds it and it refreshes

  Scenario: Grid view only hides every other pane
    Given a toolbar over a scheduled plan
    When grid view only is switched on over real panes
    Then the chart is off the panes

  Scenario: Grid view only off brings the chart back
    Given a toolbar over a scheduled plan
    When grid view only is switched off over real panes
    Then the chart is back on the panes

  Scenario: The showing test answers for a pane and a stranger
    Given a toolbar over a scheduled plan
    When a pane and a stranger are asked about over real panes
    Then the pane answers true and the stranger false

  Scenario: Hiding a stranger pane is a no-op
    Given a toolbar over a scheduled plan
    When a stranger is hidden over real panes
    Then nothing complains at all

  Scenario: The menu definitions build the full tree
    Given a toolbar over a scheduled plan
    When the menu definitions are built
    Then the file menu leads and the actions follow

  Scenario: The menu conversion carries the items across
    Given a toolbar over a scheduled plan
    When the menu conversion runs
    Then the new format holds the same menus

  Scenario: Delete pressed on the deliverables tab deletes there
    Given a toolbar over a scheduled plan
    When delete is pressed while deliverables are on top
    Then the board deletes its selection

  Scenario: Delete pressed off the task view does nothing
    Given a toolbar over a scheduled plan
    When delete is pressed while resources are on top
    Then the task list deletes nothing

  Scenario: Delete pressed on the task view deletes the selection
    Given a toolbar over a scheduled plan
    When delete is pressed with two rows selected
    Then the task list deletes them


  Scenario: New project with unsaved changes cancelled stops
    Given a toolbar over a scheduled plan
    When new project is pressed and the unsaved check cancels
    Then no fresh plan is made

  Scenario: New project with a failed save stops too
    Given a toolbar over a scheduled plan
    When new project is pressed and the save fails
    Then no fresh plan is made either

  Scenario: New project with a name blanks the plan
    Given a toolbar over a scheduled plan
    When new project is answered with a name
    Then the plan is blank and named

  Scenario: New project cancelled at the name box keeps the plan
    Given a toolbar over a scheduled plan
    When new project is cancelled at the name
    Then the plan keeps its tasks

  Scenario: Levelling the whole plan runs the engine
    Given a toolbar over a scheduled plan
    When level all is pressed
    Then the engine runs on the live plan

  Scenario: The critical redraw asks the chart to draw
    Given a toolbar over a scheduled plan
    When the critical redraw fires
    Then the chart draws

  Scenario: The status line routes to the window's own bar
    Given a toolbar over a scheduled plan
    When a status message is said
    Then the window's bar carries it

  Scenario: Copy on the deliverables tab copies deliverables
    Given a toolbar over a scheduled plan
    When copy is pressed while deliverables are on top
    Then the board copies its selection

  Scenario: Cut on the deliverables tab cuts deliverables
    Given a toolbar over a scheduled plan
    When cut is pressed while deliverables are on top
    Then the board cuts its selection

  Scenario: Paste on the deliverables tab pastes deliverables
    Given a toolbar over a scheduled plan
    When paste is pressed while deliverables are on top
    Then the board pastes its clipboard

  Scenario: Copy with a clipboard copies the selection
    Given a toolbar over a scheduled plan
    When copy is pressed with rows selected
    Then the clipboard holds them

  Scenario: Cut with a clipboard cuts the selection
    Given a toolbar over a scheduled plan
    When cut is pressed with rows selected
    Then the clipboard cuts them

  Scenario: Paste hands the press to the task list
    Given a toolbar over a scheduled plan
    When paste is pressed on the task view
    Then the task list pastes

  Scenario: Setting the task list follows its selection
    Given a toolbar over a scheduled plan
    When the task list is set again
    Then the icon row is told about it

  Scenario: The changelog opens through the toolbar
    Given a toolbar over a scheduled plan
    When the changelog is asked
    Then the changelog window is constructed

  Scenario: Resource settings opens through the toolbar
    Given a toolbar over a scheduled plan
    When resource settings is asked
    Then the settings window is constructed

  Scenario: The critical path report opens over the settled plan
    Given a toolbar over a scheduled plan
    When the critical path report is asked
    Then the report window is constructed

  Scenario: Close project cancelled at the unsaved check keeps the plan
    Given a toolbar over a scheduled plan
    When close is pressed and the unsaved check cancels
    Then the plan still has its tasks

  Scenario: Close project with a failed save keeps the plan too
    Given a toolbar over a scheduled plan
    When close is pressed and the save fails first
    Then the plan still has its tasks as well

  Scenario: Close project with no objections blanks the plan
    Given a toolbar over a scheduled plan
    When close is pressed with no objections
    Then the plan is blank and the file forgotten

  Scenario: The critical toggle off clears the rows
    Given a toolbar over a scheduled plan
    When the critical toggle fires twice
    Then the rows are cleared the second time

  Scenario: The progress group hands its percent through
    Given a toolbar over a scheduled plan
    When the progress group presses a percent
    Then the connected handler takes it

  Scenario: The mark-on-track control hands its scope through
    Given a toolbar over a scheduled plan
    When the mark-on-track control presses a scope
    Then the connected handler takes the scope

  Scenario: The style bar hands its change through
    Given a toolbar over a scheduled plan
    When the style bar applies a change
    Then the connected handler takes the change

  Scenario: An unconnected row says so instead of applying
    Given a fresh root window
    When a bare icon row applies a percent
    Then nothing is applied anywhere

  Scenario: A preview row renders its badge and chip
    Given a fresh root window
    When a dropdown menu with a preview row opens
    Then the chip carries the sample text

  Scenario: The last-resort net ignores keys that are not the shortcut
    Given a toolbar over a scheduled plan
    When a modified keypress that is not the dot arrives
    Then the net creates nothing

  Scenario: The last-resort net catches the modified dot
    Given a toolbar over a scheduled plan
    When a modified dot keypress arrives
    Then the net creates at the cursor

  Scenario: Setting a task list with a tree follows its selection
    Given a toolbar over a scheduled plan
    When a task list carrying a tree is set
    Then the selection binding is added

  Scenario: The style hotkeys bind to the window
    Given a toolbar over a scheduled plan
    When the style hotkeys are bound
    Then the binding does not raise

  Scenario: A submenu row press opens the child popup
    Given a fresh root window
    When the dropdown button's submenu row is pressed
    Then the child popup exists at the deeper level



  Scenario: A leaf press closes the menu and runs the command
    Given a fresh root window
    When the dropdown button's leaf row is pressed
    Then the command ran and the popups closed

  Scenario: Levelling a plan with nothing overallocated says so
    Given a toolbar over a scheduled plan
    When levelling runs with nothing to move
    Then the report says nothing is overallocated

  Scenario: Levelling a plan with moves counts them
    Given a toolbar over a scheduled plan
    When levelling runs with moves to make
    Then the report counts the moves

  Scenario: The update project window opens over the plan
    Given a toolbar over a scheduled plan
    When update project is asked
    Then the update window is constructed

  Scenario: The undo buttons follow the manager
    Given a toolbar over a scheduled plan
    When an undo manager is set
    Then the buttons take its state

  Scenario: Undo presses through to the manager
    Given a toolbar over a scheduled plan
    When undo is pressed
    Then the manager undoes

  Scenario: Redo presses through to the manager
    Given a toolbar over a scheduled plan
    When redo is pressed
    Then the manager redoes

  Scenario: Day mode sets the light theme
    Given a toolbar over a scheduled plan
    When day mode is asked
    Then the light theme is set

  Scenario: Night mode sets the dark theme
    Given a toolbar over a scheduled plan
    When night mode is asked
    Then the dark theme is set

  Scenario: Comparing a baseline activates it everywhere
    Given a toolbar over a scheduled plan
    When a baseline is chosen for comparison
    Then the list and chart both take it

  Scenario: The log window opens when it can
    Given a toolbar over a scheduled plan
    When the log window is asked and answers
    Then the log show was reached

  Scenario: Add task with a wired list creates at the cursor
    Given a toolbar over a scheduled plan
    When add task is pressed
    Then the list creates there

  Scenario: The create dialog cancelled saves nothing
    Given a toolbar over a scheduled plan
    When the create dialog is cancelled
    Then no row is added

  Scenario: The create dialog saved adds the row
    Given a toolbar over a scheduled plan
    When the create dialog saves a task
    Then the row joins the plan

  Scenario: Settings opens the unified window
    Given a toolbar over a scheduled plan
    When settings is asked
    Then the settings hub is constructed

  Scenario: Settings asked again lifts the open copy
    Given a toolbar over a scheduled plan
    When settings is asked with one already open
    Then the open copy is lifted instead

  Scenario: Refresh menus rebuilds the bar
    Given a toolbar over a scheduled plan
    When the menus are refreshed
    Then the bar still answers

  Scenario: Loading a saved plan replaces the fields
    Given a toolbar over a scheduled plan
    When a saved plan file is loaded by path
    Then the plan carries the file's name

  Scenario: Opening a project asks then loads
    Given a toolbar over a scheduled plan
    When open is answered with a saved plan
    Then the plan carries the opened name

  Scenario: Open cancelled loads nothing
    Given a toolbar over a scheduled plan
    When open is cancelled
    Then the plan keeps its former name

  Scenario: A mermaid import succeeds onto the plan
    Given a toolbar over a scheduled plan
    When the mermaid import is answered with a real file
    Then the import success is shown

  Scenario: A failed mermaid import is answered with the error
    Given a toolbar over a scheduled plan
    When the mermaid import is answered but the reader fails
    Then the failure error is shown

  Scenario: The html export writes through the chart settings
    Given a toolbar with a chart
    When the html export is answered with a real path
    Then the exported file exists

  Scenario: The plan history clears with the replaced plan
    Given a toolbar over a scheduled plan
    When the previous plan is forgotten
    Then the undo and clipboard both clear

  Scenario: The view state resets with the replaced plan
    Given a toolbar over a scheduled plan
    When the view state is reset
    Then every painted answer lifts off the grid

  Scenario: The filter window closes with the replaced plan
    Given a toolbar over a scheduled plan
    When the grid filter window is closed for the reset
    Then the dialog reference is dropped

  Scenario: The style hotkey toggles an emphasis on
    Given a toolbar over a scheduled plan
    When the bold hotkey fires over a plain row
    Then the row goes bold

  Scenario: The style hotkey toggles an emphasis back off
    Given a toolbar over a scheduled plan
    When the bold hotkey fires over a bold row
    Then the row goes plain again

  Scenario: The style hotkey with a disabled bar does nothing
    Given a toolbar over a scheduled plan
    When the bold hotkey fires with the bar off
    Then the row stays as it was

  Scenario: The shared style of no selection answers nothing
    Given a toolbar over a scheduled plan
    When the shared style is asked with no selection
    Then the answer is nothing

  Scenario: The shared style agrees where every row agrees
    Given a toolbar over a scheduled plan
    When the shared style is asked over uniform rows
    Then the emphasis answers on

  Scenario: The shared style disagrees where one row differs
    Given a toolbar over a scheduled plan
    When the shared style is asked over mixed rows
    Then the emphasis answers off

  Scenario: The chart setter stores the reference
    Given a toolbar over a scheduled plan
    When the chart setter is called
    Then the toolbar holds the chart

  Scenario: The dashboard setter stores the reference
    Given a toolbar over a scheduled plan
    When the dashboard setter is called
    Then the toolbar holds the dashboard

  Scenario: The timeline setter stores the reference
    Given a toolbar over a scheduled plan
    When the timeline setter is called
    Then the toolbar holds the timeline frame

  Scenario: The conversion resolves a toggle variable by name
    Given a toolbar over a scheduled plan
    When a toggle item is converted
    Then the variable is the toolbar's own

  Scenario: The connection reports actions with no handler
    Given a toolbar over a scheduled plan
    When the icon connection runs with an unknown action
    Then the missing handler is tolerated

  Scenario: The search report reaches the search box
    Given a toolbar over a scheduled plan
    When a search matches some rows
    Then the box reports the count

  Scenario: The recent gallery is empty without startup settings
    Given a toolbar over a scheduled plan
    When the recent gallery is asked with no settings
    Then the gallery is empty

  Scenario: The highlight gallery ticks the active filter
    Given a toolbar over a scheduled plan
    When the highlight gallery is built with one active
    Then the active label carries the tick

  Scenario: The highlight gallery sections the customs apart
    Given a toolbar over a scheduled plan
    When the highlight gallery is built with a custom filter
    Then a custom section header appears

  Scenario: The filter gallery ticks the active named filter
    Given a toolbar over a scheduled plan
    When the filter gallery is built with one active
    Then the named label carries the tick

  Scenario: Applying a built-in highlight paints the rows
    Given a toolbar over a scheduled plan
    When a built-in highlight is applied
    Then the rows paint and the report names it

  Scenario: Re-picking the active highlight clears it
    Given a toolbar over a scheduled plan
    When the active highlight is picked again
    Then the paint comes off

  Scenario: Refreshing the highlight repaints the current set
    Given a toolbar over a scheduled plan
    When the highlight is refreshed with one on
    Then the rows paint again

  Scenario: Refreshing a highlight whose filter is gone clears it
    Given a toolbar over a scheduled plan
    When the highlight is refreshed with its filter deleted
    Then the paint comes off instead

  Scenario: The manager entries list built-ins then customs
    Given a toolbar over a scheduled plan
    When the manager entries are asked
    Then built-ins come before customs

  Scenario: Opening a fresh filter definition passes no fill
    Given a toolbar over a scheduled plan
    When the definition builder opens empty
    Then the builder receives no definition

  Scenario: Opening a filter for editing passes the fill
    Given a toolbar over a scheduled plan
    When the definition builder opens for an edit
    Then the builder receives the definition

  Scenario: The query editor opens filled with the filter's query
    Given a toolbar over a scheduled plan
    When the query editor opens for a query filter
    Then the editor receives the query text

  Scenario: Saving a query edit writes it back under its own name
    Given a toolbar over a scheduled plan
    When the query edit saves
    Then the filter carries the new query

  Scenario: Reloading the manager refreshes an open dialog
    Given a toolbar over a scheduled plan
    When the manager reload fires with one open
    Then the dialog reloads its entries

  Scenario: Reloading the manager without a dialog does nothing
    Given a toolbar over a scheduled plan
    When the manager reload fires with none open
    Then nothing happens at all

  Scenario: The theme toggle hands the flip to the controller
    Given a toolbar over a scheduled plan
    When the theme toggle fires with a controller
    Then the controller toggles

  Scenario: The theme toggle without a controller does nothing
    Given a toolbar over a scheduled plan
    When the theme toggle fires with none
    Then nothing breaks

  Scenario: The theme sync hands the choice back to the desktop
    Given a toolbar over a scheduled plan
    When the theme sync fires with a controller
    Then the controller syncs with the system

  Scenario: Clearing the plan view state drops every filter
    Given a toolbar over a scheduled plan
    When the plan view state clears
    Then no filter or highlight survives

  Scenario: Resetting the task list plan state lifts the paint
    Given a toolbar over a scheduled plan
    When the task list plan state resets
    Then every clear method fires

  Scenario: Closing the grid filter dialog destroys it
    Given a toolbar over a scheduled plan
    When the grid filter dialog close fires
    Then the dialog is gone

  Scenario: A successful GAN import replaces the plan
    Given a toolbar over a scheduled plan
    When a GAN file imports cleanly
    Then the imported plan is in place

  Scenario: A cancelled GAN import changes nothing
    Given a toolbar over a scheduled plan
    When the GAN import is cancelled
    Then the old plan stays

  Scenario: Forgetting the previous plan clears history and view state
    Given a toolbar over a scheduled plan
    When the previous plan is forgotten again
    Then history and filters are gone

  Scenario: Taking on a loaded project's fields copies the calendars
    Given a toolbar over a scheduled plan
    When a loaded project's fields are taken on afresh
    Then the toolbar's project carries them

  Scenario: Merging loaded calendars adds the missing ones
    Given a toolbar over a scheduled plan
    When calendars merge from a loaded project
    Then the shared library grows

  Scenario: Undoing an available action reaches the plan
    Given a toolbar over a scheduled plan
    When undo fires with something to undo
    Then the undo runs and the buttons refresh

  Scenario: Undoing with nothing available does nothing
    Given a toolbar over a scheduled plan
    When undo fires with nothing to undo
    Then nothing is undone

  Scenario: Redoing an available action reaches the plan
    Given a toolbar over a scheduled plan
    When redo fires with something to redo
    Then the redo runs and the buttons refresh

  Scenario: The undo buttons follow the manager's state
    Given a toolbar over a scheduled plan
    When the undo buttons refresh with mixed states
    Then each button takes its own state

  Scenario: Setting the theme mode delegates to the controller
    Given a toolbar over a scheduled plan
    When the theme mode is set through the toolbar
    Then the controller receives the mode

  Scenario: An empty query box answers no definition
    Given a toolbar over a scheduled plan
    When the query definition is asked of an empty box
    Then no definition answers and a warning shows

  Scenario: A broken query answers no definition
    Given a toolbar over a scheduled plan
    When the query definition is asked of a broken query
    Then no definition answers with a parse warning

  Scenario: A sound query answers its definition
    Given a toolbar over a scheduled plan
    When the query definition is asked of a sound query
    Then the definition carries the query

  Scenario: Empty rules answer no definition
    Given a toolbar over a scheduled plan
    When the rules definition is asked of empty specs
    Then no definition answers at all

  Scenario: Applying a basic grid filter narrows the rows
    Given a toolbar over a scheduled plan
    When a basic filter payload applies
    Then the grid receives the specs

  Scenario: Applying an advanced payload routes to the query
    Given a toolbar over a scheduled plan
    When an advanced payload applies
    Then the query path takes it

  Scenario: Applying a sound query narrows the rows
    Given a toolbar over a scheduled plan
    When a sound query applies
    Then the grid answers with counts

  Scenario: Applying a broken query warns and keeps the rows
    Given a toolbar over a scheduled plan
    When a broken query applies
    Then a warning shows instead

  Scenario: Showing the chart hides the other panes
    Given a toolbar over a scheduled plan
    When the chart is asked to show
    Then the chart is on the panes alone

  Scenario: The first timeline showing builds the frame
    Given a toolbar over a scheduled plan
    When the timeline is asked to show
    Then the factory builds the frame and refreshes it

  Scenario: A timeline without a factory stays hidden
    Given a toolbar over a scheduled plan
    When the timeline is asked with no factory
    Then nothing is built

  Scenario: Grid-only hides every right-hand pane
    Given a toolbar over a scheduled plan
    When grid-only is switched on
    Then no pane shows beside the grid

  Scenario: Leaving grid-only brings the chart back
    Given a toolbar over a scheduled plan
    When grid-only is switched back off
    Then the chart shows again

  Scenario: A successful PNG export announces itself
    Given a toolbar over a scheduled plan
    When the PNG export succeeds
    Then a success dialog shows

  Scenario: A failed PNG export reports honestly
    Given a toolbar over a scheduled plan
    When the PNG export fails
    Then the failure is reported

  Scenario: A successful PDF export announces itself
    Given a toolbar over a scheduled plan
    When the PDF export succeeds
    Then a success dialog shows for it

  Scenario: A failed PDF export reports honestly
    Given a toolbar over a scheduled plan
    When the PDF export fails
    Then the failure is reported too

  Scenario: A cancelled PNG export does nothing
    Given a toolbar over a scheduled plan
    When the PNG export dialog is cancelled
    Then nothing exports

  Scenario: An unreadable binary project file gets the kind answer
    Given a toolbar over a scheduled plan
    When a binary project file will not read
    Then the way forward is explained

  Scenario: The legacy theme toggle reaches the controller
    Given a toolbar over a scheduled plan
    When the legacy theme toggle fires
    Then the controller flips

  Scenario: Resource Information opens with the project's pool
    Given a toolbar over a scheduled plan
    When resource settings open
    Then the window receives the repository

  Scenario: Copy with an empty selection copies nothing
    Given a toolbar over a scheduled plan
    When copy fires with nothing selected
    Then the clipboard stays empty

  Scenario: A failing search is logged and the box hears nothing
    Given a toolbar over a scheduled plan
    When the search itself raises
    Then no count is reported

  Scenario: The help button opens the user guide
    Given a toolbar over a scheduled plan
    When help is asked for
    Then the guide opens on the window

  Scenario: The link hotkey links and swallows the key
    Given a toolbar over a scheduled plan
    When the link hotkey fires
    Then the rows link and the key is eaten

  Scenario: The unlink hotkey unlinks and swallows the key
    Given a toolbar over a scheduled plan
    When the unlink hotkey fires
    Then the rows unlink and the key is eaten

  Scenario: Option with the period key starts a new task
    Given a toolbar over a scheduled plan
    When option-period arrives
    Then the new-task hotkey answers

  Scenario: Option with any other key answers nothing
    Given a toolbar over a scheduled plan
    When option-x arrives
    Then the answer is nothing at all

  Scenario: The any-key net passes ordinary keys through
    Given a toolbar over a scheduled plan
    When an ordinary key reaches the net
    Then it passes through

  Scenario: Opening a submenu places it beside the row
    Given a toolbar over a scheduled plan
    When a submenu opens for a row
    Then a submenu window exists

  Scenario: Closing the submenu destroys the window
    Given a toolbar over a scheduled plan
    When the open submenu is closed
    Then the submenu window is gone

  Scenario: The conversion treats a typeless item as an action
    Given a toolbar over a scheduled plan
    When a typeless item is converted
    Then it becomes a plain action

  Scenario: Watching the same handler twice registers it once
    Given a toolbar over a scheduled plan
    When the same dismissal handler watches twice
    Then one registration stands

  Scenario: Unwatching removes the handler from the window
    Given a toolbar over a scheduled plan
    When a watched handler is unwatched
    Then the window forgets it

  Scenario: Unwatching a handler never registered is tolerated
    Given a toolbar over a scheduled plan
    When an unknown handler is unwatched
    Then nothing complains

  Scenario: A click outside the menu dismisses it
    Given a toolbar over a scheduled plan
    When a click lands outside the open menu
    Then the menu closes

  Scenario: A click inside the menu leaves it open
    Given a toolbar over a scheduled plan
    When a click lands inside the open menu
    Then the menu survives

  Scenario: A click without a widget answers nothing
    Given a toolbar over a scheduled plan
    When a widgetless click arrives
    Then the menu stays as it was

  Scenario: A dropdown button opens its popup
    Given a toolbar over a scheduled plan
    When the dropdown button shows its menu
    Then a popup is on screen

  Scenario: Pressing the button again closes the popup
    Given a toolbar over a scheduled plan
    When the dropdown button shows its menu twice
    Then no popup remains

  Scenario: A submenu row opens a second level
    Given a toolbar over a scheduled plan
    When the submenu row is pressed
    Then two popup levels stand

  Scenario: Closing from a level keeps the shallower popup
    Given a toolbar over a scheduled plan
    When the deeper level closes
    Then the first popup survives

  Scenario: A click outside the button's menu closes it
    Given a toolbar over a scheduled plan
    When a click lands beyond the popup
    Then the button's menu closes

  Scenario: Selecting a menu item closes the menu and runs the command
    Given a toolbar over a scheduled plan
    When a menu item is selected
    Then the command runs after the close

  Scenario: A failing menu command answers with an error dialog
    Given a toolbar over a scheduled plan
    When a failing menu item is selected
    Then the failure dialog shows

  Scenario: Duplicate filter names earn numeric suffixes
    Given a toolbar over a scheduled plan
    When two same-named filters are uniquified
    Then the second carries a suffix

  Scenario: A toggle row flips its variable and closes the menu
    Given a toolbar over a scheduled plan
    When the toggle row is handled
    Then the variable flips and the command hears it

  Scenario: A failing toggle command shows the error dialog
    Given a toolbar over a scheduled plan
    When the toggle row handled fails
    Then the menu error shows

  Scenario: A preview row builds with its badge and chip
    Given a toolbar over a scheduled plan
    When a menu with a preview item builds
    Then the preview row exists


  Scenario: A successful write joins the recent list
    Given a toolbar over a scheduled plan
    When the project writes out cleanly
    Then the recent list hears of it

  Scenario: A failed write answers with an error
    Given a toolbar over a scheduled plan
    When the project write fails
    Then the save error shows

  Scenario: Loading a corrupt file answers with an error
    Given a toolbar over a scheduled plan
    When a corrupt file loads
    Then the load error shows

  Scenario: Mark on track with no work answers with guidance
    Given a toolbar over a scheduled plan
    When mark on track fires over no work
    Then guidance shows instead

  Scenario: Mark on track with everything ahead leaves it be
    Given a toolbar over a scheduled plan
    When mark on track finds nothing behind
    Then the answer says so and mentions the ahead rows

  Scenario: Mark on track with work behind updates it
    Given a toolbar over a scheduled plan
    When mark on track finds work behind
    Then the update applies

  Scenario: Applying a reset style clears the row's formatting
    Given a toolbar over a scheduled plan
    When the reset style applies to a bold row
    Then the row carries the plainest style

  Scenario: Applying a preset style carries it onto the row
    Given a toolbar over a scheduled plan
    When a preset style applies
    Then the row carries the preset

  Scenario: Applying a style with no selection does nothing
    Given a toolbar over a scheduled plan
    When a style applies with no selection
    Then no row changes

  Scenario: Progress targets reach the leaves under a summary
    Given a toolbar over a scheduled plan
    When targets are asked of a summary row
    Then the leaves answer instead

  Scenario: Progress targets of nothing are nothing
    Given a toolbar over a scheduled plan
    When targets are asked of no rows
    Then the answer is empty

  Scenario: Progress targets never repeat a row
    Given a toolbar over a scheduled plan
    When targets are asked of overlapping rows
    Then each row answers once

  Scenario: The autofilter toggle turns the headings on
    Given a toolbar over a scheduled plan
    When the autofilter is toggled on
    Then the grid hears and the var agrees

  Scenario: The autofilter toggle with explicit off turns it off
    Given a toolbar over a scheduled plan
    When the autofilter is toggled off
    Then the grid hears the off

  Scenario: Show indent tasks without a selection asks for one
    Given a toolbar over a scheduled plan
    When show-indent fires with nothing selected
    Then the guidance answer shows

  Scenario: Show indent tasks opens the folded branches
    Given a toolbar over a scheduled plan
    When show-indent fires over a selection
    Then the rows open and the report says so

  Scenario: A status message reaches the window's own bar
    Given a toolbar over a scheduled plan
    When the window has a status bar
    Then the message routes there

  Scenario: A status message without a window bar stays local
    Given a toolbar over a scheduled plan
    When the window lacks a status bar
    Then the message reports locally

  Scenario: The deliverable reports open through the board
    Given a toolbar over a scheduled plan
    When the reports entry fires
    Then the board opens its reports

  Scenario: The view context passes to the icon row
    Given a toolbar over a scheduled plan
    When the view context is set
    Then the icon row hears the view

  Scenario: The resource grid toggle swaps the board's mode
    Given a toolbar over a scheduled plan
    When the resource grid is toggled anew
    Then the board shows the grid

  Scenario: The resource grid toggle honours an explicit state
    Given a toolbar over a scheduled plan
    When the resource grid is set off
    Then the board shows the matrix

  Scenario: A widget inside a container answers within
    Given a toolbar over a scheduled plan
    When within is asked of a child path
    Then the answer is yes

  Scenario: A widget outside a container answers not within
    Given a toolbar over a scheduled plan
    When within is asked of a stranger
    Then the answer is no

  Scenario: The menu bar's outside click closes its dropdown
    Given a toolbar over a scheduled plan
    When the menu bar hears an outside click
    Then its dropdown closes

  Scenario: Closing all dropdowns destroys the open one
    Given a toolbar over a scheduled plan
    When close-all fires with a dropdown open
    Then nothing is open after

  Scenario: A successful HTML export announces itself
    Given a toolbar over a scheduled plan
    When the HTML export succeeds
    Then the success shows

  Scenario: A failed HTML export answers with an error
    Given a toolbar over a scheduled plan
    When the HTML export fails
    Then the error shows

  Scenario: A successful spreadsheet export announces itself
    Given a toolbar over a scheduled plan
    When the spreadsheet export succeeds
    Then its success shows

  Scenario: A failed spreadsheet export answers with an error
    Given a toolbar over a scheduled plan
    When the spreadsheet export fails
    Then its error shows

  Scenario: Choosing a compare baseline refreshes everything
    Given a toolbar over a scheduled plan
    When a compare baseline is chosen
    Then the manager the grid and the chart all hear

  Scenario: An unchanged working week settles nothing
    Given a toolbar over a scheduled plan
    When the same working week applies
    Then nothing is marked changed

  Scenario: New date overrides settle onto the plan
    Given a toolbar over a scheduled plan
    When different date overrides apply
    Then the change is marked

  Scenario: An edited calendar set is stored centrally
    Given a toolbar over a scheduled plan
    When a different calendar set applies
    Then the library is written

  Scenario: A custom highlight key answers through its definition
    Given a toolbar over a scheduled plan
    When a custom key's matches are asked
    Then the saved definition answers

  Scenario: A deleted custom key answers nothing
    Given a toolbar over a scheduled plan
    When a deleted key's matches are asked
    Then nothing answers

  Scenario: A built-in key answers through its selector
    Given a toolbar over a scheduled plan
    When a built-in key's matches are asked
    Then the selector answers

  Scenario: An unknown key answers nothing at all
    Given a toolbar over a scheduled plan
    When an unknown key's matches are asked
    Then nothing answers either

  Scenario: New milestone delegates to the typed creation
    Given a toolbar over a scheduled plan
    When new milestone fires
    Then a milestone creation starts

  Scenario: Settings reuses the window already open
    Given a toolbar over a scheduled plan
    When settings open while one is open
    Then the existing window lifts

  Scenario: Settings builds a window when none is open
    Given a toolbar over a scheduled plan
    When settings open with none open
    Then a new window is built

  Scenario: The baseline dialogs receive the plan and the manager
    Given a toolbar over a scheduled plan
    When each baseline dialog opens
    Then both receive their arguments

  Scenario: Refreshing the baseline views reaches every surface
    Given a toolbar over a scheduled plan
    When the baseline views refresh
    Then the grid the chart and the menus hear

  Scenario: Refreshing the style bar updates the bar and the group
    Given a toolbar over a scheduled plan
    When the style bar refreshes with both present
    Then both hear their state

  Scenario: A failing bar does not stop the group's refresh
    Given a toolbar over a scheduled plan
    When the style bar refreshes with a broken bar
    Then the group still hears

  Scenario: Setting progress over rows with no work explains itself
    Given a toolbar over a scheduled plan
    When progress is set over empty rows
    Then the explanation shows

  Scenario: Setting progress writes only the rows that differ
    Given a toolbar over a scheduled plan
    When progress is set over mixed rows
    Then only the differing rows update

  Scenario: Following the system hides the sync button
    Given a toolbar over a scheduled plan
    When the theme control refreshes in system mode
    Then the sync button is away

  Scenario: A manual choice offers the sync button
    Given a toolbar over a scheduled plan
    When the theme control refreshes in manual mode
    Then the sync button is on show


  Scenario: Update Project opens with the apply callback
    Given a toolbar over a scheduled plan
    When the update project window opens
    Then the callback is wired

  Scenario: An update with nothing to move says so
    Given a toolbar over a scheduled plan
    When the update applies and nothing moves
    Then the nothing-to-do report shows

  Scenario: An update that moves rows reports the count
    Given a toolbar over a scheduled plan
    When the update applies and rows move
    Then the count is reported and the plan refreshes

  Scenario: An update with a tracker runs as one command
    Given a toolbar over a scheduled plan
    When the update applies under a tracker
    Then the tracker carries it

  Scenario: A successful GAN export announces itself
    Given a toolbar over a scheduled plan
    When the GAN export succeeds
    Then the GAN success shows

  Scenario: A successful MS Project export announces itself
    Given a toolbar over a scheduled plan
    When the msproject export succeeds
    Then its export success shows

  Scenario: A successful spreadsheet import replaces the plan
    Given a toolbar over a scheduled plan
    When a spreadsheet imports cleanly
    Then the spreadsheet plan arrives

  Scenario: Add phase creates a phase
    Given a toolbar over a scheduled plan
    When add phase fires
    Then a phase creation starts

  Scenario: Add task delegates to the cursor insert when it can
    Given a toolbar over a scheduled plan
    When add task fires over a cursor-capable list
    Then the list inserts at the cursor

  Scenario: Add task falls back to the dialog without a list
    Given a toolbar over a scheduled plan
    When add task fires over a plain list
    Then a task creation starts

  Scenario: A cancelled creation saves nothing
    Given a toolbar over a scheduled plan
    When the creation dialog is cancelled
    Then nothing is saved

  Scenario: The manager's apply on a built-in filters the grid
    Given a toolbar over a scheduled plan
    When the manager applies a built-in
    Then the grid takes the matching rows

  Scenario: The manager's apply on a custom names it
    Given a toolbar over a scheduled plan
    When the manager applies a custom
    Then the named filter path takes it

  Scenario: The manager's highlight on a custom prefixes it
    Given a toolbar over a scheduled plan
    When the manager highlights a custom
    Then the custom key is painted

  Scenario: The manager's edit routes a query filter to the editor
    Given a toolbar over a scheduled plan
    When the manager edits a query filter
    Then the query editor opens

  Scenario: The manager's edit routes a rules filter to the builder
    Given a toolbar over a scheduled plan
    When the manager edits a rules filter
    Then the definition builder opens

  Scenario: Copying a custom filter clones it under a fresh name
    Given a toolbar over a scheduled plan
    When the manager copies a custom filter
    Then a twin is saved

  Scenario: Copying a built-in clones its underlying rules
    Given a toolbar over a scheduled plan
    When the manager copies a built-in
    Then the clone carries the rules

  Scenario: Deleting a filter takes it out of the saved set
    Given a toolbar over a scheduled plan
    When the manager deletes a filter
    Then the set no longer holds it

  Scenario: Deleting the active named filter clears its application
    Given a toolbar over a scheduled plan
    When the manager deletes the active filter
    Then the grid filters clear too

  Scenario: The sort dialog opens with the grid's columns
    Given a toolbar over a scheduled plan
    When the sort dialog opens
    Then it receives the columns

  Scenario: Levelling with nothing overallocated says so
    Given a toolbar over a scheduled plan
    When levelling runs on a calm plan
    Then the nothing-to-level report shows

  Scenario: Levelling reports what it moved
    Given a toolbar over a scheduled plan
    When levelling runs on an overallocated plan
    Then the move count is reported

  Scenario: The board choices come from the live frames
    Given a toolbar over a scheduled plan
    When the board choices are asked with frames built
    Then the frames answer

  Scenario: The board choices fall back to the saved settings
    Given a toolbar over a scheduled plan
    When the board choices are asked with nothing built
    Then the saved settings answer

  Scenario: A board export writes with the screen's palette
    Given a toolbar over a scheduled plan
    When a board export succeeds
    Then the board success shows

  Scenario: A cancelled board export writes nothing
    Given a toolbar over a scheduled plan
    When a board export is cancelled
    Then the exporter never runs

  Scenario: Focus out with a submenu open leaves the menu up
    Given a toolbar over a scheduled plan
    When focus leaves with a submenu open
    Then the menu stays up

  Scenario: Focus out inside a submenu operation leaves the menu up
    Given a toolbar over a scheduled plan
    When focus leaves mid-submenu
    Then the menu stays up too

  Scenario: Focus out with nothing open closes the menu
    Given a toolbar over a scheduled plan
    When focus leaves with nothing open
    Then the menu goes away

  Scenario: Saving a filter under a taken name is refused
    Given a toolbar over a scheduled plan
    When a save names a taken filter
    Then the refusal shows and nothing writes



  Scenario: A commandless item converts to a label-only action
    Given a toolbar over a scheduled plan
    When a commandless item is converted
    Then it falls back to a plain label

  Scenario: A bold item keeps its emphasis through conversion
    Given a toolbar over a scheduled plan
    When a bold item is converted
    Then the emphasis survives

  Scenario: Old-format separators drop out of the conversion
    Given a toolbar over a scheduled plan
    When items with a separator are converted
    Then the separator is gone

  Scenario: Saving a filter named like a built-in is refused
    Given a toolbar over a scheduled plan
    When a filter save uses a built-in's name
    Then the save answers with the refusal

  Scenario: Saving an edit replaces the old filter in place
    Given a toolbar over a scheduled plan
    When a filter save replaces an edit
    Then the old slot carries the new definition

  Scenario: Saving an edit of a missing filter appends instead
    Given a toolbar over a scheduled plan
    When a filter save names a missing original
    Then the definition joins at the end

  Scenario: The unique copy name steps past the collisions
    Given a toolbar over a scheduled plan
    When copies crowd a name
    Then the answer steps past them

  Scenario: A typed new-project name counts as naming the plan
    Given a toolbar over a scheduled plan
    When new project is answered with a real name
    Then the plan is named deliberately

  Scenario: A cancelled new project changes nothing
    Given a toolbar over a scheduled plan
    When new project is cancelled
    Then the plan is untouched

  Scenario: Edit with no selection asks for one
    Given a toolbar over a scheduled plan
    When edit fires with nothing selected
    Then the select-first message shows

  Scenario: Edit with several rows refuses to guess
    Given a toolbar over a scheduled plan
    When edit fires with two selected
    Then the choose-one message shows

  Scenario: Edit with exactly one row opens its editor
    Given a toolbar over a scheduled plan
    When edit fires with one selected
    Then the editor opens for that row

  Scenario: Saving a new task goes through the undo command
    Given a toolbar over a scheduled plan
    When a created task saves with a manager
    Then the command executes and the buttons refresh

  Scenario: Saving a new task without a manager adds it directly
    Given a toolbar over a scheduled plan
    When a created task saves with no manager
    Then the plan gains the row

  Scenario: Invoking an open submenu row again leaves it alone
    Given a fresh root window
    When a dropdown menu opens over it
    And the submenu row is invoked
    And the submenu row is invoked
    Then a second menu exists

  Scenario: Hovering the submenu row opens it too
    Given a fresh root window
    When a dropdown menu opens over it
    When the submenu row hover fires
    Then a second menu exists

  Scenario: Focus out keeps the menu while its submenu lives
    Given a fresh root window
    When a dropdown menu opens over it
    And the submenu row is invoked
    And the menu loses focus
    Then the menu itself still exists

  Scenario: Focus out without a submenu closes the menu
    Given a fresh root window
    When a dropdown menu opens over it
    When the menu loses focus
    Then the menu itself is gone

  Scenario: Reopening settings raises the window already open
    Given a toolbar over a scheduled plan
    When settings open twice in a row
    Then the second open returns the same window

  Scenario: The help button opens the user guide
    Given a toolbar over a scheduled plan
    When the help opens
    Then the user guide shows

  Scenario: A successful GAN import reports the row count
    Given a toolbar over a scheduled plan
    When a good GAN file imports
    Then the success reports the rows

  Scenario: Hide indent folds the selected rows children away
    Given a toolbar over a scheduled plan
    When hide indent runs with a folding selection
    Then the fold report shows

  Scenario: Hide indent without a selection asks for one
    Given a toolbar over a scheduled plan
    When hide indent runs with nothing selected
    Then the report asks for a row

  Scenario: The new-task hotkey creates at the cursor
    Given a toolbar over a scheduled plan
    When the new task hotkey fires
    Then a creation at the cursor ran

  Scenario: Levelling with no moves reports a quiet plan
    Given a toolbar over a scheduled plan
    When levelling finds nothing to move
    Then the report says nothing was overallocated

  Scenario: Levelling moves report the count
    Given a toolbar over a scheduled plan
    When levelling moves two rows
    Then the report mentions the moves

  Scenario: The selected style is nothing without a selection
    Given a toolbar over a scheduled plan
    When the style is asked with nothing selected
    Then no style answer comes back

  Scenario: Agreeing rows share their emphasis
    Given a toolbar over a scheduled plan
    When two bold rows are asked together
    Then the shared style is bold

  Scenario: Disagreeing rows share no emphasis
    Given a toolbar over a scheduled plan
    When a bold and a plain row are asked together
    Then the shared style is not bold

  Scenario: The style hotkey applies to the selection
    Given a toolbar over a scheduled plan
    When the bold hotkey fires with a live bar
    Then the emphasis change is applied

  Scenario: A missing icon drawing falls back to no image
    Given a toolbar over a scheduled plan
    When an icon toolbar is built on its own
    And the icon drawing comes back empty
    Then no image is made for it

  Scenario: The buttons grey out without a project
    Given a toolbar over a scheduled plan
    When a projectless icon bar refreshes its buttons
    Then the project buttons are disabled
