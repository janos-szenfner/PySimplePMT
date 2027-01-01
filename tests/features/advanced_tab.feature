Feature: Task Editor Advanced tab - deadline and constraint
  The Advanced tab carries a target deadline and a scheduling constraint.
  Both are stored on the task and drawn on the Gantt chart; a deadline the
  forecast finish overruns is flagged, and each constraint type has its own
  marker.

  @advanced
  Scenario: A new task is unconstrained with no deadline
    Given a new task
    Then its deadline is not set
    And its constraint type is "NA"
    And its constraint date is not set

  @advanced
  Scenario: The deadline and constraint survive save and load
    Given a task with a deadline and a Must Finish On constraint
    When it is written to a dict and read back
    Then the read-back deadline matches
    And the read-back constraint type is "MFO"
    And the read-back constraint date matches

  @advanced
  Scenario: An older task without the fields opens unconstrained
    Given a task dict written before the Advanced tab existed
    When it is read back
    Then its constraint type is "NA"
    And its deadline is not set

  @advanced
  Scenario: A constraint with no place for a date drops any stray one
    Given a task dict whose constraint is "ASAP" but carries a date
    When it is read back
    Then its constraint date is not set

  @advanced @needs_display
  Scenario: The constraint date is enabled only for a dated constraint
    Given an Advanced tab for a task
    Then the constraint date box is disabled
    When the constraint type is set to "Must Finish On"
    Then the constraint date box is enabled
    When the constraint type is set to "As Soon As Possible"
    Then the constraint date box is disabled

  @advanced @needs_display
  Scenario: A dated constraint with no date is refused on read
    Given an Advanced tab for a task
    When the constraint type is set to "Start No Earlier Than"
    And the constraint date is cleared
    Then reading the tab is refused

  @advanced @needs_display
  Scenario: Reset to N/A clears the deadline
    Given an Advanced tab for a task
    When a deadline is picked
    And the deadline is reset
    Then the tab reports no deadline

  @advanced @needs_display
  Scenario: A new task opens Fixed Units, effort-driven and editable
    Given an Advanced tab for a task
    Then the task type is "Fixed Units"
    And effort-driven is on
    And the effort-driven checkbox is enabled

  @advanced @needs_display
  Scenario: Fixed Work locks effort-driven on
    Given an Advanced tab for a task
    When the task type is set to "Fixed Work"
    Then effort-driven is on
    And the effort-driven checkbox is disabled

  @advanced @needs_display
  Scenario: Fixed Duration leaves effort-driven to the planner
    Given an Advanced tab for a task
    When the task type is set to "Fixed Work"
    And the task type is set to "Fixed Duration"
    Then the effort-driven checkbox is enabled

  @advanced @needs_display
  Scenario: The tab reports the chosen task type
    Given an Advanced tab for a task
    When the task type is set to "Fixed Duration"
    Then reading the tab reports task type "Fixed Duration"

  @advanced @needs_display
  Scenario: A milestone disables the effort fields
    Given an Advanced tab for a milestone
    Then the task type dropdown is disabled
    And the effort-driven checkbox is disabled

  @advanced @needs_display
  Scenario: A summary task disables the effort fields
    Given an Advanced tab for a summary task
    Then the task type dropdown is disabled
    And the effort-driven checkbox is disabled

  @advanced
  Scenario: A deadline the finish beats is drawn green, on track
    Given a chart task finishing before its deadline
    Then the deadline marker is green
    And the bar is not marked slipped

  @advanced
  Scenario: A deadline the finish overruns is drawn red and dashed
    Given a chart task finishing after its deadline
    Then the deadline marker is red
    And the deadline marker has a dashed guide line
    And the bar is marked slipped

  @advanced
  Scenario: A Must Finish On constraint shows a red lock marker
    Given a chart task with a "MFO" constraint
    Then there is a red lock marker

  @advanced
  Scenario: A Start No Earlier Than constraint shows a blue bracket
    Given a chart task with a "SNET" constraint
    Then there is a blue bracket marker

  Scenario: set_values reloads a fully dressed task
    Given an Advanced tab for a task
    When values are reloaded from a dressed task
    Then the deadline box shows the new deadline
    And the constraint dropdown shows the new constraint

  Scenario: set_values handles a bare task
    Given an Advanced tab for a task
    When values are reloaded from a bare task
    Then the deadline box is empty
    And the constraint dropdown shows the NA label

  Scenario: mark_mixed shows the various label
    Given an Advanced tab for a task
    When the tab is marked mixed
    Then the constraint dropdown shows the various label

  Scenario: revert_to_na clears the constraint
    Given an Advanced tab for a task
    When a constraint is set and then reverted
    Then the constraint dropdown shows the NA label
    And the constraint date box is empty

  Scenario: Blurring an impossible date restores the last good one
    Given an Advanced tab for a task
    When the deadline box is blurred with an impossible date
    Then the box returns to the last good text

  Scenario: Blurring a good date keeps it
    Given an Advanced tab for a task
    When the deadline box is blurred with a good date
    Then the box keeps the good date

  Scenario: Blurring an empty box is allowed
    Given an Advanced tab for a task
    When the deadline box is blurred empty
    Then no error is marked

  Scenario: The paint survives a dead entry
    Given an Advanced tab for a task
    Then painting a destroyed entry does not raise

  Scenario: The constraint conflict dialog keeps
    Given a conflict dialog with predecessors
    When keep is pressed
    Then the result is keep

  Scenario: The constraint conflict dialog removes
    Given a conflict dialog with predecessors
    When remove is pressed
    Then the result is remove

  Scenario: The constraint conflict dialog cancels on close
    Given a conflict dialog with predecessors
    When the dialog close is pressed
    Then the result is cancel

  Scenario: The constraint conflict dialog without predecessors
    Given a conflict dialog without predecessors
    Then it builds with no remove button

  Scenario: The constraint conflict ask roundtrip
    Given a conflict dialog with predecessors
    When ask is answered by a timer on the conflict dialog
    Then the conflict answer is keep

  Scenario: The effort conflict dialog builds and chooses
    Given an effort conflict dialog
    When an effort variable is chosen
    Then the effort result is that variable

  Scenario: The effort conflict dialog cancels
    Given an effort conflict dialog
    When the effort dialog is cancelled
    Then the effort result is None
