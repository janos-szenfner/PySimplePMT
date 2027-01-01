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

  Scenario: An available update is announced with the versions
    Given a Tk root window
    When the About window is opened
    And an update check reports a newer version
    Then the update label announces it

  Scenario: An unknown update check says so
    Given a Tk root window
    When the About window is opened
    And the update check could not tell
    Then the update label admits it

  Scenario: A successful download is reported on the status line
    Given a Tk root window
    When the About window is opened
    And the download succeeds
    Then the status line mentions the installer

  Scenario: A failed download re-enables the button
    Given a Tk root window
    When the About window is opened
    And the download fails on integrity
    Then the status line carries the error

  Scenario: The release page opens in the browser
    Given a Tk root window
    When the About window is opened
    And the download page is asked for
    Then the browser is handed the link

  Scenario: The assisted download runs its worker to the end
    Given a Tk root window
    When the About window is opened
    And the assisted download runs with a stubbed fetch
    Then the status line ends on the installer

  Scenario: A download with progress reports the percentage
    Given a Tk root window
    When the About window is opened
    And the worker fetch reports progress halfway
    Then the worker completes

  Scenario: A worker failure on integrity lands on the failure path
    Given a Tk root window
    When the About window is opened
    And the worker fetch raises an integrity error
    Then the failure path reports it

  Scenario: A generic worker error is also reported
    Given a Tk root window
    When the About window is opened
    And the worker fetch raises something unexpected
    Then the failure path reports it

  Scenario: A verified installer that will not open says so
    Given a Tk root window
    When the About window is opened
    And opening the installer raises
    Then the status line offers the path

  Scenario: Running the latest version says so
    Given a Tk root window
    When the About window is opened
    And the check reports the latest version
    Then the label is reassuring

  Scenario: Centring over the parent positions the window
    Given a Tk root window
    When the About window is opened
    And the window is centred over its parent
    Then the geometry is positive

  Scenario: The download page does nothing without a link
    Given a Tk root window
    When the About window is opened
    And the download page is asked with no link
    Then no browser opens

  Scenario: A failing browser open is swallowed
    Given a Tk root window
    When the About window is opened
    And the browser itself raises
    Then the window carries on

  Scenario: Closing releases the instance slot
    Given a Tk root window
    When the About window is opened
    And the window is closed
    Then reopening builds a fresh one

  Scenario: Reopening a live About window raises the same one
    Given a Tk root window
    When the About window is opened
    And the About window is opened again
    Then both opens are the same window

  Scenario: Centring over nothing uses the screen
    Given a Tk root window
    When the About window is opened
    And the window is centred over nothing
    Then the geometry is positive

  Scenario: The safe-after schedules work on the window
    Given a Tk root window
    When the About window is opened
    And a callback is scheduled through safe-after
    Then the scheduling does not raise

  Scenario: A second download request is refused while one runs
    Given a Tk root window
    When the About window is opened
    And a download is already in flight
    Then the second start is a no-op

  Scenario: A broken logo still leaves a working window
    Given a Tk root window
    When the logo loader raises
    And the About window is opened
    Then the window is there without a logo

  Scenario: Reopening over a dead window builds fresh
    Given a Tk root window
    When the About window is opened
    And the window is destroyed without closing
    Then reopening builds a fresh one

  Scenario: The window builds without a master
    Given a Tk root window
    When a masterless About window is built
    Then it exists

  Scenario: A thread that will not start falls back gracefully
    Given a Tk root window
    When the About window is opened
    And the update thread refuses to start
    Then the label admits the check failed

  Scenario: Setting the status on a dead label is swallowed
    Given a Tk root window
    When the About window is opened
    And the status label is destroyed first
    Then setting the status does not raise

  Scenario: Scheduling on a dead window is swallowed
    Given a Tk root window
    When the About window is opened
    And the window is destroyed without closing
    Then safe-after on the dead window does not raise

  Scenario: A poisoned window slot is replaced
    Given a Tk root window
    When the open-window slot holds a broken object
    Then the About window builds fresh anyway
