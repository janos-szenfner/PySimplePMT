Feature: The right-click menu reads the row it was opened on
  The clipboard service and the reordering logic are pinned in
  tests/test_copypastecut.py and tests/test_task_reordering_ui.py; the
  menu itself - what it offers, what it greys out, and where a choice
  lands - had no test. These scenarios pin the menu's own behaviour.
  They need a display and skip where there is none.

  # ---- what the move entries know about the row's position -----------------

  Scenario: The first row cannot move up
    Given a Tk root and a plan of three rows
    When the menu is built for the first row
    Then the "Move up" entry is disabled
    And the "Move to top" entry is disabled
    And the "Move down" entry is enabled
    And the "Move to bottom" entry is enabled

  Scenario: The last row cannot move down
    Given a Tk root and a plan of three rows
    When the menu is built for the last row
    Then the "Move down" entry is disabled
    And the "Move to bottom" entry is disabled
    And the "Move up" entry is enabled
    And the "Move to top" entry is enabled

  Scenario: A middle row can move either way
    Given a Tk root and a plan of three rows
    When the menu is built for the middle row
    Then the "Move up" entry is enabled
    And the "Move down" entry is enabled

  # ---- the empty space below the rows ---------------------------------------

  Scenario: Empty space greys what needs a task
    Given a Tk root and a plan of three rows
    When the menu is built for the empty space
    Then the "Move up" entry is disabled
    And the "Indent" entry is disabled
    And the "Edit" entry is disabled
    And the "Delete" entry is disabled

  Scenario: Empty space keeps create alive
    Given a Tk root and a plan of three rows
    When the menu is built for the empty space
    Then the "Create" cascade exists
    And the "Undo" entry exists

  # ---- entries whose wiring is optional --------------------------------------

  Scenario: A missing indent callback greys the entry
    Given a Tk root and a plan of three rows
    And the menu has no indent wiring
    When the menu is built for the middle row
    Then the "Indent" entry is disabled

  Scenario: Undo follows its can-callback
    Given a Tk root and a plan of three rows
    And undo is reported impossible
    When the menu is built for the middle row
    Then the "Undo" entry is disabled

  Scenario: Undo lights up when possible
    Given a Tk root and a plan of three rows
    And undo is reported possible
    When the menu is built for the middle row
    Then the "Undo" entry is enabled

  # ---- where a choice lands ----------------------------------------------------

  Scenario: Choosing move up reports the row and the target
    Given a Tk root and a plan of three rows
    When the menu is built for the middle row
    And the "Move up" entry is chosen
    Then the move was reported for the middle row as "up"

  Scenario: Choosing indent reports the row
    Given a Tk root and a plan of three rows
    When the menu is built for the middle row
    And the "Indent" entry is chosen
    Then the indent was reported for the middle row

  # ---- the selection an action acts on -------------------------------------------

  Scenario: A clicked row outside the selection collapses it
    Given a Tk root and a plan of three rows
    And the first two rows are selected
    When the menu is built for the last row
    And the "Move up" entry is chosen
    Then the move was reported for the last row only

  Scenario: A clicked row inside the selection keeps it
    Given a Tk root and a plan of three rows
    And the first two rows are selected
    When the menu is built for the first row
    And the "Move down" entry is chosen
    Then the move was reported for both selected rows
