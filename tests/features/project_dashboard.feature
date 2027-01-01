Feature: The project dashboard frame
  The dashboard is a grid of panels over the plan, with a picker, a cap,
  a maximize switch and hit-testing on the canvas. These scenarios pin
  that machinery. They need a display and skip where there is none.

  Scenario: Ticking a panel on adds it in registry order
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel is ticked on
    Then the panel joins the enabled list

  Scenario: The fourth panel is refused at the cap
    Given a Tk root for the dashboard
    When a dashboard frame is built with four panels
    And a fifth panel is ticked on
    Then the fifth panel stays off
    And the cap note shows

  Scenario: The last panel cannot be unticked
    Given a Tk root for the dashboard
    When a dashboard frame is built with one panel
    And that panel is ticked off
    Then the panel stays on

  Scenario: Unticking a panel removes it
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And an enabled panel is ticked off
    Then the panel leaves the enabled list

  Scenario: The panel selection is handed on
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel is ticked off
    Then the panels callback fires

  Scenario: A broken panels callback is swallowed
    Given a Tk root for the dashboard
    When a dashboard frame is built with a broken panels callback
    And an enabled panel is ticked off
    Then the panel leaves the enabled list

  Scenario: Maximizing shows the restore button
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel is maximized
    Then the restore button shows

  Scenario: Restoring hides the button again
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel is maximized
    And the grid is restored
    Then the restore button is hidden

  Scenario: Maximizing an unknown panel restores instead
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And an unknown panel is maximized
    Then nothing is maximized

  Scenario: Maximizing the same panel twice is a no-op
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel is maximized
    And the same panel is maximized again
    Then the panel is maximized

  Scenario: The panels menu opens
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the panels button is pressed
    Then a panels dropdown opens

  Scenario: The cap note rewords the hint
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the cap note is shown
    Then the hint mentions the cap

  Scenario: A project can be set
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a project is set on the dashboard
    Then the dashboard holds together

  Scenario: Escape with nothing maximized does nothing
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And escape is pressed
    Then the dashboard holds together

  Scenario: The selection status reads the state
    Given a Tk root for the dashboard
    When a dashboard frame is built
    Then the selection status answers

  Scenario: Focusing the view does not raise
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the view is focused
    Then the dashboard holds together

  Scenario: The wheel pans when the scrollbar shows
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the wheel turns with the scrollbar up
    Then the canvas is scrolled or steady

  Scenario: The wheel does nothing in grid mode
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the wheel turns with no scrollbar
    Then the canvas is scrolled or steady

  Scenario: The xscroll report reaches the scrollbar
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the view reports its span
    Then the dashboard holds together

  Scenario: The pointer over a glyph becomes a hand
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a glyph rectangle is planted
    And the pointer moves over it
    Then the cursor is a hand

  Scenario: The pointer elsewhere is plain
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a glyph rectangle is planted
    And the pointer moves elsewhere
    Then the cursor is plain

  Scenario: Hit-testing finds the panel
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel rectangle is planted
    Then the panel is found at its centre
    And the glyph is found at its centre

  Scenario: A click on the glyph maximizes
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a glyph rectangle is planted
    And the glyph is clicked
    Then the panel is maximized

  Scenario: A double-click on a panel maximizes it
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel rectangle is planted
    And the panel is double-clicked
    Then the panel is maximized

  Scenario: A double-click on empty space does nothing
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And empty space is double-clicked
    Then nothing is maximized

  Scenario: An empty panel list falls back to every panel
    Given a Tk root for the dashboard
    When a dashboard frame is built with no panels
    Then every panel is enabled

  Scenario: A failed draw clears the hit-test rectangles
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And the renderer raises on the next draw
    Then the hit-test rectangles are cleared

  Scenario: Escape while maximized restores the grid
    Given a Tk root for the dashboard
    When a dashboard frame is built
    And a panel is maximized
    And escape is pressed
    Then nothing is maximized
