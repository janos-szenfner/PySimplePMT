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

  Scenario: Add opens the editor with a fresh seed
    Given a Tk root and an isolated preset manager
    When the presets tab is built
    And the add button is pressed
    Then an editor dialog opens with the default seed

  Scenario: Edit opens the editor seeded from the preset
    Given a Tk root and an isolated preset manager
    And a custom preset "Mine"
    When the presets tab is built
    And the custom row's Edit is pressed
    Then the editor is seeded with "Mine"

  Scenario: Saving the editor hands the fields back
    Given a Tk root and an isolated preset manager
    When an editor dialog is built directly
    And the save is pressed with a name typed
    Then the save callback receives the fields

  Scenario: Empty fields fall back to defaults on save
    Given a Tk root and an isolated preset manager
    When an editor dialog is built directly
    And the save is pressed with everything empty
    Then the callback receives the fallback values

  Scenario: A failing save still closes the dialog
    Given a Tk root and an isolated preset manager
    When an editor dialog is built directly
    And the save callback raises
    Then the dialog closes anyway

  Scenario: Flicking a switch repaints the preview
    Given a Tk root and an isolated preset manager
    When an editor dialog is built directly
    And the bold switch is flicked
    Then the preview font is bold

  Scenario: The seed preset is a plain custom
    Given a Tk root and an isolated preset manager
    When the seed preset is asked for
    Then it is a custom with a badge and a fill
