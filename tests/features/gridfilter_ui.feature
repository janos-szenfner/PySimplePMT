Feature: The grid filter dialogs, constructed and driven

  Scenario: The grid filter dialog constructs with its controls
    Given a grid filter dialog
    Then the dialog holds a control per column

  Scenario: Specs collect from typed controls
    Given a grid filter dialog
    When text and range values are entered
    Then the collected specs carry them

  Scenario: Applying reports the collected specs
    Given a grid filter dialog
    When text and range values are entered
    And the dialog applies itself
    Then the apply callback carries the specs

  Scenario: Clearing empties everything
    Given a grid filter dialog
    When text and range values are entered
    And the dialog clears itself
    Then the clear callback ran and the specs are empty

  Scenario: Filling sections restores current specs
    Given a grid filter dialog with current specs
    Then the controls show the current values

  Scenario: The query box validates as typed
    Given a grid filter dialog
    When a valid query is typed
    Then the verdict line approves it

  Scenario: A broken query is reported
    Given a grid filter dialog
    When a broken query is typed
    Then the verdict line complains

  Scenario: Suggestions are offered and taken
    Given a grid filter dialog
    When suggestions are offered
    Then the suggestion list is shown
    When a suggestion is taken
    Then the query box holds it

  Scenario: Switching tabs carries the state
    Given a grid filter dialog
    When the advanced tab is shown and back
    Then the dialog still stands

  Scenario: The save-as callback carries the specs
    Given a grid filter dialog
    When text and range values are entered
    And save-as is pressed
    Then the save-as callback carries the specs

  Scenario: The autofilter popup constructs for a choice column
    Given an autofilter popup for a choice column
    Then the popup exists

  Scenario: The more-filters dialog constructs
    Given a more-filters dialog
    Then the more-filters dialog exists

  Scenario: The filter definition dialog constructs empty
    Given a filter definition dialog
    Then the definition dialog exists

  Scenario: The definition dialog adds and removes rows
    Given a filter definition dialog
    When rows are added and removed
    Then the definition dialog still stands
