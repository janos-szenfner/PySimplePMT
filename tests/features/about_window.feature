Feature: About PySimplePMT window
  The About window shows the logo, name, version and licence

  @about @needs_display
  Scenario: About window opens with the logo and version
    Given a Tk root window
    When the About window is opened
    Then the About window should exist
    And the About window should show the application version
    And the About window should carry the logo image

  @about @needs_display
  Scenario: Opening About twice raises the same window
    Given a Tk root window
    When the About window is opened
    And the About window is opened again
    Then both handles should be the same window

  # ---- what the update check leaves on the window ---------------------------

  Scenario: A failed check says so
    Given a Tk root window
    When the About window is opened
    And the update check answers unknown
    Then the update line reads "Couldn't check for updates."

  Scenario: An available update names the version and offers the buttons
    Given a Tk root window
    When the About window is opened
    And the update check finds version 9.9.9 with an installer
    Then the update line mentions "9.9.9"
    And the download button is visible
    And the install button is visible

  Scenario: An update without an installer offers only the page
    Given a Tk root window
    When the About window is opened
    And the update check finds version 9.9.9 without an installer
    Then the download button is visible
    And the install button is not visible

  Scenario: Being current is good news
    Given a Tk root window
    When the About window is opened
    And the update check finds nothing newer
    Then the update line reads "You have the latest version."

  Scenario: Closing clears the singleton
    Given a Tk root window
    When the About window is opened
    And the window is closed
    Then the window can be opened afresh
