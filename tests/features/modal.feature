Feature: Making a dialog modal without breaking it
  The grab handover between popup and dialog is pinned in
  dialog_chrome.feature; the retry logic of grab_when_visible itself
  was not. These scenarios pin the retry, the giving up, and the quiet
  teardown paths. They need no display: the window is a stand-in whose
  viewability the test controls.

  Scenario: A viewable window is grabbed at once
    Given a stand-in window that is viewable
    When the grab is requested
    Then the grab was set
    And no retry was scheduled

  Scenario: An unviewable window is retried later
    Given a stand-in window that is not yet viewable
    When the grab is requested
    Then no grab was set
    And a retry was scheduled

  Scenario: A window that never appears is left non-modal
    Given a stand-in window that is never viewable
    When the grab is requested at the last attempt
    Then no grab was set
    And no retry was scheduled

  Scenario: A destroyed window ends the retry quietly
    Given a stand-in window that does not exist
    When the grab is requested
    Then no grab was set
    And no retry was scheduled
