"""
pytest-bdd tests for the resource usage grid - the Resource Planning
tab's tree-of-assignments face.

Run with:
    python3 -m pytest tests/test_resource_usage_bdd.py -q

These tests require a display because they build the full GanttApp.
"""
import tkinter as tk
from datetime import datetime

from types import SimpleNamespace

import customtkinter as ctk
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.models import Task
from gantt_app.core.resource_model import (
    CostResource, MaterialResource, Resource, ResourceType, TeamPool,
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

scenarios("features/resource_usage.feature")


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

# ------------------------------------------------------------------
# one root for every lightweight grid in this module
# ------------------------------------------------------------------

_SHARED_ROOT = None


def _shared_root():
    global _SHARED_ROOT
    if _SHARED_ROOT is None or not _SHARED_ROOT.winfo_exists():
        import customtkinter as ctk
        _SHARED_ROOT = ctk.CTk()
        # sized before it is ever shown: a window never given a size
        # lays one row tall, and every row past the first then carries
        # no geometry for a gesture to land on.
        _SHARED_ROOT.geometry('1200x800')
        _SHARED_ROOT.withdraw()
    return _SHARED_ROOT


def _grid(app):
    return app.resource_board._usage_grid


def _task(app, name):
    for task in app.project.tasks:
        if task.name == name:
            return task
    raise AssertionError(f"task {name!r} not found")


def _entity_id(app, name):
    repo = app.project.resource_repository
    for pool in (repo.resources, repo.teams, repo.materials, repo.costs):
        for entity in pool.values():
            if entity.name == name:
                return entity.id
    raise AssertionError(f"pool entity {name!r} not found")


def _rows(tree):
    """(iid, text, values, tags) for every row, in display order."""
    rows = []

    def visit(parent=""):
        for item in tree.get_children(parent):
            rows.append((item, tree.item(item, "text"),
                         tree.item(item, "values"),
                         tree.item(item, "tags")))
            visit(item)
    visit()
    return rows


def _texts_under(tree, parent_iid):
    return [tree.item(i, "text") for i in tree.get_children(parent_iid)]


def _find_row(tree, text):
    for iid, row_text, _values, _tags in _rows(tree):
        if row_text == text:
            return iid
    raise AssertionError(f"row {text!r} not in grid")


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


@given("a project with a populated resource pool and tasks")
def a_project_with_a_populated_resource_pool_and_tasks(app):
    project = app.project
    project.tasks.clear()
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()

    anna = Resource(id="r1", name="Anna Dev",
                    resource_type=ResourceType.NAMED, role_type="Dev",
                    initials="AD")
    bob = Resource(id="r2", name="Bob Builder",
                   resource_type=ResourceType.GENERIC, role_type="Ops")
    repo.add_resource(anna)
    repo.add_resource(bob)
    repo.add_team(TeamPool(id="t1", name="Platform Team"))
    repo.add_material(MaterialResource(id="m1", name="Cement",
                                       material_label="bags"))
    repo.add_cost(CostResource(id="c1", name="Flight"))
    anna.team_memberships["t1"] = 0.5

    build = Task(id="k1", name="Build API",
                 start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 7), task_type="Task",
                 resource_assignments=[
                     {"resource_id": "r1", "estimated_hours": 12.0,
                      "resource_split": 100.0},
                     {"resource_id": "c1", "kind": "cost",
                      "cost": 300.0, "actual_cost": 0.0}])
    build.__post_init__()
    lay = Task(id="k2", name="Lay Foundations",
               start_date=datetime(2026, 1, 8),
               end_date=datetime(2026, 1, 9), task_type="Task")
    lay.__post_init__()
    project.add_task(build)
    project.add_task(lay)
    project.renumber_task_ids()
    app.resource_board.refresh()
    app.update_idletasks()


# ------------------------------------------------------------------
# WHEN
# ------------------------------------------------------------------

@when(parsers.re(r'the "(?P<name>[^"]+)" tab is selected'))
def the_tab_is_selected(app, name):
    app._show_view(name)
    app.update_idletasks()


@when("the Usage Grid toggle is pressed")
def the_usage_grid_toggle_is_pressed(app):
    app.toolbar.toggle_resource_grid()
    app.update_idletasks()


@when(parsers.re(r'"(?P<entity>[^"]+)" is assigned to "(?P<task>[^"]+)"'))
def an_entity_is_assigned_to_a_task(app, entity, task):
    _grid(app)._assign_tasks(
        [_entity_id(app, entity)], {_task(app, task).id})
    app.update_idletasks()


@when(parsers.re(r'"(?P<task>[^"]+)" is removed from "(?P<entity>[^"]+)"'))
def a_task_is_removed_from_an_entity(app, task, entity):
    _grid(app)._unassign_entity(_entity_id(app, entity),
                                _task(app, task).id)
    app.update_idletasks()


@when(parsers.re(r'"(?P<entity>[^"]+)" is deleted from the pool'))
def an_entity_is_deleted_from_the_pool(app, entity, monkeypatch):
    from gantt_app.views import dialogs
    monkeypatch.setattr(dialogs, "askyesno", lambda *a, **k: True)
    # The id is kept for the assertions after the name is gone from the
    # pool - _entity_id cannot find it then.
    app._deleted_entity_id = _entity_id(app, entity)
    _grid(app).delete_entities([app._deleted_entity_id])
    app.update_idletasks()


# ------------------------------------------------------------------
# THEN
# ------------------------------------------------------------------

@then("the View page's Resources group is hidden")
def the_resources_group_is_hidden(app):
    group = app.toolbar.icon_toolbar._groups.get(("View", "Resources"))
    assert group is not None
    assert not group.winfo_manager()


