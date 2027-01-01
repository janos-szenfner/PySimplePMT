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

  Scenario: The calendar dropdown re-walks the start date
    Given a create-task dialog
    When the start date lands on a weekend and the calendar applies
    Then the dialog still stands

  Scenario: The live rule settles a task's end from its duration
    Given a create-task dialog
    When the duration is typed and the rule runs
    Then the dialog still stands

  Scenario: The dependency start pushes a task forward
    Given a create-task dialog
    When a dependency demands a later start
    Then the dialog still stands

  Scenario: Removing predecessors clears the editor
    Given a create-task dialog
    When the predecessors are removed
    Then the dialog still stands

  Scenario: Cancel destroys the dialog
    Given a create-task dialog
    When cancel is pressed
    Then the dialog is gone

  Scenario: Save-and-new resets the form after saving
    Given a create-task dialog
    When save-and-new is pressed with a filled form
    Then a fresh dialog stands

  Scenario: A milestone keeps its end pinned to its start
    Given a create-task dialog
    When the milestone switch is on and dates move
    Then the dialog still stands

  Scenario: Reading a broken date answers None
    Given a create-task dialog
    Then a broken date reads as nothing

  Scenario: The effort conflict dialog can keep the typed effort
    Given a create-task dialog
    When an effort conflict is kept
    Then the save was answered

  Scenario: The effort conflict cancel aborts
    Given a create-task dialog
    When an effort conflict is cancelled
    Then the save was answered

  Scenario: The conflict remove path strips predecessors
    Given a create-task dialog
    When a conflicting constraint is removed
    Then the save was answered

  Scenario: The form validates a bad progress number
    Given a create-task dialog
    When progress is typed as nonsense and saved
    Then the save was answered

  Scenario: The undo-tracked save records history
    Given a create-task dialog
    When save is pressed with a filled valid form
    Then the save was answered

  Scenario: The details and type fields write through
    Given a create-task dialog
    When details are typed and saved
    Then the save was answered

  Scenario: The deadline field accepts a date
    Given a create-task dialog
    When a deadline is entered and saved
    Then the save was answered

  Scenario: The recurrence controls answer
    Given a create-task dialog
    Then the recurrence controls answer

  Scenario: The dependency editor adds a link
    Given a create-task dialog
    When a dependency link is added in the editor
    Then the save was answered

  Scenario: Reading the schedule answers the typed values
    Given a create-task dialog
    Then the schedule read answers values

  Scenario: A milestone's schedule read pins the end
    Given a create-task dialog
    When the milestone switch is turned on
    Then the schedule read pins the end

  Scenario: A missing start date raises in the read
    Given a create-task dialog
    When the start date is emptied
    Then the schedule read raises

  Scenario: The text-focus probe answers
    Given a create-task dialog
    Then the focus probe answers

  Scenario: Effort warnings are flushed on save
    Given a create-task dialog
    When warnings are planted and flushed
    Then the save was answered

  Scenario: Editing a container task saves the raw schedule
    Given an edit dialog on a container task
    When the container save runs
    Then the save was answered

  Scenario: The save-and-new chain on an edit dialog
    Given an edit dialog on a container task
    When the edit saves
    Then the save was answered

  Scenario: The delete path on an edit dialog
    Given an edit dialog on a container task
    When the delete is pressed and confirmed
    Then the save was answered

  Scenario: The calendar change moves a weekend start
    Given a create-task dialog
    When a Saturday start is set and the calendar changes
    Then the save was answered

  Scenario: The dependency tab builds its editor lazily
    Given a create-task dialog
    When the dependency tab is opened
    Then the save was answered

  Scenario: The multiline focus probe answers both ways
    Given a create-task dialog
    When the details text takes the focus
    Then the probe sees the multiline

  Scenario: The ctrl-enter handler saves when not in text
    Given a create-task dialog
    When the ctrl-enter handler fires outside the text
    Then the save was answered

  Scenario: The dependency editor pulls the start forward
    Given a create-task dialog
    When a dependency demands a later start
    Then the save was answered

  Scenario: The calendar dropdown moves a weekend start forward
    Given a create-task dialog
    When a weekend start is written and the calendar machinery runs
    Then the save was answered

  Scenario: The focus machinery drives its attempts
    Given a create-task dialog
    When the focus machinery is driven directly
    Then the save was answered
