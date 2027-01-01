Feature: The board redraw mixin
  The dashboard and the timeline share their resize-and-redraw skeleton.
  These scenarios pin the debounce, the size fallbacks and the skip
  paths, driving a real subclass. They need a display.

  Scenario: A big-enough canvas draws its content
    Given a Tk root for the board mixin
    When a timeline frame is built for it
    And a big size is planted and refreshed
    Then the content draw ran

  Scenario: A too-small canvas skips the draw
    Given a Tk root for the board mixin
    When a timeline frame is built for it
    And a tiny size is planted and refreshed
    Then the content draw did not run

  Scenario: A stray pixel does not schedule a redraw
    Given a Tk root for the board mixin
    When a timeline frame is built for it
    And the same size arrives twice
    Then only one redraw is pending at most

  Scenario: A second configure while one is pending is skipped
    Given a Tk root for the board mixin
    When a timeline frame is built for it
    And two configures arrive before the idle
    Then the redraw stays pending once

  Scenario: The size falls back to the last configure
    Given a Tk root for the board mixin
    When a timeline frame is built for it
    And a configure size is planted
    Then the size answers the planted size

  Scenario: Redrawing a torn-down canvas is a no-op
    Given a Tk root for the board mixin
    When a timeline frame is built for it
    And the canvas is destroyed and redrawn
    Then nothing is drawn and nothing raises