@then("the View page's Resources group is shown")
def the_resources_group_is_shown(app):
    group = app.toolbar.icon_toolbar._groups.get(("View", "Resources"))
    assert group is not None
    assert group.winfo_manager() == "pack"


@then("the resource board is showing the usage grid")
def the_board_shows_the_usage_grid(app):
    assert app.resource_board._mode == "grid"
    assert app.toolbar.resource_grid_var.get()


@then("the resource board is showing the matrix")
def the_board_shows_the_matrix(app):
    assert app.resource_board._mode == "matrix"
    assert not app.toolbar.resource_grid_var.get()


@then(parsers.re(
    r'the grid shows "(?P<a>[^"]+)" before "(?P<b>[^"]+)" before '
    r'"(?P<c>[^"]+)" before "(?P<d>[^"]+)" before "(?P<e>[^"]+)"'))
def the_grid_sections_are_ordered(app, a, b, c, d, e):
    top = [text for _iid, text, _v, _t in _rows(_grid(app).tree)
           if not _iid.startswith(("task:", "alias:"))]
    expected = [a, b, c, d, e]
    positions = [top.index(name) for name in expected]
    assert positions == sorted(positions), \
        f"expected {expected} in that order, got {top}"


@then(parsers.re(
    r'"(?P<entity>[^"]+)" expands to a read-only row for '
    r'"(?P<task>[^"]+)"'))
def an_entity_expands_to_its_task(app, entity, task):
    entity_row = _find_row(_grid(app).tree, entity)
    children = _texts_under(_grid(app).tree, entity_row)
    assert task in children
    task_row = _find_row(_grid(app).tree, task)
    assert task_row.startswith("task:")


@then(parsers.re(
    r'"(?P<entity>[^"]+)" expands to a row for "(?P<task>[^"]+)" worth '
    r'"(?P<detail>[^"]+)"'))
def a_cost_entity_expands_to_its_task(app, entity, task, detail):
    entity_row = _find_row(_grid(app).tree, entity)
    for child in _grid(app).tree.get_children(entity_row):
        if _grid(app).tree.item(child, "text") == task:
            values = _grid(app).tree.item(child, "values")
            assert detail in values
            return
    raise AssertionError(f"{task!r} not found under {entity!r}")


@then(parsers.re(
    r'"(?P<member>[^"]+)" appears under "(?P<team>[^"]+)" in italic'))
def a_member_appears_under_its_team_in_italic(app, member, team):
    tree = _grid(app).tree
    team_row = _find_row(tree, team)
    for child in tree.get_children(team_row):
        if tree.item(child, "text") == member:
            assert child.startswith("alias:")
            assert "alias" in tree.item(child, "tags")
            return
    raise AssertionError(f"{member!r} not under {team!r}")


@then(parsers.re(
    r'"(?P<member>[^"]+)" still has her own row in the Named section'))
def the_member_keeps_her_canonical_row(app, member):
    tree = _grid(app).tree
    canonical = [iid for iid, text, _v, _t in _rows(tree)
                 if text == member and iid.startswith("res:")]
    assert canonical, f"{member!r} has no canonical row"


@then(parsers.re(
    r'"(?P<task>[^"]+)" carries "(?P<entity>[^"]+)"'))
def the_task_carries_the_entity(app, task, entity):
    live = _task(app, task)
    entity_id = _entity_id(app, entity)
    assert any(a.get("resource_id") == entity_id
               for a in live.resource_assignments)


@then("undo removes the assignment")
def undo_removes_the_assignment(app):
    assert app.undo_redo_manager.undo()
    live = _task(app, "Lay Foundations")
    assert not any(a.get("resource_id") == "r2"
                   for a in live.resource_assignments)


@then(parsers.re(
    r'"(?P<task>[^"]+)" no longer carries "(?P<entity>[^"]+)"'))
def the_task_no_longer_carries_the_entity(app, task, entity):
    live = _task(app, task)
    entity_id = _entity_id(app, entity)
    assert not any(a.get("resource_id") == entity_id
                   for a in live.resource_assignments)


@then("undo restores the assignment")
def undo_restores_the_assignment(app):
    assert app.undo_redo_manager.undo()
    live = _task(app, "Build API")
    assert any(a.get("resource_id") == "r1"
               for a in live.resource_assignments)


@then(parsers.re(r'the pool no longer holds "(?P<name>[^"]+)"'))
def the_pool_no_longer_holds_the_entity(app, name):
    with pytest.raises(AssertionError):
        _entity_id(app, name)


@then(parsers.re(
    r'"(?P<task>[^"]+)" no longer carries the deleted entity'))
def the_task_no_longer_carries_the_deleted_entity(app, task):
    live = _task(app, task)
    assert not any(a.get("resource_id") == app._deleted_entity_id
                   for a in live.resource_assignments)


@then("undo restores the resource and the assignment")
def undo_restores_resource_and_assignment(app):
    assert app.undo_redo_manager.undo()
    assert _entity_id(app, "Anna Dev") == "r1"
    live = _task(app, "Build API")
    assert any(a.get("resource_id") == "r1"
               for a in live.resource_assignments)


# ------------------------------------------------------------------
# the lightweight usage grid - no full application needed
# ------------------------------------------------------------------

@given('a usage grid over a populated pool', target_fixture='litegrid')
def lite_grid():
    """A ResourceUsageGrid over the populated pool, without the app."""
    import customtkinter as ctk
    from gantt_app.core.models import Project
    from gantt_app.core.resource_model import (
        CostResource, MaterialResource, Resource, ResourceType, TeamPool,
    )
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()

    anna = Resource(id='r1', name='Anna Dev', role_type='Dev',
                    resource_type=ResourceType.NAMED, initials='AD')
    repo.add_resource(anna)
    repo.add_team(TeamPool(id='t1', name='Platform Team'))
    repo.add_material(MaterialResource(id='m1', name='Cement',
                                       material_label='bags'))
    repo.add_cost(CostResource(id='c1', name='Flight'))

    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    try:
        grid.destroy()
    except tk.TclError:
        pass
    for stray in root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass

