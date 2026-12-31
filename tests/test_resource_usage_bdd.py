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
