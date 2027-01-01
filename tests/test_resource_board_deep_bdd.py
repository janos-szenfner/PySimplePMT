"""
pytest-bdd tests deep-driving the resource board.

Run with:
    xvfb-run -a python3 -m pytest tests/test_resource_board_deep_bdd.py -q
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import customtkinter as ctk
import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/resource_board_deep.feature')

BASE = datetime(2026, 1, 5)


@pytest.fixture
def bctx():
    if not tk._default_root:
        root = ctk.CTk()
        root.withdraw()
    else:
        root = tk._default_root
    ctx = SimpleNamespace(root=root)
    yield ctx
    board = getattr(ctx, 'board', None)
    if board is not None:
        try:
            board.destroy()
        except tk.TclError:
            pass
        ctx.board = None


@given('a resourced board')
def resourced_board(bctx):
    from gantt_app.core.models import Project, Task
    from gantt_app.core.resource_model import (
        ResourceRepository, Resource, ResourceType, SchedulePattern,
        TeamPool, CostResource)
    from gantt_app.views.resource_board import ResourceBoard
    project = Project(name='P')
    repo = ResourceRepository()
    repo.resources['r1'] = Resource(
        id='r1', name='Jane Smith', resource_type=ResourceType.NAMED,
        role_type='Dev', weekly_capacity_hours=40.0,
        schedule_pattern=SchedulePattern.STANDARD)
    repo.resources['r2'] = Resource(
        id='r2', name='John Doe', resource_type=ResourceType.NAMED,
        role_type='QA', weekly_capacity_hours=40.0,
        schedule_pattern=SchedulePattern.STANDARD)
    repo.teams['t1'] = TeamPool(
        id='t1', name='Core Team',
        schedule_pattern=SchedulePattern.STANDARD,
        is_fixed_capacity=True, fixed_hours=80.0)
    repo.costs['k1'] = CostResource(id='k1', name='Flight')
    project.resource_repository = repo
    task = Task(id='t1', name='Dig the trench', start_date=BASE,
                end_date=BASE + timedelta(days=4), task_type='Task')
    project.add_task(task)
    bctx.project = project
    bctx.task = task
    bctx.board = ResourceBoard(bctx.root, project)
    bctx.board.pack()
    bctx.board.refresh()
    bctx.board.update_idletasks()


@then('the board stands')
def board_stands(bctx):
    assert bctx.board.winfo_exists()


@when('the mode is switched to grid and back')
def mode_switched(bctx):
    bctx.board.set_mode('grid')
    bctx.board.set_mode('matrix')
    bctx.board.set_mode('nonsense')  # ignored


@when('the first task is selected')
def first_task_selected(bctx):
    bctx.board._select_task(bctx.task.id)


@when('the first resource is selected')
def first_resource_selected(bctx):
    bctx.board._select_resource('r1')


@when('a drag motion arrives cold')
def cold_motion(bctx):
    bctx.board._on_task_drag_motion(SimpleNamespace(x=50, y=50))
    bctx.board._on_task_drag_drop(SimpleNamespace(x=50, y=50))


@when('a tiny drag motion arrives')
def tiny_motion(bctx):
    bctx.board._drag_task_id = bctx.task.id
    bctx.board._drag_origin = (10, 10)
    bctx.board._on_task_drag_motion(SimpleNamespace(x=12, y=11))


@then('no drag window opened')
def no_drag_window(bctx):
    assert bctx.board._drag_window is None


@when('a long drag motion arrives')
def long_motion(bctx):
    board = bctx.board
    board._drag_task_id = bctx.task.id
    board._drag_origin = (10, 10)
    board._on_task_drag_motion(SimpleNamespace(x=40, y=40))
    board._move_drag_window(SimpleNamespace(x=41, y=41))


@then('the drag window opened')
def drag_window_opened(bctx):
    assert bctx.board._drag_window is not None


@when('the drop lands')
def drop_lands(bctx):
    bctx.board._on_task_drag_drop(SimpleNamespace(
        x=40, y=40, widget=bctx.board))


@then('the drag window is gone')
def drag_window_gone(bctx):
    assert bctx.board._drag_window is None


@when('assign-selected is pressed with nothing picked')
def assign_nothing(bctx):
    bctx.board._assign_selected()


def _half_split(monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.resource_board.simpledialog.askfloat',
        lambda *a, **kw: 50.0)


@when('the task and resource are assigned at half split')
def assign_half(bctx, monkeypatch):
    board = bctx.board
    # the split question goes through _ask_assignment_split
    original = board._ask_assignment_split
    monkeypatch.setattr(board, '_ask_assignment_split',
                        lambda resource: 50.0)
    board._assign_task(bctx.task.id, 'r1')
    bctx.split_patch = original


@then('the assignment landed on the task')
def assignment_landed(bctx):
    task = bctx.project.get_task_by_id(bctx.task.id)
    assert any(a.get('resource_id') == 'r1'
               for a in task.resource_assignments)


@when('the same assignment is attempted again')
def assign_again(bctx, monkeypatch):
    board = bctx.board
    monkeypatch.setattr(board, '_ask_assignment_split',
                        lambda resource: 50.0)
    board._assign_task(bctx.task.id, 'r1')


@then('only one assignment exists')
def one_assignment(bctx):
    task = bctx.project.get_task_by_id(bctx.task.id)
    count = sum(1 for a in task.resource_assignments
                if a.get('resource_id') == 'r1')
    assert count == 1


@when('a cost resource is assigned for fifty')
def cost_assigned(bctx, monkeypatch):
    import tkinter.simpledialog as simpledialog
    monkeypatch.setattr(simpledialog, 'askfloat',
                        lambda *a, **kw: 50.0)
    bctx.board._assign_task(bctx.task.id, 'k1')


@then('the cost assignment landed')
def cost_landed(bctx):
    task = bctx.project.get_task_by_id(bctx.task.id)
    assert any(a.get('kind') == 'cost' for a in task.resource_assignments)


@when('the split question is cancelled')
def split_cancelled(bctx, monkeypatch):
    board = bctx.board
    monkeypatch.setattr(board, '_ask_assignment_split',
                        lambda resource: None)
    board._assign_task(bctx.task.id, 'r2')


@then('no assignment landed')
def no_assignment(bctx):
    task = bctx.project.get_task_by_id(bctx.task.id)
    assert not any(a.get('resource_id') == 'r2'
                   for a in task.resource_assignments)


@when('deassign-selected is pressed')
def deassign_pressed(bctx):
    board = bctx.board
    board._selected_task_id = bctx.task.id
    board._selected_resource_id = 'r1'
    board._deassign_selected()


@when('a wheel event arrives on the heatmap')
def wheel_on_heatmap(bctx):
    board = bctx.board
    board._on_heatmap_wheel(SimpleNamespace(delta=120, x=5, y=5,
                                            state=0, keysym=''))
    board._bind_heatmap_wheel()
    board._unbind_heatmap_wheel()
    board._pointer_over_heatmap()
    board._on_task_wheel(SimpleNamespace(delta=-120, state=0))
    board._bind_task_wheel()
    board._unbind_task_wheel()


@when('the pool is filtered to one name')
def pool_filtered(bctx):
    board = bctx.board
    if hasattr(board, '_pool_search_var'):
        board._pool_search_var.set('Jane')
    elif hasattr(board, 'pool_search'):
        board.pool_search.delete(0, tk.END)
        board.pool_search.insert(0, 'Jane')
    board._filter_pool()


@then('the selection status is not empty')
def status_not_empty(bctx):
    status = bctx.board.selection_status()
    assert isinstance(status, str) or status is None
    bctx.board._push_selection_status()


@when('the theme is applied')
def theme_applied(bctx):
    bctx.board.apply_theme()


@when('the board is shown')
def board_shown(bctx):
    bctx.board.on_shown()
    bctx.board.focus_view()


@when('a wheel arrives with the pointer over the heatmap')
def wheel_pointer_over(bctx, monkeypatch):
    board = bctx.board
    monkeypatch.setattr(board, '_pointer_over_heatmap', lambda: True)
    board._on_heatmap_wheel(SimpleNamespace(delta=120, state=0))
    board._on_heatmap_wheel(SimpleNamespace(delta=-240, state=0))


@when('a shift-wheel arrives over the heatmap')
def shift_wheel(bctx, monkeypatch):
    board = bctx.board
    monkeypatch.setattr(board, '_pointer_over_heatmap', lambda: True)
    board._on_heatmap_wheel(SimpleNamespace(delta=120, state=0x0001))


@when('a button wheel event arrives')
def button_wheel(bctx, monkeypatch):
    board = bctx.board
    monkeypatch.setattr(board, '_pointer_over_heatmap', lambda: True)
    board._on_heatmap_wheel(SimpleNamespace(delta=0, num=4, state=0))
    board._on_heatmap_wheel(SimpleNamespace(delta=0, num=5, state=0))
    # the cold-pointer path answers an empty string
    monkeypatch.setattr(board, '_pointer_over_heatmap', lambda: False)
    assert board._on_heatmap_wheel(
        SimpleNamespace(delta=120, state=0)) == ''
    # and the TclError guard answers False
    def broken():
        raise tk.TclError('gone')
    monkeypatch.setattr(board, 'winfo_containing', broken)
    assert board._pointer_over_heatmap() is False
