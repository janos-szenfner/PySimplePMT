"""
pytest-bdd tests for the 4-Panel Resource Planning Matrix.

Run with:
    python3 -m pytest tests/test_resource_board_bdd.py -q

These tests require a display because they build the full GanttApp.
"""
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import ttk

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.views import theme
from gantt_app.core.models import Project, Task
from gantt_app.core.resource_model import (
    CostResource, Resource, ResourceRepository, ResourceType,
    SchedulePattern, TeamPool,
)


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

pytestmark = [
    pytest.mark.skipif(not HAVE_DISPLAY, reason="needs a display"),
]

scenarios("features/resource_board.feature")


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _find_task(project, name):
    for task in project.tasks:
        if task.name == name:
            return task
    raise AssertionError(f"task {name!r} not found")


def _find_resource(project, name):
    for resource in project.resource_repository.resources.values():
        if resource.name == name:
            return resource
    raise AssertionError(f"resource {name!r} not found")


def _find_team(project, name):
    for team in project.resource_repository.teams.values():
        if team.name == name:
            return team
    raise AssertionError(f"team {name!r} not found")


def _button_text(widget):
    try:
        return widget.cget("text") or ""
    except tk.TclError:
        return ""


def _children_texts(container):
    return [_button_text(w) for w in container.winfo_children()]


def _all_tree_items(tree):
    """Return (text, values) for every item in a ttk.Treeview."""
    result = []
    def visit(parent=""):
        for item in tree.get_children(parent):
            text = tree.item(item, "text")
            values = tree.item(item, "values")
            result.append((text, values))
            visit(item)
    visit()
    return result


def _task_list_texts(app):
    tree = app.resource_board.task_tree
    app.resource_board.update_idletasks()
    return _all_tree_items(tree)


# ------------------------------------------------------------------
# GIVEN
# ------------------------------------------------------------------
@given("the application is started", target_fixture="app")
def the_application_is_started():
    import customtkinter as ctk
    from gantt_app.main import GanttApp

    ctk.set_appearance_mode("light")
    app = GanttApp()
    app.withdraw()
    app.update_idletasks()
    yield app
    try:
        app.destroy()
    except tk.TclError:
        pass


