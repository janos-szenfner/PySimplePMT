Feature: The application icon drawing
  The logo-missing fallback and the Tk photo conversion paths.

  Scenario: The icon draws at several sizes
    Then drawing the icon answers images

  Scenario: A missing logo draws a blank tile
    Given the logo cannot be read
    Then the icon still answers an image

  Scenario: The photo conversion answers a Tk image
    Then the photo conversion answers something or nothing cleanly

  Scenario: A broken draw answers None
    Given the draw itself is broken
    Then the photo conversion answers None
