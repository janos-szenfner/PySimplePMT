Feature: The dependency editor rows, deeply driven
  Remove, cycle and edit gestures on the link rows, plus the photo-icon
  fallback paths. Needs a display.

  Scenario: Removing a selected link drops it
    Given an editor with two links
    When the first row is selected and removed
    Then one link remains

  Scenario: Removing with no selection does nothing
    Given an editor with two links
    When remove is pressed with nothing selected
    Then both links remain

  Scenario: Cycling a type steps it forward
    Given an editor with two links
    When the first row's type is cycled
    Then the type moved to the next one

  Scenario: Cycling past the last type wraps round
    Given an editor with two links
    When the type is cycled through the whole ring
    Then the type is back where it started

  Scenario: Cycling hardness flips it
    Given an editor with two links
    When the first row's hardness is cycled
    Then the hardness flipped

  Scenario: Editing a row cycles its type
    Given an editor with two links
    When the first row is edited
    Then the type moved to the next one

  Scenario: Cycling with no selection does nothing
    Given an editor with two links
    When type and hardness are cycled with nothing selected
    Then nothing changed

  Scenario: get_links answers Dependency objects
    Given an editor with two links
    Then the links come back as dependencies

  Scenario: The lag reader survives junk
    Given an editor with two links
    Then junk and blank lags read as zero

  Scenario: required_start_date answers for linked rows
    Given an editor with two links
    Then the required start date answers