@given("a resource board with a project that has unassigned and assigned tasks")
def a_resource_board_with_a_project_that_has_unassigned_and_assigned_tasks(app):
    _setup_common_project(app.project)

    unassigned1 = Task(
        id="rbt-001", name="Requirements Gathering",
        start_date=datetime(2026, 1, 1),
        end_date=datetime(2026, 1, 2),
        task_type="Task",
    )
    unassigned1.__post_init__()
    app.project.add_task(unassigned1)

    unassigned2 = Task(
        id="rbt-002", name="API Integration",
        start_date=datetime(2026, 1, 3),
        end_date=datetime(2026, 1, 4),
        task_type="Task",
    )
    unassigned2.__post_init__()
    app.project.add_task(unassigned2)

    assigned = Task(
        id="rbt-003", name="Database Migration",
        start_date=datetime(2026, 1, 5),
        end_date=datetime(2026, 1, 6),
        task_type="Task",
        resource_assignments=[{
            "resource_id": "r2",
            "estimated_hours": 16.0,
            "resource_split": 100.0,
        }],
    )
    assigned.__post_init__()
    app.project.add_task(assigned)

    app.project.renumber_task_ids()
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with a project that has two unassigned tasks")
def a_resource_board_with_a_project_that_has_two_unassigned_tasks(app):
    _setup_common_project(app.project)

    for name, start in (
        ("Requirements Gathering", datetime(2026, 1, 1)),
        ("API Integration", datetime(2026, 1, 3)),
    ):
        task = Task(
            id=app.project.next_task_id(), name=name,
            start_date=start,
            end_date=start + timedelta(days=1),
            task_type="Task",
        )
        task.__post_init__()
        app.project.add_task(task)

    app.project.renumber_task_ids()
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with a project that has resources and a team")
def a_resource_board_with_a_project_that_has_resources_and_a_team(app):
    _setup_common_project(app.project)
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with a long-named resource")
def a_resource_board_with_a_long_named_resource(app):
    _setup_common_project(app.project)
    resource = app.project.resource_repository.resources["r2"]
    resource.name = "DevOps Lead Placeholder Number One"
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with a project that has an assigned task")
def a_resource_board_with_a_project_that_has_an_assigned_task(app):
    _setup_common_project(app.project)

    assigned = Task(
        id="rbt-100", name="Database Migration",
        start_date=datetime(2026, 1, 5),
        end_date=datetime(2026, 1, 6),
        task_type="Task",
        resource_assignments=[{
            "resource_id": "r1",
            "estimated_hours": 16.0,
            "resource_split": 100.0,
        }],
    )
    assigned.__post_init__()
    app.project.add_task(assigned)
    app.project.renumber_task_ids()
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with a task spanning multiple weeks")
def a_resource_board_with_a_task_spanning_multiple_weeks(app):
    _setup_common_project(app.project)
    task = Task(
        id="timeline", name="Multi-week delivery",
        start_date=datetime(2026, 1, 1),
        end_date=datetime(2026, 1, 20),
        task_type="Task",
    )
    task.__post_init__()
    app.project.add_task(task)
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with an existing overbooked allocation")
def a_resource_board_with_an_existing_overbooked_allocation(app):
    a_resource_board_with_a_task_spanning_multiple_weeks(app)
    resource = app.project.resource_repository.resources["r1"]
    resource.team_memberships = {"t1": 1.25}
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@given("a resource board with an overloaded resource")
def a_resource_board_with_an_overloaded_resource(app):
    _setup_common_project(app.project)

    overloaded = Task(
        id="rbt-200", name="Overtime Task",
        start_date=datetime(2026, 1, 5),
        end_date=datetime(2026, 1, 5),
        task_type="Task",
        resource_assignments=[{
            "resource_id": "r1",
            "estimated_hours": 60.0,
            "resource_split": 100.0,
        }],
    )
    overloaded.__post_init__()
    app.project.add_task(overloaded)
    app.project.renumber_task_ids()
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


def _setup_common_project(project: Project):
    project.tasks.clear()
    repo = ResourceRepository()
    repo.resources["r1"] = Resource(
        id="r1", name="Jane Smith",
        resource_type=ResourceType.NAMED, role_type="Dev",
        weekly_capacity_hours=40.0,
        schedule_pattern=SchedulePattern.STANDARD)
    repo.resources["r2"] = Resource(
        id="r2", name="John Doe",
        resource_type=ResourceType.NAMED, role_type="QA",
        weekly_capacity_hours=40.0,
        schedule_pattern=SchedulePattern.STANDARD)
    repo.teams["t1"] = TeamPool(
        id="t1", name="Core QA Team",
        schedule_pattern=SchedulePattern.STANDARD,
        is_fixed_capacity=True, fixed_hours=80.0)
    project.resource_repository = repo


# ------------------------------------------------------------------
# WHEN
# ------------------------------------------------------------------
@when("the user switches the application to night mode")
def the_user_switches_the_application_to_night_mode(app):
    app.theme_controller.set_mode(theme.MODE_DARK, remember=False)
    app.update_idletasks()


@when("the user switches the application to day mode")
def the_user_switches_the_application_to_day_mode(app):
    app.theme_controller.set_mode(theme.MODE_LIGHT, remember=False)
    app.update_idletasks()


@when("the user turns on resource planning")
def the_user_turns_on_resource_planning(app):
    app._show_view("Resource Planning")
    app.update_idletasks()


@when("the user turns off resource planning")
def the_user_turns_off_resource_planning(app):
    app._show_view("Task Planning")
    app.update_idletasks()


@when(parsers.parse('the user clicks the "{name}" tab'))
def the_user_clicks_the_tab(app, name):
    app._on_tab_selected(name)
    app.update_idletasks()


@when(parsers.parse('the user searches the task list for "{text}"'))
def the_user_searches_the_task_list_for(app, text):
    app.resource_board.backlog_search.delete(0, tk.END)
    app.resource_board.backlog_search.insert(0, text)
    app.resource_board._filter_task_list()
    app.resource_board.update_idletasks()


