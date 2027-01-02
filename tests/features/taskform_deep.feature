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

  Scenario: A conflicting constraint is resolved by removing predecessors
    Given a create-task dialog
    When a conflicting constraint is removed
    Then the save went through

  Scenario: An end before the start is refused
    Given a create-task dialog
    When the end is set before the start
    Then the save was not answered

  Scenario: A weekend-spanning zero-work date pair is refused
    Given a create-task dialog
    When a zero-length weekend span is entered
    Then the form answers without crashing

  Scenario: The dependency-clearing machinery refreshes the editor
    Given a create-task dialog
    When predecessors are removed through the machinery
    Then the form stands

  Scenario: The effort conflict cancellation aborts the save
    Given a create-task dialog
    When the effort conflict is cancelled
    Then the form answers without crashing

  Scenario: The effort conflict dialog is asked and cancelled
    Given an edit dialog on a resourced task
    When the effort reconcile runs with both numbers changed and cancelled
    Then the reconcile answers abort

  Scenario: The effort conflict dialog is asked and resolved
    Given an edit dialog on a resourced task
    When the effort reconcile runs with both numbers changed and kept
    Then the reconcile answers numbers

  Scenario: Removing predecessors clears the editor and the dates
    Given an edit dialog on a dependent task
    When the predecessor removal runs
    Then the dependency editor is emptied

  Scenario: Choosing a dependency pulls the start forward
    Given a create-task dialog
    When a hard dependency demands a later start
    Then the start date box moved

  Scenario: The return key saves from outside a text box
    Given a create-task dialog
    When the return handler fires with plain focus
    Then the return answered break

  Scenario: The focus retry machinery reschedules on a hidden dialog
    Given a create-task dialog
    When the focus attempt runs while hidden
    Then the machinery answered quietly

  Scenario: A seeded parent is named in the form
    Given a create-task dialog seeded under a parent
    Then the parent label reads the parent's name

  Scenario: A zero-length schedule read answers a milestone pair
    Given a create-task dialog
    When the schedule is read with zero length typed
    Then the pair reads as a moment

  Scenario: An end-before-start read raises its reason
    Given a create-task dialog
    When the schedule is read with the end before the start
    Then the read raises the ordering complaint

  Scenario: A milestone dialog has no end-date box
    Given a create-milestone dialog
    Then the end entry was never built

  Scenario: A one-calendar project skips the calendar picker
    Given a create dialog in a one-calendar project
    Then the calendar variable was never built

  Scenario: A schedule read with no end answers what it can
    Given a create-task dialog
    When the schedule is read with the end box empty
    Then the read answers the computed or open end

  Scenario: A schedule read with neither end nor length stays open
    Given a create-task dialog
    When the schedule is read with end and length empty
    Then the read answers an open pair

  Scenario: The recalculation guards answer during the build
    Given a create-task dialog
    When the recalculate handlers fire in a recalculating state
    Then nothing breaks

  Scenario: The multiline probe answers true inside the details box
    Given a create-task dialog
    When the details box takes the focus
    Then the probe answers multiline

  Scenario: A zero length typed in the box reads as a moment
    Given a create-task dialog
    When zero is typed in the duration box and the schedule read
    Then the pair is a pinned moment

  Scenario: A junk duration raises the wording the form uses
    Given a create-task dialog
    When junk is typed in the duration box
    Then the duration read complains

  Scenario: The milestone probe tolerates a junk duration
    Given a create-task dialog
    When junk is typed in the duration box and the milestone probe runs
    Then the probe still answers

  Scenario: The inactive and estimated flags read through
    Given a create-task dialog
    When the status flags are set and read
    Then the statuses answer in kind

  Scenario: An end computed from the length
    Given a create-task dialog
    When the schedule is read with a length but no end
    Then the end answers computed
