Feature: The resource settings editors, deeply driven
  The interaction methods of the four editors and the settings window,
  driven directly on constructed widgets. Needs a display.

  Scenario: Capacity entry drives a custom spread
    Given a resource editor with teams
    When the capacity is set to 20 FTE-style
    Then the daily hours sum to the weekly target

  Scenario: Capacity entry with the weekly unit
    Given a resource editor with teams
    When the capacity is set to 35 hours a week
    Then the daily hours sum to 35

  Scenario: A bad capacity entry fails the dialog
    Given a resource editor with teams
    When the capacity is set to garbage
    Then the editor shows a failure

  Scenario: Editing a daily hour switches the pattern to custom
    Given a resource editor with teams
    When a daily hour entry is edited
    Then the schedule reads custom

  Scenario: A bad daily hour fails the dialog
    Given a resource editor with teams
    When a daily hour entry is set to garbage
    Then the editor shows a failure

  Scenario: The type change repaints for generic
    Given a resource editor with teams
    When the type is switched to generic and back
    Then the dialog still stands

  Scenario: Adding a team with a split
    Given a resource editor with teams
    When the QA team is added at 50 percent
    Then the team grid lists QA at 50 percent

  Scenario: Adding a team with a bad split fails
    Given a resource editor with teams
    When the QA team is added with a garbage split
    Then the editor shows a failure

  Scenario: Removing a team takes it off the grid
    Given a resource editor with teams
    When the QA team is added at 50 percent
    And the QA row is selected and removed
    Then the team grid is empty

  Scenario: Double-clicking a team edits its split
    Given a resource editor with teams
    When the QA team is added at 50 percent
    And the QA split is edited to 25 by dialog
    Then the team grid lists QA at 25 percent

  Scenario: A cancelled split dialog changes nothing
    Given a resource editor with teams
    When the QA team is added at 50 percent
    And the QA split dialog is cancelled
    Then the team grid lists QA at 50 percent

  Scenario: Loading a dressed resource fills the form
    Given a resource editor for a dressed resource
    Then the name entry carries the resource name

  Scenario: Saving edits the existing resource
    Given a resource editor for a dressed resource
    When the name is changed and saved
    Then the resource carries the new name

  Scenario: Saving a named resource without a name fails
    Given a resource editor with teams
    When a named resource is saved without a name
    Then the editor shows a failure

  Scenario: Saving with a negative team split fails
    Given a resource editor with teams
    When the QA team is assigned at minus five
    Then the save shows a failure

  Scenario: The split validator answers numbers
    Given a resource editor with teams
    Then the split validator parses and rejects correctly

  Scenario: The team editor adds a member
    Given a team editor with resources
    When John is added at 80 percent
    Then the allocations carry John at 80

  Scenario: Adding without a selection fails
    Given a team editor with resources
    When a member is added with nothing selected
    Then the editor shows a failure

  Scenario: Adding with a garbage split fails
    Given a team editor with resources
    When John is added with a garbage split
    Then the editor shows a failure

  Scenario: Removing the selected member
    Given a team editor with resources
    When John is added at 80 percent
    And John is selected and removed
    Then the allocations are empty

  Scenario: Editing a member split by dialog
    Given a team editor with resources
    When John is added at 80 percent
    And John's split is edited to 40 by dialog
    Then the allocations carry John at 40

  Scenario: The fixed mode enables the capacity entry
    Given a team editor with resources
    When the mode is switched to fixed
    Then the fixed entry is enabled

  Scenario: The fixed summary reads the entry
    Given a team editor with resources
    When the mode is switched to fixed
    And the fixed capacity is set to 30
    Then the summary mentions fixed

  Scenario: The dynamic summary totals the members
    Given a team editor with resources
    When John is added at 80 percent
    Then the summary mentions aggregated

  Scenario: Saving a team without a name fails
    Given a team editor with resources
    When the team is saved without a name
    Then the editor shows a failure

  Scenario: Saving a new team registers it
    Given a team editor with resources
    When the team is named and saved
    Then the repo carries the new team

  Scenario: Loading a dressed team fills the form
    Given a team editor for a dressed team
    Then the team name entry carries the team name

  Scenario: The material editor builds and saves
    Given a material editor
    When the material is named and saved
    Then the repo carries the new material

  Scenario: The material editor fails without a name
    Given a material editor
    When the material is saved without a name
    Then the editor shows a failure

  Scenario: The material editor fails on a garbage rate
    Given a material editor
    When the material is saved with a garbage rate
    Then the editor shows a failure

  Scenario: Loading a dressed material fills the form
    Given a material editor for a dressed material
    Then the material entries carry its values

  Scenario: Editing a material writes it back
    Given a material editor for a dressed material
    When the material rate is changed and saved
    Then the material carries the new rate

  Scenario: The cost editor builds and saves
    Given a cost editor
    When the cost is named and saved
    Then the repo carries the new cost

  Scenario: The cost editor fails without a name
    Given a cost editor
    When the cost is saved without a name
    Then the editor shows a failure

  Scenario: Loading a dressed cost fills the form
    Given a cost editor for a dressed cost
    Then the cost entries carry its values

  Scenario: Copying and pasting a resource duplicates it
    Given a settings window with one of everything
    When the resource is copied and pasted
    Then a copy of the resource exists

  Scenario: Copying and pasting a team duplicates it
    Given a settings window with one of everything
    When the team is copied and pasted
    Then a copy of the team exists

  Scenario: Copying and pasting a material duplicates it
    Given a settings window with one of everything
    When the material is copied and pasted
    Then a copy of the material exists

  Scenario: Copying and pasting a cost duplicates it
    Given a settings window with one of everything
    When the cost is copied and pasted
    Then a copy of the cost exists

  Scenario: Pasting twice makes a numbered copy
    Given a settings window with one of everything
    When the resource is copied and pasted twice
    Then a numbered copy exists

  Scenario: Copying nothing does nothing
    Given a settings window with one of everything
    When nothing is selected and copy is pressed
    Then the clipboard stays empty

  Scenario: Deleting a resource the reader confirms
    Given a settings window with one of everything
    When the resource is deleted with a yes
    Then the resource is gone

  Scenario: Deleting a resource the reader refuses
    Given a settings window with one of everything
    When the resource is deleted with a no
    Then the resource remains

  Scenario: Deleting a team the reader confirms
    Given a settings window with one of everything
    When the team is deleted with a yes
    Then the team is gone

  Scenario: Deleting a material the reader confirms
    Given a settings window with one of everything
    When the material is deleted with a yes
    Then the material is gone

  Scenario: Deleting a cost the reader confirms
    Given a settings window with one of everything
    When the cost is deleted with a yes
    Then the cost is gone

  Scenario: The copy hotkey copies the selection
    Given a settings window with one of everything
    When the resource is selected and copy is hotkeyed
    Then the clipboard holds a resource

  Scenario: Hotkeys pass through inside an entry
    Given a settings window with one of everything
    When copy is hotkeyed from inside an entry
    Then the clipboard stays empty

  Scenario: The unique namer walks the copies
    Given a settings window with one of everything
    Then unique naming walks the copy chain

  Scenario: Filtering resources by query and type
    Given a settings window with one of everything
    Then the resource filter narrows correctly

  Scenario: The create hotkey opens the right editor
    Given a settings window with one of everything
    When the create hotkey fires on each tab
    Then each editor opened

  Scenario: The alt-key net catches the create shortcut
    Given a settings window with one of everything
    When alt-dot is pressed as an event
    Then an editor opened

  Scenario: Editing a resource through its id
    Given a settings window with one of everything
    When edit resource is called with an id
    Then a resource editor opened

  Scenario: Editing a team through its id
    Given a settings window with one of everything
    When edit team is called with an id
    Then a team editor opened

  Scenario: Editing a material through its id
    Given a settings window with one of everything
    When edit material is called with an id
    Then a material editor opened

  Scenario: Editing a cost through its id
    Given a settings window with one of everything
    When edit cost is called with an id
    Then a cost editor opened

  Scenario: Editing with nothing selected does nothing
    Given a settings window with one of everything
    When edit resource is called bare
    Then no editor opened

  Scenario: Pasting the wrong kind does nothing
    Given a settings window with one of everything
    When a resource is copied but pasted on the teams tab
    Then no extra team exists

  Scenario: Pasting an empty clipboard does nothing
    Given a settings window with one of everything
    When paste is pressed with an empty clipboard
    Then the pool is unchanged

  Scenario: Deleting with nothing selected does nothing
    Given a settings window with one of everything
    When delete is pressed with nothing selected
    Then the pool is unchanged

  Scenario: The pool-changed callback fires
    Given a settings window with one of everything
    Then pool changed reaches the callback

  Scenario: The theme apply repaints the grids
    Given a settings window with one of everything
    Then applying the theme does not raise

  Scenario: The paste hotkey pastes the clipboard
    Given a settings window with one of everything
    When the resource is copied and the paste hotkey fires
    Then a copy of the resource exists

  Scenario: Days off render as a summary
    Given a settings window with one of everything
    Then the days-off summary formats both ways

  Scenario: The resource grid row carries allocation tags
    Given a settings window with one of everything
    Then the grid row builder answers for each type

  Scenario: Selecting a row in each tab enables its buttons
    Given a settings window with one of everything
    When each row is selected in turn
    Then the edit buttons wake

  Scenario: Saving the window calls on_save
    Given a settings window with one of everything
    Then saving changes reaches the callback
