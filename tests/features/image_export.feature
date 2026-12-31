Feature: The image exporters report their failures honestly
  The written files are pinned in test_boards.py and pdf_pages.feature;
  the failure paths were not - an exporter that cannot write must say
  so rather than pretend. These scenarios pin success and failure for
  every format. Nothing here needs a display.

  Scenario: A PNG export to a writable path succeeds
    Given a one-task project to export
    When the chart is exported to PNG in a temporary directory
    Then the export reports success
    And the file exists

  Scenario: A PNG export to an impossible path reports failure
    Given a one-task project to export
    When the chart is exported to PNG at an impossible path
    Then the export reports failure

  Scenario: A PDF export to an impossible path reports failure
    Given a one-task project to export
    When the chart is exported to PDF at an impossible path
    Then the export reports failure

  Scenario: An SVG export to an impossible path reports failure
    Given a one-task project to export
    When the chart is exported to SVG at an impossible path
    Then the export reports failure

  Scenario: An HTML export to an impossible path reports failure
    Given a one-task project to export
    When the chart is exported to HTML at an impossible path
    Then the export reports failure

  Scenario: The dashboard PNG export to an impossible path reports failure
    Given a one-task project to export
    When the dashboard is exported to PNG at an impossible path
    Then the export reports failure

  Scenario: The timeline PNG export to an impossible path reports failure
    Given a one-task project to export
    When the timeline is exported to PNG at an impossible path
    Then the export reports failure

  Scenario: The dashboard PDF export to an impossible path reports failure
    Given a one-task project to export
    When the dashboard is exported to PDF at an impossible path
    Then the export reports failure

  Scenario: The timeline PDF export to an impossible path reports failure
    Given a one-task project to export
    When the timeline is exported to PDF at an impossible path
    Then the export reports failure

  Scenario: A dashboard export lands a file when the path is writable
    Given a one-task project to export
    When the dashboard is exported to PNG in a temporary directory
    Then the export reports success
    And the file exists
