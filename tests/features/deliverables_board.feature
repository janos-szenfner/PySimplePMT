Feature: The deliverables board's rows answer to what is typed and clicked
  The columns, copy-paste, editors and task picker are pinned in
  tests/test_deliverables_board.py; the filtering, the gutter marks,
  the health chip and the cell editing were not. These scenarios pin
  them. They need a display and skip where there is none.

  # ---- filtering ---------------------------------------------------------

  Scenario: Typing in the search narrows the visible rows
    Given a board with deliverables "Alpha" and "Beta"
    When the search is set to "alp"
    Then only "Alpha" is visible

  Scenario: The search matches caselessly
    Given a board with deliverables "Alpha" and "Beta"
    When the search is set to "ALPHA"
    Then only "Alpha" is visible

  Scenario: Clearing the search brings every row back
    Given a board with deliverables "Alpha" and "Beta"
    When the search is set to "alp"
    And the search is cleared
    Then both rows are visible

  Scenario: The status filter keeps only its own rows
    Given a board with a done deliverable and a started one
    When the status filter is set to "Done"
    Then only the done row is visible

  Scenario: A matching child keeps its parent visible
    Given a board with a parent "Phase" and its child "Alpha"
    When the search is set to "alpha"
    Then both rows are visible

  # ---- the gutter marks -----------------------------------------------------

  Scenario: A gutter click marks the row
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    Then "Alpha" is marked

  Scenario: A second click unmarks
    Given a board with deliverables "Alpha" and "Beta"
    When the gutter of "Alpha" is clicked
    And the gutter of "Alpha" is clicked
    Then nothing is marked

  # ---- the health chip --------------------------------------------------------

  Scenario: The chip counts the rows by health
    Given a board with a done deliverable and an overdue one
    Then the health chip mentions the count

  # ---- cell editing -------------------------------------------------------------

  Scenario: Editing a name cell writes the new name
    Given a board with deliverables "Alpha" and "Beta"
    When the name cell of "Alpha" is edited to "Alpine"
    Then the deliverable is named "Alpine"

  Scenario: Closing the editor without committing keeps the old value
    Given a board with deliverables "Alpha" and "Beta"
    When the name cell of "Alpha" is opened and abandoned
    Then the deliverable is named "Alpha"
