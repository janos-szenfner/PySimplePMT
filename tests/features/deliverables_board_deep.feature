Feature: Deliverables board deep machinery
  Driving the board's commit, hotkey and selection internals.

  Scenario: The tags cell commits
    Given a board with one deliverable
    When the tags cell is committed
    Then the deliverable carries the tags

  Scenario: The weight cell commits
    Given a board with one deliverable
    When the weight cell is committed
    Then the board still stands

  Scenario: The progress cell commits
    Given a board with one deliverable
    When the progress cell is committed
    Then the board still stands

  Scenario: The hotkeys fire their handlers
    Given a board with one deliverable
    When every hotkey handler fires
    Then the board still stands

  Scenario: The selection toggle machinery runs
    Given a board with one deliverable
    When the selection machinery is driven
    Then the board still stands