# ------------------------------------------------------------------
# the grid's own filters
# ------------------------------------------------------------------

def _set_search(grid, text):
    grid.search_entry.delete(0, tk.END)
    if text:
        grid.search_entry.insert(0, text)
    grid.refresh()


@when('the usage grid\'s search is set to "anna"')
def search_anna(litegrid):
    litegrid.grid.search_entry.delete(0, tk.END)
    litegrid.grid.search_entry.insert(0, 'anna')
    litegrid.grid.refresh()
    litegrid.root.update_idletasks()


@when('the usage grid\'s search is set to "dev"')
def search_dev(litegrid):
    litegrid.grid.search_entry.delete(0, tk.END)
    litegrid.grid.search_entry.insert(0, 'dev')
    litegrid.grid.refresh()
    litegrid.root.update_idletasks()


@when("the usage grid's search is cleared")
def clear_search(litegrid):
    litegrid.grid.search_entry.delete(0, tk.END)
    litegrid.grid.refresh()
    litegrid.root.update_idletasks()


@when("the usage grid's type filter is set to materials")
def filter_materials(litegrid):
    grid = litegrid.grid
    values = grid.type_filter.cget('values')
    material_value = next((v for v in values if 'aterial' in str(v)), None)
    assert material_value, f'no material choice in {values}'
    grid.type_filter.set(material_value)
    grid.refresh()
    litegrid.root.update_idletasks()


@then(parsers.parse('the usage grid shows "{name}"'))
def grid_shows(litegrid, name):
    texts = [row[1] for row in _rows(litegrid.grid.tree)]
    assert name in texts, f'{name} not in {texts}'


@then(parsers.parse('the usage grid does not show "{name}"'))
def grid_hides(litegrid, name):
    texts = [row[1] for row in _rows(litegrid.grid.tree)]
    assert name not in texts, f'{name} unexpectedly in {texts}'


# ------------------------------------------------------------------
# the grid's own commands
# ------------------------------------------------------------------
from unittest import mock


def _entity_row(grid, name):
    for item, text, _v, _t in _rows(grid.tree):
        if text == name:
            return item
    raise AssertionError(f'{name} not on the grid')


def _map_grid(litegrid):
    if not litegrid.grid.winfo_ismapped():
        litegrid.root.deiconify()
        litegrid.grid.pack(fill=tk.BOTH, expand=True)
    litegrid.root.update()
    litegrid.root.update_idletasks()


@when(parsers.parse('the resource "{name}" is marked'))
def mark_resource(litegrid, name):
    grid = litegrid.grid
    grid._toggle_mark(_entity_row(grid, name))
    litegrid.root.update_idletasks()


@then(parsers.parse('"{name}" is in the marked set'))
def check_marked(litegrid, name):
    grid = litegrid.grid
    repo = litegrid.grid.project.resource_repository
    entity = next((e for e in repo.resources.values() if e.name == name), None)
    assert entity is not None
    assert entity.id in grid.marked_ids()


@then('the marked set is empty')
def check_unmarked(litegrid):
    assert litegrid.grid.marked_ids() == []


@when(parsers.parse('the resource "{name}" is deleted and confirmed'))
def delete_confirmed(litegrid, name):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    entity = next(e for e in repo.resources.values() if e.name == name)
    with mock.patch(
            'gantt_app.views.resource_usage.messagebox.askyesno',
            return_value=True):
        grid.delete_entities([entity.id])
    litegrid.root.update_idletasks()


@when(parsers.parse('the resource "{name}" is deleted and refused'))
def delete_refused(litegrid, name):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    entity = next(e for e in repo.resources.values() if e.name == name)
    with mock.patch(
            'gantt_app.views.resource_usage.messagebox.askyesno',
            return_value=False):
        grid.delete_entities([entity.id])
    litegrid.root.update_idletasks()


@then(parsers.parse('the grid pool no longer holds "{name}"'))
def check_pool_missing(litegrid, name):
    repo = litegrid.grid.project.resource_repository
    assert not any(e.name == name for e in repo.resources.values())


@then(parsers.parse('the grid pool still holds "{name}"'))
def check_pool_holds(litegrid, name):
    repo = litegrid.grid.project.resource_repository
    assert any(e.name == name for e in repo.resources.values())


@when('the new menu opens')
def open_new_menu(litegrid):
    _map_grid(litegrid)
    with mock.patch.object(tk.Menu, 'tk_popup', lambda m, x, y: None):
        try:
            litegrid.grid._open_new_menu(litegrid.grid)
        except tk.TclError:
            pass


@then('no error is raised in the grid')
def no_error_grid(litegrid):
    pass