@when(parsers.parse('the user selects the "{name}" task'))
def the_user_selects_the_task(app, name):
    task = _find_task(app.project, name)
    tree = app.resource_board.task_tree
    tree.selection_set(task.id)
    tree.event_generate("<<TreeviewSelect>>")
    app.resource_board.update_idletasks()


@when(parsers.parse(
    'the user selects the "{name}" task without rebuilding the task list'))
def the_user_selects_without_rebuilding(app, name, monkeypatch):
    rebuilds = []
    monkeypatch.setattr(
        app.resource_board, "_filter_task_list", lambda: rebuilds.append(True))
    the_user_selects_the_task(app, name)
    assert not rebuilds, "selecting a task rebuilt the tree and risks recursion"


@when(parsers.parse('the user selects the "{name}" resource'))
def the_user_selects_the_resource(app, name):
    entity = _find_resource(app.project, name)
    app.resource_board._select_resource(entity.id)
    app.resource_board.update_idletasks()


@when(parsers.parse('the user selects the "{name}" team'))
def the_user_selects_the_team(app, name):
    entity = _find_team(app.project, name)
    app.resource_board._select_resource(entity.id)
    app.resource_board.update_idletasks()


@when("the user assigns the selected resource")
def the_user_assigns_the_selected_resource(app, monkeypatch):
    # Issue #99: assigning now asks the share of the resource's week;
    # the scenarios answer the default - the full week, 100%.
    monkeypatch.setattr(
        "tkinter.simpledialog.askfloat", lambda *a, **k: 100.0)
    app.resource_board._assign_selected()
    app.resource_board.update_idletasks()


@when(parsers.parse(
    "the user assigns the selected resource at {pct:g} percent"))
def the_user_assigns_at_a_share(app, monkeypatch, pct):
    """The assign question answered with a partial week (issue #99)."""
    monkeypatch.setattr(
        "tkinter.simpledialog.askfloat", lambda *a, **k: float(pct))
    app.resource_board._assign_selected()
    app.resource_board.update_idletasks()


@when("the user cancels the assignment share question")
def the_user_cancels_the_share_question(app, monkeypatch):
    """Asked for a share and closed the window instead."""
    monkeypatch.setattr(
        "tkinter.simpledialog.askfloat", lambda *a, **k: None)
    app.resource_board._assign_selected()
    app.resource_board.update_idletasks()


@when("the user selects the assigned task in the list")
def the_user_selects_the_assigned_task_in_the_list(app):
    for task in app.project.tasks:
        if task.resource_assignments:
            app.resource_board._select_task(task.id)
            app.resource_board.update_idletasks()
            return
    raise AssertionError("no assigned task found")


@when("the user de-assigns the selected task")
def the_user_de_assigns_the_selected_task(app):
    app.resource_board._deassign_selected()
    app.resource_board.update_idletasks()


@when(parsers.parse('the user filters the resource pool to "{filter}"'))
def the_user_filters_the_resource_pool_to(app, filter):
    app.resource_board.pool_filter.set(filter)
    # What the dropdown's command runs: both lists answer the same pick
    # (issue #127)
    app.resource_board._filter_pool()
    app.resource_board._draw_heatmap()
    app.resource_board.update_idletasks()


# ------------------------------------------------------------------
# THEN
# ------------------------------------------------------------------
@then("the resource task list uses dark colors")
def the_resource_task_list_uses_dark_colors(app):
    style = ttk.Style()
    assert style.lookup('ResourceBoard.Treeview', 'fieldbackground') == theme.now(
        theme.GRID_ROW_BG)
    assert style.lookup('ResourceBoard.Treeview', 'foreground') == theme.now(
        theme.GRID_TEXT)


@then("the resource canvases use dark colors")
def the_resource_canvases_use_dark_colors(app):
    canvases = (app.resource_board.pool_frame.canvas,
                app.resource_board.heatmap_canvas)
    assert all(max(canvas.winfo_rgb(canvas.cget("background"))) < 32768
               for canvas in canvases)


@then("the resource task list uses light colors")
def the_resource_task_list_uses_light_colors(app):
    the_resource_task_list_uses_dark_colors(app)


