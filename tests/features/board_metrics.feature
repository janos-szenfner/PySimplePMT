Feature: The dashboard's arithmetic reads the plan honestly
  The drawn panels are pinned in tests/test_boards.py; what they draw
  with - the numbers behind the panels, the lane packing and the label
  clipping - had no test at all. These scenarios pin the arithmetic
  itself: a panel can only lie when these do. Nothing here needs a
  display.

  # ---- weighted progress -------------------------------------------------

  Scenario: Progress is weighted by duration, not counted by rows
    Given top-level rows of 8 days at 0 percent and 2 days at 100 percent
    When the weighted progress is worked out
    Then the weighted progress is 20 percent

  Scenario: Rows below the top level do not count twice
    Given a top-level row of 4 days at 50 percent with a child at 100 percent
    When the weighted progress is worked out
    Then the weighted progress is 50 percent

  Scenario: A durationless plan reports no progress
    Given top-level rows of 0 days at 80 percent
    When the weighted progress is worked out
    Then the weighted progress is 0 percent

  # ---- the donut's slices -------------------------------------------------

  Scenario: The donut sums days per type
    Given rows of two 3-day Tasks and one 2-day Phase
    When the durations are totalled by type
    Then the Task slice is 6 days
    And the Phase slice is 2 days

  Scenario: Milestone rows form their own slice whatever their type
    Given a 0-day milestone row typed as a Task
    When the durations are totalled by type
    Then the Milestone slice is present

  Scenario: The slices follow the model's type order
    Given rows of a 2-day Task and a 3-day Phase and a 1-day Milestone flag
    When the durations are totalled by type
    Then the slices come in the order Phase, Task, Milestone

  # ---- the summary box ----------------------------------------------------

  Scenario: The KPI completion matches the weighted progress
    Given top-level rows of 8 days at 0 percent and 2 days at 100 percent
    When the KPI metrics are worked out
    Then the completion is 20 percent

  Scenario: Blank status rows count as active
    Given rows with one blank status and one Estimated status
    When the KPI metrics are worked out
    Then the active share is 50 percent
    And the estimated share is 50 percent

  Scenario: The three shares come to a hundred
    Given rows with one blank status one Estimated and one Inactive
    When the KPI metrics are worked out
    Then the three shares sum to 100 percent

  Scenario: The scope sums the top level only
    Given a top-level row of 4 days with a 3-day child
    When the KPI metrics are worked out
    Then the total scope is 4 days

  # ---- label clipping -----------------------------------------------------

  Scenario: A label that fits is returned whole
    Given a pen measuring 10 pixels per character
    When "short" is clipped to 100 pixels
    Then the clipped text is "short"

  Scenario: A long label is cut with an ellipsis
    Given a pen measuring 10 pixels per character
    When "a very long label indeed" is clipped to 50 pixels
    Then the clipped text ends with the ellipsis
    And the clipped text fits in 50 pixels

  Scenario: A hopeless width clips to nothing
    Given a pen measuring 10 pixels per character
    When "abc" is clipped to 5 pixels
    Then the clipped text is empty

  # ---- month arithmetic ---------------------------------------------------

  Scenario: Adding months stays inside the year
    When 2 months are added to March 2026
    Then the month lands on May 2026

  Scenario: Adding months crosses the year end
    When 3 months are added to November 2026
    Then the month lands on February 2027

  Scenario: The landing day is always the first
    When 1 month is added to January 31st 2026
    Then the day of the landing date is 1

  # ---- lane packing -------------------------------------------------------

  Scenario: Non-overlapping bars share one sub-lane
    Given a lane whose first bar ends at 100
    When a bar starting at 150 asks for a sub-lane
    Then it is given sub-lane 0

  Scenario: Overlapping bars stack onto the next sub-lane
    Given a lane whose first bar ends at 100
    When a bar starting at 50 asks for a sub-lane
    Then it is given sub-lane 1

  Scenario: The packing caps at two sub-lanes
    Given a lane whose first two bars end at 100
    When a bar starting at 50 asks for a sub-lane
    Then it is given at most sub-lane 1

  # ---- callout spreading ---------------------------------------------------

  Scenario: A lonely callout keeps its date position
    When a callout at 200 is spread with no neighbours
    Then it stays within reach of 200

  Scenario: A crowded callout slides off its neighbour
    When a callout at 200 is spread with a neighbour at 200
    Then it lands at least 120 away from the neighbour

  Scenario: A callout never slides past the panel's right edge
    When a callout at 890 is spread with no neighbours in a panel ending at 900
    Then it lands at or before 790