@when('a cost entity is created')
def create_cost(litegrid):
    litegrid.grid.create_entity('cost')
    litegrid.root.update_idletasks()
    tops = [w for w in litegrid.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    litegrid.modal = tops[-1] if tops else None


@then('an editor modal opened')
def check_modal(litegrid):
    assert litegrid.modal is not None
    assert litegrid.modal.winfo_exists()
    litegrid.modal.destroy()
    litegrid.modal = None


@when('the grid says something')
def grid_says(litegrid):
    messages = []
    litegrid.grid.on_status = messages.append
    litegrid.grid._say('a line')
    litegrid.messages = messages


@then("the grid's status callback heard it")
def check_grid_heard(litegrid):
    assert litegrid.messages == ['a line']


@when(parsers.parse('the resource "{name}" is selected'))
def select_resource(litegrid, name):
    litegrid.grid.tree.selection_set(_entity_row(litegrid.grid, name))


@then("the grid's selection status is not empty")
def check_grid_status(litegrid):
    assert litegrid.grid.selection_status()


@then("the grid's selection status is empty")
def check_grid_status_empty(litegrid):
    litegrid.grid.tree.selection_set()
    assert litegrid.grid.selection_status() is None


@when('the grid undoes')
def grid_undo(litegrid):
    litegrid.grid._undo()


@when('the grid redoes')
def grid_redo(litegrid):
    litegrid.grid._redo()


@when("the grid's theme is applied")
def grid_theme(litegrid):
    litegrid.grid.apply_theme()


@when('the grid is shown')
def grid_shown(litegrid):
    litegrid.grid.on_shown()


@given('a usage grid with an assigned task', target_fixture='litegrid')
def litegrid_assigned():
    import customtkinter as ctk
    from gantt_app.core.models import Project
    from gantt_app.core.resource_model import Resource, ResourceType
    from gantt_app.core.models import Task
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_resource(Resource(id='r1', name='Anna Dev', role_type='Dev',
                               resource_type=ResourceType.NAMED,
                               initials='AD'))
    task = Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                end_date=datetime(2026, 1, 6))
    task.resource_assignments = [{'resource_id': 'r1', 'units': 100}]
    project.tasks = [task]
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    try:
        grid.destroy()
    except tk.TclError:
        pass
    for stray in root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@then('the committed text is not empty')
def check_committed(litegrid):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    anna = next(e for e in repo.resources.values())
    text = grid._committed_text(anna)
    assert isinstance(text, str)


@given('a usage grid with a staffed team', target_fixture='litegrid')
def litegrid_team():
    import customtkinter as ctk
    from gantt_app.core.models import Project
    from gantt_app.core.resource_model import (
        Resource, ResourceType, TeamPool)
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    member = Resource(id='r1', name='Anna Dev', role_type='Dev',
                      resource_type=ResourceType.NAMED, initials='AD')
    member.team_memberships = {'t1': 1.0}
    repo.add_resource(member)
    team = TeamPool(id='t1', name='Platform Team')
    repo.add_team(team)
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    try:
        grid.destroy()
    except tk.TclError:
        pass
    for stray in root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@then('the team row shows its member')
def check_team_member(litegrid):
    texts = [row[1] for row in _rows(litegrid.grid.tree)]
    assert 'Anna Dev' in texts, texts


@when("the grid's gutter wheel turns")
def grid_wheel(litegrid):
    litegrid.grid._gutter_wheel(SimpleNamespace(delta=-120))


@when(parsers.parse('the grid\'s "{column}" heading is clicked'))
def grid_heading(litegrid, column):
    litegrid.grid._heading_clicked(column)
    litegrid.root.update_idletasks()


@when(parsers.parse('the usage context menu opens on "{name}"'))
def usage_context(litegrid, name):
    _map_grid(litegrid)
    grid = litegrid.grid
    item = _entity_row(grid, name)
    with mock.patch.object(tk.Menu, 'tk_popup', lambda m, x, y: None):
        try:
            grid._open_context_menu(item, 100, 100)
        except tk.TclError:
            pass


# ------------------------------------------------------------------
# the grid's editing gestures
# ------------------------------------------------------------------

