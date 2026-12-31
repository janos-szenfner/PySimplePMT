"""
pytest-bdd tests for the task list's right-click menu
(gantt_app/views/contextmenu.py).

Run with:
    python3 -m pytest tests/test_contextmenu_bdd.py -q

The clipboard service and the reordering logic are pinned elsewhere;
what is pinned here is the menu itself. The menu is built through its
own _build, the way the house tests drive popup callbacks directly - a
posted tk_popup would spin the event loop. Needs a display; skips where
there is none.
"""
import tkinter as tk
from datetime import datetime
from tkinter import ttk
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.models import Project, Task
from gantt_app.views.contextmenu import TaskContextMenu

scenarios('features/contextmenu.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def ctx():
    return SimpleNamespace(root=None, tree=None, project=None, menu_obj=None,
                           menu=None, moves=[], indents=[], kwargs={})


@given('a Tk root and a plan of three rows')
def root_and_plan(ctx):
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    ctx.root = tk.Tk()
    ctx.root.withdraw()
    ctx.tree = ttk.Treeview(ctx.root)
    today = datetime(2026, 1, 5)
    ctx.project = Project(name='Plan')
    for task_id in ('t1', 't2', 't3'):
        ctx.project.tasks.append(
            Task(id=task_id, name=f'Row {task_id}', start_date=today,
                 end_date=today))
        ctx.tree.insert('', tk.END, iid=task_id, text=task_id)


def _wire(ctx):
    """Build the menu object with recording callbacks plus any overrides."""
    callbacks = dict(
        on_move=lambda ids, target: ctx.moves.append((list(ids), target)),
        on_indent=lambda ids: ctx.indents.append(list(ids)),
        on_outdent=lambda ids: None,
        on_edit=lambda task_id: None,
        on_delete=lambda task_id: None,
        on_create=lambda task_id, task_type: None,
        can_undo=lambda: True,
        can_redo=lambda: True,
    )
    callbacks.update(ctx.kwargs)
    ctx.menu_obj = TaskContextMenu(ctx.tree, lambda: ctx.project,
                                   **callbacks)


@given('the menu has no indent wiring')
def no_indent_wiring(ctx):
    ctx.kwargs['on_indent'] = None


@given('undo is reported impossible')
def undo_impossible(ctx):
    ctx.kwargs['can_undo'] = lambda: False


@given('undo is reported possible')
def undo_possible(ctx):
    ctx.kwargs['can_undo'] = lambda: True


ROW_IDS = {'first': 't1', 'middle': 't2', 'last': 't3'}


@when(parsers.parse('the menu is built for the {position} row'))
def build_for_row(ctx, position):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.menu = ctx.menu_obj._build(ctx.project, ROW_IDS[position])


@when('the menu is built for the empty space')
def build_for_empty(ctx):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.menu = ctx.menu_obj._build(ctx.project, None)


@given('the first two rows are selected')
def select_first_two(ctx):
    ctx.tree.selection_set('t1', 't2')


def _entry_index(menu, label):
    """The index of the entry with this label, or None."""
    end = menu.index(tk.END)
    if end is None:
        return None
    for index in range(end + 1):
        try:
            if menu.entrycget(index, 'label') == label:
                return index
        except tk.TclError:
            continue
    return None


@then(parsers.parse('the "{label}" entry is {state}'))
def check_entry_state(ctx, label, state):
    index = _entry_index(ctx.menu, label)
    assert index is not None, f'no "{label}" entry in the menu'
    expected = 'normal' if state == 'enabled' else state
    actual = ctx.menu.entrycget(index, 'state')
    assert actual == expected, f'"{label}" is {actual}, expected {expected}'


@then(parsers.parse('the "{label}" cascade exists'))
def check_cascade(ctx, label):
    assert _entry_index(ctx.menu, label) is not None


@then(parsers.parse('the "{label}" entry exists'))
def check_entry_present(ctx, label):
    assert _entry_index(ctx.menu, label) is not None


@when(parsers.parse('the "{label}" entry is chosen'))
def choose_entry(ctx, label):
    index = _entry_index(ctx.menu, label)
    assert index is not None, f'no "{label}" entry in the menu'
    ctx.menu.invoke(index)


@then(parsers.parse('the move was reported for the middle row as "{target}"'))
def check_move_middle(ctx, target):
    assert ctx.moves == [(['t2'], target)], ctx.moves


@then('the indent was reported for the middle row')
def check_indent(ctx):
    assert ctx.indents == [['t2']], ctx.indents


@then('the move was reported for the last row only')
def check_move_collapsed(ctx):
    assert ctx.moves == [(['t3'], 'up')], ctx.moves


@then('the move was reported for both selected rows')
def check_move_multi(ctx):
    assert len(ctx.moves) == 1
    ids, target = ctx.moves[0]
    assert sorted(ids) == ['t1', 't2']
    assert target == 'down'


@pytest.fixture(autouse=True)
def _teardown(ctx):
    yield
    if ctx.menu is not None:
        try:
            ctx.menu.destroy()
        except Exception:
            pass
    if ctx.root is not None:
        try:
            ctx.root.destroy()
        except Exception:
            pass
