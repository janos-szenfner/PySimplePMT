Feature: The dialogs module
  Native-looking message boxes and desktop file choosers. These pin the
  pure logic, the message dialog itself, and the chooser plumbing.
  They need a display and skip where there is none.

  Scenario: The windowing system answers for the platform
    Given a Tk root for the dialogs
    Then the windowing system matches the platform

  Scenario: Native is answered for the platform
    Given a Tk root for the dialogs
    Then the native answer matches the platform

  Scenario: The chooser prefers zenity off KDE
    Given a Tk root for the dialogs
    When the desktop is GNOME and both tools exist
    Then zenity is the chooser

  Scenario: The chooser prefers kdialog on KDE
    Given a Tk root for the dialogs
    When the desktop is KDE and both tools exist
    Then kdialog is the chooser

  Scenario: No installed tool means no chooser
    Given a Tk root for the dialogs
    When neither tool exists
    Then there is no chooser

  Scenario: Zenity filters carry labels and globs
    Given a Tk root for the dialogs
    When zenity filters are built for two types
    Then the labels and globs are there

  Scenario: Kdialog filters join with newlines
    Given a Tk root for the dialogs
    When a kdialog filter is built for two types
    Then the parts are newline-joined

  Scenario: Broken entries are skipped in filters
    Given a Tk root for the dialogs
    When filters are built with a broken entry
    Then the good entry survives

  Scenario: The extension is added when missing
    Given a Tk root for the dialogs
    Then extension logic adds and keeps correctly

  Scenario: The message dialog builds with its buttons
    Given a Tk root for the dialogs
    When a message dialog is built with two buttons
    Then the buttons exist and the default has focus

  Scenario: Choosing a button sets the result
    Given a Tk root for the dialogs
    When a message dialog is built with two buttons
    And the second button is chosen
    Then the result is the second value
    And the dialog is destroyed

  Scenario: Dismissing returns the cancelling value
    Given a Tk root for the dialogs
    When a message dialog is built with two buttons
    And the dialog is dismissed
    Then the result is the first value

  Scenario: The run helper reads a finished tool
    Given a Tk root for the dialogs
    When a short true command runs
    Then the answer is its output

  Scenario: The run helper answers None on failure
    Given a Tk root for the dialogs
    When a failing command runs
    Then the answer is None

  Scenario: The run helper answers None when the tool is missing
    Given a Tk root for the dialogs
    When a missing command runs
    Then the answer is None

  Scenario: askopenfilename falls back to Tk with no chooser
    Given a Tk root for the dialogs
    When no chooser exists and open is asked
    Then Tk's own dialog is used

  Scenario: askopenfilename builds the zenity command
    Given a Tk root for the dialogs
    When zenity is the chooser and open is asked
    Then the zenity open command ran

  Scenario: asksaveasfilename adds the extension
    Given a Tk root for the dialogs
    When zenity is the chooser and save is answered bare
    Then the extension is appended

  Scenario: askdirectory builds the kdialog command
    Given a Tk root for the dialogs
    When kdialog is the chooser and a folder is asked
    Then the kdialog folder command ran

  Scenario: showinfo goes through the custom dialog off native
    Given a Tk root for the dialogs
    When showinfo is called with a stubbed ask
    Then the info icon is used

  Scenario: windowing_system falls back to x11 without Tk
    Given a Tk root for the dialogs
    Then the windowing system answers x11 without a widget

  Scenario: windowing_system survives a dead target
    Given a Tk root for the dialogs
    Then the windowing system answers x11 for a broken target

  Scenario: The ask roundtrip returns the clicked value
    Given a Tk root for the dialogs
    When ask is answered by a timer
    Then the answer is the timed value

  Scenario: The centre falls back to the screen without a master
    Given a Tk root for the dialogs
    When a masterless message dialog is built
    Then it sits on screen

  Scenario: showinfo uses Tk natively on native platforms
    Given a Tk root for the dialogs
    When native is true and showinfo is called
    Then Tk's messagebox got the call

  Scenario: askyesnocancel uses Tk natively on native platforms
    Given a Tk root for the dialogs
    When native is true and askyesnocancel is called
    Then Tk's native question got the call

  Scenario: askokcancel uses Tk natively on native platforms
    Given a Tk root for the dialogs
    When native is true and askokcancel is called
    Then Tk's native confirm got the call

  Scenario: zenity save carries the initial filename
    Given a Tk root for the dialogs
    When zenity saves with an initial filename
    Then the filename switch is in the command

  Scenario: kdialog open carries the filter
    Given a Tk root for the dialogs
    When kdialog is the chooser and open is asked
    Then the kdialog open command ran

  Scenario: zenity folder uses the directory switch
    Given a Tk root for the dialogs
    When zenity is the chooser and a folder is asked
    Then the directory switch is in the command

  Scenario: The pump survives a vanishing root
    Given a Tk root for the dialogs
    When the root dies during a run
    Then the run still answers
