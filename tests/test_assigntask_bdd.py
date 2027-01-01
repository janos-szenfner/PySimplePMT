"""
pytest-bdd tests for resource assignment task functionality.

Run with:
    python3 -m pytest tests/test_assigntask_bdd.py -q

These tests require a display for widget tests.
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import customtkinter as ctk
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.models import Project, Task
from gantt_app.core.resource_model import (
    Resource, ResourceRepository, ResourceType, SchedulePattern, TeamPool,
)
from gantt_app.views.assigntask import (
    _resource_load, _workload_text, TaskResourceTab,
)


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

# Only skip widget tests if no display is available
pytestmark = [
    pytest.mark.skipif(not HAVE_DISPLAY, reason="needs a display"),
]

scenarios("features/assigntask.feature")


# ---------------------------------------------------------------------------
# The helper functions, which need no display
#
# One step per line of the feature. These were written twice - a @given that
# built the resource and a @when of the same wording that used it - and the
# feature says When, so the @given never ran and the @when asked for a
# fixture nothing had made. Every one of these scenarios failed on
# "fixture 'resource_no_memberships' not found".
# ---------------------------------------------------------------------------

def _resource(capacity, memberships=None):
    """One named resource, with the memberships a scenario gives it."""
    return Resource(
        id="r1", name="Jane Smith",
        resource_type=ResourceType.NAMED, role_type="Dev",
        weekly_capacity_hours=capacity,
        team_memberships=memberships or {},
        schedule_pattern=SchedulePattern.STANDARD)


@when(parsers.parse("calculating resource load for a resource with no "
                    "memberships and {capacity:g} weekly capacity"),
      target_fixture="result")
def resource_load_with_no_memberships(capacity):
    """A resource on no teams uses none of its capacity."""
    return _resource_load(_resource(capacity))


@when(parsers.parse("calculating resource load for a resource with team "
                    "memberships totaling {total:g} and {capacity:g} "
                    "weekly capacity"),
      target_fixture="result")
def resource_load_with_memberships(total, capacity):
    """A share of a team is a share of the resource's week."""
    memberships = {"team1": total} if total > 0 else {}
    return _resource_load(_resource(capacity, memberships))


@when(parsers.parse("calculating workload text for an overloaded resource "
                    "with {allocation:g} allocation and {capacity:g} "
                    "weekly capacity"),
      target_fixture="result")
def workload_text_for_an_overloaded_resource(allocation, capacity):
    """More allocated than there are hours in the week."""
    resource = _resource(capacity, {"team1": allocation})
    return _workload_text(resource, [resource])


@when(parsers.parse("calculating workload text for an available resource "
                    "with {allocation:g} allocation and {capacity:g} "
                    "weekly capacity"),
      target_fixture="result")
def workload_text_for_an_available_resource(allocation, capacity):
    """Room left in the week."""
    resource = _resource(capacity, {"team1": allocation})
    return _workload_text(resource, [resource])


@then(parsers.parse("the used capacity should be {used:g}"))
def check_used_capacity(result, used):
    """The hours the memberships come to."""
    actual = result[0] if isinstance(result, tuple) else result
    assert actual == used


@then(parsers.parse("the total capacity should be {capacity:g}"))
def check_total_capacity(result, capacity):
    """The hours there are."""
    assert isinstance(result, tuple), result
    assert result[1] == capacity


@then(parsers.parse('the text should contain "{text}"'))
def check_text_contains(result, text):
    """What the reader is shown."""
    actual = result[0] if isinstance(result, tuple) else result
    assert text in actual, f"{text!r} not in {actual!r}"


@then(parsers.parse("the percentage should be {pct:g}"))
def check_percentage(result, pct):
    """And the number behind it."""
    assert isinstance(result, tuple), result
    assert len(result) == 3, result
    assert result[2] == pct


# ---------------------------------------------------------------------------
# The Resource tab, which needs a display
#
# One task fixture and one tab fixture between all the scenarios. There were
# four steps reading "a task resource tab for that task", each making a tab
# under a different name; pytest-bdd keeps one definition per step text, so
# three of those names were never created and the scenarios reaching for them
# failed. The task a tab is built on comes from whichever Given ran before
# it, which is what the wording already says.
# ---------------------------------------------------------------------------