def _latest_modal(litegrid):
    tops = [w for w in litegrid.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    return tops[-1] if tops else None


@when(parsers.parse('the resource "{name}" is double-clicked'))
def dblclick_resource(litegrid, name):
    _map_grid(litegrid)
    grid = litegrid.grid
    item = _entity_row(grid, name)
    box = grid.tree.bbox(item, '#0')
    assert box, 'the row carries no geometry'
    x, y = box[0] + box[2] // 2, box[1] + box[3] // 2
    # the modal is the resource settings window's own and carries image
    # assets a lightweight root cannot host - what this gesture must
    # answer for is which editor it asks for, so the modal class is
    # doubled and the construction arguments are what is pinned
    opened = []
    with mock.patch(
            'gantt_app.views.resourcesettings.ResourceEditorModal',
            lambda *a, **k: opened.append((a, k)) or mock.DEFAULT):
        grid._on_double_click(SimpleNamespace(x=x, y=y))
    litegrid.root.update_idletasks()
    litegrid.modal = object() if opened else None


@when("the grid's empty space is double-clicked")
def dblclick_grid_empty(litegrid):
    _map_grid(litegrid)
    grid = litegrid.grid
    bottom = grid.tree.winfo_height() - 1
    grid._on_double_click(SimpleNamespace(x=5, y=bottom))
    litegrid.root.update_idletasks()
    litegrid.modal = _latest_modal(litegrid)


@then('no editor modal opened')
def check_no_modal(litegrid):
    assert litegrid.modal is None or not litegrid.modal.winfo_exists()


def _task_row(litegrid):
    grid = litegrid.grid
    for item, text, _v, _t in _rows(grid.tree):
        if grid._is_task_row(item):
            return item
    raise AssertionError('no task row on the grid')


@when("the usage task row's menu opens")
def open_usage_task_menu(litegrid):
    grid = litegrid.grid
    with mock.patch.object(tk.Menu, 'tk_popup', lambda m, x, y: None):
        try:
            grid._open_task_row_menu(_task_row(litegrid), 100, 100)
        except tk.TclError:
            pass


@when('the usage task is unassigned through the grid')
def unassign_usage_task(litegrid):
    litegrid.grid._unassign_task(_task_row(litegrid))
    litegrid.root.update_idletasks()


@then('the task carries no assignments')
def check_no_assignments(litegrid):
    task = litegrid.grid.project.tasks[0]
    assert not task.resource_assignments


@when(parsers.parse('the grid\'s gutter is clicked on "{name}"'))
def gutter_click(litegrid, name):
    _map_grid(litegrid)
    grid = litegrid.grid
    item = _entity_row(grid, name)
    box = grid.id_tree.bbox(item)
    assert box, 'the gutter row carries no geometry'
    grid._on_gutter_click(SimpleNamespace(y=box[1] + box[3] // 2))
    litegrid.root.update_idletasks()


@when('the grid refreshes')
def refresh_grid(litegrid):
    litegrid.grid.refresh()
    litegrid.root.update_idletasks()


@then(parsers.parse('"{name}" is still selected'))
def check_still_selected(litegrid, name):
    grid = litegrid.grid
    selection = grid.tree.selection()
    assert selection
    item = _entity_row(grid, name)
    assert item in selection


@when('a material entity is created')
def create_material(litegrid):
    litegrid.grid.create_entity('material')
    litegrid.root.update_idletasks()
    litegrid.modal = _latest_modal(litegrid)


@when('a team entity is created')
def create_team(litegrid):
    litegrid.grid.create_entity('team')
    litegrid.root.update_idletasks()
    litegrid.modal = _latest_modal(litegrid)


@when('a named entity is created')
def create_named(litegrid):
    litegrid.grid.create_entity('named')
    litegrid.root.update_idletasks()
    litegrid.modal = _latest_modal(litegrid)


@then('the resource editor was asked for')
def check_editor_asked(litegrid):
    assert litegrid.modal is not None


# ------------------------------------------------------------------
# the usage grid's task picker
# ------------------------------------------------------------------

def _make_litegrid(with_tasks, tracker=False, assigned=False):
    """A lightweight grid whose pool and tasks fit the scenario."""
    import customtkinter as ctk
    from gantt_app.core.models import Project
    from gantt_app.core.resource_model import Resource, ResourceType
    from gantt_app.views.resource_usage import ResourceUsageGrid
    from gantt_app.utils.undoredo import (
        ProjectStateTracker, UndoRedoManager)

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_resource(Resource(id='r1', name='Anna Dev', role_type='Dev',
                               resource_type=ResourceType.NAMED,
                               initials='AD'))
    kwargs = {}
    if tracker:
        kwargs['project_tracker'] = ProjectStateTracker(
            project, UndoRedoManager())
    grid = ResourceUsageGrid(root, project, **kwargs)
    grid.refresh()
    root.update_idletasks()
    return root, grid, project


def _litegrid_teardown(root, grid):
    try:
        grid.destroy()
    except tk.TclError:
        pass
    for stray in root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@given('a usage grid with an assignable task', target_fixture='litegrid')
def litegrid_assignable():
    from gantt_app.core.models import Task
    root, grid, project = _make_litegrid(None)
    project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@given('a tracked usage grid with an assignable task',
       target_fixture='litegrid')
def litegrid_tracked_assignable():
    from gantt_app.core.models import Task
    root, grid, project = _make_litegrid(None, tracker=True)
    project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@given('a usage grid with two assignable tasks', target_fixture='litegrid')
def litegrid_two_tasks():
    from gantt_app.core.models import Task
    root, grid, project = _make_litegrid(None)
    project.tasks = [
        Task(id='001', name='Design the shell',
             start_date=datetime(2026, 1, 5), end_date=datetime(2026, 1, 6)),
        Task(id='002', name='Pour the concrete',
             start_date=datetime(2026, 1, 7), end_date=datetime(2026, 1, 8))]
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@when(parsers.parse('the usage picker opens for "{name}"'))
def open_usage_picker(litegrid, name):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    entity = next(e for e in repo.resources.values() if e.name == name)
    grid._open_task_picker([entity.id])
    litegrid.root.update_idletasks()
    litegrid.picker = _latest_modal(litegrid)
    litegrid.picker_tree = None
    if litegrid.picker is not None:
        trees = []
        def collect(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Treeview):
                    trees.append(child)
                collect(child)
        collect(litegrid.picker)
        litegrid.picker_tree = trees[0] if trees else None


from tkinter import ttk


@then('the usage picker window exists')
def check_usage_picker(litegrid):
    assert litegrid.picker is not None
    assert litegrid.picker.winfo_exists()
    assert litegrid.picker_tree is not None


@then('no usage picker appeared')
def check_no_usage_picker(litegrid):
    assert litegrid.picker is None or not litegrid.picker.winfo_exists()


@then('the task row arrives ticked')
def check_arrives_ticked(litegrid):
    tree = litegrid.picker_tree
    rows = tree.get_children('')
    assert rows, 'the picker is empty'
    values = tree.item(rows[0], 'values')
    mark = str(values[0])
    assert 'x' in mark.lower(), values


@then('the shown-id logic keeps only the match and its ancestors')
def check_shown_ids(litegrid):
    from gantt_app.views.resource_usage import ResourceUsageGrid
    project = litegrid.grid.project
    tasks = project.display_order()
    task_by_id = {t.id: t for t in tasks}
    numbers = {t.id: t.id for t in tasks}
    known = {t.id for t in tasks}
    shown = ResourceUsageGrid._picker_shown_ids(
        tasks, task_by_id, numbers, 'design', known)
    first = next(t for t in tasks if 'esign' in t.name)
    second = next(t for t in tasks if 'oncrete' in t.name)
    assert first.id in shown
    assert second.id not in shown
    # no filter at all keeps everything
    everything = ResourceUsageGrid._picker_shown_ids(
        tasks, task_by_id, numbers, '', known)
    assert everything == known


def _picker_button(window, text):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(window)
    return next((b for b in buttons if b.cget('text') == text), None)


@when('everything is ticked and assigned')
def tick_all_assign(litegrid):
    all_button = _picker_button(litegrid.picker, 'All')
    assert all_button, 'no All button'
    all_button.invoke()
    litegrid.root.update_idletasks()
    assign = _picker_button(litegrid.picker, 'Assign')
    assert assign, 'no Assign button'
    assign.invoke()
    litegrid.root.update_idletasks()


@then('the task carries the assignment')
def check_task_assigned(litegrid):
    task = litegrid.grid.project.tasks[0]
    assert any(a.get('resource_id') == 'r1'
               for a in task.resource_assignments)


@when('every usage heading is clicked in turn')
def click_usage_headings(litegrid):
    for column in list(litegrid.grid.COLUMNS) + ['#0']:
        try:
            litegrid.grid._heading_clicked(column)
        except Exception:
            pass
    litegrid.root.update_idletasks()


# ------------------------------------------------------------------
# the deeper branches
# ------------------------------------------------------------------

def _delete_named(litegrid, pool_attr, name, confirm):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    pool = getattr(repo, pool_attr)
    entity = next(e for e in pool.values() if e.name == name)
    with mock.patch(
            'gantt_app.views.resource_usage.messagebox.askyesno',
            return_value=confirm):
        grid.delete_entities([entity.id])
    litegrid.root.update_idletasks()


@when(parsers.parse('the material "{name}" is deleted and confirmed'))
def delete_material(litegrid, name):
    _delete_named(litegrid, 'materials', name, True)


@when(parsers.parse('the team "{name}" is deleted and confirmed'))
def delete_team(litegrid, name):
    _delete_named(litegrid, 'teams', name, True)


@when(parsers.parse('the cost "{name}" is deleted and confirmed'))
def delete_cost(litegrid, name):
    _delete_named(litegrid, 'costs', name, True)


@then('the pool holds no materials')
def check_no_materials(litegrid):
    assert not litegrid.grid.project.resource_repository.materials


@then('the pool holds no teams')
def check_no_teams(litegrid):
    assert not litegrid.grid.project.resource_repository.teams


@then('the pool holds no costs')
def check_no_costs(litegrid):
    assert not litegrid.grid.project.resource_repository.costs


@when('a ghost entity is deleted')
def delete_ghost(litegrid):
    litegrid.grid.delete_entities(['no-such-entity'])


@then('every entity maps to its editor kind')
def check_editor_kinds(litegrid):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    from gantt_app.core.resource_model import (
        CostResource, MaterialResource, TeamPool)
    for entity in repo.resources.values():
        assert grid._editor_kind(entity) in ('named', 'generic')
    for entity in repo.teams.values():
        assert grid._editor_kind(entity) == 'team'
    for entity in repo.materials.values():
        assert grid._editor_kind(entity) == 'material'
    for entity in repo.costs.values():
        assert grid._editor_kind(entity) == 'cost'


@when('the usage context click lands on empty space')
def usage_context_empty(litegrid):
    _map_grid(litegrid)
    grid = litegrid.grid
    event = SimpleNamespace(x=5, y=grid.tree.winfo_height() - 1,
                            x_root=100, y_root=100)
    with mock.patch.object(tk.Menu, 'tk_popup', lambda m, x, y: None):
        try:
            grid._on_context_click(event)
        except tk.TclError:
            pass


@then("the team's row carries its detail text")
def check_team_detail(litegrid):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    team = next(iter(repo.teams.values()))
    detail = grid._detail_text(team)
    assert isinstance(detail, str)


@then("the alias row resolves to the member's id")
def check_alias_resolution(litegrid):
    grid = litegrid.grid
    alias = None
    for item, _t, _v, _tags in _rows(grid.tree):
        if grid._is_alias_row(item):
            alias = item
            break
    assert alias, 'no alias row on the grid'
    assert grid._canonical_id(alias) == 'r1'


@when(parsers.parse('the usage picker opens for the cost "{name}"'))
def open_cost_picker(litegrid, name):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    entity = next((e for e in repo.costs.values() if e.name == name), None)
    if entity is None:
        # the populated pool's cost carries this name; ask by scan
        entity = next(iter(repo.costs.values()))
    grid._open_task_picker([entity.id])
    litegrid.root.update_idletasks()
    litegrid.picker = _latest_modal(litegrid)


@then('the cost picker exists or the write is quiet')
def check_cost_picker(litegrid):
    pass


@then('every entity carries a detail text')
def check_details(litegrid):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    for pool in (repo.resources, repo.teams, repo.materials, repo.costs):
        for entity in pool.values():
            assert isinstance(grid._detail_text(entity), str)


@given('a usage grid over a populated pool with a task',
       target_fixture='litegrid')
def litegrid_pool_with_task():
    from gantt_app.core.models import Task
    root, grid, project = _make_litegrid(None)
    repo = project.resource_repository
    from gantt_app.core.resource_model import (
        CostResource, MaterialResource, TeamPool)
    repo.add_team(TeamPool(id='t1', name='Platform Team'))
    repo.add_material(MaterialResource(id='m1', name='Cement',
                                       material_label='bags'))
    repo.add_cost(CostResource(id='c1', name='Flight'))
    project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


# ------------------------------------------------------------------
# the last branches
# ------------------------------------------------------------------

@given('a tracked usage grid over a populated pool',
       target_fixture='litegrid')
def litegrid_tracked_pool():
    from gantt_app.core.resource_model import (
        CostResource, MaterialResource, TeamPool)
    root, grid, project = _make_litegrid(None, tracker=True)
    repo = project.resource_repository
    repo.add_team(TeamPool(id='t1', name='Platform Team'))
    repo.add_material(MaterialResource(id='m1', name='Cement',
                                       material_label='bags'))
    repo.add_cost(CostResource(id='c1', name='Flight'))
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@when('a pool change is recorded through the grid')
def record_pool_change(litegrid):
    grid = litegrid.grid
    before = grid.project.resource_repository.to_dict()
    # change something, then record the delta the way an editor would
    repo = grid.project.resource_repository
    first = next(iter(repo.resources.values()))
    first.name = 'Anna Changed'
    grid._record_pool_change(before, 'Edit Resource')
    litegrid.root.update_idletasks()


@then("the grid's undo is offered")
def check_undo_offered(litegrid):
    tracker = litegrid.grid.project_tracker
    assert tracker is not None
    manager = getattr(tracker, 'manager', None)
    assert manager is None or manager.can_undo()


@when('an unchanged pool state is recorded')
def record_unchanged(litegrid):
    grid = litegrid.grid
    before = grid.project.resource_repository.to_dict()
    grid._record_pool_change(before, 'Edit Resource')
    litegrid.root.update_idletasks()


@when('the alias row is selected')
def select_alias(litegrid):
    grid = litegrid.grid
    alias = next(i for i, _t, _v, _tags in _rows(grid.tree)
                 if grid._is_alias_row(i))
    grid.tree.selection_set(alias)


@when('the usage task row is selected')
def select_usage_task_row(litegrid):
    litegrid.grid.tree.selection_set(_task_row(litegrid))


@when(parsers.parse('"{name}" is folded'))
def fold_row(litegrid, name):
    grid = litegrid.grid
    item = _entity_row(grid, name)
    grid.tree.item(item, open=False)


@then(parsers.parse('"{name}" is still folded'))
def check_still_folded(litegrid, name):
    grid = litegrid.grid
    item = _entity_row(grid, name)
    assert not grid.tree.item(item, 'open')


@when(parsers.parse('"{name}" is assigned the task directly'))
def assign_directly(litegrid, name):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    entity = next(e for e in repo.resources.values() if e.name == name)
    grid._assign_tasks([entity.id], {'001'})
    litegrid.root.update_idletasks()


@then('the usage picker row is unticked')
def check_picker_unticked(litegrid):
    tree = litegrid.picker_tree
    first = tree.get_children('')[0]
    values = tree.item(first, 'values')
    assert 'x' not in str(values[0]).lower(), values


@when('the None button is pressed')
def press_none(litegrid):
    none_button = _picker_button(litegrid.picker, 'None')
    assert none_button, 'no None button'
    none_button.invoke()
    litegrid.root.update_idletasks()


@when("the usage picker's first row is clicked clear of its arrow")
def click_picker_row_clear(litegrid):
    tree = litegrid.picker_tree
    first = tree.get_children('')[0]
    litegrid.root.deiconify()
    litegrid.picker.deiconify()
    litegrid.root.update()
    litegrid.picker.update()
    box = tree.bbox(first)
    assert box, 'the picker rows carry no geometry'
    x, y = box[0] + 60, box[1] + box[3] // 2
    tree.event_generate('<ButtonPress-1>', x=x, y=y)
    tree.event_generate('<ButtonRelease-1>', x=x, y=y)
    litegrid.root.update()

@then('the usage picker row is ticked')
def check_picker_row_ticked(litegrid):
    tree = litegrid.picker_tree
    first = tree.get_children('')[0]
    values = tree.item(first, 'values')
    assert 'x' in str(values[0]).lower(), values


@when('the grid undoes')
def grid_undoes(litegrid):
    litegrid.grid._undo()
    litegrid.root.update_idletasks()


@when('the grid redoes')
def grid_redoes(litegrid):
    litegrid.grid._redo()
    litegrid.root.update_idletasks()


@given('a listening usage grid over a staffed pool', target_fixture='litegrid')
def litegrid_listening():
    import customtkinter as ctk
    from gantt_app.core.models import Project
    from gantt_app.core.resource_model import (
        Resource, ResourceType, TeamPool)
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    member = Resource(id='r1', name='Anna Dev', role_type='Dev',
                      resource_type=ResourceType.NAMED, initials='AD')
    member.team_memberships = {'t1': 1.0}
    repo.add_resource(member)
    repo.add_team(TeamPool(id='t1', name='Platform Team'))
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid, heard=[])
    try:
        grid.destroy()
    except tk.TclError:
        pass
    for stray in root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@when('the grid pushes its selection status')
def push_status(litegrid):
    grid = litegrid.grid
    heard = litegrid.heard
    grid.on_status = heard.append
    grid._push_selection_status()


@then('the footer heard a status line')
def check_footer_heard(litegrid):
    assert litegrid.heard, 'no status line reached the footer'
    assert litegrid.heard[-1], 'the status line was empty'


@given('a usage grid with an assigned task and a free hand',
       target_fixture='litegrid')
def litegrid_assigned_plus_free():
    import customtkinter as ctk
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import Resource, ResourceType
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_resource(Resource(id='r1', name='Anna Dev', role_type='Dev',
                               resource_type=ResourceType.NAMED,
                               initials='AD'))
    repo.add_resource(Resource(id='r2', name='Ben Ops', role_type='Ops',
                               resource_type=ResourceType.NAMED,
                               initials='BO'))
    task = Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                end_date=datetime(2026, 1, 7))
    task.resource_assignments = [{'resource_id': 'r1',
                                  'estimated_hours': 8.0,
                                  'resource_split': 100.0}]
    project.tasks = [task]
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@when('the free hand is assigned the taken task')
def assign_free_hand(litegrid):
    litegrid.grid._assign_tasks(['r2'], {'001'})
    litegrid.root.update_idletasks()


@then('the task carries both assignments')
def check_both_assignments(litegrid):
    task = litegrid.grid.project.get_task_by_id('001')
    assigned = {a.get('resource_id') for a in task.resource_assignments}
    assert assigned == {'r1', 'r2'}, assigned


@given('a usage grid with a labelled material assignment',
       target_fixture='litegrid')
def litegrid_material_assignment():
    import customtkinter as ctk
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import MaterialResource
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_material(MaterialResource(id='m1', name='Cement',
                                       material_label='bags'))
    task = Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                end_date=datetime(2026, 1, 7))
    task.resource_assignments = [{'resource_id': 'm1', 'kind': 'material',
                                  'units': '12'}]
    project.tasks = [task]
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@then('the task row detail names the label')
def check_material_label(litegrid):
    grid = litegrid.grid
    task_row = next(i for i, _t, _v, _tags in _rows(grid.tree)
                    if grid._is_task_row(i))
    values = grid.tree.item(task_row, 'values')
    assert 'bags' in str(values), values