@then("the resource canvases use light colors")
def the_resource_canvases_use_light_colors(app):
    canvases = (app.resource_board.pool_frame.canvas,
                app.resource_board.heatmap_canvas)
    assert all(min(canvas.winfo_rgb(canvas.cget("background"))) > 32768
               for canvas in canvases)


@then(parsers.parse('the footer contains the "{label}" tab'))
def the_footer_contains_the_tab(app, label):
    values = list(app._view_tabs.cget("values"))
    assert label in values, f"expected {label!r} in footer tabs, got {values}"


@then(parsers.parse('the footer contains the "{label}" label'))
def the_footer_contains_the_label(app, label):
    texts = []
    for child in app.resource_switch_frame.winfo_children():
        try:
            texts.append(child.cget("text"))
        except (tk.TclError, AttributeError):
            pass
    assert label in texts, f"expected {label!r} in footer labels, got {texts}"


@then("the resource planning switch is off")
def the_resource_planning_switch_is_off(app):
    assert app._active_view == "Task Planning"


@then("the resource planning switch is on")
def the_resource_planning_switch_is_on(app):
    assert app._active_view == "Resource Planning"


@then("the Task Planning view is on top")
def the_task_planning_view_is_on_top(app):
    assert app._active_view == "Task Planning"
    assert app.content_panes.winfo_exists()
    assert app.resource_board.winfo_exists()


@then("the Resource Planning view is on top")
def the_resource_planning_view_is_on_top(app):
    assert app._active_view == "Resource Planning"
    assert app.content_panes.winfo_exists()
    assert app.resource_board.winfo_exists()


@then(parsers.parse('the "{name}" tab is active'))
def the_tab_is_active(app, name):
    assert app._view_tabs.get() == name, (
        f"expected {name!r} to be the selected tab, got {app._view_tabs.get()!r}")


@then(parsers.parse('the "{name}" tab is enabled'))
def the_tab_is_enabled(app, name):
    # Selecting it moves the tab bar and brings its view to the front; the
    # previous view is restored so the check leaves the window as found.
    before = app._view_tabs.get()
    app._on_tab_selected(name)
    app.update_idletasks()
    try:
        assert app._view_tabs.get() == name == app._active_view, (
            f"expected {name!r} to be selectable, but the tab bar is on "
            f"{app._view_tabs.get()!r}")
    finally:
        app._on_tab_selected(before)
        app.update_idletasks()


@then(parsers.parse('the task list contains "{name}" with status "{status}"'))
def the_task_list_contains_with_status(app, name, status):
    for text, values in _task_list_texts(app):
        if name in text:
            assert status in values[-1], (
                f"expected {name!r} status {status!r}, got {values}")
            return
    raise AssertionError(f"expected task {name!r} in task list")


@then(parsers.parse('the task list shows only the task named "{name}"'))
def the_task_list_shows_only_the_task_named(app, name):
    items = _task_list_texts(app)
    assert len(items) == 1, f"expected one task, got {items}"
    assert name in items[0][0], f"expected {name!r}, got {items[0][0]!r}"


@then(parsers.parse('the task list shows "{name}" with status "{status}"'))
def the_task_list_shows_with_status(app, name, status):
    for text, values in _task_list_texts(app):
        if name in text:
            assert status in values[-1], (
                f"expected {name!r} status {status!r}, got {values}")
            return
    raise AssertionError(f"expected task {name!r} in task list")


@then(parsers.parse(
    'the task list shows "{name}" as the selected row'))
def the_task_list_shows_the_selected_row(app, name):
    task = _find_task(app.project, name)
    tree = app.resource_board.task_tree
    assert tree.selection() == (task.id,), (
        f"expected {task.id!r} selected, got {tree.selection()}")


@then(parsers.parse(
    'the task list row for "{name}" carries effort, cost and priority'))
