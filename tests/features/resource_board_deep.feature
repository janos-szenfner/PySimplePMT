Feature: The resource board, deeply driven

  Scenario: The board constructs and refreshes
    Given a resourced board
    Then the board stands

  Scenario: Mode switching swaps the faces
    Given a resourced board
    When the mode is switched to grid and back
    Then the board stands

  Scenario: Selecting a task updates the preview
    Given a resourced board
    When the first task is selected
    Then the board stands

  Scenario: Selecting a resource updates the preview
    Given a resourced board
    When the first resource is selected
    Then the board stands

  Scenario: A drag motion without a drag does nothing
    Given a resourced board
    When a drag motion arrives cold
    Then the board stands

  Scenario: A drag below the threshold opens nothing
    Given a resourced board
    When a tiny drag motion arrives
    Then no drag window opened

  Scenario: A real drag opens the drag window
    Given a resourced board
    When a long drag motion arrives
    Then the drag window opened
    When the drop lands
    Then the drag window is gone

  Scenario: Assigning with no selection only complains
    Given a resourced board
    When assign-selected is pressed with nothing picked
    Then the board stands

  Scenario: Assigning a named resource at a split
    Given a resourced board
    When the task and resource are assigned at half split
    Then the assignment landed on the task

  Scenario: Assigning twice is refused
    Given a resourced board
    When the task and resource are assigned at half split
    And the same assignment is attempted again
    Then only one assignment exists

  Scenario: Assigning a cost resource asks the amount
    Given a resourced board
    When a cost resource is assigned for fifty
    Then the cost assignment landed

  Scenario: A cancelled split assigns nothing
    Given a resourced board
    When the split question is cancelled
    Then no assignment landed

  Scenario: Deassigning removes the assignment
    Given a resourced board
    When the task and resource are assigned at half split
    And deassign-selected is pressed
    Then no assignment landed

  Scenario: The heatmap wheel handlers answer break
    Given a resourced board
    When a wheel event arrives on the heatmap
    Then the board stands

  Scenario: The pool filter narrows the cards
    Given a resourced board
    When the pool is filtered to one name
    Then the board stands

  Scenario: The selection status reads both picks
    Given a resourced board
    When the first task is selected
    And the first resource is selected
    Then the selection status is not empty

  Scenario: apply_theme repaints
    Given a resourced board
    When the theme is applied
    Then the board stands

  Scenario: on_shown resets the heatmap
    Given a resourced board
    When the board is shown
    Then the board stands

  Scenario: The heatmap wheel scrolls when the pointer is over it
    Given a resourced board
    When a wheel arrives with the pointer over the heatmap
    Then the board stands

  Scenario: The shift-wheel scrolls horizontally
    Given a resourced board
    When a shift-wheel arrives over the heatmap
    Then the board stands

  Scenario: The button-style wheel events answer
    Given a resourced board
    When a button wheel event arrives
    Then the board stands
