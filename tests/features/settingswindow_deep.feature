Feature: The settings window internals
  Baseline tab, grid column editor and the reset buttons, driven
  directly. Needs a display.

  Scenario: Saving baseline settings writes the slots
    Given a settings window with a baseline manager
    When baseline names are edited and saved
    Then the manager carries the new name
    And the save is confirmed

  Scenario: Duplicate baseline names are refused
    Given a settings window with a baseline manager
    When two baselines are named the same and saved
    Then the duplicate error shows

  Scenario: Picking a baseline colour paints the button
    Given a settings window with a baseline manager
    When a colour is picked for slot one
    Then the slot colour is remembered

  Scenario: A cancelled colour pick changes nothing
    Given a settings window with a baseline manager
    When the colour pick is cancelled
    Then the slot colour is unchanged

  Scenario: Clearing baseline data calls the manager
    Given a settings window with a baseline manager
    Then clearing slot one does not raise

  Scenario: Saving grid columns writes the hidden set
    Given a settings window with a baseline manager
    When a column is hidden and saved
    Then the project carries the hidden column

  Scenario: The layout reset restores the order
    Given a settings window with a baseline manager
    When the layout is reset
    Then the reset is confirmed

  Scenario: The visibility reset restores the default
    Given a settings window with a baseline manager
    When the visibility is reset
    Then only Label is hidden

  Scenario: The theme switch applies
    Given a settings window with a baseline manager
    Then switching the theme does not raise

  Scenario: open_editor fires the tab opener
    Given a settings window with a baseline manager
    When the project editor is opened
    Then the opener fired

  Scenario: The grid column names answer
    Given a settings window with a baseline manager
    Then the grid column names are a list

  Scenario: The system refresh runs
    Given a settings window with a baseline manager
    Then refreshing the system tab does not raise

  Scenario: Clicking outside the rows closes the editor
    Given a settings window with a baseline manager
    When the grid tree is clicked on empty space
    Then no grid editor is open

  Scenario: Clicking a visibility cell opens the editor
    Given a settings window with a baseline manager
    When the first visibility cell is clicked
    Then a grid editor is open


  Scenario: Focus really leaving closes the editor
    Given a settings window with a baseline manager
    When the first visibility cell is clicked
    And focus leaves the editor for good
    Then no grid editor is open

