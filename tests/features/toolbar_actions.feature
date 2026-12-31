Feature: The toolbar's action handlers
  The buttons and menu entries past the menu tree's shape: what each one
  does when it is pressed. These scenarios drive the handlers with the
  dialogs answered the way a hand would answer them.

  Scenario: The critical path rows paint and clear
    Given a toolbar over a scheduled plan
    When the critical path rows are toggled on
    And the critical path rows are toggled off
    Then no error is raised in the toolbar

  Scenario: The grid filter window opens over the task list
    Given a toolbar with a listening task list
    When the grid filter is opened
    Then the grid filter window exists

  Scenario: The filter specs are saved under a asked name
    Given a toolbar with a listening task list
    When the filter specs are saved as "Mine"
    Then the plan carries a filter named "Mine"

  Scenario: The SVG export writes the file it is asked for
    Given a toolbar with a chart
    When the svg export is answered with a real path
    Then the exported file exists

  Scenario: The HTML export writes the file it is asked for
    Given a toolbar with a chart
    When the html export is answered with a real path
    Then the exported file exists

  Scenario: The XLSX export writes the file it is asked for
    Given a toolbar with a chart
    When the xlsx export is answered with a real path
    Then the exported file exists

  Scenario: The PNG export writes the file it is asked for
    Given a toolbar with a chart
    When the png export is answered with a real path
    Then the exported file exists

  Scenario: The cancelled export writes nothing
    Given a toolbar with a chart
    When the svg export is cancelled
    Then no export file was written
