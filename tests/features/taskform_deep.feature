Feature: The task form internals
  Schedule settling, milestone toggling, field states and the save
  chain, driven directly on a constructed dialog. Needs a display.

  Scenario: The template and seed answers
    Given a create-task dialog
    Then the template and seeds answer their kinds

  Scenario: Toggling a task to milestone zeroes the duration
    Given a create-task dialog
    When the milestone box is ticked
    Then the duration reads zero
    And the end date follows the start

  Scenario: Toggling back to task restores a length
    Given a create-task dialog
    When the milestone box is ticked and unticked
    Then the duration reads one again

  Scenario: Typing a zero length ticks the milestone box
    Given a create-task dialog
    When zero days are typed into the duration
    Then the milestone box is ticked

  Scenario: Typing a length unticks the milestone box
    Given a create-task dialog
    When the milestone box is ticked
    And one day is typed into the duration
    Then the milestone box is unticked

  Scenario: Reading dates answers None for junk
    Given a create-task dialog
    Then the date reader behaves on empty and junk

  Scenario: Field states repaint on type change
    Given a create-task dialog
    Then updating the field states does not raise

  Scenario: Save with a broken date is refused
    Given a create-task dialog
    When save is pressed with a broken date
    Then the dialog still stands

  Scenario: Save with a name writes the task
    Given a create-task dialog
    When a name is entered and save pressed
    Then the task was written

  Scenario: Save and new resets the form
    Given a create-task dialog
    When a name is entered and save-and-new pressed
    Then the form is ready for another

  Scenario: A constraint conflict keep saves anyway
    Given a create-task dialog
    When a conflicting constraint is kept
    Then the save went through

  Scenario: A constraint conflict cancel aborts the save
    Given a create-task dialog
    When a conflicting constraint is cancelled
    Then nothing was written

  Scenario: The constraint check passes with no conflict
    Given a create-task dialog
    Then the constraint check passes cleanly

  Scenario: Cancel closes without writing
    Given a create-task dialog
    When cancel is pressed
    Then nothing was written
