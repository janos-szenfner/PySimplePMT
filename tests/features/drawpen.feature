Feature: The two pens draw the same primitives
  The dashboard and the timeline draw through one pen interface, onto a
  Tk canvas on screen and into a Pillow image for export. Only the image
  pen's existence was pinned - the canvas pen's primitives, the dashed
  line arithmetic and the abstract contract had no test. The canvas
  scenarios need a display and skip where there is none.

  # ---- the contract --------------------------------------------------------

  Scenario: The base pen draws nothing itself
    When a base pen is asked to draw a rectangle
    Then the answer is NotImplementedError

  # ---- the canvas pen --------------------------------------------------------

  Scenario: Every primitive lands on the canvas
    Given a Tk canvas with a canvas pen
    When one of each primitive is drawn
    Then the canvas holds at least 7 items

  Scenario: A rounded rectangle traces a polygon
    Given a Tk canvas with a canvas pen
    When a rounded rectangle is drawn
    Then the item is a polygon

  Scenario: A zero-radius corner falls back to a rectangle
    Given a Tk canvas with a canvas pen
    When a rounded rectangle with radius zero is drawn
    Then the item is a rectangle

  Scenario: Text width is measured in pixels
    Given a Tk canvas with a canvas pen
    When a label of ten characters is measured
    Then the width is a positive number

  Scenario: A longer label measures wider
    Given a Tk canvas with a canvas pen
    When two labels of different lengths are measured
    Then the longer one measures wider

  # ---- the image pen's extras ------------------------------------------------

  Scenario: A dashed rectangle keeps its fill and dashes its border
    Given an image pen
    When a dashed filled rectangle is drawn
    Then the fill colour lands inside
    And the border pixels are not one unbroken run

  Scenario: A dashed polyline draws only the on-segments
    Given an image pen
    When a dashed line is drawn across the image
    Then some pixels along the line stay blank

  Scenario: An undashed line is one unbroken run
    Given an image pen
    When a solid line is drawn across the image
    Then every pixel along the line is painted

  Scenario: Scaled drawing lands scaled up
    Given an image pen scaled twice over
    When a small rectangle is drawn
    Then the painted region is twice as wide

  Scenario: Text width without an interpreter is an estimate
    Given an image pen
    When a label is measured
    Then the width is a positive number
