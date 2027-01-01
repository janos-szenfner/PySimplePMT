Feature: The timeline frame
  The timeline is a canvas plus a style picker, redrawn from the plan.
  These scenarios pin its construction, the picker and the redraw
  machinery. They need a display and skip where there is none.

  Scenario: The frame builds with its header and canvas
    Given a Tk root for the timeline
    When a timeline frame is built
    Then the header and the canvas exist

  Scenario: An unknown style falls back to the default
    Given a Tk root for the timeline
    When a timeline frame is built with a bogus style
    Then the style is the default

  Scenario: The picker label names the style
    Given a Tk root for the timeline
    When a timeline frame is built
    Then the picker reads the style name

  Scenario: Changing the style renames the picker and reports
    Given a Tk root for the timeline
    When a timeline frame is built
    And another style is chosen
    Then the picker reads the new name
    And the change is reported

  Scenario: Choosing the same style is a no-op
    Given a Tk root for the timeline
    When a timeline frame is built
    And the current style is chosen again
    Then no change is reported

  Scenario: Choosing a bogus style is a no-op
    Given a Tk root for the timeline
    When a timeline frame is built
    And a bogus style is chosen
    Then no change is reported

  Scenario: The styles menu opens
    Given a Tk root for the timeline
    When a timeline frame is built
    And the style picker is pressed
    Then a styles dropdown opens

  Scenario: A project can be set and redrawn
    Given a Tk root for the timeline
    When a timeline frame is built
    And a project is set on it
    Then the frame holds together

  Scenario: A non-callable project source still works
    Given a Tk root for the timeline
    When a timeline frame is built with a plain project
    Then the frame holds together

  Scenario: The theme can be reapplied
    Given a Tk root for the timeline
    When a timeline frame is built
    And the theme is reapplied
    Then the frame holds together

  Scenario: A configure event schedules a redraw
    Given a Tk root for the timeline
    When a timeline frame is built
    And a real size arrives
    Then the redraw is scheduled or drawn

  Scenario: A broken change reporter does not kill the swap
    Given a Tk root for the timeline
    When a timeline frame is built with a broken reporter
    And another style is chosen
    Then the picker reads the new name

  Scenario: A broken drawing is swallowed
    Given a Tk root for the timeline
    When a timeline frame is built
    And the drawing raises
    Then the frame holds together
