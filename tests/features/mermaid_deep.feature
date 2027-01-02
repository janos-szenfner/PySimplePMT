Feature: Mermaid importer deep machinery
  Covering the compatibility shims, metadata paths and error branches.

  Scenario: The compat task id generator answers all its branches
    Given a mermaid importer harness
    When task ids are generated for every shape of input
    Then every generated id is unique

  Scenario: The compat date formatter writes mermaid dates
    Given a mermaid importer harness
    When a date is formatted the compat way
    Then the string reads as a mermaid date

  Scenario: The compat duration reader answers for milestones and tasks
    Given a mermaid importer harness
    When durations are read for a milestone and a task
    Then the milestone reads zero and the task its span

  Scenario: The compat exporter writes a file
    Given a mermaid importer harness
    When the compat exporter writes the project
    Then the mermaid file exists

  Scenario: The compat exporter answers False on failure
    Given a mermaid importer harness
    When the compat exporter writes somewhere impossible
    Then the answer is False

  Scenario: A malformed metadata line is ignored not fatal
    Given a mermaid importer harness
    When a chart with broken metadata is imported
    Then the import answers without the metadata

  Scenario: An unknown task status reads as Active
    Given a mermaid importer harness
    When a chart carries an invented status
    Then the task imports anyway

  Scenario: A chart with no sections imports flat
    Given a mermaid importer harness
    When a plain flat chart is imported
    Then the tasks land at the top level

  Scenario: A completely empty chart answers None
    Given a mermaid importer harness
    When empty content is imported
    Then the answer is None or empty

  Scenario: Garbage content answers without crashing
    Given a mermaid importer harness
    When garbage is imported
    Then the answer is None or empty

  Scenario: The dependency sort orders predecessors first
    Given a mermaid importer harness
    When a chain of tasks is sorted for dependencies
    Then predecessors come before their successors

  Scenario: The content generator delegates to the real one
    Given a mermaid importer harness
    When the compat content generator runs
    Then mermaid content comes back

  Scenario: Duplicate ids fall to the counter branch
    Given a mermaid importer harness
    When two tasks share a colliding id shape
    Then both still get distinct ids

  Scenario: A file that cannot be read answers None
    Given a mermaid importer harness
    When a missing file is imported
    Then the file answer is None

  Scenario: The dependency parser reads bare ids
    Given a mermaid importer harness
    When a bare dependency tail is parsed
    Then the parse answers cleanly

  Scenario: Metadata with malformed entries restores what it can
    Given a mermaid importer harness
    When a chart carries metadata with broken entries
    Then the import answers without crashing

  Scenario: Metadata with unreadable progress warns and skips
    Given a mermaid importer harness
    When a chart carries metadata with bad progress
    Then the import answers without crashing

  Scenario: Metadata with malformed links skips them
    Given a mermaid importer harness
    When a chart carries metadata with broken links
    Then the import answers without crashing

  Scenario: An importer that fails mid-parse answers None
    Given a mermaid importer harness
    When the parse machinery is forced to fail
    Then the failure answer is None
