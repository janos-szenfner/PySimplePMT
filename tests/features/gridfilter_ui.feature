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

  Scenario: The suggestion machinery opens and navigates
    Given a grid filter dialog on the advanced tab
    When a partial query is typed and suggestions open
    Then the list holds rows
    When the list is pressed and keyed
    Then the dialog still stands

  Scenario: Taking a suggestion writes it into the box
    Given a grid filter dialog on the advanced tab
    When a partial query is typed and suggestions open
    And the first suggestion is taken
    Then the query box is longer

  Scenario: Escape closes the suggestions
    Given a grid filter dialog on the advanced tab
    When a partial query is typed and suggestions open
    And escape is pressed in the list
    Then the list is gone

  Scenario: A click outside the list closes it
    Given a grid filter dialog on the advanced tab
    When a partial query is typed and suggestions open
    And a click lands outside
    Then the list is gone

  Scenario: The autofilter popup sorts and closes
    Given a sorting autofilter popup
    When the sort is applied
    Then the sort callback fired

  Scenario: The autofilter popup toggles all
    Given a sorting autofilter popup
    When select-all is toggled off
    Then every row is unticked

  Scenario: A click outside the popup dismisses it
    Given a sorting autofilter popup
    When a click outside the popup is dispatched
    Then the popup is gone

  Scenario: The definition dialog drops rows
    Given a filter definition dialog
    When the first row is dropped
    Then the definition dialog still stands

  Scenario: The definition dialog builds second values
    Given a filter definition dialog
    When a range test is chosen on the first row
    Then a second value widget appears

  Scenario: A click truly outside closes the suggestions
    Given a grid filter dialog on the advanced tab
    When suggestions are showing and a click lands far outside
    Then the list is gone

  Scenario: A click inside the list picks the row
    Given a grid filter dialog on the advanced tab
    When suggestions are showing and a click lands inside the list
    Then the dialog still stands

  Scenario: Date conditions convert to specs
    Given a filtering project exists
    Then date conditions convert correctly

  Scenario: The popup applies its ticks
    Given a sorting autofilter popup
    When the popup applies
    Then the apply callback fired

  Scenario: The definition dialog collects and saves
    Given a filter definition dialog
    When a rule is filled and the dialog saves
    Then the definition save callback fired

  Scenario: The definition dialog refuses a blank rule
    Given a filter definition dialog
    When the dialog saves with nothing filled
    Then no definition was saved

  Scenario: The definition dialog rebuilds rows
    Given a filter definition dialog
    When the row's field is changed
    Then the definition dialog still stands

  Scenario: The more-filters dialog runs its actions
    Given a more-filters dialog with callbacks
    When each action is run
    Then every callback fired

  Scenario: The more-filters dialog selects and reloads
    Given a more-filters dialog with callbacks
    When an entry is selected and reloaded
    Then the more-filters dialog exists

  Scenario: The autofilter module functions answer
    Given a filtering project exists
    Then the autofilter functions answer

  Scenario: The popup clear applies nothing
    Given a sorting autofilter popup
    When the popup clear is pressed
    Then a clear was applied

  Scenario: A click inside the list picks and takes the row
    Given a grid filter dialog on the advanced tab
    When suggestions are shown and a fresh click lands inside
    Then the row is taken

  Scenario: The press serial is honoured
    Given a grid filter dialog on the advanced tab
    When a click repeats the press serial
    Then the list still shows
