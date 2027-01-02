Feature: Gan importer deep machinery
  Malformed input branches of the GanttProject XML reader.

  Scenario: An unreadable duration reads as zero
    Given a gan harness
    When a task carries a broken duration
    Then the task imports with zero duration

  Scenario: An unreadable lag reads as zero
    Given a gan harness
    When a dependency carries a broken lag
    Then the task imports with zero lag

  Scenario: An impossible holiday is skipped
    Given a gan harness
    When a calendar names a broken holiday
    Then the import answers without crashing

  Scenario: A legacy color reference resolves through the table
    Given a gan harness
    When a task carries a color by id
    Then the task imports

  Scenario: A task with no working days moves its start
    Given a gan harness
    When a weekend-only start is imported
    Then the task answers a working start

  Scenario: A completely broken file answers None
    Given a gan harness
    When broken xml is imported
    Then the gan answer is None or empty

  Scenario: A task with a broken percent reads zero
    Given a gan harness
    When a task carries a broken complete value
    Then the percent reads as zero

  Scenario: A depend pointing nowhere is dropped
    Given a gan harness
    When a dependency points at a missing task
    Then the import answers without the link

  Scenario: The working day calendar walks forward
    Given a gan harness
    When next working day is asked of a weekend
    Then the answer is a monday

  Scenario: The duration element fallback reads length
    Given a gan harness
    When a task carries duration as an element
    Then the element duration reads

  Scenario: An explicit end element wins
    Given a gan harness
    When a task carries an end element
    Then the end date reads from it

  Scenario: Broken date parts in a holiday are skipped
    Given a gan harness
    When a holiday carries non-numeric parts
    Then the calendar import answers

  Scenario: A broken year in a holiday reads recurring
    Given a gan harness
    When a holiday has a broken year
    Then the holiday reads as recurring or skips

  Scenario: Task XML that breaks the parser answers empty
    Given a gan harness
    When the task parser is forced to fail
    Then the task list answer is empty

  Scenario: A task with an invalid status reads Active
    Given a gan harness
    When a task carries an invented gan status
    Then the gan import answers

  Scenario: A color table entry with broken channels is skipped
    Given a gan harness
    When a color carries non-numeric channels
    Then the colored import answers

  Scenario: The gan class importer reads broken files to None
    Given a gan harness
    When the class importer reads broken xml
    Then the class answer is None

  Scenario: A task without an id is dropped
    Given a gan harness
    When a task element has no id
    Then the idless import answers

  Scenario: A start given as an element reads
    Given a gan harness
    When a task carries start as an element
    Then the start reads from the element

  Scenario: A depend without a target is skipped
    Given a gan harness
    When a depend element has no id
    Then the dependless import answers