def the_task_row_carries_the_inspector_fields(app, name):
    # The inspector's fields are the row's own columns now (#126) -
    # effort, duration, cost, priority, status, in column order.
    task = _find_task(app.project, name)
    tree = app.resource_board.task_tree
    values = tree.item(task.id, "values")
    assert len(values) == 5, f"expected five columns, got {values}"
    effort, duration, cost, priority, status = values
    assert effort.endswith("h"), f"effort cell: {values}"
    assert cost.startswith("$"), f"cost cell: {values}"
    assert priority == str(task.priority), f"priority cell: {values}"


@then(parsers.parse('the resource pool contains "{name}"'))
def the_resource_pool_contains(app, name):
    texts = _children_texts(app.resource_board.pool_frame.content)
    assert any(name in t for t in texts), (
        f"expected {name!r} in resource pool, got {texts}")


@then(parsers.parse('the resource pool contains only "{name}"'))
def the_resource_pool_contains_only(app, name):
    texts = _children_texts(app.resource_board.pool_frame.content)
    assert len(texts) == 1, f"expected one pool card, got {texts}"
    assert name in texts[0], f"expected {name!r}, got {texts[0]!r}"


@then(parsers.parse('the preview label contains "{name}"'))
def the_preview_label_contains(app, name):
    text = app.resource_board.preview_label.cget("text")
    assert name in text, f"expected {name!r} in preview, got {text!r}"


@then("the resource board uses compact panel proportions")
def the_resource_board_uses_compact_panel_proportions(app):
    board = app.resource_board
    board.update_idletasks()
    # The paned split sets the widths, not the panel content, so a long name
    # wraps rather than widening a panel. Check the default 2:1:4 split,
    # computed for a known width, and that selecting a resource left it
    # untouched (no divider was dragged).
    assert not board._user_sized
    positions = board._default_sash_positions(800)
    widths = [positions[0],
              positions[1] - positions[0],
              800 - positions[1]]
    assert abs(widths[0] - 2 * widths[1]) <= 2, widths
    assert abs(widths[2] - 4 * widths[1]) <= 4, widths


@then("the resource board panels are a resizable split")
def the_panels_are_a_resizable_split(app):
    board = app.resource_board
    assert isinstance(board._panes, ttk.PanedWindow)
    assert len(board._panes.panes()) == 3


@when("the user drags a panel divider")
def the_user_drags_a_panel_divider(app):
    app.resource_board._note_manual_resize()


@then("the default panel split is no longer reasserted")
def the_default_split_is_no_longer_reasserted(app):
    board = app.resource_board
    assert board._user_sized
    # A later layout change now leaves the reader's split alone.
    board._keep_default_proportions()
    assert board._user_sized


@then("the task list scrolls vertically with the wheel")
def the_task_list_scrolls_with_the_wheel(app):
    board = app.resource_board
    calls = []
    board.task_tree.yview_scroll = lambda *a: calls.append(a)

    class _Wheel:
        delta = -120
        num = 5
        state = 0

    result = board._on_task_wheel(_Wheel())
    assert calls, "the wheel did not scroll the task tree"
    assert result == "break"


@when("the resource board is shown")
def the_resource_board_is_shown(app):
    app.resource_board.on_shown()
    app.update_idletasks()


@then("the heatmap is scrolled to its left edge")
def the_heatmap_is_scrolled_to_its_left_edge(app):
    assert app.resource_board.heatmap_canvas.xview()[0] == 0.0


@then("long resource text is wrapped")
def long_resource_text_is_wrapped(app):
    preview_wrap = float(str(
        app.resource_board.preview_label.cget("wraplength")))
    cards = app.resource_board.pool_frame.content.winfo_children()
    card_wraps = [float(str(card._text_label.cget("wraplength")))
                  for card in cards]
    assert preview_wrap > 0
    assert card_wraps
    assert all(length > 0 for length in card_wraps)


@then(parsers.parse('the task "{name}" has an assignment to "{resource}"'))
def the_task_has_an_assignment_to(app, name, resource):
    task = _find_task(app.project, name)
    entities = list(app.project.resource_repository.resources.values())
    entities += list(app.project.resource_repository.teams.values())
    entity = next(item for item in entities if item.name == resource)
    assert any(a.get("resource_id") == entity.id
               for a in task.resource_assignments), (
        f"task {name} is not assigned to {resource}")


