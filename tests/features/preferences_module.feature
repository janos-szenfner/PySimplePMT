Feature: The application preferences file
  Settings.json read-modify-write for the calendar library and the
  baseline slot labels. Pure logic - no display needed.

  Scenario: A missing file reads as empty defaults
    Given a temporary settings directory
    Then the calendar library is the presets
    And the baseline slot preferences are empty

  Scenario: A damaged file reads as empty
    Given a temporary settings directory
    When the settings file is filled with junk
    Then the calendar library is the presets

  Scenario: A non-object file reads as empty
    Given a temporary settings directory
    When the settings file holds a list
    Then the calendar library is the presets

  Scenario: Saving calendars writes them into the file
    Given a temporary settings directory
    When the calendar library is saved
    Then the file carries the calendars key
    And loading them back answers the same library

  Scenario: Saving one key keeps the others
    Given a temporary settings directory
    When the calendar library is saved
    And baseline preferences are saved on top
    Then the file still carries the calendars key

  Scenario: Malformed calendars read as empty
    Given a temporary settings directory
    When the calendars key holds junk
    Then the calendar library is empty

  Scenario: Baseline slots round trip
    Given a temporary settings directory
    When baseline preferences are saved on top
    Then loading them answers the same entries

  Scenario: Bad slot keys are dropped on load
    Given a temporary settings directory
    When the slots key carries bad entries
    Then only the good slots load

  Scenario: Applying preferences overlays the manager
    Given a temporary settings directory
    When preferences are applied to a baseline manager
    Then the slot carries the stored name and colour

  Scenario: Applying to no manager answers False
    Given a temporary settings directory
    Then applying to nothing answers False

  Scenario: An empty application answers False
    Given a temporary settings directory
    Then applying empty preferences answers False