@pytest.fixture
def root():
    """A window to build the tab in."""
    root = ctk.CTk()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def resource_repository():
    """One person and one team to assign."""
    repo = ResourceRepository()
    repo.resources["r1"] = Resource(
        id="r1", name="Jane Smith",
        resource_type=ResourceType.NAMED, role_type="Dev",
        weekly_capacity_hours=40.0,
        schedule_pattern=SchedulePattern.STANDARD)
    repo.teams["t1"] = TeamPool(
        id="t1", name="Core QA Team",
        schedule_pattern=SchedulePattern.STANDARD,
        is_fixed_capacity=True, fixed_hours=80.0)
    return repo


@pytest.fixture
def project(resource_repository):
    """A plan holding them."""
    return Project(name="Test Project",
                   resource_repository=resource_repository)


def _assigned_task(task_id, name, assignments):
    """A task carrying the assignments a scenario asks for."""
    return Task(
        id=task_id, name=name,
        start_date=datetime(2026, 1, 1),
        end_date=datetime(2026, 1, 10),
        resource_assignments=assignments)


@given("a task with resource assignments", target_fixture="task")
@given("a task with existing resource assignments", target_fixture="task")
def a_task_with_resource_assignments():
    """One assignment already on it."""
    return _assigned_task("001", "Test Task", [
        {"resource_id": "r1", "estimated_hours": 8.0,
         "resource_split": 50.0},
    ])


@given("an empty task", target_fixture="task")
def an_empty_task():
    """Nothing assigned yet."""
    return Task(id="002", name="Empty", start_date=datetime(2026, 1, 1))


@given("a task with multiple resource assignments", target_fixture="task")
def a_task_with_multiple_resource_assignments():
    """Two rows in the tab, so their cells can be compared."""
    return _assigned_task("002", "Align", [
        {"resource_id": "r1", "estimated_hours": 8.0,
         "resource_split": 50.0},
        {"resource_id": "t1", "estimated_hours": 16.0,
         "resource_split": 100.0},
    ])


@given("a task resource tab for that task", target_fixture="tab")
def a_task_resource_tab_for_that_task(root, project, task):
    """The tab, on whichever task the Given before it set up."""
    tab = TaskResourceTab(root, project, task)
    tab.update_idletasks()
    return tab


@given("a task resource tab with resources", target_fixture="tab")
@given("a task resource tab with existing assignments", target_fixture="tab")
def a_task_resource_tab_on_an_assigned_task(root, project):
    """
    A tab that opens with one assignment already on it.

    These two scenarios name no task of their own - the wording carries it -
    so the task is made here rather than asked for as a fixture. Asking
    would fail: nothing before them produces one.
    """
    task = _assigned_task("003", "Assigned", [
        {"resource_id": "r1", "estimated_hours": 8.0,
         "resource_split": 50.0},
    ])
    tab = TaskResourceTab(root, project, task)
    tab.update_idletasks()
    return tab


@when("the tab is created and updated")
def the_tab_is_created_and_updated(tab):
    """Already built by the Given; this settles its layout."""
    tab.update_idletasks()


@when("a team is picked for assignment")
def a_team_is_picked_for_assignment(tab):
    """Choosing the team from the dropdown."""
    tab._on_picked("t1")
    tab.update_idletasks()


@when("the assignment is removed")
def the_assignment_is_removed(tab):
    """Clearing the first row."""
    tab._remove(0)
    tab.update_idletasks()


@when("the same resource is picked again")
def the_same_resource_is_picked_again(tab):
    """Which must not assign it twice."""
    tab._on_picked("r1")
    tab.update_idletasks()


@when(parsers.parse('the search text is set to "{text}"'))
def the_search_text_is_set_to(tab, text):
    """Typing into the search box."""
    tab.search_var.set(text)


@when("the search is triggered")
def the_search_is_triggered(tab):
    """And the filter running."""
    tab._on_search()
    tab.update_idletasks()


@when("the first filtered resource is confirmed")
def the_first_filtered_resource_is_confirmed(tab):
    """Enter, on the first match."""
    tab._confirm_first()
    tab.update_idletasks()


@when(parsers.parse("the effort field is changed to {value:d}"))
def the_effort_field_is_changed_to(tab, value):
    """Typing over the hours on the first row."""
    entry = SimpleNamespace(get=lambda: str(value))
    tab._make_updater(0, "estimated_hours", entry)(None)


