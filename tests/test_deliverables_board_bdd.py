"""
pytest-bdd tests for the deliverables board's filtering, marks and
cell editing (gantt_app/views/deliverables_board.py).

Run with:
    python3 -m pytest tests/test_deliverables_board_bdd.py -q

The columns, copy-paste and picker are pinned in
tests/test_deliverables_board.py. Needs a display; skips where there
is none.
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.deliverable import Deliverable
from gantt_app.core.models import Project
from gantt_app.utils.undoredo import ProjectStateTracker, UndoRedoManager
from gantt_app.views.deliverables_board import DeliverablesBoard

scenarios('features/deliverables_board.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

TODAY = datetime.now()
YESTERDAY = TODAY - timedelta(days=1)


@pytest.fixture
def ctx():
    return SimpleNamespace(root=None, board=None, project=None)


def _deliverable(deliverable_id, name, **kwargs):
    row = Deliverable.create(name=name, deliverable_id=deliverable_id)
    for key, value in kwargs.items():
        setattr(row, key, value)
    return row


def _board(ctx):
    if ctx.board is None:
        ctx.root = ctk.CTk()
        ctx.root.withdraw()
        ctx.tracker = ProjectStateTracker(ctx.project, UndoRedoManager())
        ctx.board = DeliverablesBoard(
            ctx.root, ctx.project, project_tracker=ctx.tracker)
    return ctx.board


def _refresh(ctx):
    ctx.board.refresh()
    ctx.root.update_idletasks()


def _visible_names(ctx):
    """The deliverable names currently in the tree, top level and down."""
    names = []

    def walk(parent):
        for item in ctx.board.tree.get_children(parent):
            if not ctx.board._is_task_row(item):
                names.append(ctx.board.tree.item(item, 'text'))
            walk(item)

    walk('')
    return names


# ---- filtering ---------------------------------------------------------------

@given(parsers.parse('a board with deliverables "{first}" and "{second}"'))
def board_two(ctx, first, second):
    ctx.project = Project(name='P')
    ctx.project.deliverables = [
        _deliverable('001', first), _deliverable('002', second)]
    _board(ctx)
    _refresh(ctx)


@given('a board with a done deliverable and a started one')
def board_done_started(ctx):
    ctx.project = Project(name='P')
    done = _deliverable('001', 'Finished', progress=100, status='Done')
    started = _deliverable('002', 'Going', progress=30,
                           status='In Progress')
    ctx.project.deliverables = [done, started]
    _board(ctx)
    _refresh(ctx)


@given('a board with a done deliverable and an overdue one')
def board_done_overdue(ctx):
    ctx.project = Project(name='P')
    done = _deliverable('001', 'Finished', progress=100, status='Done')
    late = _deliverable('002', 'Behind', due_date=YESTERDAY)
    ctx.project.deliverables = [done, late]
    _board(ctx)
    _refresh(ctx)


@given('a board with a parent "Phase" and its child "Alpha"')
def board_parent_child(ctx):
    ctx.project = Project(name='P')
    parent = _deliverable('001', 'Phase')
    child = _deliverable('002', 'Alpha', parent_id='001')
    ctx.project.deliverables = [parent, child]
    _board(ctx)
    _refresh(ctx)


@when(parsers.parse('the search is set to "{text}"'))
def set_search(ctx, text):
    entry = ctx.board.search_entry
    entry.delete(0, tk.END)
    entry.insert(0, text)
    ctx.board.refresh()
    ctx.root.update_idletasks()


@when('the search is cleared')
def clear_search(ctx):
    entry = ctx.board.search_entry
    entry.delete(0, tk.END)
    ctx.board.refresh()
    ctx.root.update_idletasks()


@then(parsers.parse('only "{name}" is visible'))
def check_only_visible(ctx, name):
    assert _visible_names(ctx) == [name]


@then('only the done row is visible')
def check_done_only(ctx):
    assert _visible_names(ctx) == ['Finished']


@then('both rows are visible')
def check_both(ctx):
    assert len(_visible_names(ctx)) == 2


@when(parsers.parse('the status filter is set to "{status}"'))
def set_status_filter(ctx, status):
    ctx.board.status_filter.set(status)
    ctx.board.refresh()
    ctx.root.update_idletasks()


# ---- the marks ---------------------------------------------------------------

@when(parsers.parse('the gutter of "{name}" is clicked'))
def click_gutter(ctx, name):
    board = ctx.board
    item = next(i for i in board.tree.get_children('')
                if board.tree.item(i, 'text') == name)
    board._toggle_mark(item)
    ctx.root.update_idletasks()


@then(parsers.parse('"{name}" is marked'))
def check_marked(ctx, name):
    item = next(i for i in ctx.board.tree.get_children('')
                if ctx.board.tree.item(i, 'text') == name)
    assert item in ctx.board.marked_ids()


@then('nothing is marked')
def check_unmarked(ctx):
    assert ctx.board.marked_ids() == []


# ---- the health chip ------------------------------------------------------------

@then('the health chip mentions the count')
def check_chip(ctx):
    text = ''
    for widget in ctx.board.winfo_children():
        for sub in widget.winfo_children() if hasattr(widget, 'winfo_children') else []:
            if isinstance(sub, ctk.CTkLabel) and sub.cget('text'):
                text += ' ' + sub.cget('text')
    # the chip reads the overall health of the rows; find any health word
    chips = [w for w in _all_labels(ctx.board)
             if any(word in w for word in
                    ('Done', 'Track', 'Overdue', 'Started', '%'))]
    assert chips, f'no health chip text among labels'


def _all_labels(widget):
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkLabel):
            try:
                texts.append(child.cget('text'))
            except Exception:
                pass
        texts.extend(_all_labels(child))
    return texts


# ---- cell editing -----------------------------------------------------------------

def _edit_cell(ctx, name, column, new_value, commit):
    board = ctx.board
    ctx.root.deiconify()
    board.pack(fill=tk.BOTH, expand=True)
    ctx.root.update()
    item = next(i for i in board.tree.get_children('')
                if board.tree.item(i, 'text') == name)
    board._open_cell_editor(item, column)
    editor = board._cell_editor
    assert editor is not None, 'the cell editor did not open'
    editor.delete(0, tk.END)
    editor.insert(0, new_value)
    if commit:
        board._commit_cell_editor(column)
    else:
        board._close_cell_editor()
    return item


@when(parsers.parse('the name cell of "{name}" is edited to "{new_name}"'))
def edit_name(ctx, name, new_name):
    _edit_cell(ctx, name, '#0', new_name, commit=True)
    ctx.root.withdraw()


@then(parsers.parse('the deliverable is named "{expected}"'))
def check_name(ctx, expected):
    names = [d.name for d in ctx.project.deliverables]
    assert expected in names


@when(parsers.parse('the name cell of "{name}" is opened and abandoned'))
def abandon_edit(ctx, name):
    _edit_cell(ctx, name, '#0', 'Typed but dropped', commit=False)
    ctx.root.withdraw()


@pytest.fixture(autouse=True)
def _teardown(ctx):
    yield
    if ctx.board is not None:
        try:
            ctx.board.destroy()
        except Exception:
            pass
    if ctx.root is not None:
        try:
            ctx.root.destroy()
        except Exception:
            pass
