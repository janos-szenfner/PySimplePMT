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

  Scenario: Edit with nothing selected is answered, not raised
    Given a toolbar with a listening task list
    When edit is pressed with no selection
    Then the toolbar answered with a message

  Scenario: Edit with one selection opens the task's editor
    Given a toolbar with a listening task list
    When edit is pressed with "001" selected
    Then the task list edited "001"

  Scenario: Edit with several selected is answered, not raised
    Given a toolbar with a listening task list
    When edit is pressed with both tasks selected
    Then the toolbar answered with a message

  Scenario: Indent and outdent reach the task list
    Given a toolbar with a listening task list
    When indent and outdent are pressed with "002" selected
    Then no error is raised in the toolbar

  Scenario: The timeline view is built and shown
    Given a toolbar with a listening task list
    When the timeline is shown
    Then the timeline frame exists

  Scenario: The MS Project export writes the file it is asked for
    Given a toolbar with a chart
    When the msproject export is answered with a real path
    Then the exported file exists

  Scenario: The GAN export writes the file it is asked for
    Given a toolbar with a chart
    When the gan export is answered with a real path
    Then the exported file exists

  Scenario: The MS Project import reads a real file back
    Given a toolbar with a chart
    When the msproject import is answered with a real export
    Then the import is answered with a message

  Scenario: Copy and cut reach the clipboard manager
    Given a toolbar with a clipboard
    When copy and cut are pressed with "001" selected
    Then the clipboard heard both

  Scenario: Paste reaches the task list
    Given a toolbar with a clipboard
    When paste is pressed
    Then the task list pasted

  Scenario: Undo and redo reach their manager
    Given a toolbar with an undo manager
    When undo and redo are pressed
    Then no error is raised in the toolbar

  Scenario: Copy with nothing selected copies nothing
    Given a toolbar with a clipboard
    When copy is pressed with no selection
    Then the clipboard heard nothing