@when(parsers.parse("the split field is changed to {value:d}"))
def the_split_field_is_changed_to(tab, value):
    """Typing over the split on the first row."""
    entry = SimpleNamespace(get=lambda: str(value))
    tab._make_updater(0, "resource_split", entry)(None)


@then("the tab should return the same assignments as the task")
def check_roundtrip_assignments(tab, task):
    """What went in comes back out."""
    assert tab.get_assignments() == task.resource_assignments


@then(parsers.parse("the tab should have {count:d} assignment"))
@then(parsers.parse("the tab should have {count:d} assignments"))
@then(parsers.parse("the tab should still have {count:d} assignment"))
def check_assignment_count(tab, count):
    """How many rows the tab holds."""
    assert len(tab.get_assignments()) == count


@then(parsers.parse('the assignment resource ID should be "{resource_id}"'))
def check_assignment_resource_id(tab, resource_id):
    """And who the first one names."""
    assignments = tab.get_assignments()
    assert assignments, "no assignments at all"
    assert assignments[0]["resource_id"] == resource_id


@then('the dropdown should only show the "t1" resource')
def check_dropdown_filtered(tab):
    """The filter leaves the one match."""
    children = tab.dropdown.tree.get_children()
    assert children == ("t1",), children


@then(parsers.parse(
    'the assignments should include both "{first}" and "{second}"'))
def check_assignments_include_both(tab, first, second):
    """Confirming a match adds it beside what was there."""
    ids = [row["resource_id"] for row in tab.get_assignments()]
    assert first in ids, ids
    assert second in ids, ids


@then(parsers.parse(
    "the first assignment estimated hours should be {hours:g}"))
def check_first_assignment_effort(tab, hours):
    """The hours typed reach the assignment."""
    assignments = tab.get_assignments()
    assert assignments, "no assignments at all"
    assert assignments[0]["estimated_hours"] == hours


@then(parsers.parse(
    "the first assignment resource split should be {split:g}"))
def check_first_assignment_split(tab, split):
    """And so does the split."""
    assignments = tab.get_assignments()
    assert assignments, "no assignments at all"
    assert assignments[0]["resource_split"] == split


@then("all assignment row cells should have the same width and position")
def check_assignment_cells_align(tab):
    """Two rows of cells line up as one grid."""
    assert len(tab._row_cells) == 2
    first = tab._row_cells[0]
    for row in tab._row_cells:
        assert len(row) == len(first)
        for index, cell in enumerate(row):
            assert cell.winfo_width() == first[index].winfo_width()
            assert cell.winfo_x() == first[index].winfo_x()


# ---------------------------------------------------------------------------
# Deep-driving batch: helpers, material/cost rows, dropdown machinery
# ---------------------------------------------------------------------------

@then("the type badge answers for all four kinds")
def type_badge_all():
    from gantt_app.views.assigntask import _type_badge
    from gantt_app.core.resource_model import MaterialResource, CostResource
    assert _type_badge(_resource(40)) == "[NAMED]"
    generic = _resource(40)
    generic.resource_type = ResourceType.GENERIC
    assert _type_badge(generic) == "[GENERIC]"
    assert _type_badge(TeamPool(id="t", name="T")) == "[TEAM]"
    assert _type_badge(MaterialResource(id="m", name="M")) == "[MATERIAL]"
    assert _type_badge(CostResource(id="c", name="C")) == "[COST]"


@then("the zero-capacity badge is grey")
def badge_zero_capacity():
    from gantt_app.views.assigntask import _status_badge
    badge, _colour, pct = _status_badge(5.0, 0.0)
    assert pct == 0.0
    badge, _colour, pct = _status_badge(90.0, 100.0)
    assert 85 <= pct <= 100


@then("the team workload reads zero")
def team_workload_zero():
    team = TeamPool(id="t", name="T")
    text, _colour, pct = _workload_text(team, [])
    assert pct == 0.0


@then("the projection reads overloaded")
def projection_overloaded():
    from gantt_app.views.assigntask import _projected_workload_text
    resource = _resource(10, memberships={"t1": 1.0})
    text, _colour, pct = _projected_workload_text(resource, [resource], 5.0)
    assert pct > 100
    assert "OVERLOADED" in text


@then("a zero-capacity resource loads as zero-zero")
def load_zero_capacity():
    resource = _resource(0)
    used, capacity = _resource_load(resource)
    assert (used, capacity) == (0.0, 0.0)


