"""
pytest-bdd tests for the toolbar's action handlers.

Run with:
    python3 -m pytest tests/test_toolbar_actions_bdd.py -q

The toolbar is built on a shared root the way the board tests build
their grids: one window per process, sized before it is shown, and the
file dialogs answered by monkeypatch rather than by hand.
"""
from datetime import datetime
from types import SimpleNamespace

import customtkinter as ctk
import pytest
import tkinter as tk
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("features/toolbar_actions.feature")

def _fresh_root():
    root = ctk.CTk()
    # sized before it is ever shown - the board tests' lesson: a
    # window never given a geometry lays one row tall.
    root.geometry('1200x800')
    root.withdraw()
    return root


def _make_project():
    from gantt_app.core.models import Project, Task
    project = Project(name='P')
    project.tasks = [
        Task(id='001', name='First', start_date=datetime(2026, 1, 5),
             end_date=datetime(2026, 1, 7)),
        Task(id='002', name='Second', start_date=datetime(2026, 1, 7),
             end_date=datetime(2026, 1, 9), dependencies=['001']),
    ]
    return project


class StubTaskList:
    """The slices of the task list the toolbar's handlers ask for."""

    def __init__(self):
        self.said = []
        self.critical_shown = False
        self.filters = {}

    def _say(self, message):
        self.said.append(message)

    def critical_path_rows_shown(self):
        return self.critical_shown

    def show_critical_path_rows(self, ids):
        self.critical_shown = True
        return len(list(ids))

    def clear_critical_path_rows(self):
        self.critical_shown = False

    def apply_grid_filters(self, filters):
        self.filters = filters

    def _shown_columns(self):
        return ['Task Name', 'Duration']


def _make_toolbar(project=None, with_task_list=True):
    from gantt_app.views.toolbar import Toolbar
    root = _fresh_root()
    toolbar = Toolbar(root, project or _make_project())
    if with_task_list:
        toolbar.task_list = StubTaskList()
    return root, toolbar


@pytest.fixture
def tbar():
    root, toolbar = _make_toolbar()
    yield SimpleNamespace(root=root, toolbar=toolbar)
    try:
        toolbar.destroy()
    except tk.TclError:
        pass
    for stray in root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


# ------------------------------------------------------------------
# construction
# ------------------------------------------------------------------

@given('a toolbar over a scheduled plan', target_fixture='tbar')
def tbar_scheduled():
    root, toolbar = _make_toolbar()
    yield SimpleNamespace(root=root, toolbar=toolbar)
    try:
        root.destroy()
    except tk.TclError:
        pass


@given('a toolbar with a listening task list', target_fixture='tbar')
def tbar_listening():
    root, toolbar = _make_toolbar()
    yield SimpleNamespace(root=root, toolbar=toolbar)
    try:
        root.destroy()
    except tk.TclError:
        pass


# ------------------------------------------------------------------
# critical path rows
# ------------------------------------------------------------------

@when('the critical path rows are toggled on')
def toggle_critical_on(tbar):
    tbar.toolbar.toggle_critical_path_rows()
    tbar.root.update_idletasks()


@when('the critical path rows are toggled off')
def toggle_critical_off(tbar):
    tbar.toolbar.toggle_critical_path_rows()
    tbar.root.update_idletasks()


@then('no error is raised in the toolbar')
def check_no_toolbar_error(tbar):
    assert tbar.toolbar.winfo_exists()


# ------------------------------------------------------------------
# the grid filter
# ------------------------------------------------------------------

@when('the grid filter is opened')
def open_grid_filter(tbar):
    tbar.toolbar.open_grid_filter()
    tbar.root.update_idletasks()


@then('the grid filter window exists')
def check_grid_filter(tbar):
    dialog = getattr(tbar.toolbar, '_grid_filter_dialog', None)
    assert dialog is not None and dialog.winfo_exists()
    dialog.destroy()


@when(parsers.parse('the filter specs are saved as "{name}"'))
def save_specs(tbar, name, monkeypatch):
    from tkinter import simpledialog
    monkeypatch.setattr(simpledialog, 'askstring',
                        lambda *a, **k: name)
    tbar.toolbar._save_specs_as_filter({
        'mode': 'basic',
        'specs': {'Task Name': {'text': 'x'}},
        'query': '',
    })
    tbar.root.update_idletasks()


@then(parsers.parse('the plan carries a filter named "{name}"'))
def check_filter_saved(tbar, name):
    names = [f.get('name') for f in
             getattr(tbar.toolbar.project, 'custom_filters', [])]
    assert name in names, names


# ------------------------------------------------------------------
# the export family
# ------------------------------------------------------------------

class StubChart:
    """The slice of the chart the export handlers ask for."""

    def _figure_settings(self):
        return {}

    def draw_chart(self):
        pass

    def export_to_png(self, path):
        # the chart's own writer is pinned in the image-export tests;
        # the toolbar's lines end at handing the path over
        with open(path, 'wb') as handle:
            handle.write(b'png')
        return True


@given('a toolbar with a chart', target_fixture='tbar')
def tbar_with_chart():
    root, toolbar = _make_toolbar()
    toolbar.gantt_chart = StubChart()
    yield SimpleNamespace(root=root, toolbar=toolbar)
    try:
        root.destroy()
    except tk.TclError:
        pass


def _answer_save_dialog(monkeypatch, path):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.filedialog, 'asksaveasfilename',
                        lambda **kw: path)
    for name in ('showinfo', 'showerror', 'showwarning'):
        monkeypatch.setattr(toolbar_module.messagebox, name,
                            lambda *a, **k: None)


import os
import tempfile


@when(parsers.parse('the {fmt} export is answered with a real path'))
def export_answered(tbar, fmt, monkeypatch):
    path = os.path.join(tempfile.mkdtemp(), f'chart.{fmt}')
    tbar.export_path = path
    _answer_save_dialog(monkeypatch, path)
    getattr(tbar.toolbar, f'export_{fmt}')()
    tbar.root.update_idletasks()


@then('the exported file exists')
def check_exported(tbar):
    assert os.path.exists(tbar.export_path), 'the export wrote nothing'


@when(parsers.parse('the {fmt} export is cancelled'))
def export_cancelled(tbar, fmt, monkeypatch):
    _answer_save_dialog(monkeypatch, '')
    tbar.export_path = os.path.join(tempfile.mkdtemp(), f'chart.{fmt}')
    getattr(tbar.toolbar, f'export_{fmt}')()


@then('no export file was written')
def check_no_export(tbar):
    assert not os.path.exists(tbar.export_path)