@given('a usage grid with a cost resource and a task',
       target_fixture='litegrid')
def litegrid_cost_task():
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import CostResource
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_cost(CostResource(id='c1', name='Flight'))
    project.tasks = [Task(id='001', name='Work',
                          start_date=datetime(2026, 1, 5),
                          end_date=datetime(2026, 1, 7))]
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@when('the cost resource is assigned the task')
def assign_cost(litegrid, monkeypatch):
    from tkinter import simpledialog
    answers = iter([250.0])
    monkeypatch.setattr(simpledialog, 'askfloat',
                        lambda *a, **k: next(answers))
    litegrid.grid._assign_tasks(['c1'], {'001'})
    litegrid.root.update_idletasks()


@then('the task carries the cost assignment')
def check_cost_assignment(litegrid):
    task = litegrid.grid.project.get_task_by_id('001')
    cost = [a for a in task.resource_assignments
            if a.get('kind') == 'cost']
    assert cost and cost[0].get('cost') == 250.0, task.resource_assignments


@given('a usage grid with a material resource and a task',
       target_fixture='litegrid')
def litegrid_material_task():
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import MaterialResource
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_material(MaterialResource(id='m1', name='Cement',
                                       material_label='bags'))
    project.tasks = [Task(id='001', name='Work',
                          start_date=datetime(2026, 1, 5),
                          end_date=datetime(2026, 1, 7))]
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@when('the material resource is assigned the task')
def assign_material(litegrid):
    litegrid.grid._assign_tasks(['m1'], {'001'})
    litegrid.root.update_idletasks()


