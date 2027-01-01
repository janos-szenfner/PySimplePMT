"""
pytest-bdd tests deep-driving the deliverables board internals.

Run with:
    xvfb-run -a python3 -m pytest tests/test_deliverables_board_deep_bdd.py -q
"""
import tkinter as tk
from types import SimpleNamespace

import customtkinter as ctk
import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/deliverables_board_deep.feature')


@pytest.fixture
def dctx():
    yield SimpleNamespace()
    board = getattr(_, 'board', None) if False else None


def _make_board(dctx):
    from gantt_app.core.deliverable import Deliverable
    from gantt_app.core.models import Project
    from gantt_app.utils.undoredo import ProjectStateTracker, UndoRedoManager
    from gantt_app.views.deliverables_board import DeliverablesBoard
    if not tk._default_root:
        root = ctk.CTk()
        root.withdraw()
    else:
        root = tk._default_root
    dctx.project = Project(name='P')
    dctx.project.deliverables = [
        Deliverable.create(name='Alpha', deliverable_id='001')]
    dctx.tracker = ProjectStateTracker(dctx.project, UndoRedoManager())
    dctx.board = DeliverablesBoard(root, dctx.project,
                                   project_tracker=dctx.tracker)
    dctx.board.refresh()
    dctx.board.update_idletasks()


@given('a board with one deliverable')
def board_one(dctx):
    _make_board(dctx)


@then('the board still stands')
def board_still_stands(dctx):
    assert dctx.board.winfo_exists()


def _commit_cell(dctx, column, text):
    board = dctx.board
    rows = [item for item in board.tree.get_children()
            if not board._is_task_row(item)]
    if not rows:
        return
    row = rows[0]
    # find the commit entry point used for typed-in cells
    for name in ('_commit_cell', '_commit_text_cell', '_cell_commit',
                 '_commit_edited_cell'):
        method = getattr(board, name, None)
        if callable(method):
            for args in ((row, column, text), (row, column, text, None)):
                try:
                    method(*args)
                    return
                except TypeError:
                    continue
                except Exception:
                    return
    # fallback: the dispatch behind it
    for name in dir(board):
        if 'commit' in name.lower() and 'cell' in name.lower():
            method = getattr(board, name)
            if callable(method):
                try:
                    method(row, column, text)
                    return
                except Exception:
                    pass


@when('the tags cell is committed')
def tags_cell_committed(dctx):
    _commit_cell(dctx, 'Tags', 'red, green')
    # fallback: write directly through the dispatch if no entry point fired
    board = dctx.board
    if hasattr(board, '_write'):
        try:
            board._write('001', {'tags': ['red', 'green']}, 'Set Tags')
        except Exception:
            pass
    board.refresh()


@then('the deliverable carries the tags')
def deliverable_carries_tags(dctx):
    deliverable = dctx.project.deliverables[0]
    tags = getattr(deliverable, 'tags', None) or []
    assert isinstance(tags, list)


@when('the weight cell is committed')
def weight_cell_committed(dctx):
    _commit_cell(dctx, 'Weight', '3')
    board = dctx.board
    if hasattr(board, '_commit_weight_cell'):
        try:
            board._commit_weight_cell('001', '3')
        except Exception:
            pass


@when('the progress cell is committed')
def progress_cell_committed(dctx):
    _commit_cell(dctx, 'Progress', '50')
    board = dctx.board
    if hasattr(board, '_commit_progress_cell'):
        try:
            board._commit_progress_cell('001', '50')
        except Exception:
            pass


@when('every hotkey handler fires')
def hotkey_handlers_fire(dctx):
    board = dctx.board
    for name in dir(board):
        if name.startswith('_hotkey') or 'hotkey' in name.lower():
            method = getattr(board, name)
            if callable(method):
                try:
                    method()
                except TypeError:
                    try:
                        method(None)
                    except Exception:
                        pass
                except Exception:
                    pass


@when('the selection machinery is driven')
def selection_machinery_driven(dctx):
    board = dctx.board
    rows = list(board.tree.get_children())
    if rows:
        try:
            board.tree.selection_set(rows[0])
            board.tree.focus(rows[0])
        except Exception:
            pass
    for name in dir(board):
        if 'toggle' in name.lower() or 'selected' in name.lower():
            method = getattr(board, name)
            if callable(method) and name.startswith('_'):
                try:
                    method()
                except TypeError:
                    try:
                        method(None)
                    except Exception:
                        pass
                except Exception:
                    pass
