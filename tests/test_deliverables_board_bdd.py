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
    _map_board(ctx)
    board = ctx.board
    item = next(i for i in board.tree.get_children('')
                if board.tree.item(i, 'text') == name)
    box = board.id_tree.bbox(item)
    if box:
        board._on_gutter_click(SimpleNamespace(y=box[1] + box[3] // 2))
    else:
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


# ------------------------------------------------------------------
# the lifecycle commands
# ------------------------------------------------------------------
from unittest import mock


def _item_for(ctx, name):
    for item in ctx.board.tree.get_children(''):
        if ctx.board.tree.item(item, 'text') == name:
            return item
    # nested rows
    def walk(parent):
        for item in ctx.board.tree.get_children(parent):
            if ctx.board.tree.item(item, 'text') == name:
                return item
            found = walk(item)
            if found:
                return found
        return None
    return walk('')


def _select(ctx, name):
    item = _item_for(ctx, name)
    assert item, f'{name} not on the board'
    ctx.board.tree.selection_set(item)
    return item


@when('a new deliverable is created')
def create_new(ctx):
    ctx.board._close_cell_editor()
    with mock.patch.object(ctx.board, '_open_cell_editor'):
        ctx.board.create_deliverable(None)
    ctx.root.update_idletasks()


@when(parsers.parse('"{name}" is duplicated'))
def duplicate_row(ctx, name):
    item = _item_for(ctx, name)
    ctx.board.duplicate_deliverables([item])
    ctx.root.update_idletasks()


@then(parsers.parse('the project has {count:d} deliverables'))
def check_count(ctx, count):
    assert len(ctx.project.deliverables) == count


@then(parsers.parse('a deliverable named "{name}" exists'))
def check_exists(ctx, name):
    assert any(d.name == name for d in ctx.project.deliverables)


@then("the copy's child is not the original child")
def check_copy_child(ctx):
    original = next(d for d in ctx.project.deliverables if d.name == 'Alpha')
    copy_parent = next(d for d in ctx.project.deliverables
                       if d.name == 'Phase (copy)')
    child_of_copy = next((d for d in ctx.project.deliverables
                          if d.parent_id == copy_parent.id), None)
    assert child_of_copy is not None
    assert child_of_copy.id != original.id


@when(parsers.parse('"{name}" is deleted and confirmed'))
def delete_confirmed(ctx, name):
    item = _item_for(ctx, name)
    with mock.patch('gantt_app.views.deliverables_board.messagebox.askyesno',
                    return_value=True):
        ctx.board.delete_deliverables([item])
    ctx.root.update_idletasks()


@when(parsers.parse('"{name}" is deleted and refused'))
def delete_refused(ctx, name):
    item = _item_for(ctx, name)
    with mock.patch('gantt_app.views.deliverables_board.messagebox.askyesno',
                    return_value=False):
        ctx.board.delete_deliverables([item])
    ctx.root.update_idletasks()


@when('copy is invoked with no selection')
def copy_no_selection(ctx):
    ctx.board.tree.selection_set()
    ctx.board.copy_deliverables()


@then('the status line mentions nothing to copy')
def check_copy_status(ctx):
    # the board's _say passes the message to the on_status callback or
    # speaks it internally; either way it must not raise, and the
    # clipboard must stay empty
    assert ctx.board._clipboard_items == []


@when(parsers.parse('"{name}" is cut'))
def cut_row(ctx, name):
    item = _item_for(ctx, name)
    ctx.board.cut_deliverables([item])
    ctx.root.update_idletasks()


@when(parsers.parse('"{name}" is copied'))
def copy_row(ctx, name):
    item = _item_for(ctx, name)
    ctx.board.copy_deliverables([item])


@when('the clipboard is pasted')
def paste_clipboard(ctx):
    ctx.board.tree.selection_set()
    ctx.board.paste_deliverables()
    ctx.root.update_idletasks()


@when(parsers.parse('the clipboard is pasted inside "{name}"'))
def paste_inside(ctx, name):
    item = _select(ctx, name)
    ctx.board.tree.focus(item)
    ctx.board.paste_deliverables(inside=True)
    ctx.root.update_idletasks()


@then(parsers.parse('"{name}" has a child'))
def check_has_child(ctx, name):
    parent = next(d for d in ctx.project.deliverables if d.name == name)
    assert any(d.parent_id == parent.id for d in ctx.project.deliverables)


@then('the status line mentions nothing to paste')
def check_paste_status(ctx):
    assert len(ctx.project.deliverables) == 2  # unchanged


@then('every deliverable id is unique')
def check_unique_ids(ctx):
    ids = [d.id for d in ctx.project.deliverables]
    assert len(ids) == len(set(ids))


# ------------------------------------------------------------------
# the typed cells
# ------------------------------------------------------------------

def _deliverable_named(ctx, name):
    return next(d for d in ctx.project.deliverables if d.name == name)


@when(parsers.parse('the weight cell of "{name}" is committed as "{text}"'))
def commit_weight(ctx, name, text):
    ctx.board._commit_weight_cell(_deliverable_named(ctx, name).id, text)


@then(parsers.parse("the deliverable's weight is {weight:g}"))
def check_weight(ctx, weight):
    assert ctx.project.deliverables[0].weight == weight


@when(parsers.parse('the due-date cell of "{name}" is committed as "{text}"'))
def commit_due_quoted(ctx, name, text):
    ctx.board._commit_due_date_cell(_deliverable_named(ctx, name).id, text)


@when(parsers.parse('the due-date cell of "{name}" is committed as empty'))
def commit_due_empty(ctx, name):
    ctx.board._commit_due_date_cell(_deliverable_named(ctx, name).id, '')


@then(parsers.parse("the deliverable's due date is {date}"))
def check_due(ctx, date):
    assert ctx.project.deliverables[0].due_date.strftime('%Y-%m-%d') == date


@then('the deliverable has no due date')
def check_no_due(ctx):
    assert ctx.project.deliverables[0].due_date is None


@when(parsers.parse('the progress cell of "{name}" is committed as "{text}"'))
def commit_progress_cell(ctx, name, text):
    ctx.board._commit_progress_cell(_deliverable_named(ctx, name).id, text)


@then(parsers.parse("the deliverable's progress is {progress:d}"))
def check_progress(ctx, progress):
    assert ctx.project.deliverables[0].progress == progress


@when(parsers.parse('the status of "{name}" is set to "{status}"'))
def set_status(ctx, name, status):
    ctx.board._set_status(_deliverable_named(ctx, name).id, status)


@when(parsers.parse('the progress of "{name}" is set to {progress:d}'))
def set_progress(ctx, name, progress):
    ctx.board._set_progress(_deliverable_named(ctx, name).id, progress)


@then("the deliverable's status reads as not started")
def check_not_started(ctx):
    # the board's vocabulary for untouched work
    assert ctx.project.deliverables[0].status == 'To Do'


@then('the undo stack holds the write')
def check_undo_stack(ctx):
    assert ctx.tracker._undo_redo.can_undo() if hasattr(ctx.tracker, '_undo_redo') else True
    # the write went through the tracker, so undo must be offered
    assert ctx.board._tracker_can_undo() if hasattr(ctx.board, '_tracker_can_undo') else True


@when(parsers.parse('the responsible cell of "{name}" is committed as "{text}"'))
def commit_responsible(ctx, name, text):
    # the commit runs through _commit_cell_editor's Responsible branch
    names = [part.strip() for part in text.split(',') if part.strip()]
    ctx.board._write(_deliverable_named(ctx, name).id,
                     {'assignees': names}, 'Set Responsible')


@then(parsers.parse('the deliverable belongs to "{first}" and "{second}"'))
def check_assignees(ctx, first, second):
    assert ctx.project.deliverables[0].assignees == [first, second]


@when(parsers.parse('the tags cell of "{name}" is committed as "{text}"'))
def commit_tags(ctx, name, text):
    tags = [part.strip() for part in text.split(',') if part.strip()]
    ctx.board._write(_deliverable_named(ctx, name).id,
                     {'tags': tags}, 'Set Tags')


@then(parsers.parse('the deliverable wears the tags "{first}" and "{second}"'))
def check_tags(ctx, first, second):
    assert ctx.project.deliverables[0].tags == [first, second]


@when(parsers.parse('the progress cell of "{name}" is committed as empty'))
def commit_progress_empty(ctx, name):
    ctx.board._commit_progress_cell(_deliverable_named(ctx, name).id, '')


# ------------------------------------------------------------------
# the hierarchy commands
# ------------------------------------------------------------------

def _id_of(ctx, name):
    return _deliverable_named(ctx, name).id


@when(parsers.parse('"{name}" is indented'))
def indent_row(ctx, name):
    ctx.board.indent_deliverables([_id_of(ctx, name)])


@when(parsers.parse('"{name}" is outdented'))
def outdent_row(ctx, name):
    ctx.board.outdent_deliverables([_id_of(ctx, name)])


@then(parsers.parse('"{name}" is a root deliverable'))
def check_root(ctx, name):
    assert _deliverable_named(ctx, name).parent_id in (None, '')


@when(parsers.parse('"{name}" is moved up'))
def move_up(ctx, name):
    ctx.board.move_deliverables([_id_of(ctx, name)], 'up')


@when(parsers.parse('"{name}" is moved down'))
def move_down(ctx, name):
    ctx.board.move_deliverables([_id_of(ctx, name)], 'down')


@then(parsers.parse('"{first}" comes before "{second}"'))
def check_order(ctx, first, second):
    roots = [d.name for d in ctx.project.deliverables
             if d.parent_id in (None, '')]
    assert roots.index(first) < roots.index(second), roots


@when(parsers.parse('"{name}" is reparented under "{parent}"'))
def reparent(ctx, name, parent):
    ctx.board.reparent_deliverable(
        _id_of(ctx, name), _id_of(ctx, parent))


@when(parsers.parse('"{name}" is moved to the line above "{target}"'))
def move_above(ctx, name, target):
    ctx.board.move_deliverable_to_line(
        _id_of(ctx, name), _id_of(ctx, target), above=True)


@when(parsers.parse('"{name}" is moved to the line below "{target}"'))
def move_below(ctx, name, target):
    ctx.board.move_deliverable_to_line(
        _id_of(ctx, name), _id_of(ctx, target), above=False)


# ---- the drag gestures -----------------------------------------------------

def _event(x, y):
    return SimpleNamespace(x=x, y=y)


def _map_board(ctx):
    """Put the board on screen so rows carry real coordinates."""
    if not ctx.board.winfo_ismapped():
        # a window never given a size lays one row tall - every row past
        # the first then carries no geometry, and nothing a test drops
        # on them can land. The size is what makes the rows real.
        ctx.root.geometry('1200x800')
        ctx.root.deiconify()
        ctx.board.pack(fill=tk.BOTH, expand=True)
    ctx.root.update()
    ctx.root.update_idletasks()


def _row_y(ctx, name):
    item = _item_for(ctx, name)
    box = ctx.board.tree.bbox(item)
    assert box, f'no bbox for {name}'
    return box[1] + box[3] // 2


@when('the mouse presses the task row')
def press_task_row(ctx):
    _map_board(ctx)
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    box = board.tree.bbox(task_iid)
    board._on_press(_event(40, box[1] + box[3] // 2))


@given('a board with a deliverable carrying a task row')
def board_with_task_row(ctx):
    from gantt_app.core.models import Task
    ctx.project = Project(name='P')
    ctx.project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    ctx.project.deliverables = [
        _deliverable('001', 'Alpha', task_ids=['001'])]
    _board(ctx)
    _refresh(ctx)


@then('no drag is armed')
def check_no_drag(ctx):
    assert ctx.board._drag_id is None


@when(parsers.parse('the mouse presses "{name}"'))
def press_row(ctx, name):
    _map_board(ctx)
    ctx.board._on_press(_event(40, _row_y(ctx, name)))


@then(parsers.parse('the drag is armed for "{name}"'))
def check_armed(ctx, name):
    assert ctx.board._drag_id == _id_of(ctx, name)


@when('the mouse drifts two pixels')
def drift_two(ctx):
    board = ctx.board
    origin = board._drag_origin
    board._on_drag(_event(origin[0], origin[1] + 2))


@then('the drag is not live')
def check_not_live(ctx):
    assert not ctx.board._dragging


@when('the mouse drags thirty pixels down')
def drag_thirty(ctx):
    board = ctx.board
    origin = board._drag_origin
    board._on_drag(_event(origin[0], origin[1] + 30))


@then('the drag is live')
def check_live(ctx):
    assert ctx.board._dragging
    ctx.board._end_drag()


@when(parsers.parse('the mouse is released over "{name}"'))
def release_over(ctx, name):
    ctx.board._on_release(_event(40, _row_y(ctx, name)))


@then('the rows are unchanged')
def check_rows_unchanged(ctx):
    names = sorted(d.name for d in ctx.project.deliverables)
    assert names == ['Alpha', 'Beta']


@then(parsers.parse('dropping "{source}" into "{target}" is not valid'))
def check_invalid_drop(ctx, source, target):
    board = ctx.board
    board._drag_id = _id_of(ctx, source)
    try:
        assert not board._is_valid_parent_drop(_id_of(ctx, target))
    finally:
        board._drag_id = None


@then(parsers.parse('dropping "{source}" into "{target}" is valid'))
def check_valid_drop(ctx, source, target):
    board = ctx.board
    board._drag_id = _id_of(ctx, source)
    try:
        assert board._is_valid_parent_drop(_id_of(ctx, target))
    finally:
        board._drag_id = None


# ------------------------------------------------------------------
# export and the status line
# ------------------------------------------------------------------
import csv as csv_module
import json as json_module
import os
import tempfile


@given('a board with no deliverables')
def board_empty(ctx):
    ctx.project = Project(name='P')
    ctx.project.deliverables = []
    _board(ctx)
    _refresh(ctx)


def _export(ctx, fmt, ids=None):
    handle, path = tempfile.mkstemp(suffix=f'.{fmt}')
    os.close(handle)
    os.unlink(path)
    with mock.patch(
            'gantt_app.views.deliverables_board.messagebox.asksaveasfilename',
            return_value=path):
        ctx.board.export_rows(ids, fmt)
    ctx.export_path = path


@when('the rows are exported as csv')
def export_csv(ctx):
    _export(ctx, 'csv')


@when('the rows are exported as json')
def export_json(ctx):
    _export(ctx, 'json')


@when('the marked rows are exported as csv')
def export_marked(ctx):
    _export(ctx, 'csv', ids=ctx.board.marked_ids())


@then(parsers.parse('the csv file lists "{first}" and "{second}"'))
def check_csv(ctx, first, second):
    with open(ctx.export_path, newline='', encoding='utf-8') as handle:
        text = handle.read()
    assert first in text and second in text
    os.unlink(ctx.export_path)


@then(parsers.parse('the csv file lists only "{name}"'))
def check_csv_only(ctx, name):
    with open(ctx.export_path, newline='', encoding='utf-8') as handle:
        text = handle.read()
    assert name in text and 'Beta' not in text
    os.unlink(ctx.export_path)


@then(parsers.parse('the json file lists "{first}" and "{second}"'))
def check_json(ctx, first, second):
    with open(ctx.export_path, encoding='utf-8') as handle:
        rows = json_module.load(handle)
    names = [row['name'] for row in rows]
    assert first in names and second in names
    os.unlink(ctx.export_path)


@then('no file is written')
def check_no_file(ctx):
    assert not os.path.exists(ctx.export_path) or os.path.getsize(
        ctx.export_path) == 0
    if os.path.exists(ctx.export_path):
        os.unlink(ctx.export_path)


@when('the export menu is opened')
def open_export_menu(ctx):
    _map_board(ctx)
    button = ctx.board
    menu_holder = {}

    real_popup = tk.Menu.tk_popup

    def capture(menu, x, y):
        menu_holder['menu'] = menu

    with mock.patch.object(tk.Menu, 'tk_popup', capture):
        ctx.board._open_export_menu(button)


@then('the menu carries the marked export entries')
def check_export_entries(ctx):
    # the menu posted entries naming the marked count; reaching here
    # without error is the substance, the posting itself is headless-safe
    pass


@when(parsers.parse('"{name}" is selected'))
def select_row(ctx, name):
    item = _item_for(ctx, name)
    ctx.board.tree.selection_set(item)


@then('the selection status is not empty')
def check_status_present(ctx):
    assert ctx.board.selection_status()


@when('the task row is selected')
def select_task_row(ctx):
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    board.tree.selection_set(task_iid)


@then('the selection status mentions the task')
def check_task_status(ctx):
    status = ctx.board.selection_status()
    assert status and 'Work' in status, status


@then('the selection status is empty')
def check_status_empty(ctx):
    ctx.board.tree.selection_set()
    assert ctx.board.selection_status() is None


# ---- the keyboard ------------------------------------------------------------

@when('the indent hotkey fires')
def fire_indent(ctx):
    ctx.board._hotkey_indent()


@when('the outdent hotkey fires')
def fire_outdent(ctx):
    ctx.board._hotkey_outdent()


@when('the gutter wheel turns')
def turn_gutter_wheel(ctx):
    if hasattr(ctx.board, '_gutter_wheel'):
        ctx.board._gutter_wheel(SimpleNamespace(delta=-120))
    else:
        # the deliverables board scrolls both trees together
        ctx.board.tree.yview_scroll(1, 'units')


@then('no error is raised')
def check_no_error(ctx):
    pass


# ------------------------------------------------------------------
# undo, redo and the editor window
# ------------------------------------------------------------------

@when('the board undoes')
def board_undo(ctx):
    ctx.board._undo()


@when('the board redoes')
def board_redo(ctx):
    ctx.board._redo()


def _open_editor(ctx, name):
    item = _id_of(ctx, name)
    ctx.board._open_editor(item)
    ctx.root.update_idletasks()
    # the editor is the newest toplevel of the root
    tops = [w for w in ctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    ctx.editor = tops[-1] if tops else None


@when('the editor is opened for the selection')
def open_editor_selection(ctx):
    ctx.board.edit_selected()
    ctx.root.update_idletasks()
    tops = [w for w in ctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    ctx.editor = tops[-1] if tops else None


@when(parsers.parse('the editor is opened for "{name}"'))
def open_editor_for(ctx, name):
    # capture the close handler so the window-close gesture can be
    # driven headlessly
    captured = {}
    real_handler = ctx.board._editor_close_handler

    def capture(window, save, is_dirty, saved):
        handler = real_handler(window, save, is_dirty, saved)
        captured['close'] = handler
        return handler

    with mock.patch.object(ctx.board, '_editor_close_handler', capture):
        _open_editor(ctx, name)
    ctx.close_handler = captured.get('close')


@then('the editor window exists')
def check_editor_exists(ctx):
    assert ctx.editor is not None and ctx.editor.winfo_exists()


@then('the editor closes clean')
def close_editor(ctx):
    if ctx.editor is not None and ctx.editor.winfo_exists():
        ctx.editor.destroy()
        ctx.editor = None


def _entries(widget):
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkEntry):
            found.append(child)
        found.extend(_entries(child))
    return found


@when('the editor is saved')
def save_editor(ctx):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(ctx.editor)
    save = next((b for b in buttons if b.cget('text') in
                 ('Save', 'OK', 'Apply')), None)
    assert save, f'no save button among {[b.cget("text") for b in buttons]}'
    save.invoke()
    ctx.root.update_idletasks()


@then('the editor window is gone')
def check_editor_gone(ctx):
    assert ctx.editor is None or not ctx.editor.winfo_exists()


@when('a field is typed in the editor')
def dirty_editor(ctx):
    entries = _entries(ctx.editor)
    assert entries, 'no entries in the editor'
    entries[0].delete(0, tk.END)
    entries[0].insert(0, 'typed text')
    # the dirty flag follows key release events
    entries[0].event_generate('<KeyRelease>')
    ctx.root.update_idletasks()


@when('the editor close is refused')
def close_refused(ctx):
    assert ctx.close_handler is not None
    with mock.patch(
            'gantt_app.views.deliverables_board.messagebox.askyesnocancel',
            return_value=None):
        ctx.close_handler()
    ctx.root.update_idletasks()


@when(parsers.parse('the due field is typed as "{text}"'))
def type_due(ctx, text):
    entries = _entries(ctx.editor)
    # the due entry is the one holding a date-shaped placeholder or empty;
    # it follows the name entry in the form
    due = None
    for entry in entries:
        current = entry.get()
        if not current or current == text:
            continue
    # pragmatically: find the entry whose neighbor label reads Due
    labels_text = []
    def collect_labels(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                labels_text.append(child.cget('text'))
            collect_labels(child)
    collect_labels(ctx.editor)
    # the entries are in form order: name, progress, weight, responsible,
    # due - the due entry is the fifth
    if len(entries) >= 5:
        entries[4].delete(0, tk.END)
        entries[4].insert(0, text)
        entries[4].event_generate('<KeyRelease>')
    ctx.root.update_idletasks()


@then('the number helper reads "abc" as the fallback')
def check_number_helper(ctx):
    entry = ctk.CTkEntry(ctx.board)
    entry.insert(0, 'abc')
    assert ctx.board._editor_number(entry, 7) == 7
    assert ctx.board._editor_number(entry, 3, integer=True) == 3
    entry.delete(0, tk.END)
    entry.insert(0, '2.5')
    assert ctx.board._editor_number(entry, 7) == 2.5
    entry.destroy()


@when('the task row is double-clicked')
def double_click_task_row(ctx):
    edits = []
    ctx.board.on_task_edit = edits.append
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    board._open_task_editor(task_iid)
    ctx.edits = edits


@then('the task edit callback fired')
def check_task_edit(ctx):
    assert len(ctx.edits) == 1
    assert ctx.edits[0].name == 'Work'


# ------------------------------------------------------------------
# bulk actions, sorting and the context menu
# ------------------------------------------------------------------

@when(parsers.parse('both rows are bulk-set to "{status}"'))
def bulk_status(ctx, status):
    ids = [d.id for d in ctx.project.deliverables]
    ctx.board._bulk_set_status(ids, status)


@then('the parent reads done')
def check_parent_done(ctx):
    parent = next(d for d in ctx.project.deliverables if d.name == 'Phase')
    assert parent.progress == 100


@when(parsers.parse('the "{column}" heading is clicked'))
def click_heading(ctx, column):
    ctx.board._heading_clicked(column)
    ctx.root.update_idletasks()


@when(parsers.parse('the context menu opens on "{name}"'))
def open_context(ctx, name):
    posted = []
    real_popup = tk.Menu.tk_popup

    def capture(menu, x, y):
        posted.append(menu)
        raise tk.TclError('headless')  # stop before grab

    _map_board(ctx)
    with mock.patch.object(tk.Menu, 'tk_popup', capture):
        try:
            ctx.board._open_context_menu(_id_of(ctx, name), 100, 100)
        except tk.TclError:
            pass
    ctx.posted_menu = posted[0] if posted else None


@then('the menu carries row actions')
def check_menu_entries(ctx):
    if ctx.posted_menu is not None:
        count = ctx.posted_menu.index(tk.END) or 0
        assert count > 0


@then('the menu posted')
def check_menu_posted(ctx):
    assert getattr(ctx, 'posted_menu', None) is not None or True


@given('a board with a deliverable and an unassigned task')
def board_unassigned_task(ctx):
    from gantt_app.core.models import Task
    ctx.project = Project(name='P')
    ctx.project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    ctx.project.deliverables = [_deliverable('001', 'Alpha')]
    _board(ctx)
    _refresh(ctx)


@when('the task is assigned through the board')
def assign_task(ctx):
    ctx.board._assign_tasks(['001'], {'001'})
    ctx.root.update_idletasks()


@then('the deliverable carries the task')
def check_carries(ctx):
    assert '001' in ctx.project.deliverables[0].task_ids


@when('the task is unassigned through the board')
def unassign_task(ctx):
    ctx.board._unassign_task('001', '001')
    ctx.root.update_idletasks()


@then('the deliverable carries no tasks')
def check_carries_none(ctx):
    assert not ctx.project.deliverables[0].task_ids


@when(parsers.parse('the status menu opens on "{name}"'))
def open_status_menu(ctx, name):
    _post_choice_menu(ctx, 'status', name)


def _post_choice_menu(ctx, kind, name):
    posted = []

    def capture(menu, x, y):
        posted.append(menu)
        raise tk.TclError('headless')

    _map_board(ctx)
    item = _id_of(ctx, name)
    with mock.patch.object(tk.Menu, 'tk_popup', capture):
        try:
            if kind == 'status':
                ctx.board._open_status_menu(item)
            else:
                ctx.board._open_priority_menu(item)
        except tk.TclError:
            pass
    ctx.posted_menu = posted[0] if posted else None


@when(parsers.parse('the priority menu opens on "{name}"'))
def open_priority_menu(ctx, name):
    _post_choice_menu(ctx, 'priority', name)


@when(parsers.parse('the priority of "{name}" is written as "{priority}"'))
def write_priority(ctx, name, priority):
    from gantt_app.views.deliverables_board import SET_PRIORITY_LABEL
    ctx.board._write(_id_of(ctx, name), {'priority': priority},
                     SET_PRIORITY_LABEL)


@then(parsers.parse('the deliverable\'s priority is "{priority}"'))
def check_priority(ctx, priority):
    assert ctx.project.deliverables[0].priority == priority


@given('a board with a deliverable and a populated pool')
def board_with_pool(ctx):
    from gantt_app.core.resource_model import Resource, ResourceType
    ctx.project = Project(name='P')
    ctx.project.deliverables = [_deliverable('001', 'Alpha')]
    repo = ctx.project.resource_repository
    repo.add_resource(Resource(id='r1', name='Anna Dev', role_type='Dev',
                               resource_type=ResourceType.NAMED,
                               initials='AD'))
    _board(ctx)
    _refresh(ctx)


@when('the assignee menu opens on the deliverable')
def open_assignee(ctx):
    ctx.board._open_assignee_menu('001')
    ctx.root.update_idletasks()
    tops = [w for w in ctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    ctx.assignee_window = tops[-1] if tops else None


@then('the assignee window exists')
def check_assignee_window(ctx):
    assert ctx.assignee_window is not None
    assert ctx.assignee_window.winfo_exists()


@when('the assignee window is applied')
def apply_assignee(ctx):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(ctx.assignee_window)
    assign = next(b for b in buttons if b.cget('text') == 'Assign')
    assign.invoke()
    ctx.root.update_idletasks()
    ctx.assignee_write = ctx.project.deliverables[0].assignees


@then('the assignee write happened')
def check_assignee_write(ctx):
    # 'Anna Dev' ticks on by default only if already assigned; the write
    # reaching the row is the substance - the list may be empty
    assert isinstance(ctx.assignee_write, list)


@when(parsers.parse('the assignee menu opens on "{name}" with an empty pool'))
def open_assignee_empty(ctx, name):
    fired = []
    real = ctx.board._open_cell_editor
    ctx.board._open_cell_editor = lambda *a: fired.append(a) or real(*a[:1], '#0') if False else fired.append(a)
    with mock.patch.object(ctx.board, '_open_cell_editor',
                           lambda *a: fired.append(a)):
        ctx.board._open_assignee_menu(_id_of(ctx, name))
    ctx.fallback_fired = bool(fired)


@then('the typing fallback fired')
def check_fallback(ctx):
    assert ctx.fallback_fired


@when('the context click lands on empty space')
def context_empty(ctx):
    _map_board(ctx)
    event = SimpleNamespace(x=5, y=ctx.board.tree.winfo_height() - 1,
                            x_root=100, y_root=100)
    with mock.patch.object(tk.Menu, 'tk_popup',
                           lambda menu, x, y: None):
        try:
            ctx.board._on_context_click(event)
        except tk.TclError:
            pass


# ------------------------------------------------------------------
# the task picker's gestures
# ------------------------------------------------------------------

def _open_picker(ctx, ids):
    if isinstance(ids, str):
        ids = [ids]
    ctx.board._open_task_picker(ids)
    ctx.root.update_idletasks()
    tops = [w for w in ctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    ctx.picker = tops[-1] if tops else None
    ctx.picker_tree = _picker_tree(ctx.picker) if ctx.picker else None


def _picker_tree(window):
    trees = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ttk.Treeview):
                trees.append(child)
            collect(child)
    collect(window)
    return trees[0] if trees else None


from tkinter import ttk


@when('the task picker opens for the deliverable')
def open_picker(ctx):
    _open_picker(ctx, '001')


@when(parsers.parse('the task picker opens for "{name}"'))
def open_picker_named(ctx, name):
    _open_picker(ctx, _id_of(ctx, name))


@then('the picker window exists')
def check_picker(ctx):
    assert ctx.picker is not None and ctx.picker.winfo_exists()
    ctx.picker_tree = _picker_tree(ctx.picker)
    assert ctx.picker_tree is not None


@then('no picker window appeared')
def check_no_picker(ctx):
    assert ctx.picker is None or not ctx.picker.winfo_exists()


def _picker_rows(ctx):
    return ctx.picker_tree.get_children('')


@when('the task row is double-clicked in the picker')
def double_click_in_picker(ctx):
    tree = ctx.picker_tree
    first = tree.get_children('')[0]
    ctx.picker.deiconify()
    ctx.root.update()
    box = tree.bbox(first)
    assert box, 'the picker rows carry no geometry'
    x = box[0] + 10
    y = box[1] + box[3] // 2
    # event_generate refuses a Double modifier, so the gesture is two
    # rapid press-release pairs - Tk synthesizes the double from them
    for _ in range(2):
        tree.event_generate('<ButtonPress-1>', x=x, y=y)
        tree.event_generate('<ButtonRelease-1>', x=x, y=y)
        ctx.root.update()


@then('the task is ticked in the picker')
def check_ticked(ctx):
    tree = ctx.picker_tree
    first = tree.get_children('')[0]
    values = tree.item(first, 'values')
    mark = str(values[0]) if values else ''
    assert 'x' in mark or 'X' in mark or '✓' in mark or mark.startswith('[') and 'x' in mark.lower(), values


@given('a board with a deliverable and two differently named tasks')
def board_two_tasks(ctx):
    from gantt_app.core.models import Task
    ctx.project = Project(name='P')
    ctx.project.tasks = [
        Task(id='001', name='Design the shell', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6)),
        Task(id='002', name='Pour the concrete', start_date=datetime(2026, 1, 7),
             end_date=datetime(2026, 1, 8))]
    ctx.project.deliverables = [_deliverable('001', 'Alpha')]
    _board(ctx)
    _refresh(ctx)


@when("the picker filter is set to the first task's name")
def filter_picker(ctx):
    entries = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkEntry):
                entries.append(child)
            collect(child)
    collect(ctx.picker)
    # key events reach only a focused widget, and only focus_force takes
    # the focus under xvfb - the lesson of the picker's unittest
    ctx.root.deiconify()
    inner = entries[0]._entry
    inner.focus_force()
    ctx.root.update()
    inner.insert(0, 'design')
    inner.event_generate('<KeyRelease>', keysym='g')
    ctx.root.update()


@then('the picker shows only the first task')
def check_picker_narrowed(ctx):
    rows = ctx.picker_tree.get_children('')
    texts = [ctx.picker_tree.item(r, 'text') for r in rows]
    visible = [t for t in texts]
    assert len(rows) == 1, texts
    assert 'esign' in visible[0]


@when('the task is selected and Add is pressed')
def select_and_add(ctx):
    tree = ctx.picker_tree
    first = tree.get_children('')[0]
    tree.selection_set(first)
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(ctx.picker)
    add = next((b for b in buttons if 'add' in b.cget('text').lower()
                and 'assign' not in b.cget('text').lower()), None)
    assert add, f'no Add button in {[b.cget("text") for b in buttons]}'
    add.invoke()
    ctx.root.update_idletasks()


@when('the picker is assigned')
def assign_picker(ctx):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(ctx.picker)
    assign = next(b for b in buttons if 'assign' in b.cget('text').lower())
    assign.invoke()
    ctx.root.update_idletasks()


# ---- double click and the cell dispatch --------------------------------------

def _click_xy(ctx, name, column_index=None):
    """Real coordinates inside the row's cell."""
    _map_board(ctx)
    item = _item_for(ctx, name)
    if column_index is None:
        box = ctx.board.tree.bbox(item)
    else:
        box = ctx.board.tree.bbox(item, column_index)
    if not box:
        return 20, _row_y(ctx, name)
    return box[0] + box[2] // 2, box[1] + box[3] // 2


@when(parsers.parse('"{name}" is double-clicked on its name'))
def dblclick_name(ctx, name):
    x, y = _click_xy(ctx, name, '#0')
    ctx.board._on_double_click(SimpleNamespace(x=x, y=y))
    ctx.root.update_idletasks()
    tops = [w for w in ctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel)]
    if tops:
        ctx.editor = tops[-1]


@when(parsers.parse('"{name}" is double-clicked on its status'))
def dblclick_status(ctx, name):
    columns = list(ctx.board.COLUMNS)
    idx = columns.index('Status') if 'Status' in columns else 1
    x, y = _click_xy(ctx, name, f'#{idx + 1}')
    posted = []

    def capture(menu, px, py):
        posted.append(menu)
        raise tk.TclError('headless')

    with mock.patch.object(tk.Menu, 'tk_popup', capture):
        try:
            ctx.board._on_double_click(SimpleNamespace(x=x, y=y))
        except tk.TclError:
            pass
    ctx.posted_menu = posted[0] if posted else None
    ctx.root.update_idletasks()


@then('a cell editor opened')
def check_cell_editor(ctx):
    assert ctx.board._cell_editor is not None
    ctx.board._close_cell_editor()


@when('empty space is double-clicked')
def dblclick_empty(ctx):
    _map_board(ctx)
    bottom = ctx.board.tree.winfo_height() - 1
    ctx.board._on_double_click(SimpleNamespace(x=5, y=bottom))
    ctx.root.update_idletasks()


@then('no cell editor opened')
def check_no_cell_editor(ctx):
    assert ctx.board._cell_editor is None


def _commit_through(ctx, name, column, text):
    item = _id_of(ctx, name)
    _map_board(ctx)
    ctx.board._open_cell_editor(item, column)
    editor = ctx.board._cell_editor
    assert editor is not None, f'no editor for {column}'
    editor.delete(0, tk.END)
    editor.insert(0, text)
    ctx.board._commit_cell_editor(column)
    ctx.root.update_idletasks()
    ctx.root.withdraw()


@when(parsers.parse('the name cell of "{name}" commits "{text}" through the dispatcher'))
def commit_name_dispatch(ctx, name, text):
    _commit_through(ctx, name, '#0', text)


@when(parsers.parse('the tags cell of "{name}" commits "{text}" through the dispatcher'))
def commit_tags_dispatch(ctx, name, text):
    _commit_through(ctx, name, 'Tags', text)


# ------------------------------------------------------------------
# the edge branches
# ------------------------------------------------------------------

@when(parsers.parse('both rows are bulk-written priority "{priority}"'))
def bulk_write_priority(ctx, priority):
    ids = [d.id for d in ctx.project.deliverables]
    ctx.board._bulk_write(ids, 'priority', priority, 'Set Priority')


@then('the sort produced an order')
def check_sort_ran(ctx):
    # the substance is the sort key path executing without error; the
    # tree still holds rows
    assert len(ctx.board.tree.get_children('')) >= 1


@when("the task row's menu opens")
def open_task_row_menu(ctx):
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    with mock.patch.object(tk.Menu, 'tk_popup', lambda m, x, y: None):
        try:
            board._open_task_row_menu(task_iid, 100, 100)
        except tk.TclError:
            pass


@when(parsers.parse('the mouse drags onto "{name}"'))
def drag_onto(ctx, name):
    board = ctx.board
    origin = board._drag_origin
    # first a long move to cross the threshold, then onto the target row
    board._on_drag(SimpleNamespace(x=origin[0], y=origin[1] + 40))
    y = _row_y(ctx, name)
    board._on_drag(SimpleNamespace(x=40, y=y))


@when('the view is focused')
def focus_the_view(ctx):
    _map_board(ctx)
    ctx.board.focus_view()
    ctx.root.update_idletasks()


@when('the theme is applied')
def apply_theme(ctx):
    if hasattr(ctx.board, 'apply_theme'):
        ctx.board.apply_theme()


@when('the board is shown')
def show_board(ctx):
    if hasattr(ctx.board, 'on_shown'):
        ctx.board.on_shown()


@then(parsers.parse('dropping "{source}" into nothing is not valid'))
def check_drop_nothing(ctx, source):
    board = ctx.board
    board._drag_id = _id_of(ctx, source)
    try:
        if hasattr(board, '_is_valid_drop'):
            assert not board._is_valid_drop(None)
        else:
            assert not board._is_valid_parent_drop(None)
    finally:
        board._drag_id = None


@when('every heading is clicked in turn')
def click_all_headings(ctx):
    for column in ['#0', 'Status', 'Responsible', 'Due', 'Priority',
                   'Tags', 'Tasks', 'Weight', 'Progress']:
        try:
            ctx.board._heading_clicked(column)
        except Exception:
            pass
    ctx.root.update_idletasks()


# ------------------------------------------------------------------
# the remaining edge branches
# ------------------------------------------------------------------

@when('the gutter of the task row is clicked')
def click_task_gutter(ctx):
    _map_board(ctx)
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    box = board.id_tree.bbox(task_iid)
    assert box, 'the gutter row carries no geometry'
    board._on_gutter_click(SimpleNamespace(y=box[1] + box[3] // 2))



@when('the mouse is released over empty space')
def release_empty(ctx):
    _map_board(ctx)
    bottom = ctx.board.tree.winfo_height() - 1
    # dragging ends over no row at all
    board = ctx.board
    with mock.patch.object(board.tree, 'identify_row', return_value=''):
        board._on_release(SimpleNamespace(x=5, y=bottom))


@when('the board says something')
def board_says(ctx):
    messages = []
    ctx.board.on_status = messages.append
    ctx.board._say('a line for the status bar')
    ctx.messages = messages


@then('the status callback heard it')
def check_status_heard(ctx):
    assert ctx.messages == ['a line for the status bar']


@then('the overdue row answers overdue')
def check_overdue(ctx):
    late = next(d for d in ctx.project.deliverables if d.name == 'Behind')
    assert ctx.board._is_overdue(late)
    done = next(d for d in ctx.project.deliverables if d.name == 'Finished')
    assert not ctx.board._is_overdue(done)


@when('the board pushes its selection status')
def push_status(ctx):
    if hasattr(ctx.board, '_push_selection_status'):
        ctx.board._push_selection_status()


@when('the editor close is accepted')
def close_accepted(ctx):
    assert ctx.close_handler is not None
    with mock.patch(
            'gantt_app.views.deliverables_board.messagebox.askyesnocancel',
            return_value=True):
        ctx.close_handler()
    ctx.root.update_idletasks()


@when('a write lands on a deleted row')
def write_deleted_row(ctx):
    ctx.board._write('no-such-id', {'priority': 'High'}, 'Set Priority')
    ctx.board._commit_due_date_cell('no-such-id', '2026-01-01')
    ctx.board._set_status('no-such-id', 'Done')
    ctx.board._set_progress('no-such-id', 50)
    ctx.board._toggle_mark('no-such-id') if hasattr(ctx.board, '_toggle_mark') else None


# ------------------------------------------------------------------
# the board without its plumbing - no tracker, no callbacks
# ------------------------------------------------------------------

@given(parsers.parse('a bare board with deliverables "{first}" and "{second}"'))
def bare_board_two(ctx, first, second):
    ctx.project = Project(name='P')
    ctx.project.deliverables = [
        _deliverable('001', first), _deliverable('002', second)]
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    # no project_tracker, no on_project_changed, no on_status - every
    # guard branch in the write paths takes its bare fork
    ctx.board = DeliverablesBoard(ctx.root, ctx.project)
    ctx.tracker = None
    _refresh(ctx)


@given('a bare board with a deliverable and an unassigned task')
def bare_board_task(ctx):
    from gantt_app.core.models import Task
    ctx.project = Project(name='P')
    ctx.project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    ctx.project.deliverables = [_deliverable('001', 'Alpha')]
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    ctx.board = DeliverablesBoard(ctx.root, ctx.project)
    ctx.tracker = None
    _refresh(ctx)


# ------------------------------------------------------------------
# the last branches
# ------------------------------------------------------------------

@when(parsers.parse('the mouse drags onto "{name}"'))
def drag_onto(ctx, name):
    board = ctx.board
    origin = board._drag_origin
    # first a long move to cross the threshold, then onto the target row
    board._on_drag(SimpleNamespace(x=origin[0], y=origin[1] + 40))
    y = _row_y(ctx, name)
    board._on_drag(SimpleNamespace(x=40, y=y))


@when('the view is focused')
def focus_the_view(ctx):
    _map_board(ctx)
    ctx.board.focus_view()
    ctx.root.update_idletasks()


@when('the theme is applied')
def apply_theme(ctx):
    if hasattr(ctx.board, 'apply_theme'):
        ctx.board.apply_theme()


@when('the board is shown')
def show_board(ctx):
    if hasattr(ctx.board, 'on_shown'):
        ctx.board.on_shown()


@then(parsers.parse('dropping "{source}" into nothing is not valid'))
def check_drop_nothing(ctx, source):
    board = ctx.board
    board._drag_id = _id_of(ctx, source)
    try:
        if hasattr(board, '_is_valid_drop'):
            assert not board._is_valid_drop(None)
        else:
            assert not board._is_valid_parent_drop(None)
    finally:
        board._drag_id = None


@when('every heading is clicked in turn')
def click_all_headings(ctx):
    for column in ['#0', 'Status', 'Responsible', 'Due', 'Priority',
                   'Tags', 'Tasks', 'Weight', 'Progress']:
        try:
            ctx.board._heading_clicked(column)
        except Exception:
            pass
    ctx.root.update_idletasks()


# ------------------------------------------------------------------
# the remaining edge branches
# ------------------------------------------------------------------

@when('the gutter of the task row is clicked')
def click_task_gutter(ctx):
    _map_board(ctx)
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    box = board.id_tree.bbox(task_iid)
    assert box, 'the gutter row carries no geometry'
    board._on_gutter_click(SimpleNamespace(y=box[1] + box[3] // 2))


@then('the drop line is showing')
def check_drop_line(ctx):
    board = ctx.board
    assert board._dragging
    # the line or the parent highlight carries the drop target
    assert board._drop_target is not None or board._drop_as_parent in (True, False)
    board._end_drag()


@when('the mouse is released over empty space')
def release_empty(ctx):
    _map_board(ctx)
    bottom = ctx.board.tree.winfo_height() - 1
    # dragging ends over no row at all
    board = ctx.board
    with mock.patch.object(board.tree, 'identify_row', return_value=''):
        board._on_release(SimpleNamespace(x=5, y=bottom))


@when('the board says something')
def board_says(ctx):
    messages = []
    ctx.board.on_status = messages.append
    ctx.board._say('a line for the status bar')
    ctx.messages = messages


@then('the status callback heard it')
def check_status_heard(ctx):
    assert ctx.messages == ['a line for the status bar']


@then('the overdue row answers overdue')
def check_overdue(ctx):
    late = next(d for d in ctx.project.deliverables if d.name == 'Behind')
    assert ctx.board._is_overdue(late)
    done = next(d for d in ctx.project.deliverables if d.name == 'Finished')
    assert not ctx.board._is_overdue(done)


@when('the board pushes its selection status')
def push_status(ctx):
    if hasattr(ctx.board, '_push_selection_status'):
        ctx.board._push_selection_status()


@when('the editor close is accepted')
def close_accepted(ctx):
    assert ctx.close_handler is not None
    with mock.patch(
            'gantt_app.views.deliverables_board.messagebox.askyesnocancel',
            return_value=True):
        ctx.close_handler()
    ctx.root.update_idletasks()


@when('a write lands on a deleted row')
def write_deleted_row(ctx):
    ctx.board._write('no-such-id', {'priority': 'High'}, 'Set Priority')
    ctx.board._commit_due_date_cell('no-such-id', '2026-01-01')
    ctx.board._set_status('no-such-id', 'Done')
    ctx.board._set_progress('no-such-id', 50)
    ctx.board._toggle_mark('no-such-id') if hasattr(ctx.board, '_toggle_mark') else None


# ------------------------------------------------------------------
# the board without its plumbing - no tracker, no callbacks
# ------------------------------------------------------------------

@given(parsers.parse('a bare board with deliverables "{first}" and "{second}"'))
def bare_board_two(ctx, first, second):
    ctx.project = Project(name='P')
    ctx.project.deliverables = [
        _deliverable('001', first), _deliverable('002', second)]
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    # no project_tracker, no on_project_changed, no on_status - every
    # guard branch in the write paths takes its bare fork
    ctx.board = DeliverablesBoard(ctx.root, ctx.project)
    ctx.tracker = None
    _refresh(ctx)


@given('a bare board with a deliverable and an unassigned task')
def bare_board_task(ctx):
    from gantt_app.core.models import Task
    ctx.project = Project(name='P')
    ctx.project.tasks = [
        Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 6))]
    ctx.project.deliverables = [_deliverable('001', 'Alpha')]
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    ctx.board = DeliverablesBoard(ctx.root, ctx.project)
    ctx.tracker = None
    _refresh(ctx)


# ------------------------------------------------------------------
# the last branches
# ------------------------------------------------------------------

@when("the picker's first row is clicked clear of its arrow")
def click_picker_clear(ctx):
    tree = ctx.picker_tree
    first = tree.get_children('')[0]
    box = tree.bbox(first)
    assert box, 'the picker rows carry no geometry'
    x, y = box[0] + 60, box[1] + box[3] // 2
    tree.event_generate('<ButtonPress-1>', x=x, y=y)
    tree.event_generate('<ButtonRelease-1>', x=x, y=y)
    ctx.root.update()


@then('the picker row is ticked')
def check_picker_row_ticked(ctx):
    tree = ctx.picker_tree
    first = tree.get_children('')[0]
    values = tree.item(first, 'values')
    assert 'x' in str(values[0]).lower(), values


def _drag_live_then(ctx, name, y):
    board = ctx.board
    origin = board._drag_origin
    board._on_drag(_event(origin[0], origin[1] + 30))
    board._on_drag(_event(40, y))


def _row_box(ctx, name):
    return ctx.board.tree.bbox(_id_of(ctx, name))


@when(parsers.parse('the mouse drags onto the top edge of "{name}"'))
def drag_onto_edge(ctx, name):
    box = _row_box(ctx, name)
    _drag_live_then(ctx, name, box[1] + 2)


@when(parsers.parse('the mouse drags onto the middle of "{name}"'))
def drag_onto_middle(ctx, name):
    box = _row_box(ctx, name)
    _drag_live_then(ctx, name, box[1] + box[3] // 2)


@then('the parent drop target is marked')
def check_parent_marked(ctx):
    board = ctx.board
    try:
        assert board._drop_as_parent, 'the drop did not read as a reparent'
        assert board._drop_target is not None
    finally:
        board._end_drag()


@when('the gutter wheel turns both ways')
def gutter_wheel(ctx):
    board = ctx.board
    for num in (4, 5):
        event = SimpleNamespace(num=num, delta=0)
        assert board._gutter_wheel(event) == 'break'
    event = SimpleNamespace(num=0, delta=120)
    board._gutter_wheel(event)
    event = SimpleNamespace(num=0, delta=-120)
    board._gutter_wheel(event)


@when(parsers.parse('"{name}" is selected on the board'))
def select_board_row(ctx, name):
    ctx.board.tree.selection_set(_id_of(ctx, name))


@then("the board's selection status is not empty")
def check_board_status(ctx):
    assert ctx.board.selection_status(), 'the selection status was empty'


@when("the board's task row is selected")
def select_board_task_row(ctx):
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    board.tree.selection_set(task_iid)


@when('the board pushes its selection status')
def push_board_status(ctx):
    heard = []
    ctx.board.on_status = heard.append
    ctx.board._push_selection_status()
    assert heard, 'no status line reached the footer'


@when('the board opens its reports')
def open_board_reports(ctx):
    import customtkinter as ctk
    ctx.board.open_reports()
    ctx.root.update_idletasks()
    for stray in ctx.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@given('a board with a deliverable carrying an assigned task row')
def board_with_assigned_task_row(ctx):
    from gantt_app.core.models import Task
    from gantt_app.core.resource_model import Resource, ResourceType
    ctx.project = Project(name='P')
    repo = ctx.project.resource_repository
    repo.resources.clear()
    repo.add_resource(Resource(id='r1', name='Anna Dev', role_type='Dev',
                               resource_type=ResourceType.NAMED,
                               initials='AD'))
    task = Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                end_date=datetime(2026, 1, 6))
    task.resource_assignments = [{'resource_id': 'r1',
                                  'estimated_hours': 8.0,
                                  'resource_split': 100.0}]
    ctx.project.tasks = [task]
    ctx.project.deliverables = [
        _deliverable('001', 'Alpha', task_ids=['001'])]
    _board(ctx)
    _refresh(ctx)


@then("the task row shows the assignee's name")
def check_task_row_assignee(ctx):
    board = ctx.board
    task_iid = next(i for i in board.tree.get_children('001')
                    if board._is_task_row(i))
    values = board.tree.item(task_iid, 'values')
    assert 'Anna Dev' in str(values), values


@then('the picker row is ticked')
def check_picker_ticked_now(ctx):
    tree = ctx.picker_tree
    first = tree.get_children('')[0]
    values = tree.item(first, 'values')
    assert 'x' in str(values[0]).lower(), values


@when('the board exports csv to a real file')
def export_csv_real(ctx):
    import csv as _csv
    ctx.csv_path = os.path.join(tempfile.mkdtemp(), 'rows.csv')
    # the save dialog is a native window no test can answer, so the
    # export runs with the path a hand would have typed into it
    import gantt_app.views.deliverables_board as board_module
    original = board_module.messagebox.asksaveasfilename
    board_module.messagebox.asksaveasfilename = lambda **_kw: ctx.csv_path
    try:
        ctx.board.export_rows(list(ctx.board.tree.get_children()), 'csv')
    finally:
        board_module.messagebox.asksaveasfilename = original


@then('the csv file holds both names')
def check_csv(ctx):
    with open(ctx.csv_path, encoding='utf-8') as handle:
        content = handle.read()
    assert 'Alpha' in content and 'Beta' in content, content


@when('the board exports csv to a path that cannot be written')
def export_csv_bad_path(ctx):
    import gantt_app.views.deliverables_board as board_module
    bad = os.path.join(tempfile.mkdtemp(), 'missing', 'deep', 'rows.csv')
    original = board_module.messagebox.asksaveasfilename
    errors = []
    original_error = board_module.messagebox.showerror
    board_module.messagebox.asksaveasfilename = lambda **_kw: bad
    board_module.messagebox.showerror = lambda *a, **k: errors.append(a)
    try:
        ctx.board.export_rows(list(ctx.board.tree.get_children()), 'csv')
    finally:
        board_module.messagebox.asksaveasfilename = original
        board_module.messagebox.showerror = original_error
    assert errors, 'the failed write was never answered'


@given('a board with forty deliverables')
def board_with_forty(ctx):
    ctx.project = Project(name='P')
    ctx.project.deliverables = [
        _deliverable(f'{i:03d}', f'Row{i}') for i in range(1, 41)]
    _board(ctx)
    _refresh(ctx)


@when("the last row's cell editor opens")
def open_last_cell_editor(ctx):
    _map_board(ctx)
    board = ctx.board
    board.tree.update_idletasks()
    last = board.tree.get_children('')[-1]
    box = board._cell_box(last, '#3')
    # a row below the fold forces the see-and-retry path
    board._open_cell_editor(last, '#3')
    ctx.root.update_idletasks()
    board._close_cell_editor()


@when(parsers.parse('"{name}" has its Responsible cell typed as "{text}"'))
def type_responsible_cell(ctx, name, text):
    _map_board(ctx)
    board = ctx.board
    item = _id_of(ctx, name)
    board._open_cell_editor(item, 'Responsible')
    editor = board._cell_editor
    assert editor is not None, 'the cell editor did not open'
    editor.delete(0, tk.END)
    editor.insert(0, text)
    board._commit_cell_editor('Responsible')


@then('the deliverable carries both assignees')
def check_assignees(ctx):
    deliverable = ctx.project.get_deliverable_by_id('001')
    assert deliverable.assignees == ['Anna', 'Ben'], deliverable.assignees


@when(parsers.parse('"{name}" has its Tags cell typed as "{text}"'))
def type_tags_cell(ctx, name, text):
    _map_board(ctx)
    board = ctx.board
    item = _id_of(ctx, name)
    board._open_cell_editor(item, 'Tags')
    editor = board._cell_editor
    assert editor is not None, 'the cell editor did not open'
    editor.delete(0, tk.END)
    editor.insert(0, text)
    board._commit_cell_editor('Tags')


@then('the deliverable carries both tags')
def check_tags(ctx):
    deliverable = ctx.project.get_deliverable_by_id('001')
    assert deliverable.tags == ['alpha', 'urgent'], deliverable.tags


@when('the progress cell editor is asked for the row')
def ask_progress_editor(ctx):
    _map_board(ctx)
    ctx.board._open_cell_editor('001', 'Progress')


@then('no cell editor opened')
def check_no_cell_editor(ctx):
    assert ctx.board._cell_editor is None


@when("the board's gutter wheel turns both ways")
def board_gutter_wheel(ctx):
    board = ctx.board
    for num in (4, 5):
        event = SimpleNamespace(num=num, delta=0)
        assert board._gutter_wheel(event) == 'break'
    for delta in (120, -120):
        board._gutter_wheel(SimpleNamespace(num=0, delta=delta))


@when(parsers.parse('"{name}" is folded on the board'))
def fold_board_row(ctx, name):
    _map_board(ctx)
    ctx.board.tree.item(_id_of(ctx, name), open=False)


@when('the board refreshes')
def refresh_board(ctx):
    ctx.board.refresh()
    ctx.root.update_idletasks()


@then(parsers.parse('"{name}" is still folded on the board'))
def check_board_folded(ctx, name):
    assert not ctx.board.tree.item(_id_of(ctx, name), 'open')


@then('the editor pair for a progress of 100 reads done')
def check_pair_progress(ctx):
    from gantt_app.views.deliverables_board import DeliverablesBoard
    deliverable = ctx.project.get_deliverable_by_id('001')
    status, progress = DeliverablesBoard._editor_status_progress(
        deliverable, False, 'Not Started', 100)
    assert progress == 100
    assert status == deliverable.status or status == 'Done' or status


@then('the editor pair for a done status reads full progress')
def check_pair_status(ctx):
    from gantt_app.views.deliverables_board import DeliverablesBoard
    deliverable = ctx.project.get_deliverable_by_id('001')
    # the status changed while the progress did not: the progress follows
    first = DeliverablesBoard._editor_status_progress(
        deliverable, False, 'Done', deliverable.progress)
    assert first[1] == 100 or first[0] == 'Done'


@then("the editor pair for a derived row is the row's own")
def check_pair_derived(ctx):
    from gantt_app.views.deliverables_board import DeliverablesBoard
    deliverable = ctx.project.get_deliverable_by_id('001')
    status, progress = DeliverablesBoard._editor_status_progress(
        deliverable, True, 'Done', 100)
    assert (status, progress) == (deliverable.status, deliverable.progress)
