Feature: The deliverables checklist tabs
  Both sides of the task-deliverable link as checkbox lists.

  Scenario: The task tab lists deliverables pre-ticked
    Given a project with deliverables and a member task
    When the task deliverables tab is built
    Then the member deliverable starts ticked
    And the other deliverable starts unticked

  Scenario: An empty project shows the placeholder
    Given a project without deliverables
    When the task deliverables tab is built
    Then the placeholder shows instead

  Scenario: A new task starts with nothing ticked
    Given a project with deliverables and a member task
    When the tab is built for no task
    Then nothing starts ticked

  Scenario: selected_ids reads the ticks
    Given a project with deliverables and a member task
    When the task deliverables tab is built
    Then selected ids match the ticks

  Scenario: The deliverable tab lists tasks pre-ticked
    Given a project with deliverables and a member task
    When the deliverable tasks tab is built
    Then the member task starts ticked

  Scenario: The deliverable tab with no tasks shows the placeholder
    Given a project with deliverables and a member task
    When the deliverable tab is built for an empty project
    Then its placeholder shows instead