@then("the task has no resource assignments")
def the_task_has_no_resource_assignments(app):
    for task in app.project.tasks:
        if task.name == "Database Migration":
            assert task.resource_assignments == [], (
                f"task still has assignments: {task.resource_assignments}")
            return
    raise AssertionError("Database Migration task not found")


@then(parsers.parse(
    'the assignment on "{task_name}" to "{resource}" is at {pct:g} percent'))
def the_assignment_is_at_a_share(app, task_name, resource, pct):
    """The asked share landed on the assignment, as units (issue #99)."""
    task = _find_task(app.project, task_name)
    entities = list(app.project.resource_repository.resources.values())
    entities += list(app.project.resource_repository.teams.values())
    entity = next(item for item in entities if item.name == resource)
    assignment = next(
        (a for a in task.resource_assignments
         if a.get("resource_id") == entity.id), None)
    assert assignment is not None, f"no assignment to {resource}"
    assert assignment["resource_split"] == pct, assignment


@then(parsers.parse(
    'the task "{name}" has no assignment to "{resource}"'))
def the_task_has_no_assignment_to(app, name, resource):
    task = _find_task(app.project, name)
    entities = list(app.project.resource_repository.resources.values())
    entities += list(app.project.resource_repository.teams.values())
    entity = next(item for item in entities if item.name == resource)
    assert not any(a.get("resource_id") == entity.id
                   for a in task.resource_assignments)


@then("the heatmap canvas has drawing items")
def the_heatmap_canvas_has_drawing_items(app):
    items = app.resource_board.heatmap_canvas.find_all()
    assert len(items) > 0, "heatmap canvas is empty"


def _heatmap_day_headers(app):
    canvas = app.resource_board.heatmap_canvas
    return [canvas.itemcget(item, "text") for item in canvas.find_all()
            if canvas.type(item) == "text" and canvas.coords(item)[1] == 15]


@then(parsers.parse('the heatmap starts on "{label}"'))
def the_heatmap_starts_on(app, label):
    assert _heatmap_day_headers(app)[0] == label


@then(parsers.parse('the heatmap ends on "{label}"'))
def the_heatmap_ends_on(app, label):
    assert _heatmap_day_headers(app)[-1] == label


@then(parsers.parse("the heatmap contains {count:d} day columns"))
def the_heatmap_contains_day_columns(app, count):
    assert len(_heatmap_day_headers(app)) == count


@then(parsers.parse('the heatmap contains text for "{name}"'))
def the_heatmap_contains_text_for(app, name):
    canvas = app.resource_board.heatmap_canvas
    texts = [canvas.itemcget(i, "text")
             for i in canvas.find_all()
             if canvas.type(i) == "text"]
    assert any(name in t for t in texts), (
        f"expected {name!r} in heatmap texts, got {texts}")


@then(parsers.parse(
    'the heatmap cell for "{resource}" on "{day}" is over capacity'))
def the_heatmap_cell_is_over_capacity(app, resource, day):
    canvas = app.resource_board.heatmap_canvas
    text_items = [item for item in canvas.find_all()
                  if canvas.type(item) == "text"]
    x = canvas.coords(next(item for item in text_items
                           if canvas.itemcget(item, "text") == day))[0]
    y = canvas.coords(next(item for item in text_items
                           if canvas.itemcget(item, "text") == resource))[1]
    cells = [item for item in canvas.find_all()
             if canvas.type(item) == "rectangle"
             and canvas.coords(item)[0] < x < canvas.coords(item)[2]
             and canvas.coords(item)[1] < y < canvas.coords(item)[3]]
    assert len(cells) == 1
    assert canvas.itemcget(cells[0], "fill") == "#e74c3c"


@then("the heatmap contains an over-capacity rectangle")
def the_heatmap_contains_an_over_capacity_rectangle(app):
    canvas = app.resource_board.heatmap_canvas
    fills = [canvas.itemcget(i, "fill")
             for i in canvas.find_all()
             if canvas.type(i) == "rectangle"]
    assert "#e74c3c" in fills, (
        f"expected over-capacity red, got {fills}")


