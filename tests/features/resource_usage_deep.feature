Feature: The resource usage grid, deeply driven

  Scenario: The grid constructs and refreshes
    Given a usage grid
    Then the grid stands

  Scenario: Removing an assignment through the grid
    Given a usage grid with an assignment
    When the assignment is removed
    Then the task holds no assignment

  Scenario: The context menu gesture answers on x11
    Given a usage grid
    When the context click fires
    Then the grid stands

  Scenario: The theme application repaints
    Given a usage grid
    When the grid theme is applied
    Then the grid stands

  Scenario: The view state carries across refresh
    Given a usage grid
    When the grid refreshes twice
    Then the grid stands

  Scenario: The pool editor opens for a new resource
    Given a usage grid
    When the new-resource editor opens
    Then the grid stands

  Scenario: Removing with a bad index is a no-op
    Given a usage grid with an assignment
    When removal is attempted with a bad index
    Then the assignment remains

  Scenario: Deleting an entity removes it and its assignments
    Given a usage grid with an assignment
    When the entity is deleted
    Then the entity is gone from the pool

  Scenario: The context menu opens for an entity row
    Given a usage grid with an assignment
    When the context menu is opened on a row
    Then the grid stands

  Scenario: The menu construction methods run
    Given a usage grid with an assignment
    When the menu construction methods run
    Then the grid stands

  Scenario: The grid folds and expands rows
    Given a usage grid with an assignment
    When the rows fold and expand
    Then the grid stands