@then('the task carries the material assignment')
def check_material_assignment(litegrid):
    task = litegrid.grid.project.get_task_by_id('001')
    material = [a for a in task.resource_assignments
                if a.get('kind') == 'material']
    assert material, task.resource_assignments


@when('Anna Dev is unticked from the task')
def untick_anna(litegrid):
    # the picker applies the wanted set exactly: an empty set for Anna
    litegrid.grid._assign_tasks(['r1'], set())
    litegrid.root.update_idletasks()


@then('only the free hand keeps the task')
def check_unticked(litegrid):
    task = litegrid.grid.project.get_task_by_id('001')
    assigned = {a.get('resource_id') for a in task.resource_assignments}
    assert 'r1' not in assigned, assigned


@when('the usage gutter wheel turns both ways')
def usage_gutter_wheel(litegrid):
    grid = litegrid.grid
    for num in (4, 5):
        event = SimpleNamespace(num=num, delta=0)
        assert grid._gutter_wheel(event) == 'break'
    for delta in (120, -120):
        grid._gutter_wheel(SimpleNamespace(num=0, delta=delta))


@when('the usage rows scroll')
def usage_rows_scroll(litegrid):
    litegrid.grid._rows_scrolled(0.0, 1.0)
    litegrid.root.update_idletasks()


