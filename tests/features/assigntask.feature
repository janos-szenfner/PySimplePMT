Feature: Resource assignment task functionality
  Tests for the resource assignment tab and its helper functions.

  Scenario: Resource load with no memberships returns zero used capacity
    When calculating resource load for a resource with no memberships and 40.0 weekly capacity
    Then the used capacity should be 0.0
    And the total capacity should be 40.0

  Scenario: Resource load with memberships calculates used capacity correctly
    When calculating resource load for a resource with team memberships totaling 0.75 and 40.0 weekly capacity
    Then the used capacity should be 30.0
    And the total capacity should be 40.0

  Scenario: Workload text flags overloaded resources
    When calculating workload text for an overloaded resource with 1.5 allocation and 40.0 weekly capacity
    Then the text should contain "60 / 40 hrs"
    And the text should contain "OVERLOADED"
    And the percentage should be 150.0

  Scenario: Workload text flags available resources
    When calculating workload text for an available resource with 0.5 allocation and 40.0 weekly capacity
    Then the text should contain "20 / 40 hrs"
    And the percentage should be 50.0

  Scenario: Task resource tab builds and round-trips existing assignments
    Given a task with resource assignments
    And a task resource tab for that task
    When the tab is created and updated
    Then the tab should return the same assignments as the task

  Scenario: Task resource tab can add and remove assignments
    Given an empty task
    And a task resource tab for that task
    When a team is picked for assignment
    Then the tab should have 1 assignment
    And the assignment resource ID should be "t1"
    When the assignment is removed
    Then the tab should have 0 assignments

  Scenario: Task resource tab rejects duplicate resources
    Given a task with existing resource assignments
    And a task resource tab for that task
    When the same resource is picked again
    Then the tab should still have 1 assignment

  Scenario: Task resource tab dropdown filters on search
    Given a task resource tab with resources
    When the search text is set to "Core"
    And the search is triggered
    Then the dropdown should only show the "t1" resource

  Scenario: Task resource tab enter selects first filtered resource
    Given a task resource tab with resources
    When the search text is set to "Core"
    And the search is triggered
    And the first filtered resource is confirmed
    Then the assignments should include both "r1" and "t1"

  Scenario: Task resource tab effort field change updates assignment
    Given a task resource tab with existing assignments
    When the effort field is changed to 300
    Then the first assignment estimated hours should be 300.0

  Scenario: Task resource tab split field change updates assignment
    Given a task resource tab with existing assignments
    When the split field is changed to 50
    Then the first assignment resource split should be 50.0

  Scenario: Task resource tab assignment cells align
    Given a task with multiple resource assignments
    And a task resource tab for that task
    When the tab is created and updated
    Then all assignment row cells should have the same width and position
  Scenario: The type badge names every kind
    Then the type badge answers for all four kinds

  Scenario: The status badge handles zero capacity
    Then the zero-capacity badge is grey

  Scenario: The workload text handles a zero-capacity team
    Then the team workload reads zero

  Scenario: The projected workload flags an overload
    Then the projection reads overloaded

  Scenario: Material rows render with their cost read-out
    Given a task resource tab with a material assignment
    Then the material cost text carries units and dollars

  Scenario: The material cost text falls back on bad units
    Given a task resource tab with a material assignment
    When the material units are garbage
    Then the cost text falls back to the rate

  Scenario: Editing material units updates the cost read-out
    Given a task resource tab with a material assignment
    When the material units updater fires with a rate
    Then the row cost text updates

  Scenario: Cost rows render with their amounts
    Given a task resource tab with a cost assignment
    Then the cost row shows its amount

  Scenario: The dropdown toggles on and off
    Given a task resource tab with existing assignments
    When the dropdown is toggled twice
    Then it ends hidden

  Scenario: Enter picks the first filtered row
    Given a task resource tab with existing assignments
    When enter is pressed with a search
    Then the first match is assigned

  Scenario: The hours updater survives garbage
    Given a task resource tab with existing assignments
    When the hours updater fires with garbage
    Then the hours read zero

  Scenario: The projected workload refreshes a row
    Given a task resource tab with existing assignments
    When the projected workload refreshes row zero
    Then the workload label carries hours

  Scenario: Picking a duplicate is refused
    Given a task resource tab with existing assignments
    When the same resource is picked again
    Then there is still one assignment

  Scenario: The resource load with zero capacity is zero
    Then a zero-capacity resource loads as zero-zero

  Scenario: The dropdown select and confirm paths
    Given a task resource tab with existing assignments
    When the dropdown row is chosen and confirmed
    Then the dropdown hides
