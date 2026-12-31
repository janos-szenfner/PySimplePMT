Feature: The baseline set and clear dialogs
  The dialogs the Baselines ribbon opens had almost no test - the
  manager behind them is pinned in baselines.feature, but the dialogs'
  own choices were not. These scenarios pin what the dialogs do with a
  click of OK. They need a display and skip where there is none; the
  confirmation boxes are faked.

  Scenario: The set dialog opens on the active slot
    Given a Tk root and a project with a baseline manager
    And slot 2 is the active baseline
    When the set dialog is opened
    Then the chosen slot is slot 2's label

  Scenario: OK captures the baseline without switching comparison on
    Given a Tk root and a project with a baseline manager
    When the set dialog is opened
    And OK is pressed
    Then baseline 1 is set
    And no slot is active

  Scenario: OK with the roll-up ticked rolls the baseline up
    Given a Tk root and a project with a baseline manager
    When the set dialog is opened
    And the roll-up box is ticked
    And OK is pressed
    Then the capture was asked to roll up

  Scenario: The clear dialog asks before clearing
    Given a Tk root and a project with a baseline manager
    And baseline 1 is captured
    When the clear dialog is opened
    And OK is pressed with the confirmation answered no
    Then baseline 1 is still set

  Scenario: A confirmed clear clears
    Given a Tk root and a project with a baseline manager
    And baseline 1 is captured
    When the clear dialog is opened
    And OK is pressed with the confirmation answered yes
    Then baseline 1 is unset

  Scenario: Clearing an unset slot says so instead of asking
    Given a Tk root and a project with a baseline manager
    When the clear dialog is opened
    And OK is pressed
    Then the already-unset box was shown
    And no confirmation was asked
