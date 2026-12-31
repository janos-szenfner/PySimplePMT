Feature: The deliverable reports panel reads the plan honestly
  The panel the Deliverables ribbon opens - the RAG cards, the status
  distribution bar and the report table - had no test at all: nothing
  referenced the module. The health rules themselves are pinned in
  deliverable_health.feature; what is pinned here is the panel's own
  arithmetic and construction. The window scenarios need a display and
  skip where there is none.

  # ---- the counting the cards and chart share -----------------------------

  Scenario: The counts tally every row once
    Given deliverables one done one overdue one on track and one not started
    When the report counts them by health
    Then the counts hold 1 done
    And the counts hold 1 overdue
    And the counts hold 1 on track
    And the counts hold 1 not started

  Scenario: An empty plan counts nothing
    Given a plan with no deliverables
    When the report counts them by health
    Then the counts are empty

  # ---- the constants the panel draws with ---------------------------------

  Scenario: Every health state has a label and a colour
    Then every counted health state is labelled
    And every counted health state is coloured

  Scenario: The health order names each state exactly once
    Then the health order holds 5 states
    And the health order covers every labelled state

  # ---- the window itself ----------------------------------------------------

  Scenario: The panel opens with a row per deliverable
    Given a Tk root window
    And a plan with two deliverables
    When the reports panel is opened
    Then the report table holds 2 rows
    And the panel is closed

  Scenario: The rows carry their health labels
    Given a Tk root window
    And a plan with a done deliverable and an overdue one
    When the reports panel is opened
    Then a row reads "Done"
    And a row reads "Overdue"
    And the panel is closed

  Scenario: An empty plan opens without error
    Given a Tk root window
    And a plan with no deliverables
    When the reports panel is opened
    Then the report table holds 0 rows
    And the panel is closed

  Scenario: The rows are numbered in display order
    Given a Tk root window
    And a plan with two deliverables
    When the reports panel is opened
    Then the first row is numbered "D-001"
    And the second row is numbered "D-002"
    And the panel is closed