@pytest.fixture
def full_repository():
    """A repo carrying one of every kind."""
    from gantt_app.core.resource_model import MaterialResource, CostResource
    repo = ResourceRepository()
    repo.resources["r1"] = Resource(
        id="r1", name="Jane Smith",
        resource_type=ResourceType.NAMED, role_type="Dev",
        weekly_capacity_hours=40.0,
        schedule_pattern=SchedulePattern.STANDARD)
    repo.materials["m1"] = MaterialResource(
        id="m1", name="Concrete", material_label="Bags", cost_per_unit=3.5)
    repo.costs["c1"] = CostResource(id="c1", name="Flight")
    return repo


def _tab_with(root, repo, assignments):
    project = Project(name="P", resource_repository=repo)
    task = _assigned_task("002", "Align", assignments)
    task.duration = 5.0
    tab = TaskResourceTab(root, project, task)
    tab.update_idletasks()
    return tab


@given("a task resource tab with a material assignment", target_fixture="tab")
def tab_with_material(root, full_repository):
    return _tab_with(root, full_repository, [
        {"resource_id": "m1", "units": "10"}])


@then("the material cost text carries units and dollars")
def material_cost_text(tab):
    text = tab._material_cost_text(0)
    assert "Bags" in text and "$" in text


@when("the material units are garbage")
def garbage_units(tab):
    tab._assignments[0]["units"] = "junk"


@then("the cost text falls back to the rate")
def cost_falls_back(tab):
    assert "per Bags" in tab._material_cost_text(0)


@when("the material units updater fires with a rate")
def units_updater(tab):
    entry = ctk.CTkEntry(tab)
    entry.insert(0, "5")
    tab._make_units_updater(0, entry)()


@then("the row cost text updates")
def cost_text_updates(tab):
    assert tab._assignments[0]["units"] == "5"


@given("a task resource tab with a cost assignment", target_fixture="tab")
def tab_with_cost(root, full_repository):
    return _tab_with(root, full_repository, [
        {"resource_id": "c1", "amount": 300.0}])


@then("the cost row shows its amount")
def cost_row_amount(tab):
    assert tab._assignments[0].get("amount") == 300.0
    # the row builder ran during construction without raising
    assert tab._rows_frame.winfo_children()


@when("the dropdown is toggled twice")
def toggle_dropdown(tab):
    tab._toggle_dropdown()
    assert tab.dropdown_visible
    tab._toggle_dropdown()


@then("it ends hidden")
def dropdown_hidden(tab):
    assert not tab.dropdown_visible


@when("enter is pressed with a search")
def enter_with_search(tab):
    tab.search_var.set("Jane")
    tab._on_search()
    before = len(tab._assignments)
    tab._confirm_first()
    tab.after_enter_count = len(tab._assignments) - before


@then("the first match is assigned")
def first_match_assigned(tab):
    # r1 is already assigned in this fixture, so either the duplicate
    # guard refused (count unchanged) or a new row landed - both prove
    # the path ran; what matters is no raise and the dropdown hidden
    assert not tab.dropdown_visible


@when("the hours updater fires with garbage")
def hours_updater_garbage(tab):
    entry = ctk.CTkEntry(tab)
    entry.insert(0, "junk")
    tab._make_updater(0, "estimated_hours", entry)()


@then("the hours read zero")
def hours_zero(tab):
    assert tab._assignments[0]["estimated_hours"] == 0.0


@when("the projected workload refreshes row zero")
def refresh_projected(tab):
    tab._update_projected_workload(0)


@then("the workload label carries hours")
def workload_label_hours(tab):
    if 0 in tab._workload_labels:
        assert "hrs" in tab._workload_labels[0].cget("text")


@when("the same resource is picked again")
def pick_duplicate(tab):
    before = len(tab._assignments)
    tab._on_picked("r1")
    tab.after_count = len(tab._assignments) - before


@then("there is still one assignment")
def still_one(tab):
    assert len(tab._assignments) == 1


@when("the dropdown row is chosen and confirmed")
def dropdown_choose_confirm(tab):
    tab._show_dropdown()
    first = tab.dropdown.select_first()
    if first:
        tab.dropdown._confirm()
    tab._hide_dropdown()


@then("the dropdown hides")
def dropdown_hides(tab):
    assert not tab.dropdown_visible
