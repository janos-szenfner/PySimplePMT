Feature: The small modules' remaining lines

  Scenario: The modal grab machinery runs on real windows
    Given a bare root
    When a toplevel is grabbed and released
    Then the grab machinery answered

  Scenario: The modal grab tolerates dead windows
    Given a bare root
    When grab is attempted on a destroyed window
    Then nothing raised

  Scenario: The grab restore hands back to the previous window
    Given a bare root
    When a second window takes and releases the grab
    Then nothing raised

  Scenario: Preferences tolerate unreadable files
    Given a bare root
    When settings load from a broken file
    Then defaults answer

  Scenario: Preferences report write failures
    Given a bare root
    When a setting write fails
    Then the failure is reported False

  Scenario: Preferences drop malformed calendars
    Given a bare root
    When calendars load malformed data
    Then the default registry answers

  Scenario: Reading settings tolerates an unreadable file
    Given a bare root
    When the settings path is a directory
    Then empty settings answer

  Scenario: Writing a key reports an unwritable file
    Given a bare root
    When the settings path is unwritable
    Then the write answers False

  Scenario: Malformed calendars fall back to the default registry
    Given a bare root
    When the calendars key holds malformed data
    Then the default calendar registry answers

  Scenario: Baseline slot preferences apply names
    Given a bare root
    When slot preferences apply to a manager
    Then the application ran

  Scenario: Baseline slot preferences tolerate a missing manager
    Given a bare root
    When slot preferences apply to no manager
    Then nothing was applied

  Scenario: The mermaid export dialog's size and browse answer
    Given a bare root
    When the mermaid dialog is constructed and browsed
    Then the dialog answered

  Scenario: The mermaid export open helper tolerates failure
    Given a bare root
    When the open helper fails to construct
    Then the error was reported

  Scenario: The baseline dialogs answer their slots
    Given a bare root
    When baseline dialogs are constructed
    Then they answered

  Scenario: The tooltip machinery shows and hides
    Given a bare root
    When a tooltip is attached shown and hidden
    Then the tooltip answered

  Scenario: All live tooltips hide at once
    Given a bare root
    When hide-all is invoked
    Then nothing raised

  Scenario: The critical path window answers its summary
    Given a bare root
    When the critical path window is constructed
    Then the window answered

  Scenario: The critical path helper tolerates failure
    Given a bare root
    When the critical path helper is invoked broken
    Then nothing raised

  Scenario: The scrollframe scrolls and resizes
    Given a bare root
    When a scrollframe is constructed and scrolled
    Then the frame answered

  Scenario: The progress group redraws
    Given a bare root
    When a progress group is constructed and redrawn
    Then the group answered

  Scenario: The theme apply machinery repaints widgets
    Given a bare root
    When the theme apply runs with widgets present
    Then the theme answered

  Scenario: Scrollbars are restyled through the tree
    Given a bare root
    When the tree restyle walks the widgets
    Then nothing raised

  Scenario: The appearance follower polls
    Given a bare root
    When the follower polls with a changed appearance
    Then the follower answered

  Scenario: The system detection answers
    Given a bare root
    Then system detection answers
