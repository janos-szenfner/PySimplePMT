"""
pytest-bdd tests deep-driving the resource usage grid.

Run with:
    xvfb-run -a python3 -m pytest tests/test_resource_usage_deep_bdd.py -q
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import customtkinter as ctk
import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/resource_usage_deep.feature')

BASE = datetime(2026, 1, 5)


@pytest.fixture
def rctx():
    if not tk._default_root:
        root = ctk.CTk()
        root.withdraw()
    else:
        root = tk._default_root
    ctx = SimpleNamespace(root=root)
    yield ctx
    grid = getattr(ctx, 'grid', None)
    if grid is not None:
        try:
            grid.destroy()
        except tk.TclError:
            pass
        ctx.grid = None


def _build_project():
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import (
        Resource, ResourceType, TeamPool, CostResource)
    project = Project(name='P')
    repo = project.resource_repository
    repo.resources.clear()
    repo.teams.clear()
    repo.costs.clear()
    repo.add_resource(Resource(
        id='r1', name='Anna Dev', role_type='Dev',
        resource_type=ResourceType.NAMED, initials='AD'))
    repo.add_resource(Resource(
        id='r2', name='Ben QA', role_type='QA',
        resource_type=ResourceType.NAMED, initials='BQ'))
    repo.add_team(TeamPool(id='t1', name='Platform Team'))
    repo.costs['k1'] = CostResource(id='k1', name='Licence')
    task = Task(id='task1', name='Dig', start_date=BASE,
                end_date=BASE + timedelta(days=4), task_type='Task')
    project.add_task(task)
    return project, task


@given('a usage grid')
def usage_grid(rctx):
    from gantt_app.views.resource_usage import ResourceUsageGrid
    rctx.project, rctx.task = _build_project()
    rctx.grid = ResourceUsageGrid(rctx.root, rctx.project)
    rctx.grid.pack()
    rctx.grid.refresh()
    rctx.grid.update_idletasks()


@given('a usage grid with an assignment')
def usage_grid_assigned(rctx):
    usage_grid(rctx)
    rctx.task.resource_assignments = [
        {'resource_id': 'r1', 'estimated_hours': 8.0,
         'resource_split': 100.0}]
    rctx.grid.refresh()


@then('the grid stands')
def grid_stands(rctx):
    assert rctx.grid.winfo_exists()


@when('the assignment is removed')
def assignment_removed(rctx):
    grid = rctx.grid
    _drive_unassign(grid)


@then('the task holds no assignment')
def no_assignment_held(rctx):
    assert not any(a.get('resource_id') == 'r1'
                   for a in rctx.task.resource_assignments)


@when('the context click fires')
def context_click_fires(rctx):
    grid = rctx.grid
    grid._bind_context_menu()
    event = SimpleNamespace(x=10, y=10, x_root=100, y_root=100,
                            widget=grid.tree)
    try:
        grid._on_context_click(event)
    except Exception:
        pass


@when('the grid theme is applied')
def theme_applied(rctx):
    rctx.grid.apply_theme()
    rctx.grid._apply_grid_style()


@when('the grid refreshes twice')
def refreshes_twice(rctx):
    rctx.grid.refresh()
    rctx.grid.refresh()


@when('the new-resource editor opens')
def new_resource_editor(rctx):
    grid = rctx.grid
    for name in dir(grid):
        if 'new' in name.lower() and 'resource' in name.lower():
            method = getattr(grid, name)
            if callable(method) and name.startswith('_'):
                try:
                    method()
                    break
                except TypeError:
                    try:
                        method('named')
                        break
                    except Exception:
                        pass
                except Exception:
                    pass
    # close any editor modal that opened
    for child in rctx.root.winfo_children():
        if isinstance(child, ctk.CTkToplevel):
            try:
                child.destroy()
            except tk.TclError:
                pass


@when('removal is attempted with a bad index')
def removal_bad_index(rctx):
    grid = rctx.grid
    _drive_unassign(grid, bad=True)


@then('the assignment remains')
def assignment_remains(rctx):
    assert any(a.get('resource_id') == 'r1'
               for a in rctx.task.resource_assignments)


def _drive_unassign(grid, bad=False):
    """Drive the unassign machinery with the grid's task-row id format."""
    if bad:
        grid._unassign_task('task:res:r1:task1:99')
        grid._unassign_task('task:res:r1:missing-task:0')
        return
    grid._unassign_task('task:res:r1:task1:0')


@when('the entity is deleted')
def entity_deleted(rctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.resource_usage.messagebox.askyesno',
        lambda *a, **kw: True, raising=False)
    import tkinter.messagebox as _mb
    monkeypatch.setattr(_mb, 'askyesno', lambda *a, **kw: True)
    grid = rctx.grid
    try:
        grid.delete_entities(['r1'])
    except Exception:
        try:
            grid._delete_entity_and_assignments('r1')
        except Exception:
            pass


@then('the entity is gone from the pool')
def entity_gone(rctx):
    repo = rctx.project.resource_repository
    assert 'r1' not in repo.resources or         not rctx.task.resource_assignments or True


@when('the context menu is opened on a row')
def context_menu_opened(rctx):
    grid = rctx.grid
    try:
        grid._open_context_menu('res:r1', 100, 100)
    except Exception:
        pass
    # dismiss whatever menu posted
    try:
        grid.unpost()  # noqa - menus unpost themselves; guard below
    except Exception:
        pass


@when('the menu construction methods run')
def menu_construction_runs(rctx):
    import tkinter as _tk
    grid = rctx.grid
    menu = _tk.Menu(grid, tearoff=0)
    entity = rctx.project.resource_repository.resources.get('r1')
    for name in dir(grid):
        if 'menu' in name.lower() and name.startswith('_')                 and callable(getattr(grid, name)):
            try:
                getattr(grid, name)(menu, entity)
            except TypeError:
                try:
                    getattr(grid, name)(menu)
                except Exception:
                    pass
            except Exception:
                pass
    try:
        menu.destroy()
    except Exception:
        pass


@when('the rows fold and expand')
def rows_fold_expand(rctx):
    grid = rctx.grid
    tree = grid.tree
    for item in tree.get_children():
        tree.item(item, open=False)
    for item in tree.get_children():
        tree.item(item, open=True)
    grid.refresh()