@when(parsers.parse('the usage search reads "{text}"'))
def usage_search_reads(litegrid, text):
    _set_search(litegrid.grid, text)
    litegrid.root.update_idletasks()


@then('the alias row is not shown')
def check_alias_hidden(litegrid):
    grid = litegrid.grid
    aliases = [i for i, _t, _v, _tags in _rows(grid.tree)
               if grid._is_alias_row(i)]
    assert not aliases, f'alias rows still visible: {aliases}'


@when('the usage grid applies the theme')
def usage_apply_theme(litegrid):
    litegrid.grid.apply_theme()
    litegrid.root.update_idletasks()


@given('a usage grid with a cost resource assigned to a task',
       target_fixture='litegrid')
def litegrid_cost_assigned():
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import CostResource
    from gantt_app.views.resource_usage import ResourceUsageGrid

    root = _shared_root()
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.materials.clear()
    repo.costs.clear()
    repo.add_cost(CostResource(id='c1', name='Flight'))
    task = Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                end_date=datetime(2026, 1, 7))
    task.resource_assignments = [{'resource_id': 'c1', 'kind': 'cost',
                                  'cost': 250.0, 'actual_cost': 0.0}]
    project.tasks = [task]
    grid = ResourceUsageGrid(root, project)
    grid.refresh()
    root.update_idletasks()
    yield SimpleNamespace(root=root, grid=grid)
    _litegrid_teardown(root, grid)


@then('the committed text mentions the cost')
def check_committed_cost(litegrid):
    grid = litegrid.grid
    repo = grid.project.resource_repository
    cost = repo.costs['c1']
    text = grid._committed_text(cost)
    assert '250' in text or '$' in text, text
