Feature: The application log window
  The log window shows the records utils/log.py collects. These scenarios
  pin its construction, filtering, refreshing and actions. They need a
  display and skip where there is none.

  Scenario: The window builds with its controls
    Given a Tk root for the log window
    When the log window is shown
    Then the level menu and the buttons exist

  Scenario: Showing it twice raises the same window
    Given a Tk root for the log window
    When the log window is shown
    And the log window is shown again
    Then both log windows are the same

  Scenario: Picking a level refilters the view
    Given a Tk root for the log window
    When the log window is shown
    And the Error level is picked
    Then the filter is error-only

  Scenario: Toggling auto-refresh off cancels the timer
    Given a Tk root for the log window
    When the log window is shown
    And auto-refresh is switched off
    Then no refresh is queued

  Scenario: Toggling auto-refresh on again queues one timer
    Given a Tk root for the log window
    When the log window is shown
    And auto-refresh is switched off
    And auto-refresh is switched on
    Then exactly one refresh is queued

  Scenario: A tick refreshes and requeues
    Given a Tk root for the log window
    When the log window is shown
    And a tick fires
    Then the view is still live

  Scenario: Refreshing redraws when the log grows
    Given a Tk root for the log window
    When the log window is shown
    And a new record is logged
    And the log view refreshes
    Then the new record shows

  Scenario: The status line counts the records
    Given a Tk root for the log window
    When the log window is shown
    Then the status line mentions entries

  Scenario: Copy puts the log on the clipboard
    Given a Tk root for the log window
    When the log window is shown
    And the copy is pressed
    Then the clipboard holds the log

  Scenario: Save As writes the log out
    Given a Tk root for the log window
    When the log window is shown
    And the save is answered with a path
    Then the log file is written

  Scenario: Save As cancelled does nothing
    Given a Tk root for the log window
    When the log window is shown
    And the save is cancelled
    Then no log file is written

  Scenario: A failing save reports the error
    Given a Tk root for the log window
    When the log window is shown
    And the save is answered but the write fails
    Then the failure is reported

  Scenario: Clear confirmed empties the view
    Given a Tk root for the log window
    When the log window is shown
    And the clear is confirmed
    Then the log buffer is empty

  Scenario: Clear declined keeps the records
    Given a Tk root for the log window
    When the log window is shown
    And the clear is declined
    Then the log buffer is untouched

  Scenario: Closing cancels the refresh timer
    Given a Tk root for the log window
    When the log window is shown
    And the window close is pressed
    Then the instance slot is free
