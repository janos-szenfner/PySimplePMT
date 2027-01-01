Feature: The formatting style bar
  The style bar is the row of emphasis, colour and preset controls in the
  icon toolbar. These scenarios pin its construction, its presses and the
  popups. They need a display and skip where there is none.

  Scenario: The bar builds with every control
    Given a Tk root for the style bar
    When a style bar is built
    Then every control exists

  Scenario: The controls start disabled
    Given a Tk root for the style bar
    When a style bar is built
    Then the buttons are disabled

  Scenario: Enabling the bar wakes the buttons
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a bold selection
    Then the buttons are enabled
    And the bold toggle reads as pressed

  Scenario: Pressing bold applies the inverse
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And the bold button is pressed
    Then bold on is applied

  Scenario: Pressing a live toggle turns it off
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a bold selection
    And the bold button is pressed
    Then bold off is applied

  Scenario: A disabled bar applies nothing
    Given a Tk root for the style bar
    When a style bar is built
    And the bold button is pressed
    Then nothing is applied

  Scenario: A handler error does not take the bar down
    Given a Tk root for the style bar
    When a style bar is built with a broken handler
    And the bar is enabled with a plain selection
    And the bold button is pressed
    Then the bar is still there

  Scenario: The ink button opens the palette
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And the ink button is pressed
    Then a swatch popup opens

  Scenario: Picking a swatch applies its colour
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And a swatch popup is opened directly
    And the first swatch is picked
    Then the colour is applied

  Scenario: The clear swatch applies nothing-colour
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And a swatch popup is opened directly
    And the clear swatch is picked
    Then a clear colour is applied

  Scenario: The preset menu items have sections
    Given a Tk root for the style bar
    When a style bar is built
    And the preset items are asked for
    Then a default entry heads the list
    And the standard section is there

  Scenario: Custom presets add their own section
    Given a Tk root for the style bar
    When a style bar is built
    And the preset items are asked with a custom present
    Then the custom section is there

  Scenario: The preset menu opens over the button
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And the presets button is pressed
    Then a dropdown opens

  Scenario: The state sweep survives dead buttons
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And one button is destroyed first
    Then the state sweep does not raise

  Scenario: Colours show on the indicators
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a coloured selection
    Then the indicators show the colours

  Scenario: The custom picker applies the chosen colour
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And a swatch popup is opened directly
    And the custom picker answers a colour
    Then the chosen colour is applied

  Scenario: The popup close releases it
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And a swatch popup is opened directly
    And the popup is closed
    Then the popup is gone

  Scenario: A pick through a broken handler is swallowed
    Given a Tk root for the style bar
    When a style bar is built
    And the bar is enabled with a plain selection
    And a popup with a broken pick is opened
    And the first swatch is picked
    Then the popup is gone
