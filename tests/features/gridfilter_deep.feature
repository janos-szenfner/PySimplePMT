Feature: The grid filter logic, deeply driven
  Column values, spec conversion, rule matching - pure logic, no display.

  Scenario: The identity columns answer
    Given a filtering project
    Then the identity columns read correctly

  Scenario: The schedule columns answer
    Given a filtering project
    Then the schedule columns read correctly

  Scenario: The flag columns answer
    Given a filtering project
    Then the flag columns read correctly

  Scenario: The project columns answer
    Given a filtering project
    Then the project columns read correctly

  Scenario: The baseline columns answer with variances
    Given a filtering project
    Then the baseline columns read correctly

  Scenario: Choice values collect what the plan holds
    Given a filtering project
    Then choice values answer for several columns

  Scenario: filter_is_active tells set from unset
    Given a filtering project
    Then active specs read correctly

  Scenario: Row matching by text and range
    Given a filtering project
    Then row specs match correctly

  Scenario: Filtered ids keep the ancestors
    Given a filtering project
    When a text filter matches only the child
    Then the child and its parent are visible

  Scenario: No filters means everything
    Given a filtering project
    Then empty filters answer None and empty

  Scenario: specs_to_rules converts each kind
    Given a filtering project
    Then the rule conversion answers for every kind

  Scenario: specs_to_query renders text
    Given a filtering project
    Then the query conversion answers text

  Scenario: rule_matches honours the tests
    Given a filtering project
    Then the rule tests answer correctly

  Scenario: definition_matching_ids answers the matches
    Given a filtering project
    Then a definition matches its rows

  Scenario: definition visible ids include ancestors
    Given a filtering project
    Then a definition's visible rows carry ancestors

  Scenario: Numeric conditions map to min and max specs
    Given the numeric condition builder
    When each comparison test is applied
    Then the specs carry the right bounds

  Scenario: The suggestion click dispatcher answers
    Given the numeric condition builder
    When the click dispatch internals are exercised
    Then the machinery answered
