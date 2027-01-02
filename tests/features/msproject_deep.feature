Feature: MS Project importer deep machinery
  Malformed input branches and helper edge cases.

  Scenario: Unreadable dates warn and skip
    Given an msproject harness
    When dates in every broken shape are parsed
    Then every broken date answers None

  Scenario: Every readable date format parses
    Given an msproject harness
    When dates in every good shape are parsed
    Then every good date answers a datetime

  Scenario: A malformed duration number reads as zero
    Given an msproject harness
    When a duration with a broken number is parsed
    Then the duration answers without crashing

  Scenario: An unreadable outline level reads as top level
    Given an msproject harness
    When a task carries a broken outline level
    Then the import reads it at the top

  Scenario: An unreadable link lag reads as zero
    Given an msproject harness
    When a link carries a broken lag
    Then the import answers with the task

  Scenario: An unreadable percent complete reads as zero
    Given an msproject harness
    When a task carries a broken percent
    Then the import reads zero percent

  Scenario: An invalid status reads as Active
    Given an msproject harness
    When a task carries an invented status
    Then the status reads Active

  Scenario: A calendar exception spanning years is capped
    Given an msproject harness
    When a calendar exception spans a decade
    Then the exception is capped

  Scenario: A file that is not xml answers None
    Given an msproject harness
    When nonsense bytes are imported
    Then the answer is none or empty

  Scenario: A task with no start date is skipped
    Given an msproject harness
    When a task element has no start
    Then the import answers without it

  Scenario: A week day with a broken type is ignored
    Given an msproject harness
    When a calendar carries a broken day type
    Then the calendar imports anyway

  Scenario: A shutdown spanning a decade is capped
    Given an msproject harness
    When a calendar exception names ten years
    Then the import answers without hanging

  Scenario: A duration with a broken fractional number
    Given an msproject harness
    When fractional garbage durations are parsed
    Then the durations answer without crashing

  Scenario: A file with broken xml answers None
    Given an msproject harness
    When xml that does not parse is imported
    Then the xml answer is None
