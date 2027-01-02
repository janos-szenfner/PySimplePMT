Feature: A project manager's end-to-end journeys
  These scenarios drive the real application the way a user does:
  building a plan from nothing, editing it, and saving it.

  Scenario: A user opens the application to a fresh plan
    When the user opens the application
    Then the plan is empty and ready

  Scenario: A user creates their first tasks
    Given the user has the application open
    When the user adds three tasks one after another
    Then the plan holds three tasks in order

  Scenario: A user builds a phase by indenting tasks
    Given the user has a plan with tasks
    When the user indents the second and third tasks under the first
    Then the first task is a phase with two children

  Scenario: A user edits a task through its dialog
    Given the user has a plan with tasks
    When the user opens the first task and renames it through the dialog
    Then the task carries the new name everywhere

  Scenario: A user chains tasks with dependencies
    Given the user has a plan with tasks
    When the user links the first task to the second
    Then the second task cannot start before the first finishes

  Scenario: A user turns a task into a milestone
    Given the user has a plan with tasks
    When the user opens the second task and switches on the milestone
    Then the task shows zero duration

  Scenario: A user types progress onto a task
    Given the user has a plan with tasks
    When the user marks the first task half done
    Then the progress shows in the grid

  Scenario: A user duplicates a task with copy and paste
    Given the user has a plan with tasks
    When the user copies the first task and pastes it
    Then a copy of the task exists in the plan

  Scenario: A user deletes a task and regrets it
    Given the user has a plan with tasks
    When the user deletes the third task
    Then the plan holds one less task
    When the user undoes the deletion
    Then the third task is back

  Scenario: A user saves the plan and everything survives
    Given the user has a plan with tasks
    When the user saves the plan to disk
    Then the file on disk holds every task

  Scenario: A user searches for a task by name
    Given the user has a plan with tasks
    When the user searches for one task's name
    Then only matching rows stay visible

  Scenario: A user sorts the grid
    Given the user has a plan with tasks
    When the user sorts by name
    Then the rows order alphabetically

  Scenario: A user reorders tasks by moving them
    Given the user has a plan with tasks
    When the user moves the last task to the top
    Then the moved task sits first

  Scenario: A user edits dates in the grid cells
    Given the user has a plan with tasks
    When the user types a new duration into the duration cell
    Then the task's end date moves out

  Scenario: A user staffs the plan with a resource
    Given the user has a plan with tasks
    When the user adds a resource and assigns it to the first task
    Then the task shows the resource

  Scenario: A user reopens a saved plan
    Given the user has a plan with tasks
    When the user saves the plan to disk
    And the saved plan is read back
    Then every task round-trips

  Scenario: A user outdents a task back to the top level
    Given the user has a plan with tasks
    When the user indents the second and third tasks under the first
    And the user outdents the second task
    Then the second task stands at the top level again

  Scenario: A user undoes a chain of edits
    Given the user has a plan with tasks
    When the user renames a task twice and undoes twice
    Then the original name returns

  Scenario: A user inspects the undo history availability
    Given the user has a plan with tasks
    Then undo and redo answer availability

  Scenario: A user hides finished rows with a filter
    Given the user has a plan with tasks
    When the user filters the grid by a name
    Then non-matching rows drop out of the grid
    When the user clears the filter
    Then every row returns

  Scenario: A user cuts a task and pastes it elsewhere
    Given the user has a plan with tasks
    When the user cuts the second task and pastes it under the first
    Then the plan still holds all the work

  Scenario: A user switches the milestone back to a task
    Given the user has a plan with tasks
    When the user opens the second task and switches on the milestone
    And the user opens the task again and switches the milestone off
    Then the task has a duration again

  Scenario: A user explores the grid's columns
    Given the user has a plan with tasks
    When the user reorders and resets the columns
    Then the grid keeps working

  Scenario: A user folds a phase closed and open
    Given the user has a plan with tasks
    When the user indents the second and third tasks under the first
    And the user folds the phase closed and open again
    Then the grid keeps working

  Scenario: A user drives the timeline membership
    Given the user has a plan with tasks
    When the user adds the first task to the timeline
    Then the grid keeps working

  Scenario: A user paints the critical path
    Given the user has a plan with tasks
    When the user shows and clears the critical rows
    Then the grid keeps working

  Scenario: A user works the clipboard availability
    Given the user has a plan with tasks
    Then the clipboard answers what it can do

  Scenario: A user walks through every view of the plan
    Given the user has a plan with tasks
    When the user visits each view in turn
    Then the active view tracks the walk

  Scenario: A user zooms the chart in and out
    Given the user has a plan with tasks
    When the user zooms the chart twice in and once out
    Then the chart scale changed

  Scenario: A user opens the project settings
    Given the user has a plan with tasks
    When the user opens and closes the project settings
    Then the plan keeps its tasks

  Scenario: A user edits a task through the real dialog
    Given the user has a plan with tasks
    When the user renames a task through its dialog
    Then the grid shows the new name

  Scenario: A user drags a task down the list
    Given the user has a plan with tasks
    When the user moves the first task below the last
    Then the order in the plan follows

  Scenario: A user baselines the plan and watches it drift
    Given the user has a plan with tasks
    When the user baselines the plan and then moves a task out
    Then the baseline remembers where the task used to start

  Scenario: A user exports the plan as a document
    Given the user has a plan with tasks
    When the user exports the plan to a file
    Then the exported document names the tasks

  Scenario: A user creates a deliverable for the plan
    Given the user has a plan with tasks
    When the user adds a deliverable and links the first task
    Then the deliverable tracks its task

  Scenario: A user sets a deadline on a task
    Given the user has a plan with tasks
    When the user gives the first task a deadline
    Then the deadline survives a save round-trip

  Scenario: A user constrains when a task may start
    Given the user has a plan with tasks
    When the user pins the second task's start with a constraint
    Then the constraint is stored on the task

  Scenario: A user finishes a task completely
    Given the user has a plan with tasks
    When the user marks the first task fully complete
    Then the task reads as done

  Scenario: A user writes notes on a task
    Given the user has a plan with tasks
    When the user writes details onto the first task
    Then the details survive a save round-trip

  Scenario: A user deletes two tasks at once
    Given the user has a plan with tasks
    When the user selects two tasks and deletes them together
    Then only one task remains

  Scenario: A user links tasks by typing dependency syntax
    Given the user has a plan with tasks
    When the user types a predecessor into the dependency cell
    Then the dependency lands on the task

  Scenario: A user labels a task for the board
    Given the user has a plan with tasks
    When the user tags the first task with a label
    Then the label survives a save round-trip

  Scenario: A user levels an overloaded resource
    Given the user has a plan with tasks
    When the user double-books a resource and levels the plan
    Then the levelling answers with the plan still standing

  Scenario: A user staffs two tasks with the same person
    Given the user has a plan with tasks
    When the user assigns one resource to two tasks
    Then both tasks carry the assignment

  Scenario: A user moves the whole project out
    Given the user has a plan with tasks
    When the user shifts every task by a week
    Then the plan's dates all moved together

  Scenario: A user watches a phase roll up progress
    Given the user has a plan with tasks
    When the user finishes the child of a phase
    Then the phase shows the progress of its children

  Scenario: A user undoes a paste and redoes it
    Given the user has a plan with tasks
    When the user copies pastes undoes and redoes
    Then the plan ends with the extra copy in place

  Scenario: A user saves the plan under a new name
    Given the user has a plan with tasks
    When the user saves the plan twice under two names
    Then both files on disk hold the tasks

  Scenario: A user filters the grid down to nothing and back
    Given the user has a plan with tasks
    When the user searches for a task that does not exist
    Then the grid empties and recovers when cleared

  Scenario: A user checks what the plan costs
    Given the user has a plan with tasks
    When the user staffs a task with a paid resource
    Then the resource carries its rate

  Scenario: A user nests phases two levels deep
    Given the user has a plan with tasks
    When the user indents the third under the second under the first
    Then the plan shows the nesting in its structure

  Scenario: A user chains the whole plan end to end
    Given the user has a plan with tasks
    When the user links every task to the next
    Then every task after the first has a predecessor

  Scenario: A user colors a task to make it stand out
    Given the user has a plan with tasks
    When the user paints the first task red
    Then the style survives a save round-trip

  Scenario: A user collapses and reopens the whole plan
    Given the user has a plan with tasks
    When the user folds every row closed then open
    Then all the rows are back

  Scenario: A user duplicates a whole phase
    Given the user has a plan with tasks
    When the user copies a phase with its child
    Then the plan holds both copies of the child

  Scenario: A user unassigns a resource they assigned
    Given the user has a plan with tasks
    When the user staffs then unstaffs the first task
    Then the task carries no assignment

  Scenario: A user checks which tasks are late
    Given the user has a plan with tasks
    When the user asks the plan for its late tasks
    Then the answer is a list

  Scenario: A user renames the project itself
    Given the user has a plan with tasks
    When the user gives the project a proper name
    Then the name survives a save round-trip

  Scenario: A user builds a plan from scratch to saved file
    Given the user has the application open
    When the user adds tasks chains them and saves
    Then the file holds the chain

  Scenario: A user estimates a task loosely
    Given the user has a plan with tasks
    When the user flags the first task as estimated
    Then the estimate flag survives a save round-trip

  Scenario: A user leans on undo the way the menu offers it
    Given the user has a plan with tasks
    When the user edits through the tracker and undoes through the manager
    Then the manager answers whether more undo is there

  Scenario: A user writes a filter in the filter language
    Given the user has a plan with tasks
    When the user filters with a real query
    Then the matching ids come back

  Scenario: A user follows the critical chain
    Given the user has a plan with tasks
    When the user chains the tasks and asks for the critical path
    Then the chain is critical end to end

  Scenario: A user checks the deliverables board
    Given the user has a plan with tasks
    When the user opens the deliverables view
    Then the board view stands

  Scenario: A user checks the resource usage view
    Given the user has a plan with tasks
    When the user opens the resource usage view
    Then the usage view stands

  Scenario: A user edits two tasks in one session
    Given the user has a plan with tasks
    When the user renames two tasks in a row
    Then both new names are in the plan

  Scenario: A user makes a task last two weeks
    Given the user has a plan with tasks
    When the user stretches the first task across two weeks
    Then the duration reads as ten working days or more

  Scenario: A user moves a milestone to a fixed date
    Given the user has a plan with tasks
    When the user makes a milestone and pins its date
    Then the milestone sits on that date

  Scenario: A user closes the plan and starts a new one
    Given the user has a plan with tasks
    When the user clears the plan for a fresh start
    Then the plan is empty again

  Scenario: A user asks the grid what columns it has
    Given the user has a plan with tasks
    When the user reads the grid's column headers
    Then the headers name the task fields

  Scenario: A user copies tasks through the grid's own clipboard
    Given the user has a plan with tasks
    When the user copies the first task with the grid clipboard and pastes
    Then the paste lands in the plan

  Scenario: A user cuts a task through the grid's own clipboard
    Given the user has a plan with tasks
    When the user cuts the last task with the grid clipboard and pastes
    Then the plan still holds the task once

  Scenario: A user exports the grid to a spreadsheet
    Given the user has a plan with tasks
    When the user exports the plan to xlsx
    Then the spreadsheet file exists

  Scenario: A user edits a task with effort in mind
    Given the user has a plan with tasks
    When the user sets the first task effort-driven
    Then the effort flag survives a save round-trip

  Scenario: A user selects several tasks at once
    Given the user has a plan with tasks
    When the user selects every row in the grid
    Then the grid reports the selection

  Scenario: A user indents with the grid's own machinery
    Given the user has a plan with tasks
    When the user indents the second row through the grid
    Then the second row answers as a child

  Scenario: A user gives a task a colour label for filtering
    Given the user has a plan with tasks
    When the user marks the first task with its colour
    Then the colour reads back off the task

  Scenario: A user leans on redo after undoing too far
    Given the user has a plan with tasks
    When the user edits undoes and redoes through the manager
    Then the redo answer comes back

  Scenario: A user double-checks dates on the summary row
    Given the user has a plan with tasks
    When the user nests children and reads the parent's span
    Then the parent covers its children

  Scenario: A user saves over an existing file
    Given the user has a plan with tasks
    When the user saves twice to the same file
    Then the final file holds the latest edit

  Scenario: A user schedules a start-to-start overlap
    Given the user has a plan with tasks
    When the user links the tasks start-to-start
    Then the dependency carries its type

  Scenario: A user adds lag to a dependency
    Given the user has a plan with tasks
    When the user links with three days of lag
    Then the lag is stored on the link

  Scenario: A user unlinks two tasks
    Given the user has a plan with tasks
    When the user links then unlinks the tasks
    Then the dependency is gone

  Scenario: A user types into the autofilter row
    Given the user has a plan with tasks
    When the user filters a column by typing
    Then the grid narrows and recovers

  Scenario: A user opens the same plan twice in a row
    Given the user has a plan with tasks
    When the user saves reopens and reopens again
    Then both reads agree with each other

  Scenario: A user fills a week with back-to-back tasks
    Given the user has a plan with tasks
    When the user lays five tasks across the week
    Then the week is fully planned

  Scenario: A user checks the plan's finish date
    Given the user has a plan with tasks
    When the user asks when the plan ends
    Then the finish is the last task's end

  Scenario: A user gives two tasks the same start
    Given the user has a plan with tasks
    When the user runs two tasks in parallel
    Then both tasks share the start date

  Scenario: A user renumbers after shuffling
    Given the user has a plan with tasks
    When the user shuffles the order and renumbers
    Then every id is still unique

  Scenario: A user inspects a task's full detail
    Given the user has a plan with tasks
    When the user reads back everything about the first task
    Then the detail is complete and coherent

  Scenario: A user keeps two baselines side by side
    Given the user has a plan with tasks
    When the user baselines twice at different times
    Then both baselines are kept

  Scenario: A user clears a baseline they no longer want
    Given the user has a plan with tasks
    When the user baselines then clears the baseline
    Then the slot is empty again

  Scenario: A user works a finish-to-finish pair
    Given the user has a plan with tasks
    When the user links the tasks finish-to-finish
    Then the link reads back off the task

  Scenario: A user keeps notes with markup characters
    Given the user has a plan with tasks
    When the user writes details full of markup
    Then the markup survives a save round-trip exactly

  Scenario: A user books a resource part-time
    Given the user has a plan with tasks
    When the user assigns a resource at half units
    Then the assignment carries the units

  Scenario: A user gives the plan a real calendar shape
    Given the user has a plan with tasks
    When the user checks the plan's working calendar
    Then a working calendar answers

  Scenario: A user deletes a phase with children
    Given the user has a plan with tasks
    When the user deletes the parent of a child
    Then the plan stays coherent afterwards

  Scenario: A user reads the plan as data
    Given the user has a plan with tasks
    When the user serializes the whole project
    Then every task appears in the data

  Scenario: A user starts a task after the weekend
    Given the user has a plan with tasks
    When the user starts the first task on a Monday
    Then the start reads back exactly

  Scenario: A user builds the same plan twice identically
    Given the user has the application open
    When the user builds the same three tasks twice
    Then both builds agree in data

  Scenario: A user exports the chart as a picture
    Given the user has a plan with tasks
    When the user exports the chart to PNG
    Then the picture file exists with content

  Scenario: A user exports the chart as a document
    Given the user has a plan with tasks
    When the user exports the chart to PDF
    Then the document file exists with content

  Scenario: A user exports the chart as a web page
    Given the user has a plan with tasks
    When the user exports the chart to HTML
    Then the web page names the tasks

  Scenario: A user exports the chart as vector art
    Given the user has a plan with tasks
    When the user exports the chart to SVG
    Then the vector file exists with content

  Scenario: A user exports for Microsoft Project
    Given the user has a plan with tasks
    When the user exports to the MS Project format
    Then the msproject file exists with content

  Scenario: A user exports the native format directly
    Given the user has a plan with tasks
    When the user exports with the gan exporter
    Then the gan file round-trips the tasks

  Scenario: A user exports the dashboard as a picture
    Given the user has a plan with tasks
    When the user exports the dashboard to PNG
    Then the dashboard picture file exists

  Scenario: A user exports the timeline as a picture
    Given the user has a plan with tasks
    When the user exports the timeline to PNG
    Then the timeline picture file exists

  Scenario: A user staffs the plan with a team
    Given the user has a plan with tasks
    When the user adds a team pool to the resources
    Then the team sits in the repository

  Scenario: A user stocks the plan with material
    Given the user has a plan with tasks
    When the user adds a material resource
    Then the material sits in the repository

  Scenario: A user budgets a cost resource
    Given the user has a plan with tasks
    When the user adds a cost resource
    Then the cost sits in the repository

  Scenario: A user constrains a task to start exactly on a date
    Given the user has a plan with tasks
    When the user pins a must-start-on constraint
    Then the must-start constraint is stored

  Scenario: A user constrains a task to finish no later than a date
    Given the user has a plan with tasks
    When the user pins a finish-no-later constraint
    Then the finish constraint is stored

  Scenario: A user gives a task high priority
    Given the user has a plan with tasks
    When the user raises the first task's priority
    Then the priority survives a save round-trip

  Scenario: A user tracks a task's status
    Given the user has a plan with tasks
    When the user sets the first task's status
    Then the status survives a save round-trip

  Scenario: A user puts a task on the timeline
    Given the user has a plan with tasks
    When the user flags the first task for the timeline
    Then the timeline flag survives a save round-trip

  Scenario: A user links tasks softly
    Given the user has a plan with tasks
    When the user links with a soft dependency
    Then the hardness is stored on the link

  Scenario: A user links finish-to-start with negative lag
    Given the user has a plan with tasks
    When the user links with negative lag for overlap
    Then the negative lag is stored

  Scenario: A user tries the grid's machinery on an empty plan
    Given the user has the application open
    When the user sorts searches and folds nothing
    Then the application stands unbothered

  Scenario: A user plans with a hundred tasks
    Given the user has the application open
    When the user builds a hundred tasks
    Then the grid holds them all

  Scenario: A user names tasks in their own language
    Given the user has a plan with tasks
    When the user renames a task with unicode
    Then the unicode survives a save round-trip

  Scenario: A user opens a plan file with problems
    Given the user has a plan with tasks
    When the user reads a file missing half its fields
    Then the read answers without crashing

  Scenario: A user tries to make a circular chain
    Given the user has a plan with tasks
    When the user links the last task back to the first
    Then the plan answers coherently

  Scenario: A user plans a single day task
    Given the user has a plan with tasks
    When the user shrinks the first task to one day
    Then the task reads as a single day

  Scenario: A user plans a year-long task
    Given the user has a plan with tasks
    When the user stretches the first task across a year
    Then the end is a year out

  Scenario: A user edits the same task twice in one session
    Given the user has a plan with tasks
    When the user renames the first task twice over
    Then the second name is the one that sticks

  Scenario: A user imports what they exported
    Given the user has a plan with tasks
    When the user exports then imports the plan
    Then the imported plan matches the original

  Scenario: A user works with milestones in a chain
    Given the user has a plan with tasks
    When the user chains tasks through a milestone
    Then the chain reads end to end

  Scenario: A user depends on a phase as a whole
    Given the user has a plan with tasks
    When the user links a task to a phase
    Then the phase link reads back

  Scenario: A user splits attention across two projects
    Given the user has a plan with tasks
    When the user serializes two different projects apart
    Then the data differs between them

  Scenario: A user schedules around the new year
    Given the user has a plan with tasks
    When the user crosses the year boundary
    Then the dates read coherently across it

  Scenario: A user checks elapsed days on a task
    Given the user has a plan with tasks
    When the user reads the elapsed time of the first task
    Then the elapsed answer is a number

  Scenario: A user gives every task the same name
    Given the user has a plan with tasks
    When the user names every task identically
    Then the plan still tells them apart by id

  Scenario: A user moves a task with children wholesale
    Given the user has a plan with tasks
    When the user moves a parent and its child together
    Then the family moves as one

  Scenario: A user dates a task in the distant past
    Given the user has a plan with tasks
    When the user backdates the first task by years
    Then the old dates read back exactly

  Scenario: A user dates a task far in the future
    Given the user has a plan with tasks
    When the user pushes the first task decades out
    Then the future dates read back exactly

  Scenario: A user leans on progress rollback
    Given the user has a plan with tasks
    When the user marks progress then walks it back
    Then the progress reads zero again

  Scenario: A user stacks many dependencies on one task
    Given the user has a plan with tasks
    When the user gives the last task every predecessor
    Then all the links read back

  Scenario: A user round-trips through the spreadsheet format
    Given the user has a plan with tasks
    When the user exports to xlsx and imports it back
    Then the spreadsheet round-trip preserves the plan

  Scenario: A user round-trips through the mermaid format
    Given the user has a plan with tasks
    When the user exports to mermaid and imports it back
    Then the mermaid round-trip preserves the plan

  Scenario: A user round-trips through the MS Project format
    Given the user has a plan with tasks
    When the user exports to msproject and imports it back
    Then the msproject round-trip preserves the plan

  Scenario: A user opens a file that is not a plan at all
    Given the user has a plan with tasks
    When the user reads a file full of nonsense
    Then the nonsense read answers without crashing

  Scenario: A user opens an empty file
    Given the user has a plan with tasks
    When the user reads a completely empty file
    Then the empty read answers without crashing

  Scenario: A user switches the application dark and light
    Given the user has a plan with tasks
    When the user flips the appearance twice
    Then the application still shows the plan

  Scenario: A user checks the calendar's holidays
    Given the user has a plan with tasks
    When the user asks the calendar about working days
    Then weekdays answer as working days

  Scenario: A user assigns a task its own calendar
    Given the user has a plan with tasks
    When the user gives the first task a calendar id
    Then the calendar id survives a save round-trip

  Scenario: A user measures the team's capacity
    Given the user has a plan with tasks
    When the user checks a resource's capacity numbers
    Then the capacity reads as positive

  Scenario: A user reads the plan's resource list
    Given the user has a plan with tasks
    When the user lists every resource in the repository
    Then the list answers coherently

  Scenario: A user overrides a task's resource calendars
    Given the user has a plan with tasks
    When the user sets the task to ignore resource calendars
    Then the override survives a save round-trip

  Scenario: A user manually schedules a task
    Given the user has a plan with tasks
    When the user flags the first task as manually scheduled
    Then the manual flag survives a save round-trip

  Scenario: A user tries every dependency type in turn
    Given the user has a plan with tasks
    When the user cycles through all four dependency types
    Then each type reads back in turn

  Scenario: A user checks what a task allows
    Given the user has a plan with tasks
    When the user asks the first task what it permits
    Then the permissions answer consistently

  Scenario: A user creates a task through the grid's own entry point
    Given the user has a plan with tasks
    When the user creates a task the way the grid does
    Then the plan holds a fourth task

  Scenario: A user deletes through the grid's own entry point
    Given the user has a plan with tasks
    When the user deletes a row the way the grid does
    Then the row is gone from the plan

  Scenario: A user hides and shows grid columns
    Given the user has a plan with tasks
    When the user hides a column then shows it again
    Then the grid's columns are restored

  Scenario: A user reorders the grid's columns
    Given the user has a plan with tasks
    When the user shuffles the column order
    Then the grid still renders every row

  Scenario: A user applies and clears grid filters
    Given the user has a plan with tasks
    When the user applies a grid filter then clears it
    Then every row returns to view

  Scenario: A user sorts then clears the sort
    Given the user has a plan with tasks
    When the user sorts the grid then clears the sort
    Then the original order returns

  Scenario: A user commits a name through the cell editor
    Given the user has a plan with tasks
    When the user commits a rename through the editor machinery
    Then the task carries the edited name

  Scenario: A user commits progress through the cell editor
    Given the user has a plan with tasks
    When the user commits progress through the editor machinery
    Then the task carries the edited progress

  Scenario: A user commits a label through the cell editor
    Given the user has a plan with tasks
    When the user commits a label through the editor machinery
    Then the task carries the edited label

  Scenario: A user creates at the cursor position
    Given the user has a plan with tasks
    When the user creates a task at the cursor
    Then the new task joins the plan

  Scenario: A user works two plans in sequence in one session
    Given the user has a plan with tasks
    When the user clears and rebuilds without closing
    Then the rebuilt plan stands on its own

  Scenario: A user's work survives grid refreshes
    Given the user has a plan with tasks
    When the user refreshes the grid over and over
    Then nothing about the plan changes

  Scenario: A user leans on the grid after heavy editing
    Given the user has a plan with tasks
    When the user performs twenty mixed edits in a row
    Then the plan is still coherent at the end

  Scenario: A user checks dependencies survive serialization
    Given the user has a plan with tasks
    When the user chains tasks and round-trips the plan
    Then the chain survives the round-trip

  Scenario: A user checks resources survive serialization
    Given the user has a plan with tasks
    When the user staffs a task and round-trips the plan
    Then the resource data survives the round-trip

  Scenario: A user checks deliverables survive serialization
    Given the user has a plan with tasks
    When the user adds a deliverable and round-trips the plan
    Then the deliverable survives the round-trip

  Scenario: A user asks the project its name history
    Given the user has a plan with tasks
    When the user renames the project twice
    Then the final name is what reads back

  Scenario: A user relies on ids staying stable
    Given the user has a plan with tasks
    When the user edits everything but the structure
    Then the task ids do not move

  Scenario: A user checks the plan answers about itself
    Given the user has a plan with tasks
    When the user asks the project basic questions
    Then the answers agree with the tasks

  Scenario: A user closes and reopens in the same session
    Given the user has a plan with tasks
    When the user tears down and rebuilds the application
    Then the new application stands clean

  Scenario: A user zooms the chart to fit the whole plan
    Given the user has a plan with tasks
    When the user asks the chart to fit everything
    Then the chart still draws

  Scenario: A user resets the chart's zoom
    Given the user has a plan with tasks
    When the user zooms in then resets
    Then the chart answers the reset

  Scenario: A user redraws the chart after edits
    Given the user has a plan with tasks
    When the user edits then redraws the chart
    Then the redraw answers cleanly

  Scenario: A user scrolls the chart with the wheel
    Given the user has a plan with tasks
    When the user scrolls the chart horizontally
    Then the chart takes the scroll

  Scenario: A user resizes the window with the plan open
    Given the user has a plan with tasks
    When the user resizes the chart area
    Then the chart takes the resize

  Scenario: A user rebuilds the chart from scratch
    Given the user has a plan with tasks
    When the user clears and rebuilds the chart
    Then the rebuilt chart draws the tasks

  Scenario: A user reads the chart's current settings
    Given the user has a plan with tasks
    When the user asks the chart for its settings
    Then the settings answer coherently

  Scenario: A user switches the active baseline display
    Given the user has a plan with tasks
    When the user tells the chart which baseline to show
    Then the chart takes the baseline switch

  Scenario: A user drives the chart with an empty plan
    Given the user has the application open
    When the user zooms scrolls and redraws nothing
    Then the chart stands unbothered

  Scenario: A user exports the live chart itself
    Given the user has a plan with tasks
    When the user asks the chart to export itself
    Then the chart export answers

  Scenario: A user checks duration answers in days
    Given the user has a plan with tasks
    When the user reads the first task's duration
    Then the duration agrees with the dates

  Scenario: A user works with lag measured in weeks
    Given the user has a plan with tasks
    When the user links with lag in another unit
    Then the lag unit reads back

  Scenario: A user removes one dependency of several
    Given the user has a plan with tasks
    When the user unlinks one of two predecessors
    Then the other link survives

  Scenario: A user edits dates backwards and forwards
    Given the user has a plan with tasks
    When the user moves the first task back then forward
    Then the task ends where it began

  Scenario: A user checks leaf and container answers
    Given the user has a plan with tasks
    When the user nests and asks the tasks their kinds
    Then the kinds answer consistently

  Scenario: A user reads a milestone's effective dates
    Given the user has a plan with tasks
    When the user reads the effective dates of a milestone
    Then the effective answers agree

  Scenario: A user probes placeholder behavior
    Given the user has a plan with tasks
    When the user asks each task if it is a placeholder
    Then the placeholder answers are boolean

  Scenario: A user checks what a phase contains
    Given the user has a plan with tasks
    When the user nests children and asks the parent
    Then the parent knows its children

  Scenario: A user compares two tasks directly
    Given the user has a plan with tasks
    When the user compares the first two tasks by date
    Then the earlier one starts first or ties

  Scenario: A user relies on renumbering being stable
    Given the user has a plan with tasks
    When the user renumbers twice in a row
    Then the ids are the same both times

  Scenario: A user saves through the application's own save
    Given the user has a plan with tasks
    When the user saves through the app's save_project
    Then the app answers the save

  Scenario: A user marks the plan dirty and clean
    Given the user has a plan with tasks
    When the user edits and the plan goes dirty then clean
    Then the dirty flag answered both ways

  Scenario: A user selects a task for the app to notice
    Given the user has a plan with tasks
    When the user selects the first row for the app
    Then the app takes the selection

  Scenario: A user triggers the app's task-saved path
    Given the user has a plan with tasks
    When the user notifies the app a task was saved
    Then the app takes the notification

  Scenario: A user refreshes everything at once
    Given the user has a plan with tasks
    When the user asks the app to update all
    Then every view still stands

  Scenario: A user starts a brand new project over the old one
    Given the user has a plan with tasks
    When the user starts a new project
    Then a fresh empty plan answers

  Scenario: A user copies through the app's own clipboard
    Given the user has a plan with tasks
    When the user copies a selection the app's way
    Then the app clipboard answers

  Scenario: A user pastes through the app's own clipboard
    Given the user has a plan with tasks
    When the user copies then pastes the app's way
    Then the paste answers through the app

  Scenario: A user deletes through the app's own delete
    Given the user has a plan with tasks
    When the user deletes a selection the app's way
    Then the app delete answers

  Scenario: A user edits a task through the app's edit path
    Given the user has a plan with tasks
    When the user asks the app to edit the first task
    Then the edit path answers

  Scenario: A user watches a successor follow its predecessor
    Given the user has a plan with tasks
    When the user links the tasks and pushes the first out
    Then the schedule machinery answers

  Scenario: A user asks the plan to schedule itself
    Given the user has a plan with tasks
    When the user applies the plan's scheduling
    Then the plan still dates every task

  Scenario: A user asks which dates a constraint allows
    Given the user has a plan with tasks
    When the user asks for constrained dates
    Then the answer respects the constraint

  Scenario: A user links through the project's own linker
    Given the user has a plan with tasks
    When the user links two tasks through the project
    Then the project-level link lands

  Scenario: A user checks indent permissions before indenting
    Given the user has a plan with tasks
    When the user asks which tasks can indent
    Then the permissions are honest

  Scenario: A user depends on dates meeting a constraint
    Given the user has a plan with tasks
    When the user asks what dates meet the constraint
    Then the dates answer coherently

  Scenario: A user reschedules after removing a link
    Given the user has a plan with tasks
    When the user unlinks and reschedules
    Then every task still has dates

  Scenario: A user pushes a predecessor and checks the chain
    Given the user has a plan with tasks
    When the user moves the chain's first link out a week
    Then the chain stays internally consistent

  Scenario: A user applies backward scheduling
    Given the user has a plan with tasks
    When the user schedules backwards from the end
    Then the backward pass answers

  Scenario: A user probes the schedule order
    Given the user has a plan with tasks
    When the user asks the plan its schedule order
    Then the order covers the tasks

  Scenario: A user organizes deliverables into a hierarchy
    Given the user has a plan with tasks
    When the user nests one deliverable under another
    Then the deliverable hierarchy reads back

  Scenario: A user tracks deliverable progress from its tasks
    Given the user has a plan with tasks
    When the user links tasks to a deliverable with progress
    Then the deliverable answers its progress

  Scenario: A user splits a team across the plan
    Given the user has a plan with tasks
    When the user adds members to a team pool
    Then the team pool knows its members

  Scenario: A user filters with a date query
    Given the user has a plan with tasks
    When the user queries tasks starting before a date
    Then the date query answers with matches

  Scenario: A user filters with a progress query
    Given the user has a plan with tasks
    When the user queries tasks by their progress
    Then the progress query answers coherently

  Scenario: A user assigns two resources to one task
    Given the user has a plan with tasks
    When the user double-staffs the first task
    Then both assignments sit on the task

  Scenario: A user removes one of two resources
    Given the user has a plan with tasks
    When the user unstaffs one of two assignments
    Then one assignment remains

  Scenario: A user checks the plan across month boundaries
    Given the user has a plan with tasks
    When the user spans a task across three months
    Then the span reads in months correctly

  Scenario: A user gives tasks overlapping identical dates
    Given the user has a plan with tasks
    When the user stacks all three tasks on the same dates
    Then the plan holds the overlap coherently

  Scenario: A user clears every progress mark at once
    Given the user has a plan with tasks
    When the user zeroes progress everywhere
    Then the plan reads as not started

  Scenario: A user sorts by the start date
    Given the user has a plan with tasks
    When the user shuffles dates and sorts by start
    Then the rows order chronologically

  Scenario: A user sorts by progress
    Given the user has a plan with tasks
    When the user varies progress and sorts by it
    Then the sort machinery answers

  Scenario: A user undoes a deep chain of edits
    Given the user has a plan with tasks
    When the user makes five edits and undoes them all
    Then the plan returns toward its origin

  Scenario: A user keeps working after view hopping
    Given the user has a plan with tasks
    When the user hops views three times then edits
    Then the edit lands in the plan

  Scenario: A user compares two baselines
    Given the user has a plan with tasks
    When the user baselines twice with edits between
    Then the two baselines differ

  Scenario: A user checks task uniqueness after heavy editing
    Given the user has a plan with tasks
    When the user copies edits deletes and renumbers
    Then no two tasks share an id

  Scenario: A user reads the grid after clearing filters
    Given the user has a plan with tasks
    When the user filters filters and finally clears
    Then the full grid is back

  Scenario: A user depends on search being repeatable
    Given the user has a plan with tasks
    When the user searches the same term twice
    Then both searches answer alike

  Scenario: A user relies on the plan after mass deletion
    Given the user has a plan with tasks
    When the user deletes everything but one task
    Then the survivor reads correctly

  Scenario: A user rebuilds after deleting everything
    Given the user has a plan with tasks
    When the user deletes all and starts over
    Then the new plan has no trace of the old

  Scenario: A user levels with options of their choosing
    Given the user has a plan with tasks
    When the user levels with explicit options
    Then the levelled plan still stands

  Scenario: A user reads the critical path analysis
    Given the user has a plan with tasks
    When the user asks for the schedule analysis
    Then the analysis answers with data

  Scenario: A user prints the plan
    Given the user has a plan with tasks
    When the user asks for the print path
    Then the print request answers without harm

  Scenario: A user inspects the undo history depth
    Given the user has a plan with tasks
    When the user checks how much undo is kept
    Then the history depth is bounded

  Scenario: A user probes slack on a flexible task
    Given the user has a plan with tasks
    When the user reads slack or float answers
    Then the slack answer is numeric or absent

  Scenario: A user checks task shapes for the chart
    Given the user has a plan with tasks
    When the user reads each task's shape
    Then the shapes answer consistently

  Scenario: A user checks milestone zero duration
    Given the user has a plan with tasks
    When the user measures a milestone's duration
    Then the milestone measures zero

  Scenario: A user relies on equality of identical saves
    Given the user has a plan with tasks
    When the user serializes the plan twice unchanged
    Then the two serializations match exactly

  Scenario: A user checks dependencies reject duplication
    Given the user has a plan with tasks
    When the user links the same pair twice
    Then only one link exists

  Scenario: A user finishes with a complete project snapshot
    Given the user has a plan with tasks
    When the user takes the final full snapshot
    Then the snapshot is complete and valid
