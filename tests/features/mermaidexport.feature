Feature: The Mermaid export sheet
  The sheet Export > Mermaid opens had no test at all. These scenarios
  pin its defaults, its theme fallback and the export itself. They need
  a display and skip where there is none; the native save box and the
  message boxes are faked, since driving them would end the test.

  Scenario: The sheet opens on the chart's own settings
    Given a Tk root and a project
    And a chart drawn at size 18 with the Forest theme
    When the export sheet is opened
    Then the size reads 18
    And the theme reads "Forest"

  Scenario: Bare defaults stand in when there is no chart
    Given a Tk root and a project
    When the export sheet is opened with no chart
    Then the size reads 12
    And the theme reads "Default"

  Scenario: An unknown theme falls back to Default
    Given a Tk root and a project
    And a chart drawn with theme "Nonsense"
    When the export sheet is opened
    Then the theme reads "Default"

  Scenario: Moving the size slider keeps the label in step
    Given a Tk root and a project
    When the export sheet is opened
    And the size is set to 20
    Then the size label reads "20px"

  Scenario: Export writes the file in the chosen theme
    Given a Tk root and a project with one task
    When the export sheet is opened
    And the destination is a real path
    And Export is pressed
    Then the mermaid file exists
    And the success box was shown

  Scenario: A failed export is reported as an error
    Given a Tk root and a project with one task
    When the export sheet is opened
    And the destination is an unwritable path
    And Export is pressed
    Then the error box was shown
