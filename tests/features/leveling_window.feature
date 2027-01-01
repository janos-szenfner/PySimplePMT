Feature: The levelling preview window
  The summary line, the two tables, Apply and the single-window reuse.

  Scenario: A full run fills both tables
    Given a levelling window over a full plan
    Then the moves table has rows
    And the unresolved table has rows
    And the summary mentions slipping and skipping

  Scenario: A clean plan says there is nothing to level
    Given a levelling window over a clean plan
    Then the summary says nothing to level

  Scenario: An unchanged finish reads unchanged
    Given a levelling window over a tidy plan
    Then the summary says the finish is unchanged

  Scenario: Apply hands the plan to the callback
    Given a levelling window over a full plan
    When apply is pressed
    Then the callback received the plan
    And the window is gone

  Scenario: Reopening reuses the open window
    Given a levelling window over a full plan
    When the preview is opened again
    Then it is the same window

  Scenario: The gave-up note shows
    Given a levelling window over a capped plan
    Then the summary mentions the pass cap

  Scenario: Destroying forgets the open window
    Given a levelling window over a full plan
    When the window is destroyed
    Then no open window is remembered
