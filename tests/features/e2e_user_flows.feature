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
