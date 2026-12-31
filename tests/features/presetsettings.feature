Feature: The style presets settings tab
  The preset manager is pinned in preset_manager.feature; the settings
  tab that shows it was not. These scenarios pin the grid's rows, the
  locked built-ins, and what the actions do. They need a display and
  skip where there is none.

  Scenario: The grid lists every preset
    Given a Tk root and an isolated preset manager
    When the presets tab is built
    Then the grid shows a row per preset

  Scenario: A built-in row is locked, with no actions
    Given a Tk root and an isolated preset manager
    When the presets tab is built
    Then the built-in rows read locked
    And the built-in rows carry no Edit button

  Scenario: A custom row carries Edit and Delete
    Given a Tk root and an isolated preset manager
    And a custom preset "Mine"
    When the presets tab is built
    Then the custom row carries an Edit button
    And the custom row carries a Delete button

  Scenario: Delete removes the preset through the manager
    Given a Tk root and an isolated preset manager
    And a custom preset "Mine"
    When the presets tab is built
    And the custom row's Delete is pressed
    Then the manager holds no custom presets

  Scenario: Refresh redraws the grid after a change
    Given a Tk root and an isolated preset manager
    When the presets tab is built
    And a custom preset arrives afterwards
    Then the grid shows the new preset's row

  Scenario: A destroyed tab unsubscribes
    Given a Tk root and an isolated preset manager
    When the presets tab is built
    And the tab is destroyed
    Then the manager holds no refresh listener
