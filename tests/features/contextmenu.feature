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

  Scenario: Move hands the chosen rows to the handler
    Given a context menu over a stub tree
    When a move is invoked for two rows
    Then the move handler receives both

  Scenario: A failing move is swallowed
    Given a context menu over a stub tree
    When a move is invoked with a broken handler
    Then nothing propagates

  Scenario: Indent calls the indent handler
    Given a context menu over a stub tree
    When an indent is invoked
    Then the indent handler ran

  Scenario: Level without a handler does nothing
    Given a context menu without handlers
    When an indent is invoked
    Then nothing happens

  Scenario: Create hands the type and the row over
    Given a context menu over a stub tree
    When a create is invoked for a milestone
    Then the create handler receives both

  Scenario: Undo and redo call their handlers
    Given a context menu over a stub tree
    When undo and redo are invoked
    Then both handlers ran

  Scenario: Edit hands the clicked row over
    Given a context menu over a stub tree
    When an edit is invoked for a row
    Then the edit handler receives it

  Scenario: Delete uses the selection with the clicked row
    Given a context menu over a stub tree
    When a delete is invoked for a row
    Then the delete handler receives the row

  Scenario: Timeline uses the selection too
    Given a context menu over a stub tree
    When a timeline add is invoked
    Then the timeline handler receives the rows

  Scenario: Copy and cut hand the rows over
    Given a context menu over a stub tree
    When copy and cut are invoked
    Then both clipboard handlers ran

  Scenario: Paste at a row calls the paste handler
    Given a context menu over a stub tree
    When a paste is invoked at a row
    Then the paste handler ran

  Scenario: After-menu defers to the idle queue
    Given a context menu over a stub tree
    When an action goes through after-menu
    Then it is scheduled not run

  Scenario: After-menu on a dead tree runs directly
    Given a context menu over a dead tree
    When an action goes through after-menu
    Then it runs right away

  Scenario: Showing the menu posts it over the row
    Given a Tk root and a plan of three rows
    When the menu is shown over the middle row
    Then a menu is posted
    And the middle row is selected

  Scenario: Showing over empty space clears the selection
    Given a Tk root and a plan of three rows
    And the first two rows are selected
    When the menu is shown over the empty space
    Then a menu is posted

  Scenario: Showing without a project does nothing
    Given a Tk root and a plan of three rows
    When the menu is shown with no project
    Then no menu is posted

  Scenario: Focus lost with no menu is a no-op
    Given a context menu over a stub tree
    When focus is lost with no menu up
    Then nothing happens

  Scenario: Focus inside the menu keeps it posted
    Given a context menu over a stub tree
    When the focus check finds a widget inside
    Then the menu stays posted

  Scenario: Focus outside the menu unposts it
    Given a context menu over a stub tree
    When the focus check finds a widget outside
    Then the menu is unposted

  Scenario: The inside-menu path comparison
    Given a context menu over a stub tree
    When menu paths are compared
    Then submenus count and siblings do not

  Scenario: Every broken handler is swallowed
    Given a context menu over a stub tree
    When every invoke runs with broken handlers
    Then nothing propagates

  Scenario: Paste inside hands the flag over
    Given a context menu over a stub tree
    When a paste-inside is invoked at a row
    Then the paste handler gets the inside flag

  Scenario: The paste-acceptance check reads the task
    Given a context menu over a stub tree
    When the paste acceptance is asked for a missing task
    Then the answer is no

  Scenario: Focus lost defers the decision
    Given a context menu over a stub tree
    When focus is lost with a live menu
    Then the decision is scheduled

  Scenario: Focus lost on a dead menu unposts directly
    Given a context menu over a stub tree
    When focus is lost with a dead menu
    Then the unpost runs right away

  Scenario: Unposting a dead menu is swallowed
    Given a context menu over a stub tree
    When the menu unpost raises
    Then nothing propagates

  Scenario: Invokes without handlers are all no-ops
    Given a context menu without handlers
    When every invoke runs without handlers
    Then nothing happens

  Scenario: Paste acceptance for a container task
    Given a Tk root and a plan of three rows
    When paste acceptance is asked for a real row
    Then the answer reflects the task type

  Scenario: The focus question tolerates an unknown window
    Given a context menu over a stub tree
    When focus_get raises for an unknown window
    Then the menu is unposted
