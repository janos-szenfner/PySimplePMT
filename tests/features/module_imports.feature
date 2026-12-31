Feature: Every production module imports cleanly
  A module nobody opens during a test run can ship with a broken import
  and nobody notices until a user opens that window. The export pipeline
  broke exactly this way in v1.72.8's first build: an import dropped in
  a refactor, caught only by luck of which suite ran. These scenarios
  walk the whole gantt_app package and import every module by name, the
  way the application eventually does. Nothing here needs a display.

  Scenario: The core modules import
    When the "core" package is walked and imported
    Then every module imported without error
    And the walk found some modules

  Scenario: The view modules import
    When the "views" package is walked and imported
    Then every module imported without error
    And the walk found some modules

  Scenario: The utility modules import
    When the "utils" package is walked and imported
    Then every module imported without error
    And the walk found some modules

  Scenario: The walk covers the whole package
    When the whole package is walked and imported
    Then every module imported without error
    And the walk reached at least 80 modules
