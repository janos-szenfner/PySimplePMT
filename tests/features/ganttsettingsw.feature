Feature: The Gantt chart settings dialog
  The dialog edits the chart's colours, font and theme. These scenarios
  pin its construction, the apply round-trip, the theme preview and the
  pickers. They need a display and skip where there is none.

  Scenario: The dialog builds on the chart's current settings
    Given a Tk root for the chart settings
    When the settings dialog is built
    Then the entries show the chart's colours

  Scenario: Apply writes the entries back to the chart
    Given a Tk root for the chart settings
    When the settings dialog is built
    And a colour is edited and applied
    Then the chart carries the new colour
    And the chart is redrawn
    And the callback receives the settings
    And the dialog is gone

  Scenario: Apply without a callback still works
    Given a Tk root for the chart settings
    When the settings dialog is built without a callback
    And the settings are applied
    Then the dialog is gone

  Scenario: Reset restores the defaults
    Given a Tk root for the chart settings
    When the settings dialog is built
    And the reset is pressed
    Then the theme reads Default

  Scenario: Cancel closes without applying
    Given a Tk root for the chart settings
    When the settings dialog is built
    And the cancel is pressed
    Then the dialog is gone
    And the chart is unchanged

  Scenario: Choosing a theme fills the colour entries
    Given a Tk root for the chart settings
    When the settings dialog is built
    And a different theme is chosen
    Then the entries take the theme's colours

  Scenario: The theme preview paints on open
    Given a Tk root for the chart settings
    When the settings dialog is built
    Then the preview has a colour

  Scenario: The task colour picker writes the choice
    Given a Tk root for the chart settings
    When the settings dialog is built
    And the task colour picker answers a colour
    Then the task entry holds it

  Scenario: A cancelled picker changes nothing
    Given a Tk root for the chart settings
    When the settings dialog is built
    And the task colour picker is cancelled
    Then the task entry is unchanged

  Scenario: The font slider updates its label
    Given a Tk root for the chart settings
    When the settings dialog is built
    And the font slider moves
    Then the font label follows

  Scenario: Every colour picker writes its choice
    Given a Tk root for the chart settings
    When the settings dialog is built
    And every picker answers a colour
    Then every entry holds its colour

  Scenario: The real picker asks the platform
    Given a Tk root for the chart settings
    When the settings dialog is built
    And the platform chooser answers a colour
    Then the chosen colour comes back
