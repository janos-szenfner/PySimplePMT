Feature: The Gantt chart widget, deeply driven
  Zoom, resize, scrolling, theme and export paths driven directly on a
  constructed chart. Needs a display.

  Scenario: Zoom in and out move the level
    Given a Gantt chart on a small project
    When the zoom is raised and lowered
    Then the zoom level moved both ways

  Scenario: Zoom clamps at the limits
    Given a Gantt chart on a small project
    When the zoom is forced past both ends
    Then the zoom stays inside the bounds

  Scenario: A repeat zoom to the same level does not redraw
    Given a Gantt chart on a small project
    When the zoom is set to its own level
    Then no redraw was scheduled

  Scenario: Zoom reset returns to one
    Given a Gantt chart on a small project
    When the zoom is doubled then reset
    Then the zoom is one again

  Scenario: Zoom to fit with an unsized pane is a no-op
    Given a Gantt chart on a small project
    Then zooming to fit does not raise

  Scenario: A resize event from a child is ignored
    Given a Gantt chart on a small project
    When a resize event arrives from a child widget
    Then no resize job is armed

  Scenario: A resize event arms the settle timer
    Given a Gantt chart on a small project
    When a resize event arrives from the chart itself
    Then a resize job is armed

  Scenario: Destroying cancels a pending resize
    Given a Gantt chart on a small project
    When a resize is armed and the chart destroyed
    Then nothing raises

  Scenario: The theme apply redraws
    Given a Gantt chart on a small project
    Then applying the theme does not raise

  Scenario: Releasing a missing photo is quiet
    Given a Gantt chart on a small project
    Then releasing the photo twice does not raise

  Scenario: The message helper draws text
    Given a Gantt chart on a small project
    Then showing a message does not raise

  Scenario: The wheel handler answers steps
    Given a Gantt chart on a small project
    Then the wheel helpers behave

  Scenario: Exporting PNG and PDF reaches the exporters
    Given a Gantt chart on a small project
    When both exports are fired with patched writers
    Then both writers were called

  Scenario: Clearing the chart shows the empty message
    Given a Gantt chart on a small project
    When the chart is cleared
    Then the chart frame holds the message

  Scenario: Setting a new project redraws
    Given a Gantt chart on a small project
    When a fresh project is set
    Then the chart carries it

  Scenario: The selection machinery settles
    Given a Gantt chart on a small project
    Then driving the selection methods does not raise

  Scenario: Settings snapshots answer
    Given a Gantt chart on a small project
    Then the settings snapshots answer their kinds

  Scenario: The real draw renders the small project
    Given a Gantt chart on a small project
    When the real draw runs
    Then a photo is on screen

  Scenario: The draw failure shows the error message
    Given a Gantt chart on a small project
    When the real draw runs with rendering broken
    Then the error message shows instead

  Scenario: The draw wires a baseline slot
    Given a Gantt chart on a small project
    When a baseline is wired and the real draw runs
    Then a photo is on screen

  Scenario: set_task_list binds and redraws
    Given a Gantt chart on a small project
    When a task list is introduced
    Then the chart carries the list

  Scenario: The selection redraw requeues on change
    Given a Gantt chart on a small project
    When the selection changes underneath
    Then the settle timer armed

  Scenario: set_active_baseline remembers the slot
    Given a Gantt chart on a small project
    When a baseline slot is set
    Then the chart remembers it

  Scenario: build_figure answers a figure
    Given a Gantt chart on a small project
    Then building the figure answers one

  Scenario: The resize settle fires the redraw
    Given a Gantt chart on a small project
    When the resize settle runs directly
    Then nothing raises

  Scenario: Releasing a real photo clears it
    Given a Gantt chart on a small project
    When a real photo is released
    Then the photo reference is None

  Scenario: Zoom to fit with zero natural width is a no-op
    Given a Gantt chart on a small project
    When fit is asked with a zero-width plan
    Then the zoom is unchanged

  Scenario: A resize schedules and settles the redraw
    Given a Gantt chart on a small project
    When the chart is resized and settles
    Then the chart still stands

  Scenario: The selection settle timer fires
    Given a Gantt chart on a small project
    When a selection settle fires
    Then the chart still stands

  Scenario: Destroying the chart cancels its timers
    Given a Gantt chart on a small project
    When the chart is destroyed mid-resize
    Then nothing went wrong
