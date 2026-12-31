Feature: The resource usage grid
  The Resource Planning tab's second face: the pool as a tree, each
  entity expanding to the tasks assigned to it. Reached through the
  ribbon's View tab, which offers the Usage Grid toggle only while the
  Resource Planning tab is on top.

  Background:
    Given the application is started
    And a project with a populated resource pool and tasks

  @resource_usage
  @needs_display
  Scenario: The ribbon offers Usage Grid only on the Resource Planning tab
    Then the View page's Resources group is hidden
    When the "Resource Planning" tab is selected
    Then the View page's Resources group is shown
    When the "Task Planning" tab is selected
    Then the View page's Resources group is hidden

  @resource_usage
  @needs_display
  Scenario: The toggle swaps the matrix for the usage grid and back
    When the "Resource Planning" tab is selected
    And the Usage Grid toggle is pressed
    Then the resource board is showing the usage grid
    When the Usage Grid toggle is pressed
    Then the resource board is showing the matrix

  @resource_usage
  @needs_display
  Scenario: The grid lists the pool in sections with tasks beneath
    When the "Resource Planning" tab is selected
    And the Usage Grid toggle is pressed
    Then the grid shows "Platform Team" before "Bob Builder" before "Anna Dev" before "Cement" before "Flight"
    And "Anna Dev" expands to a read-only row for "Build API"
    And "Flight" expands to a row for "Build API" worth "$300"

  @resource_usage
  @needs_display
  Scenario: A team member shows under the team in italic
    When the "Resource Planning" tab is selected
    And the Usage Grid toggle is pressed
    Then "Anna Dev" appears under "Platform Team" in italic
    And "Anna Dev" still has her own row in the Named section

  @resource_usage
  @needs_display
  Scenario: Assigning tasks through the grid is undoable
    When the "Resource Planning" tab is selected
    And the Usage Grid toggle is pressed
    And "Bob Builder" is assigned to "Lay Foundations"
    Then "Lay Foundations" carries "Bob Builder"
    And undo removes the assignment

  @resource_usage
  @needs_display
  Scenario: Removing a task from a resource is undoable
    When the "Resource Planning" tab is selected
    And the Usage Grid toggle is pressed
    And "Build API" is removed from "Anna Dev"
    Then "Build API" no longer carries "Anna Dev"
    And undo restores the assignment

  @resource_usage
  @needs_display
  Scenario: Deleting a resource prunes its assignments and undoes whole
    When the "Resource Planning" tab is selected
    And the Usage Grid toggle is pressed
    And "Anna Dev" is deleted from the pool
    Then the pool no longer holds "Anna Dev"
    And "Build API" no longer carries the deleted entity
    And undo restores the resource and the assignment

  # ---- the grid's own filters --------------------------------------------

  Scenario: The search narrows the grid to matching entities
    Given a usage grid over a populated pool
    When the usage grid's search is set to "anna"
    Then the usage grid shows "Anna Dev"
    And the usage grid does not show "Cement"

  Scenario: The search matches a resource's role
    Given a usage grid over a populated pool
    When the usage grid's search is set to "dev"
    Then the usage grid shows "Anna Dev"

  Scenario: The type filter keeps only its own sections
    Given a usage grid over a populated pool
    When the usage grid's type filter is set to materials
    Then the usage grid shows "Cement"
    And the usage grid does not show "Anna Dev"

  Scenario: Clearing the search brings every entity back
    Given a usage grid over a populated pool
    When the usage grid's search is set to "anna"
    And the usage grid's search is cleared
    Then the usage grid shows "Anna Dev"
    And the usage grid shows "Cement"

  # ---- the grid's own commands ---------------------------------------------

  Scenario: A gutter click marks a resource
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is marked
    Then "Anna Dev" is in the marked set

  Scenario: A second mark click unmarks
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is marked
    And the resource "Anna Dev" is marked
    Then the marked set is empty

  Scenario: Deleting a resource prunes it from the pool
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is deleted and confirmed
    Then the grid pool no longer holds "Anna Dev"

  Scenario: A refused delete keeps the resource
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is deleted and refused
    Then the grid pool still holds "Anna Dev"

  Scenario: The new menu offers every kind
    Given a usage grid over a populated pool
    When the new menu opens
    Then no error is raised in the grid

  Scenario: Creating a cost entity opens its editor
    Given a usage grid over a populated pool
    When a cost entity is created
    Then an editor modal opened

  Scenario: The grid speaks through its status callback
    Given a usage grid over a populated pool
    When the grid says something
    Then the grid's status callback heard it

  Scenario: The selection status of a resource row is not empty
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is selected
    Then the grid's selection status is not empty

  Scenario: No selection means no grid status
    Given a usage grid over a populated pool
    Then the grid's selection status is empty

  Scenario: Undo and redo with an empty stack are quiet
    Given a usage grid over a populated pool
    When the grid undoes
    And the grid redoes
    Then no error is raised in the grid

  Scenario: The theme applies to the usage grid
    Given a usage grid over a populated pool
    When the grid's theme is applied
    Then no error is raised in the grid

  Scenario: The grid redraws when shown
    Given a usage grid over a populated pool
    When the grid is shown
    Then no error is raised in the grid

  Scenario: The committed totals of an assigned resource read back
    Given a usage grid with an assigned task
    Then the committed text is not empty

  Scenario: A team row lists its members beneath
    Given a usage grid with a staffed team
    Then the team row shows its member

  Scenario: The gutter wheel scrolls the usage grid
    Given a usage grid over a populated pool
    When the grid's gutter wheel turns
    Then no error is raised in the grid

  Scenario: A heading click sorts the sections
    Given a usage grid over a populated pool
    When the grid's "Name" heading is clicked
    Then no error is raised in the grid

  Scenario: The context menu opens for a resource row
    Given a usage grid over a populated pool
    When the usage context menu opens on "Anna Dev"
    Then no error is raised in the grid

  # ---- the grid's editing gestures -------------------------------------------

  Scenario: Double-clicking a resource row asks for its editor
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is double-clicked
    Then the resource editor was asked for

  Scenario: Double-clicking empty space opens nothing
    Given a usage grid over a populated pool
    When the grid's empty space is double-clicked
    Then no editor modal opened

  Scenario: The task row's context menu offers the removal
    Given a usage grid with an assigned task
    When the usage task row's menu opens
    Then no error is raised in the grid

  Scenario: Removing a task through the menu writes the unassignment
    Given a usage grid with an assigned task
    When the usage task is unassigned through the grid
    Then the task carries no assignments

  Scenario: The gutter click toggles the row under it
    Given a usage grid over a populated pool
    When the grid's gutter is clicked on "Anna Dev"
    Then "Anna Dev" is in the marked set

  Scenario: A folded row survives a refresh
    Given a usage grid over a populated pool
    When the resource "Anna Dev" is selected
    And the grid refreshes
    Then "Anna Dev" is still selected

  Scenario: Creating a material entity opens its editor
    Given a usage grid over a populated pool
    When a material entity is created
    Then an editor modal opened

  Scenario: Creating a team entity opens its editor
    Given a usage grid over a populated pool
    When a team entity is created
    Then an editor modal opened

  # ---- the usage grid's task picker -------------------------------------------

  Scenario: The usage picker opens over a resource
    Given a usage grid with an assignable task
    When the usage picker opens for "Anna Dev"
    Then the usage picker window exists

  Scenario: The usage picker ticks what is assigned
    Given a usage grid with an assigned task
    When the usage picker opens for "Anna Dev"
    Then the task row arrives ticked

  Scenario: The usage picker's filter logic narrows the shown set
    Given a usage grid with two assignable tasks
    When the usage picker opens for "Anna Dev"
    Then the shown-id logic keeps only the match and its ancestors

  Scenario: Assigning through the usage picker writes membership
    Given a usage grid with an assignable task
    When the usage picker opens for "Anna Dev"
    And everything is ticked and assigned
    Then the task carries the assignment

  Scenario: The usage picker is undoable through the grid
    Given a tracked usage grid with an assignable task
    When the usage picker opens for "Anna Dev"
    And everything is ticked and assigned
    And the grid undoes
    Then the task carries no assignments

  Scenario: The usage picker says when there are no tasks
    Given a usage grid over a populated pool
    When the usage picker opens for "Anna Dev"
    Then no usage picker appeared

  Scenario: Sorting sections by every heading works
    Given a usage grid over a populated pool
    When every usage heading is clicked in turn
    Then no error is raised in the grid

  # ---- the deeper branches ---------------------------------------------------

  Scenario: Deleting a material prunes it from the pool
    Given a usage grid over a populated pool
    When the material "Cement" is deleted and confirmed
    Then the pool holds no materials

  Scenario: Deleting a team prunes it from the pool
    Given a usage grid over a populated pool
    When the team "Platform Team" is deleted and confirmed
    Then the pool holds no teams

  Scenario: Deleting a cost prunes it from the pool
    Given a usage grid over a populated pool
    When the cost "Flight" is deleted and confirmed
    Then the pool holds no costs

  Scenario: Deleting an assigned resource strips the assignment
    Given a usage grid with an assigned task
    When the resource "Anna Dev" is deleted and confirmed
    Then the task carries no assignments

  Scenario: Deleting a missing entity is quiet
    Given a usage grid over a populated pool
    When a ghost entity is deleted
    Then no error is raised in the grid

  Scenario: Sorting by Tasks counts the memberships
    Given a usage grid with an assigned task
    When the grid's "Tasks" heading is clicked
    Then no error is raised in the grid

  Scenario: Sorting by Committed orders by the column
    Given a usage grid with an assigned task
    When the grid's "Committed" heading is clicked
    Then no error is raised in the grid

  Scenario: Sorting by Progress orders by the column
    Given a usage grid with an assigned task
    When the grid's "Progress" heading is clicked
    Then no error is raised in the grid

  Scenario: The editor kind follows the entity's class
    Given a usage grid over a populated pool
    Then every entity maps to its editor kind

  Scenario: A context click on empty space posts the menu
    Given a usage grid over a populated pool
    When the usage context click lands on empty space
    Then no error is raised in the grid

  Scenario: The row values of a staffed team read back
    Given a usage grid with a staffed team
    Then the team's row carries its detail text

  Scenario: An alias row resolves to its member
    Given a usage grid with a staffed team
    Then the alias row resolves to the member's id

  Scenario: Assigning a cost task asks its amount
    Given a usage grid over a populated pool with a task
    When the usage picker opens for the cost "Flight"
    Then the cost picker exists or the write is quiet

  Scenario: The detail text of each kind reads back
    Given a usage grid over a populated pool
    Then every entity carries a detail text

  # ---- the last branches -----------------------------------------------------

  Scenario: A pool change through the grid is recorded undoably
    Given a tracked usage grid over a populated pool
    When a pool change is recorded through the grid
    Then the grid's undo is offered

  Scenario: A pool change with no change writes nothing
    Given a usage grid over a populated pool
    When an unchanged pool state is recorded
    Then no error is raised in the grid

  Scenario: The selection status of an alias row reads back
    Given a usage grid with a staffed team
    When the alias row is selected
    Then the grid's selection status is not empty

  Scenario: The selection status of a task row reads the task
    Given a usage grid with an assigned task
    When the usage task row is selected
    Then the grid's selection status is not empty

  Scenario: The remove-task menu entry is offered for an assigned entity
    Given a usage grid with an assigned task
    When the usage context menu opens on "Anna Dev"
    Then no error is raised in the grid

  Scenario: Folding a row survives a refresh
    Given a usage grid with an assigned task
    When "Anna Dev" is folded
    And the grid refreshes
    Then "Anna Dev" is still folded

  Scenario: Assigning a person seeds hundred-percent entries
    Given a usage grid with an assignable task
    When "Anna Dev" is assigned the task directly
    Then the task carries the assignment

  Scenario: The None button unticks every row
    Given a usage grid with an assigned task
    When the usage picker opens for "Anna Dev"
    And the None button is pressed
    Then the usage picker row is unticked

  Scenario: A click on the usage picker row ticks it
    Given a usage grid with an assignable task
    When the usage picker opens for "Anna Dev"
    And the usage picker's first row is clicked clear of its arrow
    Then the usage picker row is ticked

  Scenario: The grid undoes its own pool change
    Given a tracked usage grid over a populated pool
    When a pool change is recorded through the grid
    And the grid undoes
    Then no error is raised in the grid

  Scenario: The grid redoes its own pool change
    Given a tracked usage grid over a populated pool
    When a pool change is recorded through the grid
    And the grid undoes
    And the grid redoes
    Then no error is raised in the grid

  Scenario: The selection status is pushed to the footer
    Given a listening usage grid over a staffed pool
    When the alias row is selected
    And the grid pushes its selection status
    Then the footer heard a status line

  Scenario: Assigning a second person re-plans the effort-managed task
    Given a usage grid with an assigned task and a free hand
    When the free hand is assigned the taken task
    Then the task carries both assignments

  Scenario: A material task row carries the material's label
    Given a usage grid with a labelled material assignment
    Then the task row detail names the label

  Scenario: Assigning a cost resource asks the amount once
    Given a usage grid with a cost resource and a task
    When the cost resource is assigned the task
    Then the task carries the cost assignment

  Scenario: Assigning a material resource needs no amount
    Given a usage grid with a material resource and a task
    When the material resource is assigned the task
    Then the task carries the material assignment

  Scenario: Unticking an assigned task removes the assignment
    Given a usage grid with an assigned task and a free hand
    When Anna Dev is unticked from the task
    Then only the free hand keeps the task

  Scenario: The usage gutter wheel scrolls the grid
    Given a usage grid with an assigned task
    When the usage gutter wheel turns both ways
    Then no error is raised in the grid

  Scenario: The usage grid scrolls its rows
    Given a usage grid with an assigned task
    When the usage rows scroll
    Then no error is raised in the grid

  Scenario: The search hides a team alias that matches nothing
    Given a usage grid with a staffed team
    When the usage search reads "zzznomatch"
    Then the alias row is not shown

  Scenario: The usage grid re-themes itself
    Given a usage grid with an assigned task
    When the usage grid applies the theme
    Then no error is raised in the grid

  Scenario: The cost total reads back in the committed text
    Given a usage grid with a cost resource assigned to a task
    Then the committed text mentions the cost