@then(parsers.parse('the resource pool card for "{name}" is red'))
def the_resource_pool_card_is_red(app, name):
    texts = _children_texts(app.resource_board.pool_frame.content)
    card = next(text for text in texts if name in text)
    assert card.startswith("🔴"), card


@then(parsers.parse(
    'the resource pool card for "{name}" shows "{booking}"'))
def the_resource_pool_card_shows_booking(app, name, booking):
    texts = _children_texts(app.resource_board.pool_frame.content)
    card = next(text for text in texts if name in text)
    assert booking in card, card


@then(parsers.parse('the resource pool card for "{name}" shows a percentage above 100'))
def the_resource_pool_card_for_shows_a_percentage_above_100(app, name):
    texts = _children_texts(app.resource_board.pool_frame.content)
    for text in texts:
        if name in text:
            import re
            match = re.search(r'\((\d+)%', text)
            assert match, f"no percentage found in {text!r}"
            assert int(match.group(1)) > 100, (
                f"expected percentage above 100 in {text!r}")
            return
    raise AssertionError(f"card for {name!r} not found")


# ------------------------------------------------------------------
# Issue #124 - indented tasks on the board's task list
# ------------------------------------------------------------------
@given("a resource board with a project that has an indented task")
def a_resource_board_with_an_indented_task(app):
    _setup_common_project(app.project)

    phase = Task(
        id="rbt-p", name="Build", task_type="Phase",
        start_date=datetime(2026, 1, 1),
        end_date=datetime(2026, 1, 9))
    phase.__post_init__()
    app.project.add_task(phase)
    child = Task(
        id="rbt-c", name="Frame", task_type="Task",
        parent_task_id="rbt-p",
        start_date=datetime(2026, 1, 1),
        end_date=datetime(2026, 1, 2))
    child.__post_init__()
    app.project.add_task(child)

    app.project.renumber_task_ids()
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@when("the reader folds the indented task's parent")
def the_reader_folds_the_indented_tasks_parent(app):
    parent = _find_task(app.project, "Build")
    app.resource_board.task_tree.item(parent.id, open=False)
    # The open-close binding is how a click records a fold
    app.resource_board._on_task_tree_open_close()


@when("the resource board refreshes")
def the_resource_board_refreshes(app):
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@then("the indented task is on the task list")
def the_indented_task_is_on_the_task_list(app):
    parent = _find_task(app.project, "Build")
    child = _find_task(app.project, "Frame")
    tree = app.resource_board.task_tree
    assert tree.exists(child.id)
    # ...and on screen, not parked under a folded parent: open is how
    # a branch's children get drawn at all.
    assert tree.item(parent.id, "open")


@then("the indented task's parent stays folded")
def the_indented_tasks_parent_stays_folded(app):
    parent = _find_task(app.project, "Build")
    assert not app.resource_board.task_tree.item(parent.id, "open")


# ------------------------------------------------------------------
# Issue #127 - the pool and the heat map answer one filter
# ------------------------------------------------------------------
@given("a resource board with a project that has a cost resource")
def a_resource_board_with_a_cost_resource(app):
    _setup_common_project(app.project)
    app.project.resource_repository.costs["k1"] = CostResource(
        id="k1", name="Licence Fee")
    app.resource_board.refresh()
    app.resource_board.update_idletasks()


@then(parsers.parse('the heatmap does not contain text for "{name}"'))
def the_heatmap_does_not_contain_text_for(app, name):
    canvas = app.resource_board.heatmap_canvas
    texts = [canvas.itemcget(i, "text")
             for i in canvas.find_all()
             if canvas.type(i) == "text"]
    assert all(name not in t for t in texts), (
        f"expected {name!r} gone from heatmap texts, got {texts}")


@when("heat-map redraws are being counted")
def heat_map_redraws_are_being_counted(app):
    board = app.resource_board
    draws = []
    original = board._draw_heatmap

    def counted():
        draws.append(1)
        return original()

    board._draw_heatmap = counted
    app._heatmap_draws = draws


@then("the heatmap was redrawn for the pick")
def the_heatmap_was_redrawn_for_the_pick(app):
    assert app._heatmap_draws, (
        "selecting a resource did not repaint the heat map")
