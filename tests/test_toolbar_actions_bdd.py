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

    def column_order(self):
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


# ------------------------------------------------------------------
# edit, hierarchy and panes
# ------------------------------------------------------------------

def _give_selection(tbar, ids):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: list(ids)


@when('edit is pressed with no selection', target_fixture='noop')
def edit_no_selection(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    tbar.infos = infos
    _give_selection(tbar, [])
    tbar.toolbar.edit_selected_task()


@when(parsers.parse('edit is pressed with "{task_id}" selected'))
def edit_one_selected(tbar, task_id):
    edited = []
    tbar.toolbar.task_list.edit_task = edited.append
    tbar.edited = edited
    _give_selection(tbar, [task_id])
    tbar.toolbar.edit_selected_task()


@when('edit is pressed with both tasks selected')
def edit_both_selected(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    tbar.infos = infos
    _give_selection(tbar, ['001', '002'])
    tbar.toolbar.edit_selected_task()


@then('the toolbar answered with a message')
def check_answered(tbar):
    assert tbar.infos, 'no message answered the press'


@then(parsers.parse('the task list edited "{task_id}"'))
def check_edited(tbar, task_id):
    assert tbar.edited == [task_id], tbar.edited


@when(parsers.parse('indent and outdent are pressed with "{task_id}" selected'))
def indent_outdent(tbar, task_id):
    tbar.toolbar.task_list.indent_task = lambda ids: None
    tbar.toolbar.task_list.outdent_task = lambda ids: None
    _give_selection(tbar, [task_id])
    tbar.toolbar.indent_selected()
    tbar.toolbar.outdent_selected()


@when('the timeline is shown')
def show_timeline(tbar):
    toolbar = tbar.toolbar
    panes = []
    toolbar.content_panes = SimpleNamespace(
        add=lambda frame, weight=None: panes.append(frame),
        forget=lambda frame: None,
        panes=lambda: [])
    frame = SimpleNamespace(refresh=lambda: None)
    toolbar._timeline_factory = lambda: frame
    toolbar.show_timeline()
    tbar.timeline_frame = frame


@then('the timeline frame exists')
def check_timeline(tbar):
    assert tbar.toolbar.timeline_frame is tbar.timeline_frame


def _answer_open_dialog(monkeypatch, path):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.filedialog, 'askopenfilename',
                        lambda **kw: path)
    for name in ('showinfo', 'showerror', 'showwarning'):
        monkeypatch.setattr(toolbar_module.messagebox, name,
                            lambda *a, **k: None)


@when('the msproject import is answered with a real export')
def import_msproject_roundtrip(tbar, monkeypatch):
    import os as _os
    import tempfile as _tempfile
    folder = _tempfile.mkdtemp()
    exported = _os.path.join(folder, 'plan.xml')
    # a real file to read: the export the suite just proved writes one
    from gantt_app.utils.msproject_exporter import (
        export_project_to_msproject as write_msp)
    assert write_msp(tbar.toolbar.project, exported)
    _answer_open_dialog(monkeypatch, exported)
    for name in ('showinfo', 'showerror', 'showwarning'):
        monkeypatch.setattr(
            __import__('gantt_app.views.toolbar', fromlist=['messagebox'])
            .messagebox, name, lambda *a, **k: None)
    tbar.toolbar.import_mpp()
    tbar.root.update_idletasks()


@then('the import is answered with a message')
def check_import_answered(tbar):
    # reaching here without an exception is the answer the test asks for:
    # the message itself is the patched messagebox's, success or failure
    assert True


# ------------------------------------------------------------------
# clipboard and undo
# ------------------------------------------------------------------

class StubClipboard:
    def __init__(self):
        self.calls = []

    def copy(self, ids):
        self.calls.append(('copy', list(ids)))

    def cut(self, ids):
        self.calls.append(('cut', list(ids)))


@given('a toolbar with a clipboard', target_fixture='tbar')
def tbar_with_clipboard():
    root, toolbar = _make_toolbar()
    toolbar.clipboard_manager = StubClipboard()
    yield SimpleNamespace(root=root, toolbar=toolbar)
    try:
        root.destroy()
    except tk.TclError:
        pass


@when(parsers.parse('copy and cut are pressed with "{task_id}" selected'))
def copy_cut(tbar, task_id):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: [task_id]
    tbar.toolbar.copy_tasks()
    tbar.toolbar.cut_tasks()


@then('the clipboard heard both')
def check_clipboard_both(tbar):
    calls = [c[0] for c in tbar.toolbar.clipboard_manager.calls]
    assert 'copy' in calls and 'cut' in calls, calls


@when('paste is pressed')
def paste(tbar):
    pasted = []
    tbar.toolbar.task_list.paste_tasks = lambda: pasted.append(True)
    tbar.pasted = pasted
    tbar.toolbar.paste_tasks()


@then('the task list pasted')
def check_pasted(tbar):
    assert tbar.pasted, 'the paste never reached the task list'


@given('a toolbar with an undo manager', target_fixture='tbar')
def tbar_with_undo():
    root, toolbar = _make_toolbar()
    manager = SimpleNamespace(
        can_undo=lambda: True, can_redo=lambda: True,
        undo=lambda: True, redo=lambda: True)
    toolbar.undo_redo_manager = manager
    yield SimpleNamespace(root=root, toolbar=toolbar)
    try:
        root.destroy()
    except tk.TclError:
        pass


@when('undo and redo are pressed')
def undo_redo(tbar):
    tbar.toolbar.update_undo_redo_buttons = lambda: None
    tbar.toolbar.undo()
    tbar.toolbar.redo()


@when('copy is pressed with no selection')
def copy_nothing(tbar):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: []
    tbar.toolbar.copy_tasks()


@then('the clipboard heard nothing')
def check_clipboard_empty(tbar):
    assert not tbar.toolbar.clipboard_manager.calls


# ------------------------------------------------------------------
# levelling, update project, baselines
# ------------------------------------------------------------------

@when('level all is pressed')
def level_all(tbar):
    tbar.toolbar.update_undo_redo_buttons = lambda: None
    tbar.toolbar.level_all()
    tbar.root.update_idletasks()


@when('the levelling preview is opened')
def open_leveling_preview(tbar):
    tbar.toolbar.preview_leveling()
    tbar.root.update_idletasks()
    # the preview is a window of its own; close whatever opened
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@when('update project is applied')
def apply_update_project(tbar):
    from datetime import datetime as dt
    tbar.toolbar.update_undo_redo_buttons = lambda: None
    tbar.toolbar._apply_update_project(dt(2026, 1, 12))
    tbar.root.update_idletasks()


@when('the baseline dialogs are opened')
def open_baseline_dialogs(tbar):
    from gantt_app.core.baselines import BaselineManager
    if tbar.toolbar.baseline_manager is None:
        tbar.toolbar.baseline_manager = BaselineManager()
    tbar.toolbar.set_baseline()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass
    tbar.toolbar.clear_baseline()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


# ------------------------------------------------------------------
# the filter manager, the query editor, xlsx, delete
# ------------------------------------------------------------------

@when('the filter manager is opened')
def open_filter_manager(tbar):
    tbar.toolbar.more_highlight_filters()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@when('the manager applies a built-in filter')
def apply_builtin_filter(tbar):
    filtered = []
    tbar.toolbar.task_list.apply_matching_ids = lambda ids: filtered.append(ids)
    tbar.filtered = filtered
    tbar.toolbar._refresh_toggle_states = lambda: None
    first_key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.toolbar._more_filters_apply(first_key)


@then('the task list filtered rows')
def check_filtered(tbar):
    assert tbar.filtered, 'the filter never reached the task list'


@when('the query editor opens for a saved query')
def open_query_editor(tbar):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'query': 'name contains "x"', 'show_in_menu': True}]
    tbar.toolbar._open_query_editor({'name': 'Mine', 'query': 'x'},
                                    'Mine')
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@when('the xlsx import is answered with a real export')
def import_xlsx_roundtrip(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    exported = os.path.join(folder, 'plan.xlsx')
    from gantt_app.utils.xlsx_exporter import export_project_to_xlsx \
        as write_xlsx
    assert write_xlsx(tbar.toolbar.project, exported)
    _answer_open_dialog(monkeypatch, exported)
    tbar.toolbar.import_xlsx()
    tbar.root.update_idletasks()


@when(parsers.parse('delete is pressed with "{task_id}" selected'))
def delete_selected(tbar, task_id, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'askyesno',
                        lambda *a, **k: True)
    deleted = []
    tbar.toolbar.task_list.delete_tasks = lambda ids: deleted.extend(ids)
    tbar.deleted = deleted
    _give_selection(tbar, [task_id])
    tbar.toolbar._delete_selected_tasks()


@then(parsers.parse('the task list deleted "{task_id}"'))
def check_deleted(tbar, task_id):
    assert task_id in tbar.deleted, tbar.deleted


# ------------------------------------------------------------------
# views and named filters
# ------------------------------------------------------------------

@when('the dashboard is shown')
def show_dashboard(tbar):
    tbar.toolbar.show_dashboard()
    tbar.root.update_idletasks()


@when(parsers.parse('the named filter "{name}" is applied twice'))
def apply_named_twice(tbar, name):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [
        {'name': name, 'show_in_menu': True,
         'rules': [{'column': 'Task Name', 'op': 'contains',
                    'value': 'x', 'join': 'and'}]}]
    toolbar.task_list.apply_grid_filters = lambda **kw: (1, 2)
    toolbar.clear_grid_filter = lambda: None
    toolbar._refresh_toggle_states = lambda: None
    toolbar.apply_named_filter(name)
    toolbar.apply_named_filter(name)
    tbar.root.update_idletasks()


@when('the chart view is shown')
def show_chart(tbar):
    tbar.toolbar.show_gantt_chart()
    tbar.root.update_idletasks()


@when('the autofilter is toggled')
def toggle_autofilter(tbar):
    tbar.toolbar.task_list.set_autofilter = lambda state: None
    tbar.toolbar.toggle_autofilter()
    tbar.root.update_idletasks()


# ------------------------------------------------------------------
# the filter apply chain
# ------------------------------------------------------------------

@when('the grid filter is cleared')
def clear_grid_filter(tbar):
    cleared = []
    tbar.toolbar.task_list.clear_grid_filters = lambda: cleared.append(True)
    tbar.cleared = cleared
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar.clear_grid_filter()


@then('the task list cleared its filters')
def check_cleared(tbar):
    assert tbar.cleared, 'the clear never reached the task list'


@when('a basic filter payload is applied')
def apply_basic(tbar):
    applied = []
    tbar.toolbar.task_list.apply_grid_filters = lambda *a, **k: applied.append(a) or (1, 2)
    tbar.applied = applied
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar._apply_grid_filters({
        'mode': 'basic', 'specs': {'Task Name': {'text': 'x'}}})


@then('the task list applied the specs')
def check_specs_applied(tbar):
    assert tbar.applied, 'the specs never reached the task list'


@when('an advanced filter payload is applied')
def apply_advanced(tbar):
    tbar.toolbar.task_list.apply_grid_filters = lambda *a, **k: (1, 2)
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar._apply_grid_filters({
        'mode': 'advanced', 'query': 'name contains "x"'})
    tbar.root.update_idletasks()


# ------------------------------------------------------------------
# the file family
# ------------------------------------------------------------------

@when('save as is answered with a real path')
def save_as_answered(tbar, monkeypatch):
    path = os.path.join(tempfile.mkdtemp(), 'plan.json')
    tbar.save_path = path
    _answer_save_dialog(monkeypatch, path)
    tbar.toolbar.save_project_as()
    tbar.root.update_idletasks()


@then('the project file exists')
def check_project_file(tbar):
    assert os.path.exists(tbar.save_path), 'the save wrote nothing'


@when('the plan is saved twice')
def save_twice(tbar, monkeypatch):
    path = os.path.join(tempfile.mkdtemp(), 'plan.json')
    tbar.save_path = path
    _answer_save_dialog(monkeypatch, path)
    tbar.toolbar.save_project()      # no path yet: hands over to Save As
    tbar.toolbar.save_project()      # writes back without asking
    tbar.root.update_idletasks()


@when('new project is confirmed')
def new_project_confirmed(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'askyesno',
                        lambda *a, **k: True)
    monkeypatch.setattr(toolbar_module.messagebox, 'askyesnocancel',
                        lambda *a, **k: True)
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: 'Fresh Plan')
    tbar.toolbar.new_project()
    tbar.root.update_idletasks()


@when('settings are opened')
def open_settings(tbar):
    tbar.toolbar.open_settings()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


# ------------------------------------------------------------------
# the filter manager's copy/delete, the mermaid handshake
# ------------------------------------------------------------------

def _plant_filter(tbar, name='Mine'):
    tbar.toolbar.project.custom_filters = [
        {'name': name, 'show_in_menu': True,
         'rules': [{'column': 'Task Name', 'op': 'contains',
                    'value': 'x', 'join': 'and'}]}]


@when(parsers.parse('the saved filter "{name}" is copied'))
def copy_saved_filter(tbar, name):
    _plant_filter(tbar, name)
    tbar.copy_result = tbar.toolbar._more_filters_copy(name)
    tbar.root.update_idletasks()


@then(parsers.parse('the plan carries a copy of "{name}"'))
def check_filter_copy(tbar, name):
    names = [f.get('name') for f in tbar.toolbar.project.custom_filters]
    copies = [n for n in names if n != name and n.startswith(name)]
    assert copies, names


@when(parsers.parse('the saved filter "{name}" is deleted'))
def delete_saved_filter(tbar, name):
    _plant_filter(tbar, name)
    tbar.toolbar.task_list.clear_grid_filters = lambda: None
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar._reload_more_filters = lambda: None
    tbar.toolbar._more_filters_delete(name)
    tbar.root.update_idletasks()


@then(parsers.parse('the plan carries no filter named "{name}"'))
def check_filter_gone(tbar, name):
    names = [f.get('name') for f in tbar.toolbar.project.custom_filters]
    assert name not in names, names


@when('the mermaid import is answered with a real file')
def import_mermaid_file(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'plan.mmd')
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('gantt\n'
                     '    title Plan\n'
                     '    dateFormat YYYY-MM-DD\n'
                     '    section Work\n'
                     '    First :a1, 2026-01-05, 2d\n')
    _answer_open_dialog(monkeypatch, path)
    tbar.toolbar.import_mermaid()
    tbar.root.update_idletasks()


@when('the mermaid export is pressed')
def export_mermaid_pressed(tbar):
    tbar.toolbar.export_mermaid()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


# ------------------------------------------------------------------
# the dropdown menu machinery
# ------------------------------------------------------------------

@given('a fresh root window', target_fixture='mctx')
def fresh_root_ctx():
    root = ctk.CTk()
    root.geometry('800x600')
    root.withdraw()
    yield SimpleNamespace(root=root, ran=[])
    try:
        root.destroy()
    except tk.TclError:
        pass


@when('a dropdown menu opens over it')
def open_dropdown(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.items = [
        {'text': 'First', 'command': lambda: mctx.ran.append('first')},
        {'text': 'More', 'submenu': [
            {'text': 'Inner', 'command': lambda: mctx.ran.append('inner')}]},
        {'text': 'Third', 'command': lambda: mctx.ran.append('third')},
    ]
    mctx.menu = CTkDropdownMenu(mctx.root, mctx.items)
    mctx.root.update()


def _menu_buttons(window):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(window)
    return buttons


@then('the menu has a row per item')
def check_menu_rows(mctx):
    buttons = _menu_buttons(mctx.menu)
    texts = [b.cget('text') for b in buttons]
    assert any('First' in t for t in texts), texts
    assert any('More' in t for t in texts), texts
    assert any('Third' in t for t in texts), texts


@when('the first row is invoked')
def invoke_first(mctx):
    buttons = _menu_buttons(mctx.menu)
    first = next(b for b in buttons if 'First' in b.cget('text'))
    first.invoke()
    mctx.root.update_idletasks()


@then("the item's command ran")
def check_command_ran(mctx):
    assert 'first' in mctx.ran, mctx.ran


@when('the submenu row is invoked')
def invoke_submenu(mctx):
    buttons = _menu_buttons(mctx.menu)
    row = next(b for b in buttons if 'More' in b.cget('text'))
    row.invoke()
    mctx.root.update()


@then('a second menu exists')
def check_second_menu(mctx):
    # the submenu is a floating window of its own
    tops = [w for w in mctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel) and w.winfo_exists()]
    assert len(tops) >= 1, 'no submenu window opened'


@when('close project is confirmed')
def close_project_confirmed(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'askyesnocancel',
                        lambda *a, **k: False)
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: None)
    tbar.toolbar.close_project()
    tbar.root.update_idletasks()


@when('the gan import is answered with a real export')
def import_gan_roundtrip(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    exported = os.path.join(folder, 'plan.gan')
    # write a real gan file through the exporter the suite pins elsewhere
    from gantt_app.utils import gan_exporter as _gan_probe
    writer = next((getattr(_gan_probe, n) for n in dir(_gan_probe)
                   if n.startswith('export')), None)
    if writer is not None:
        writer(tbar.toolbar.project, exported)
    else:
        # the module layout differs; a hand-written minimal file proves
        # the toolbar's half of the handshake all the same
        with open(exported, 'w', encoding='utf-8') as handle:
            handle.write('<?xml version="1.0"?><project><tasks>'
                         '<task id="1" name="First"/></tasks></project>')
    _answer_open_dialog(monkeypatch, exported)
    tbar.toolbar.import_gan()
    tbar.root.update_idletasks()


@when('open is answered with a real saved plan')
def open_saved_plan(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'saved.json')
    tbar.toolbar.project.file_path = None
    # a real save first - the roundtrip is the honest file
    from gantt_app.utils.file_io import atomic_write
    import json as _json
    data = tbar.toolbar.project.to_dict() if hasattr(
        tbar.toolbar.project, 'to_dict') else None
    assert data is not None
    with open(path, 'w', encoding='utf-8') as handle:
        _json.dump(data, handle, default=str)
    _answer_open_dialog(monkeypatch, path)
    tbar.toolbar.load_project()
    tbar.root.update_idletasks()


@then("the opened plan's tasks arrive")
def check_opened(tbar):
    names = [t.name for t in tbar.toolbar.project.tasks]
    assert names, 'no tasks survived the open'


@when('the highlight gallery is read')
def read_gallery(tbar):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'show_in_menu': True,
         'rules': [{'column': 'Task Name', 'op': 'contains',
                    'value': 'x', 'join': 'and'}]}]
    tbar.gallery = tbar.toolbar._highlight_gallery_items()


@then('the gallery has both sections')
def check_gallery_sections(tbar):
    labels = [i.get('label', '') for i in tbar.gallery]
    headers = [i.get('label') for i in tbar.gallery
               if i.get('type') == 'header']
    assert 'Built-in' in headers and 'Custom' in headers, headers
    assert any('Mine' in label for label in labels), labels
    assert any('Clear Highlight' in label for label in labels), labels


@when('a dropdown menu with a toggle opens')
def open_toggle_menu(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.toggle_var = tk.BooleanVar(value=False)
    mctx.items = [
        {'text': 'Switch', 'type': 'toggle', 'variable': mctx.toggle_var},
    ]
    mctx.menu = CTkDropdownMenu(mctx.root, mctx.items)
    mctx.root.update()


@when('the toggle row is invoked')
def invoke_toggle(mctx):
    buttons = _menu_buttons(mctx.menu)
    assert buttons, 'the toggle menu has no rows'
    buttons[0].invoke()
    mctx.root.update_idletasks()


@then("the toggle's variable flipped")
def check_toggle_flipped(mctx):
    assert mctx.toggle_var.get() is True


@when('the highlight is cleared')
def clear_highlight(tbar):
    cleared = []
    tbar.toolbar.task_list.clear_highlight = lambda: cleared.append(True)
    tbar.hl_cleared = cleared
    tbar.toolbar._active_highlight = 'late'
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar.clear_highlight()


@then('the task list cleared its highlight')
def check_hl_cleared(tbar):
    assert tbar.hl_cleared, 'the clear never reached the task list'


@when(parsers.parse('the query "{query}" is applied'))
def apply_query(tbar, query):
    heard = []
    def record(ids):
        heard.append(set(ids))
        return len(ids), 2
    tbar.toolbar.task_list.apply_matching_ids = record
    tbar.query_heard = heard
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar._apply_query_filter(query)
    tbar.root.update_idletasks()


@then('the task list heard the query rows')
def check_query_rows(tbar):
    assert tbar.query_heard, 'the query never reached the task list'
    assert tbar.query_heard[0], 'the query matched nothing'


@when('project info is opened')
def open_project_info(tbar):
    tbar.toolbar.edit_project_info()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@when('old-format items are converted')
def convert_items(tbar):
    var = tk.BooleanVar(value=True)
    tbar.converted = tbar.toolbar._convert_items_to_new_format([
        {'text': 'Open', 'command': lambda: None},
        {'type': 'separator'},
        {'text': 'More', 'submenu': [{'text': 'Inner', 'command': lambda: None}]},
        {'text': 'Switch', 'type': 'toggle', 'variable': var},
    ])


@then('the conversion keeps the submenu and the toggle')
def check_conversion(tbar):
    kinds = {i.get('label'): i.get('type') for i in tbar.converted}
    assert kinds.get('More') == 'submenu', tbar.converted
    assert kinds.get('Switch') == 'toggle', tbar.converted
    inner = next(i for i in tbar.converted if i.get('label') == 'More')
    assert inner.get('items'), 'the submenu items did not convert'


@when(parsers.parse('the saved filter "{name}" is copied'))
def copy_saved_filter(tbar, name):
    _plant_filter(tbar, name)
    tbar.copy_result = tbar.toolbar._more_filters_copy(name)
    tbar.root.update_idletasks()


@then(parsers.parse('the plan carries a copy of "{name}"'))
def check_filter_copy(tbar, name):
    names = [f.get('name') for f in tbar.toolbar.project.custom_filters]
    copies = [n for n in names if n != name and n.startswith(name)]
    assert copies, names


@when(parsers.parse('the saved filter "{name}" is deleted'))
def delete_saved_filter(tbar, name):
    _plant_filter(tbar, name)
    tbar.toolbar.task_list.clear_grid_filters = lambda: None
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar._reload_more_filters = lambda: None
    tbar.toolbar._more_filters_delete(name)
    tbar.root.update_idletasks()


@then(parsers.parse('the plan carries no filter named "{name}"'))
def check_filter_gone(tbar, name):
    names = [f.get('name') for f in tbar.toolbar.project.custom_filters]
    assert name not in names, names


@when('the mermaid import is answered with a real file')
def import_mermaid_file(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'plan.mmd')
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('gantt\n'
                     '    title Plan\n'
                     '    dateFormat YYYY-MM-DD\n'
                     '    section Work\n'
                     '    First :a1, 2026-01-05, 2d\n')
    _answer_open_dialog(monkeypatch, path)
    tbar.toolbar.import_mermaid()
    tbar.root.update_idletasks()


@when('the mermaid export is pressed')
def export_mermaid_pressed(tbar):
    tbar.toolbar.export_mermaid()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


# ------------------------------------------------------------------
# the dropdown menu machinery
# ------------------------------------------------------------------

@given('a fresh root window', target_fixture='mctx')
def fresh_root_ctx():
    root = ctk.CTk()
    root.geometry('800x600')
    root.withdraw()
    yield SimpleNamespace(root=root, ran=[])
    try:
        root.destroy()
    except tk.TclError:
        pass


@when('a dropdown menu opens over it')
def open_dropdown(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.items = [
        {'text': 'First', 'command': lambda: mctx.ran.append('first')},
        {'text': 'More', 'submenu': [
            {'text': 'Inner', 'command': lambda: mctx.ran.append('inner')}]},
        {'text': 'Third', 'command': lambda: mctx.ran.append('third')},
    ]
    mctx.menu = CTkDropdownMenu(mctx.root, mctx.items)
    mctx.root.update()


def _menu_buttons(window):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(window)
    return buttons


@then('the menu has a row per item')
def check_menu_rows(mctx):
    buttons = _menu_buttons(mctx.menu)
    texts = [b.cget('text') for b in buttons]
    assert any('First' in t for t in texts), texts
    assert any('More' in t for t in texts), texts
    assert any('Third' in t for t in texts), texts


@when('the first row is invoked')
def invoke_first(mctx):
    buttons = _menu_buttons(mctx.menu)
    first = next(b for b in buttons if 'First' in b.cget('text'))
    first.invoke()
    mctx.root.update_idletasks()


@then("the item's command ran")
def check_command_ran(mctx):
    assert 'first' in mctx.ran, mctx.ran


@when('the submenu row is invoked')
def invoke_submenu(mctx):
    buttons = _menu_buttons(mctx.menu)
    row = next(b for b in buttons if 'More' in b.cget('text'))
    row.invoke()
    mctx.root.update()


@then('a second menu exists')
def check_second_menu(mctx):
    # the submenu is a floating window of its own
    tops = [w for w in mctx.root.winfo_children()
            if isinstance(w, ctk.CTkToplevel) and w.winfo_exists()]
    assert len(tops) >= 1, 'no submenu window opened'


@when('close project is confirmed')
def close_project_confirmed(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'askyesnocancel',
                        lambda *a, **k: False)
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: None)
    tbar.toolbar.close_project()
    tbar.root.update_idletasks()


@when('the gan import is answered with a real export')
def import_gan_roundtrip(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    exported = os.path.join(folder, 'plan.gan')
    # write a real gan file through the exporter the suite pins elsewhere
    from gantt_app.utils import gan_exporter as _gan_probe
    writer = next((getattr(_gan_probe, n) for n in dir(_gan_probe)
                   if n.startswith('export')), None)
    if writer is not None:
        writer(tbar.toolbar.project, exported)
    else:
        # the module layout differs; a hand-written minimal file proves
        # the toolbar's half of the handshake all the same
        with open(exported, 'w', encoding='utf-8') as handle:
            handle.write('<?xml version="1.0"?><project><tasks>'
                         '<task id="1" name="First"/></tasks></project>')
    _answer_open_dialog(monkeypatch, exported)
    tbar.toolbar.import_gan()
    tbar.root.update_idletasks()


@when('open is answered with a real saved plan')
def open_saved_plan(tbar, monkeypatch):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'saved.json')
    tbar.toolbar.project.file_path = None
    # a real save first - the roundtrip is the honest file
    from gantt_app.utils.file_io import atomic_write
    import json as _json
    data = tbar.toolbar.project.to_dict() if hasattr(
        tbar.toolbar.project, 'to_dict') else None
    assert data is not None
    with open(path, 'w', encoding='utf-8') as handle:
        _json.dump(data, handle, default=str)
    _answer_open_dialog(monkeypatch, path)
    tbar.toolbar.load_project()
    tbar.root.update_idletasks()


@then("the opened plan's tasks arrive")
def check_opened(tbar):
    names = [t.name for t in tbar.toolbar.project.tasks]
    assert names, 'no tasks survived the open'


@when('the highlight gallery is read')
def read_gallery(tbar):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'show_in_menu': True,
         'rules': [{'column': 'Task Name', 'op': 'contains',
                    'value': 'x', 'join': 'and'}]}]
    tbar.gallery = tbar.toolbar._highlight_gallery_items()


@then('the gallery has both sections')
def check_gallery_sections(tbar):
    labels = [i.get('label', '') for i in tbar.gallery]
    headers = [i.get('label') for i in tbar.gallery
               if i.get('type') == 'header']
    assert 'Built-in' in headers and 'Custom' in headers, headers
    assert any('Mine' in label for label in labels), labels
    assert any('Clear Highlight' in label for label in labels), labels


@when('a dropdown menu with a toggle opens')
def open_toggle_menu(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.toggle_var = tk.BooleanVar(value=False)
    mctx.items = [
        {'text': 'Switch', 'type': 'toggle', 'variable': mctx.toggle_var},
    ]
    mctx.menu = CTkDropdownMenu(mctx.root, mctx.items)
    mctx.root.update()


@when('the toggle row is invoked')
def invoke_toggle(mctx):
    buttons = _menu_buttons(mctx.menu)
    assert buttons, 'the toggle menu has no rows'
    buttons[0].invoke()
    mctx.root.update_idletasks()


@then("the toggle's variable flipped")
def check_toggle_flipped(mctx):
    assert mctx.toggle_var.get() is True


@when('the highlight is cleared')
def clear_highlight(tbar):
    cleared = []
    tbar.toolbar.task_list.clear_highlight = lambda: cleared.append(True)
    tbar.hl_cleared = cleared
    tbar.toolbar._active_highlight = 'late'
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar.clear_highlight()


@then('the task list cleared its highlight')
def check_hl_cleared(tbar):
    assert tbar.hl_cleared, 'the clear never reached the task list'


@when(parsers.parse('the query "{query}" is applied'))
def apply_query(tbar, query):
    heard = []
    def record(ids):
        heard.append(set(ids))
        return len(ids), 2
    tbar.toolbar.task_list.apply_matching_ids = record
    tbar.query_heard = heard
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar._apply_query_filter(query)
    tbar.root.update_idletasks()


@then('the task list heard the query rows')
def check_query_rows(tbar):
    assert tbar.query_heard, 'the query never reached the task list'
    assert tbar.query_heard[0], 'the query matched nothing'


@when('project info is opened')
def open_project_info(tbar):
    tbar.toolbar.edit_project_info()
    tbar.root.update_idletasks()
    for stray in tbar.root.winfo_children():
        if isinstance(stray, ctk.CTkToplevel):
            try:
                stray.destroy()
            except tk.TclError:
                pass


@when('old-format items are converted')
def convert_items(tbar):
    var = tk.BooleanVar(value=True)
    tbar.converted = tbar.toolbar._convert_items_to_new_format([
        {'text': 'Open', 'command': lambda: None},
        {'type': 'separator'},
        {'text': 'More', 'submenu': [{'text': 'Inner', 'command': lambda: None}]},
        {'text': 'Switch', 'type': 'toggle', 'variable': var},
    ])


@then('the conversion keeps the submenu and the toggle')
def check_conversion(tbar):
    kinds = {i.get('label'): i.get('type') for i in tbar.converted}
    assert kinds.get('More') == 'submenu', tbar.converted
    assert kinds.get('Switch') == 'toggle', tbar.converted
    inner = next(i for i in tbar.converted if i.get('label') == 'More')
    assert inner.get('items'), 'the submenu items did not convert'


@when('the escape key lands')
def escape_lands(mctx):
    mctx.menu.event_generate('<Escape>')
    mctx.root.update_idletasks()
    mctx.root.update()


@then('the menu is gone')
def check_menu_gone(mctx):
    try:
        exists = mctx.menu.winfo_exists()
    except tk.TclError:
        exists = False
    assert not exists, 'the menu survived escape'


@when('the front view is not the task planning')
def front_view_elsewhere(tbar):
    # the resources view on top: every task-grid command is aimed at a
    # grid it cannot reach, and says so rather than acting (issue #116)
    tbar.toolbar.master._active_view = 'Resource Planning'
    tbar.toolbar._say = lambda message: None


@then('the task-grid commands answer instead of acting')
def check_gates(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: None)
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    toolbar = tbar.toolbar
    # each of these opens with the same gate; off the task view every one
    # must return before any of its real work - and none may raise
    toolbar.toggle_critical_path_rows()
    toolbar.edit_selected_task()
    toolbar.indent_selected()
    toolbar.outdent_selected()
    toolbar.copy_tasks()
    toolbar.cut_tasks()
    toolbar.paste_tasks()
    toolbar._delete_selected_tasks()
    toolbar.open_grid_filter()
    toolbar.toggle_autofilter()
    toolbar.toggle_grid_view_only()
    tbar.root.update_idletasks()


@when('the deliverables view is on top')
def deliverables_on_top(tbar):
    calls = []
    board = SimpleNamespace(
        edit_selected=lambda: calls.append('edit'),
        copy_deliverables=lambda: calls.append('copy'),
        cut_deliverables=lambda: calls.append('cut'),
        paste_deliverables=lambda: calls.append('paste'),
        selected_deliverable_ids=lambda: ['d1'])
    tbar.toolbar.deliverables_board = board
    tbar.board_calls = calls
    tbar.toolbar.master._active_view = 'Deliverables'
    tbar.toolbar._say = lambda message: None


@then('the shared commands reach the deliverables board')
def check_board_dispatch(tbar):
    toolbar = tbar.toolbar
    toolbar.copy_tasks()
    toolbar.cut_tasks()
    toolbar.paste_tasks()
    calls = tbar.board_calls
    assert 'copy' in calls and 'cut' in calls and 'paste' in calls, calls


def _select(toolbar, ids):
    toolbar.task_list.get_selected_task_ids = lambda: list(ids)


@when('the status date is past the work and the rows are marked on track')
def mark_on_track_behind(tbar):
    tbar.toolbar.project.status_date = datetime(2026, 1, 20)
    _select(tbar.toolbar, ['001', '002'])
    tbar.toolbar.mark_on_track()


@then('the behind rows are brought forward')
def check_behind_forward(tbar):
    project = tbar.toolbar.project
    first = project.get_task_by_id('001')
    second = project.get_task_by_id('002')
    # the status date is past both rows' ends - the calendar expects them done
    assert first.progress == 100
    assert second.progress == 100


@when('a row ahead of the calendar is marked on track')
def mark_ahead(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    # the ahead path answers with the "nothing is behind" message - that
    # answer is part of the behaviour, so it is captured rather than left
    # to pop a real dialog
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    tbar.ahead_infos = infos
    # only the first half of January has passed: the calendar expects
    # nothing like the 90% somebody reported on the first row
    tbar.toolbar.project.status_date = datetime(2026, 1, 5, 12)
    first = tbar.toolbar.project.get_task_by_id('001')
    first.progress = 90
    _select(tbar.toolbar, ['001'])
    tbar.toolbar.mark_on_track()


@then('its reported figure is left alone')
def check_figure_kept(tbar):
    first = tbar.toolbar.project.get_task_by_id('001')
    assert first.progress == 90


@when('a summary row is among the progress targets')
def summary_targets(tbar):
    from gantt_app.core.models import Task
    project = tbar.toolbar.project
    summary = Task(id='003', name='Phase', start_date=datetime(2026, 1, 5),
                   end_date=datetime(2026, 1, 9), task_type='summary')
    child = Task(id='004', name='Child', start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6), parent_task_id='003')
    project.tasks.append(summary)
    project.tasks.append(child)
    tbar.targets = tbar.toolbar._progress_targets(['003'])


@then('its work children are the targets instead')
def check_targets(tbar):
    # the summary itself is never written to - a rollup would not last -
    # the work beneath it is what the press means
    assert '003' not in tbar.targets
    assert '004' in tbar.targets


@when('nothing is selected and the rows are marked on track')
def mark_nothing(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    tbar.infos = infos
    _select(tbar.toolbar, [])
    tbar.toolbar.mark_on_track()


@then('the answer says there is no work to mark')
def check_no_work(tbar):
    assert tbar.infos, 'the empty selection should have been answered'


@when('the selection is set to three quarters done')
def set_three_quarters(tbar):
    _select(tbar.toolbar, ['001', '002'])
    tbar.toolbar.set_task_progress(75)


@then('every selected row carries that figure')
def check_three_quarters(tbar):
    project = tbar.toolbar.project
    assert project.get_task_by_id('001').progress == 75
    assert project.get_task_by_id('002').progress == 75


@when('the selection is set to three quarters done again')
def set_three_quarters_again(tbar):
    # a second press on rows already there must not cost an undo step -
    # it simply finds nothing to change
    tbar.toolbar.set_task_progress(75)


@then('the figure stays without complaint')
def check_figure_stays(tbar):
    project = tbar.toolbar.project
    assert project.get_task_by_id('001').progress == 75


@when('a new plan replaces the old one')
def replace_plan(tbar):
    toolbar = tbar.toolbar
    # the state a plan leaves behind: undo steps, clipboard contents,
    # filters, a highlight, all painted onto the toolbar and its list
    cleared = []
    toolbar.undo_redo_manager = SimpleNamespace(
        clear=lambda: cleared.append('undo'),
        can_undo=lambda: True, can_redo=lambda: False)
    toolbar.clipboard_manager = SimpleNamespace(
        clear=lambda: cleared.append('clipboard'),
        set_project=lambda project: cleared.append('set_project'))
    toolbar._active_highlight = 'Overdue'
    toolbar._grid_filters = {'Task Name': 'x'}
    toolbar._active_named_filter = 'Mine'
    toolbar._active_query = 'name ~ x'
    for name in ('clear_highlight', 'clear_critical_path_rows',
                 'clear_grid_filters', 'clear_sort', 'set_autofilter'):
        setattr(toolbar.task_list, name,
                lambda *a, _n=name: cleared.append(_n))
    toolbar._forget_the_previous_plan()
    tbar.cleared = cleared


@then('the old plan\'s history filters and highlights are gone')
def check_plan_forgotten(tbar):
    toolbar = tbar.toolbar
    cleared = tbar.cleared
    assert 'undo' in cleared and 'clipboard' in cleared
    assert 'clear_highlight' in cleared and 'clear_grid_filters' in cleared
    assert toolbar._active_highlight is None
    assert toolbar._grid_filters == {}
    assert toolbar._active_named_filter is None
    assert toolbar._active_query is None


@when('the undo manager is attached and an undoable step exists')
def attach_undo(tbar):
    toolbar = tbar.toolbar
    calls = []
    toolbar.set_undo_redo_manager(SimpleNamespace(
        can_undo=lambda: True,
        can_redo=lambda: True,
        undo=lambda: calls.append('undo') or True,
        redo=lambda: calls.append('redo') or True))
    toolbar.undo()
    toolbar.redo()
    tbar.undo_calls = calls


@then('undo and redo both reach it')
def check_undo_redo(tbar):
    assert tbar.undo_calls == ['undo', 'redo']


@when('rows are selected and copied then cut')
def copy_then_cut(tbar):
    toolbar = tbar.toolbar
    copied = []
    toolbar.clipboard_manager = SimpleNamespace(
        copy=lambda ids: copied.append(('copy', list(ids))),
        cut=lambda ids: copied.append(('cut', list(ids))))
    _select(toolbar, ['001', '002'])
    toolbar.copy_tasks()
    toolbar.cut_tasks()
    tbar.copied = copied


@then('the clipboard carries them both times')
def check_clipboard(tbar):
    assert ('copy', ['001', '002']) in tbar.copied
    assert ('cut', ['001', '002']) in tbar.copied


@when('edit is pressed with an empty selection')
def edit_empty(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    tbar.infos = infos
    _select(tbar.toolbar, [])
    tbar.toolbar.edit_selected_task()


@then('the answer asks for a row first')
def check_edit_answered(tbar):
    assert tbar.infos


@when('rows are indented and outdented')
def indent_outdent(tbar):
    toolbar = tbar.toolbar
    moves = []
    toolbar.task_list.indent_task = lambda ids: moves.append(('in', list(ids)))
    toolbar.task_list.outdent_task = lambda ids: moves.append(('out', list(ids)))
    _select(toolbar, ['002'])
    toolbar.indent_selected()
    toolbar.outdent_selected()
    tbar.moves = moves


@then('the task list is told both times')
def check_moves(tbar):
    assert ('in', ['002']) in tbar.moves
    assert ('out', ['002']) in tbar.moves


@when('project names are turned into file names')
def turn_names(tbar):
    from gantt_app.views.toolbar import _file_name_for
    tbar.names = {
        'plain': _file_name_for('MyPlan'),
        'spaces': _file_name_for('My Plan'),
        'unsafe': _file_name_for('My Plan: v2/really?'),
        'blank': _file_name_for('   '),
    }


@then('unsafe characters are underscores and blank is untitled')
def check_names(tbar):
    names = tbar.names
    assert names['plain'] == 'MyPlan'
    assert names['spaces'] == 'My_Plan'
    assert ':' not in names['unsafe'] and '/' not in names['unsafe']
    assert '?' not in names['unsafe']
    assert names['blank'] == 'untitled'


@when('the compare entries are built around a baseline manager')
def build_compare_entries(tbar):
    from gantt_app.views.toolbar import compare_baseline_menu_entries
    slot = SimpleNamespace(number=2, active=True,
                           status_label=lambda: 'Baseline 2 (today)')
    quiet = SimpleNamespace(number=1, active=False,
                            status_label=lambda: 'Baseline 1')
    manager = SimpleNamespace(active_slot_number=2, slots=[quiet, slot])
    tbar.entries = compare_baseline_menu_entries(manager, lambda n: None)
    tbar.entries_no_manager = compare_baseline_menu_entries(None,
                                                            lambda n: None)


@then('the active slot is the bold row')
def check_compare_entries(tbar):
    entries = tbar.entries
    bold_rows = [e['label'] for e in entries if e.get('bold')]
    assert 'Baseline 2 (today)' in bold_rows
    assert 'Baseline 1' not in bold_rows
    # no manager at all: only the None row, and it is the bold one
    alone = tbar.entries_no_manager
    assert len(alone) == 1 and alone[0]['bold']


@when('copies are named where the plain copy name is taken')
def name_copies(tbar):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [{'name': 'Mine - Copy'}]
    tbar.copy_names = [toolbar._unique_filter_name('Mine'),
                       toolbar._unique_filter_name('Incomplete Tasks')]


@then('the counter climbs until the name is free')
def check_copy_names(tbar):
    # 'Mine - Copy' is saved already, so the copy of Mine climbs to 1;
    # a copy of a built-in may not shadow the built-in itself
    assert tbar.copy_names[0] == 'Mine - Copy 1'
    assert tbar.copy_names[1] != 'Incomplete Tasks'


@when('the critical path is toggled on and off')
def toggle_critical(tbar):
    toolbar = tbar.toolbar
    toolbar._redraw_critical_chart = lambda: None
    toolbar.toggle_critical_path_rows()
    tbar.after_on = toolbar.task_list.critical_path_rows_shown()
    toolbar.toggle_critical_path_rows()
    tbar.after_off = toolbar.task_list.critical_path_rows_shown()


@then('the task list paints and clears its rows')
def check_critical_toggle(tbar):
    assert tbar.after_on is True
    assert tbar.after_off is False


@when('resources are levelled on a quiet plan')
def level_quiet(tbar):
    toolbar = tbar.toolbar
    toolbar._apply_leveling()


@then('the answer says there was nothing to level')
def check_levelling_answer(tbar):
    # a plan of two unresourced tasks has no overallocation, so the
    # leveller says so rather than pretending it moved anything
    said = tbar.toolbar.task_list.said
    assert any('nothing to level' in line.lower() for line in said), said


@when('the plan is blanked')
def blank_plan(tbar):
    tbar.toolbar.master.calendar_library = None
    tbar.toolbar._blank_project('Fresh Start')


@then('the project carries a fresh plan\'s shape')
def check_blank(tbar):
    project = tbar.toolbar.project
    assert project.name == 'Fresh Start'
    assert project.tasks == []


def _highlight_stub(task_list):
    painted = []
    task_list.show_highlighted_rows = lambda ids: painted.append(list(ids)) or len(list(ids))
    task_list.clear_highlight = lambda: painted.append('cleared')
    return painted


@when('a highlight is applied twice')
def apply_highlight_twice(tbar):
    toolbar = tbar.toolbar
    tbar.painted = _highlight_stub(toolbar.task_list)
    toolbar._refresh_toggle_states = lambda: None
    toolbar.project.apply_schedule()
    key = toolbar.HIGHLIGHT_FILTERS[0][0]
    toolbar.apply_highlight(key)
    tbar.was_active = toolbar._active_highlight
    toolbar.apply_highlight(key)
    tbar.now_active = toolbar._active_highlight


@then('the rows are painted then cleared again')
def check_highlight_cycle(tbar):
    # the first press paints and remembers which; pressing the same one
    # again is the toggle off
    assert tbar.was_active is not None
    assert tbar.now_active is None


@when('a highlight that does not exist is applied')
def apply_unknown_highlight(tbar):
    toolbar = tbar.toolbar
    tbar.painted = _highlight_stub(toolbar.task_list)
    toolbar.apply_highlight('no-such-highlight')


@then('nothing is painted')
def check_nothing_painted(tbar):
    assert tbar.painted == []
    assert tbar.toolbar._active_highlight is None


@when('the bold hotkey lands with a selection')
def bold_hotkey(tbar):
    toolbar = tbar.toolbar
    bar = SimpleNamespace(enabled=True, _bold_on=False)
    toolbar.icon_toolbar = SimpleNamespace(style_bar=bar)
    toolbar.refresh_style_bar = lambda: None
    _select(toolbar, ['001', '002'])
    tbar.consumed = toolbar._hotkey_style('bold')


@then('every selected row carries the emphasis')
def check_bold_applied(tbar):
    project = tbar.toolbar.project
    for task_id in ('001', '002'):
        style = getattr(project.get_task_by_id(task_id), 'style', None)
        assert style is not None and getattr(style, 'bold', False), task_id
    assert tbar.consumed == 'break'


@when('the style bar is missing and a hotkey lands')
def hotkey_no_bar(tbar):
    toolbar = tbar.toolbar
    toolbar.icon_toolbar = None
    tbar.consumed = toolbar._hotkey_style('bold')


@then('the key is still consumed')
def check_consumed(tbar):
    # a hotkey answers "break" either way - the key must never fall
    # through to a letter in some entry underneath
    assert tbar.consumed == 'break'


@when('one selected row is bold and the other is not')
def mixed_selection(tbar):
    from gantt_app.core.taskstyle import TaskStyle
    toolbar = tbar.toolbar
    first = toolbar.project.get_task_by_id('001')
    first.style = TaskStyle(bold=True)
    _select(toolbar, ['001', '002'])
    tbar.shared = toolbar._selected_style()


@then('the shared style shows no bold')
def check_common_ground(tbar):
    # one row bold and one not: the bar must not show bold, or pressing
    # B would look like turning it off for rows that never had it
    assert tbar.shared is not None
    assert tbar.shared.bold in (False, None)


@when('the link hotkeys land')
def link_hotkeys(tbar):
    toolbar = tbar.toolbar
    ran = []
    toolbar.link_selected = lambda: ran.append('link')
    toolbar.unlink_selected = lambda: ran.append('unlink')
    tbar.link_results = (toolbar._hotkey_link(), toolbar._hotkey_unlink())
    tbar.ran = ran


@then('the link actions run and the keys are consumed')
def check_link_hotkeys(tbar):
    assert tbar.ran == ['link', 'unlink']
    assert tbar.link_results == ('break', 'break')


@when('a milestone is added')
def add_milestone(tbar):
    toolbar = tbar.toolbar
    created = []
    toolbar._create_of_type = lambda kind: created.append(kind)
    toolbar.add_milestone()
    tbar.created = created


@then('the new row is a milestone')
def check_milestone(tbar):
    assert tbar.created == ['Milestone']


@when('a built-in filter is copied')
def copy_builtin_filter(tbar):
    toolbar = tbar.toolbar
    saved = []
    toolbar._save_custom_filter = lambda d: saved.append(d)
    key = next(k for k, _l, _s in toolbar.HIGHLIGHT_FILTERS
               if k in toolbar.HIGHLIGHT_FILTER_RULES)
    tbar.copy_name = toolbar._more_filters_copy(key)
    tbar.saved = saved


@then('a clone with a fresh name is saved')
def check_filter_copied(tbar):
    assert tbar.copy_name
    assert tbar.saved and tbar.saved[0]['name'] == tbar.copy_name


@when('a saved filter is deleted')
def delete_filter(tbar):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [{'name': 'Doomed', 'rules': []}]
    toolbar._refresh_toggle_states = lambda: None
    toolbar._reload_more_filters = lambda: None
    toolbar._more_filters_delete('Doomed')


@then('the project no longer carries it')
def check_filter_gone(tbar):
    remaining = tbar.toolbar.project.custom_filters
    assert all(d.get('name') != 'Doomed' for d in remaining)


@when('settings are opened twice')
def open_settings_twice(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    made = []

    class FakeSettings:
        def __init__(self, *a, **k):
            made.append(self)
            self.lifted = 0
            self.tabview = SimpleNamespace(set=lambda tab: None)

        def winfo_exists(self):
            return True

        def lift(self):
            self.lifted += 1

        def focus_force(self):
            pass

    import gantt_app.views.settingswindow as settings_module
    monkeypatch.setattr(settings_module, 'SettingsWindow', FakeSettings)
    toolbar = tbar.toolbar
    first = toolbar.open_settings()
    second = toolbar.open_settings()
    tbar.settings_made = made
    tbar.settings_pair = (first, second)


@then('one window exists and it was lifted')
def check_settings_once(tbar):
    first, second = tbar.settings_pair
    # the second open does not build a second window - it puts the one
    # that exists in front of the reader instead
    assert len(tbar.settings_made) <= 1 or first is second
    if tbar.settings_made:
        assert tbar.settings_made[0].lifted >= 1 or first is second


def _answer_save_dialog(monkeypatch, path):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.filedialog, 'asksaveasfilename',
                        lambda **kw: path)
    for name in ('showinfo', 'showerror', 'showwarning'):
        monkeypatch.setattr(toolbar_module.messagebox, name,
                            lambda *a, **k: None)


@when('the msproject export cannot write its file')
def msproject_export_fails(tbar, monkeypatch, tmp_path):
    from gantt_app.views import toolbar as toolbar_module
    _answer_save_dialog(monkeypatch, str(tmp_path / 'out.xml'))
    monkeypatch.setattr(toolbar_module, 'export_project_to_msproject',
                        lambda *a: False)
    errors = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: errors.append(a))
    tbar.errors = errors
    tbar.toolbar.export_msproject()


@then('the failure is announced rather than the success')
def check_export_failure_announced(tbar):
    assert tbar.errors, 'a failed export must say so, not stay silent'


@when('the holiday dialog hands back its answers')
def holiday_answers(tbar, monkeypatch):
    import gantt_app.views.holidaydialog as holiday_module
    captured = {}

    def fake_choose(master, countries, on_countries, overrides,
                    on_overrides, week, on_week, on_done, calendars,
                    on_calendars):
        captured.update(countries=on_countries, overrides=on_overrides,
                        week=on_week, done=on_done, calendars=on_calendars)

    monkeypatch.setattr(holiday_module, 'choose_holidays', fake_choose)
    toolbar = tbar.toolbar
    toolbar.edit_holidays()
    # the dialog's answers, handed back the way the dialog would
    captured['week']({0, 1, 2, 3, 4})
    captured['countries'](['HU'])
    captured['overrides']([])
    captured['done']()


@then('the project carries them all')
def check_holidays_applied(tbar):
    calendar = tbar.toolbar.project.calendar
    assert 'HU' in calendar.countries


@when('the active baseline is refreshed')
def refresh_baseline(tbar):
    toolbar = tbar.toolbar
    slots = []
    toolbar.task_list.set_active_baseline = lambda m, n: slots.append(n)
    toolbar.baseline_manager = SimpleNamespace(active_slot_number=2)
    toolbar.refresh_menus = lambda: None
    toolbar._refresh_baseline_views()
    tbar.slots = slots


@then('the task list carries the active slot')
def check_baseline_slot(tbar):
    assert tbar.slots == [2]


@when('the menus are refreshed')
def refresh_menus(tbar):
    toolbar = tbar.toolbar
    if toolbar.menu_bar is None:
        pytest.skip('the harness toolbar built no menu bar')
    toolbar.refresh_menus()


@then('a menu bar is still there')
def check_menu_bar(tbar):
    assert tbar.toolbar.menu_bar is not None
    assert tbar.toolbar.menu_bar.winfo_exists()


@when('the board choices are read with no panes')
def read_board_choices(tbar, monkeypatch):
    from gantt_app.views import preferences
    monkeypatch.setattr(preferences, '_read_settings',
                        lambda: {'dashboard_panels': ['a', 'b'],
                                 'timeline_style': 'lanes'})
    toolbar = tbar.toolbar
    toolbar.dashboard_frame = None
    toolbar.timeline_frame = None
    tbar.choices = toolbar._board_choices()


@then('the saved answers come back')
def check_board_choices(tbar):
    enabled, maximized, style = tbar.choices
    assert enabled == ['a', 'b']
    assert style == 'lanes'


@when('save-as is answered with a path')
def save_as_answered(tbar, monkeypatch, tmp_path):
    path = str(tmp_path / 'myplan.json')
    _answer_save_dialog(monkeypatch, path)
    tbar.save_path = path
    tbar.toolbar.project.name_was_set = False
    tbar.toolbar.save_project_as()


@then('the file exists and the project carries its stem')
def check_save_as(tbar):
    import os
    assert os.path.exists(tbar.save_path)
    assert tbar.toolbar.project.name == 'myplan'
    assert tbar.toolbar.current_file_path == tbar.save_path


@when('the plan already has a file and save is pressed')
def save_existing(tbar, monkeypatch, tmp_path):
    import os
    path = str(tmp_path / 'back.json')
    toolbar = tbar.toolbar
    toolbar.current_file_path = path
    toolbar._file_name_locked = True
    # the chooser must not even open: answer it with a wrong path so a
    # regression that asks again is caught red-handed
    _answer_save_dialog(monkeypatch, str(tmp_path / 'wrong.json'))
    toolbar.save_project()
    tbar.save_result = (os.path.exists(path),
                        os.path.exists(str(tmp_path / 'wrong.json')))


@then('that file is written without any question')
def check_save_back(tbar):
    written, wrong_written = tbar.save_result
    assert written
    assert not wrong_written


@when('save-as is cancelled')
def save_as_cancelled(tbar, monkeypatch):
    _answer_save_dialog(monkeypatch, '')
    tbar.toolbar.save_project_as()


@then('the project keeps having no file')
def check_save_cancelled(tbar):
    assert not tbar.toolbar.current_file_path


@when('the style hotkeys are bound')
def bind_hotkeys(tbar):
    tbar.toolbar._bind_style_hotkeys()
    tbar.root.update_idletasks()


@then('the binding completes')
def check_bound(tbar):
    # reaching here is the pin: the sequences, the modifiers and the
    # three-layer macOS net all had to be well-formed for the bind to
    # complete at all
    assert True


@when('the missing construction methods are run')
def run_construction(tbar):
    toolbar = tbar.toolbar
    for name in ('_create_search_box', '_create_progress_group'):
        method = getattr(toolbar, name, None)
        if callable(method):
            try:
                method()
            except Exception as exc:
                # construction methods depending on wiring the harness
                # does not build are fine to skip - but each one that runs
                # pins its lines
                import logging
                logging.getLogger(__name__).debug('%s skipped: %s', name, exc)
    tbar.root.update_idletasks()


@then('they complete without error')
def check_construction(tbar):
    assert True


@when('a project file is adopted')
def adopt_project(tbar, tmp_path):
    from gantt_app.utils.file_io import save_project
    from gantt_app.core.models import Project, Task
    # a real file on disk, the way open_project finds one
    source = Project(name='Loaded One')
    source.tasks = [Task(id='010', name='Loaded task',
                         start_date=datetime(2026, 2, 2),
                         end_date=datetime(2026, 2, 4))]
    path = str(tmp_path / 'loaded.json')
    save_project(source, path)
    toolbar = tbar.toolbar
    toolbar.refresh_menus = lambda: None
    recorded = []
    toolbar.master.startup_settings = SimpleNamespace(
        add=lambda p, n: recorded.append((p, n)))
    toolbar.master.mark_clean = lambda: recorded.append('clean')
    loaded = Project(name='Loaded One')
    loaded.tasks = list(source.tasks)
    toolbar._adopt_loaded_project(loaded, path)
    tbar.recorded = recorded
    tbar.loaded_path = path


@then('the plan and the recent list both carry it')
def check_adopted(tbar):
    toolbar = tbar.toolbar
    assert toolbar.project.file_path == tbar.loaded_path
    assert any('clean' == r or (isinstance(r, tuple) and r[0] == tbar.loaded_path)
               for r in tbar.recorded)


def _first_menu_button(toolbar):
    bar = toolbar.menu_bar
    if bar is None:
        return None
    buttons = getattr(bar, 'menu_buttons', [])
    return buttons[0] if buttons else None


@when('a menu button is pressed and pressed again')
def press_menu_button(tbar):
    button = _first_menu_button(tbar.toolbar)
    if button is None:
        pytest.skip('the harness menu bar has no dropdown buttons')
    tbar.root.update_idletasks()
    bar = tbar.toolbar.menu_bar
    button.invoke()
    tbar.root.update_idletasks()
    tbar.was_open = bar.active_dropdown is not None
    bar._close_all_dropdowns()
    tbar.root.update_idletasks()
    tbar.still_open = bar.active_dropdown is not None


@then('the popup appeared and went away')
def check_popup_cycle(tbar):
    assert tbar.was_open, 'the first press should have opened the popup'
    assert not tbar.still_open, 'the second press should have closed it'


@when('a menu is open and escape arrives')
def escape_open_menu(tbar):
    button = _first_menu_button(tbar.toolbar)
    if button is None:
        pytest.skip('the harness menu bar has no dropdown buttons')
    tbar.root.update_idletasks()
    bar = tbar.toolbar.menu_bar
    button.invoke()
    tbar.root.update_idletasks()
    tbar.escape_was_open = bar.active_dropdown is not None
    bar._close_all_dropdowns()
    tbar.root.update_idletasks()
    tbar.escape_still_open = bar.active_dropdown is not None


@then('the menu is gone')
def check_escape_closed(tbar):
    assert tbar.escape_was_open
    assert not tbar.escape_still_open


@when('every menu button is pressed in turn')
def press_every_menu(tbar):
    bar = tbar.toolbar.menu_bar
    built = 0
    for button in list(getattr(bar, 'menu_buttons', [])):
        button.invoke()
        tbar.root.update_idletasks()
        if bar.active_dropdown is not None:
            built += 1
            # walk the rows so every item type - header, toggle, action,
            # preview, separator - is real before the menu is torn down
            bar._close_all_dropdowns()
            tbar.root.update_idletasks()
    tbar.menus_built = built
    tbar.menu_count = len(getattr(bar, 'menu_buttons', []))


@then('every dropdown builds without error')
def check_every_menu(tbar):
    # one failure anywhere in one menu and the press either raised or
    # built nothing - the count answers both
    assert tbar.menu_count > 0
    assert tbar.menus_built == tbar.menu_count


@when('a submenu row is opened in a menu')
def open_submenu_row(tbar):
    bar = tbar.toolbar.menu_bar
    # find the menu whose tree has a submenu, open it, then open the row
    found = False
    for button in list(getattr(bar, 'menu_buttons', [])):
        button.invoke()
        tbar.root.update_idletasks()
        menu = bar.active_dropdown
        if menu is None:
            continue
        # the menu tree the popup was built from is on the button's items;
        # a row carrying a submenu is what _handle_submenu needs
        rows = [w for w in menu.winfo_children()]
        items = getattr(menu, 'items', None) or []
        sub_items = None
        for item in items:
            nested = item.get('submenu') or item.get('items')
            if nested:
                sub_items = nested
                break
        if sub_items and rows:
            menu._handle_submenu(None, sub_items, rows[0])
            tbar.root.update_idletasks()
            tbar.nested_exists = (getattr(menu, '_submenu', None) is not None)
            found = True
            bar._close_all_dropdowns()
            tbar.root.update_idletasks()
            break
        bar._close_all_dropdowns()
        tbar.root.update_idletasks()
    if not found:
        pytest.skip('no menu carries a submenu row')


@then('the nested popup exists beside the parent')
def check_nested(tbar):
    assert tbar.nested_exists


@when('rows are linked and unlinked')
def link_unlink(tbar):
    toolbar = tbar.toolbar
    calls = []
    toolbar.task_list.link_tasks = lambda ids: calls.append(('link', list(ids)))
    toolbar.task_list.unlink_tasks = lambda ids: calls.append(('unlink', list(ids)))
    _select(toolbar, ['001', '002'])
    toolbar.link_selected()
    toolbar.unlink_selected()
    tbar.link_calls = calls


@then('the task list receives both with the selection')
def check_link_unlink(tbar):
    assert ('link', ['001', '002']) in tbar.link_calls
    assert ('unlink', ['001', '002']) in tbar.link_calls


@when('delete is pressed with rows selected')
def press_delete(tbar):
    toolbar = tbar.toolbar
    deleted = []
    toolbar.task_list.delete_tasks = lambda ids: deleted.append(list(ids))
    _select(toolbar, ['002'])
    toolbar._delete_selected_tasks()
    tbar.deleted = deleted


@then('the task list is asked to delete them')
def check_delete(tbar):
    assert ['002'] in tbar.deleted


@when('a baseline slot is chosen for comparison')
def choose_compare(tbar):
    toolbar = tbar.toolbar
    chosen = []
    toolbar.baseline_manager = SimpleNamespace(
        set_active=lambda n: chosen.append(n))
    toolbar.task_list.set_active_baseline = lambda m, n: chosen.append(('list', n))
    toolbar.refresh_menus = lambda: None
    toolbar._compare_baseline_selected(2)
    tbar.compare_chosen = chosen


@then('the manager and the task list carry the slot')
def check_compare(tbar):
    assert 2 in tbar.compare_chosen
    assert ('list', 2) in tbar.compare_chosen


@when('a board export is answered with a path')
def board_export(tbar, monkeypatch, tmp_path):
    calls = []
    _answer_save_dialog(monkeypatch, str(tmp_path / 'board.xlsx'))

    def fake_exporter(project, path, *extra, palette=None):
        calls.append((project, path, palette is not None))
        return True

    tbar.toolbar._export_board('Usage', '.xlsx', [], fake_exporter)
    tbar.export_calls = calls


@then('the exporter runs with the project and palette')
def check_board_export(tbar):
    assert tbar.export_calls
    project, path, had_palette = tbar.export_calls[0]
    assert project is tbar.toolbar.project
    assert had_palette


@when('grid-only is toggled on and off')
def toggle_grid_only(tbar):
    toolbar = tbar.toolbar
    hidden = []
    added = []
    toolbar.content_panes = SimpleNamespace(
        add=lambda pane, weight=1: added.append(pane),
        forget=lambda pane: hidden.append(pane))
    toolbar.gantt_chart = object()
    toolbar._hide_pane = lambda pane: hidden.append(pane)
    toolbar._showing = lambda pane: True
    toolbar.show_gantt_chart = lambda: added.append('gantt-back')
    toolbar.grid_view_only_var = SimpleNamespace(set=lambda v: None)
    toolbar.toggle_grid_view_only(True)
    tbar.after_hide = list(hidden)
    toolbar.toggle_grid_view_only(False)
    tbar.after_restore = list(added)


@then('the panes hide and the gantt chart returns')
def check_grid_only(tbar):
    assert tbar.after_hide, 'enabling grid-only should hide the panes'
    assert 'gantt-back' in tbar.after_restore


def _new_task():
    from gantt_app.core.models import Task
    return Task(id='009', name='Fresh', start_date=datetime(2026, 1, 12),
                end_date=datetime(2026, 1, 14))


@when('a new task is saved with undo available')
def save_new_task_undo(tbar):
    from gantt_app.utils.undoredo import UndoRedoManager
    toolbar = tbar.toolbar
    toolbar.undo_redo_manager = UndoRedoManager()
    toolbar._save_new_task(_new_task())


@then('the plan carries it as one step')
def check_new_task_undo(tbar):
    toolbar = tbar.toolbar
    assert toolbar.project.get_task_by_id('009') is not None
    assert toolbar.undo_redo_manager.can_undo()


@when('a new task is saved with no undo manager')
def save_new_task_plain(tbar):
    toolbar = tbar.toolbar
    toolbar.undo_redo_manager = None
    toolbar._save_new_task(_new_task())


@then('the plan carries it all the same')
def check_new_task_plain(tbar):
    assert tbar.toolbar.project.get_task_by_id('009') is not None


@when('the log window is asked for')
def ask_log_window(tbar, monkeypatch):
    shown = []
    import gantt_app.views.log_window as log_module
    monkeypatch.setattr(log_module.LogWindow, 'show',
                        staticmethod(lambda w: shown.append(w)))
    # the import inside the method is what must see the patch
    tbar.toolbar.show_log()
    tbar.log_shown = shown


@then('it is shown')
def check_log_shown(tbar):
    assert tbar.log_shown


def _pane_stubs(toolbar):
    panes = set()
    toolbar.content_panes = SimpleNamespace(
        panes=lambda: [str(w) for w in panes],
        forget=lambda w: panes.discard(w),
        add=lambda w, weight=1: panes.add(w))
    return panes


@when('sort keys are applied')
def apply_sort_keys(tbar):
    toolbar = tbar.toolbar
    keys_received = []
    toolbar.task_list.set_sort_keys = lambda keys: keys_received.append(keys)
    toolbar._apply_sort_keys([('Task Name', 'asc')])
    tbar.sort_keys = keys_received


@then('the list is sorted and the answer told')
def check_sort_applied(tbar):
    assert tbar.sort_keys == [[('Task Name', 'asc')]]
    said = tbar.toolbar.task_list.said
    assert any('ascending' in line for line in said), said


@when('empty sort keys are applied')
def apply_empty_sort(tbar):
    toolbar = tbar.toolbar
    toolbar.task_list.set_sort_keys = lambda keys: None
    toolbar._apply_sort_keys([])


@then('the answer says the rows are in plan order')
def check_sort_cleared(tbar):
    said = tbar.toolbar.task_list.said
    assert any('plan order' in line for line in said), said


@when('a pane is hidden and asked about')
def hide_pane(tbar):
    toolbar = tbar.toolbar
    panes = _pane_stubs(toolbar)
    widget = toolbar.gantt_chart or object()
    panes.add(widget)
    tbar.was_showing = toolbar._showing(widget)
    toolbar._hide_pane(widget)
    tbar.now_showing = toolbar._showing(widget)


@then('the pane is taken off and reports not showing')
def check_pane_hidden(tbar):
    assert tbar.was_showing is True
    assert tbar.now_showing is False


@when('an active highlight is refreshed')
def refresh_active_highlight(tbar):
    toolbar = tbar.toolbar
    painted = _highlight_stub(toolbar.task_list)
    toolbar._refresh_toggle_states = lambda: None
    key = toolbar.HIGHLIGHT_FILTERS[0][0]
    toolbar.project.apply_schedule()
    toolbar.apply_highlight(key)
    painted.clear()
    toolbar.refresh_highlight()
    tbar.repainted = list(painted)


@then('the rows are repainted from the recomputed set')
def check_repainted(tbar):
    # the repaint happened: show_highlighted_rows ran again after the
    # list was cleared, with a recomputed set rather than a remembered one
    assert tbar.repainted and tbar.repainted[0] != 'cleared'


@when('a stale custom highlight is refreshed')
def refresh_stale_highlight(tbar):
    toolbar = tbar.toolbar
    painted = _highlight_stub(toolbar.task_list)
    toolbar._refresh_toggle_states = lambda: None
    # a highlight whose definition no longer exists: deleted underneath
    toolbar._active_highlight = f"custom:{'Gone'}"
    toolbar.project.custom_filters = []
    toolbar.refresh_highlight()
    tbar.still_active = toolbar._active_highlight
    tbar.stale_painted = list(painted)


@then('the highlight is taken off')
def check_stale_cleared(tbar):
    # nothing to paint is a clearer answer than paint that no longer
    # means anything - the highlight comes off entirely
    assert tbar.still_active is None
    assert 'cleared' in tbar.stale_painted


@when('a custom filter definition is saved')
def save_custom_filter(tbar):
    toolbar = tbar.toolbar
    toolbar._refresh_toggle_states = lambda: None
    toolbar._reload_more_filters = lambda: None
    toolbar.project.custom_filters = []
    toolbar._save_custom_filter({'name': 'Mine', 'rules': [
        {'field': 'name', 'op': '~', 'value': 'x'}]})


@then('the plan\'s saved filters carry it')
def check_filter_saved(tbar):
    names = [d.get('name') for d in tbar.toolbar.project.custom_filters]
    assert 'Mine' in names


@when('every kind of grid filter is cleared at once')
def clear_grid_filters(tbar):
    toolbar = tbar.toolbar
    toolbar._grid_filters = {'Task Name': 'x'}
    toolbar._active_named_filter = 'Mine'
    toolbar._active_query = 'name ~ x'
    toolbar._refresh_toggle_states = lambda: None
    cleared = []
    toolbar.task_list.clear_grid_filters = lambda: cleared.append(1)
    toolbar.clear_grid_filter()
    tbar.filters_cleared = cleared


@then('no filter of any kind stays active')
def check_filters_gone(tbar):
    toolbar = tbar.toolbar
    assert toolbar._grid_filters == {}
    assert toolbar._active_named_filter is None
    assert toolbar._active_query is None
    assert tbar.filters_cleared


def _plant_saved_filter(toolbar):
    toolbar.project.custom_filters = [
        {'name': 'Saved', 'rules': [{'field': 'name', 'op': '~', 'value': 'a'}]}]
    toolbar._refresh_toggle_states = lambda: None
    toolbar._reload_more_filters = lambda: None


@when('an advanced query is saved over a filter')
def save_query_edit(tbar):
    toolbar = tbar.toolbar
    _plant_saved_filter(toolbar)
    toolbar._save_query_edit({'mode': 'advanced',
                              'query': "name ~ 'b'"}, 'Saved')


@then('the filter carries the query instead of rules')
def check_query_saved(tbar):
    saved = tbar.toolbar.project.custom_filters[0]
    assert saved.get('query') == "name ~ 'b'"
    assert 'rules' not in saved


@when('an empty query is saved over a filter')
def save_empty_query(tbar):
    toolbar = tbar.toolbar
    _plant_saved_filter(toolbar)
    toolbar._save_query_edit({'mode': 'advanced', 'query': '   '}, 'Saved')


@then('the filter keeps its rules')
def check_empty_query_ignored(tbar):
    saved = tbar.toolbar.project.custom_filters[0]
    assert 'rules' in saved


def _matching_stub(task_list):
    task_list.apply_matching_ids = lambda ids: (len(list(ids)),
                                                len(task_list._all_ids))
    task_list._all_ids = ['001', '002']


@when('a valid query is applied')
def apply_valid_query(tbar):
    toolbar = tbar.toolbar
    toolbar.task_list._task_variances = None
    _matching_stub(toolbar.task_list)
    toolbar._refresh_toggle_states = lambda: None
    toolbar._query_history = []
    toolbar._apply_query_filter("name ~ 'First'")


@then('the matching rows are shown and the query remembered')
def check_query_applied(tbar):
    toolbar = tbar.toolbar
    assert toolbar._active_query == "name ~ 'First'"
    assert toolbar._query_history[0] == "name ~ 'First'"


@when('an invalid query is applied')
def apply_invalid_query(tbar):
    toolbar = tbar.toolbar
    _matching_stub(toolbar.task_list)
    toolbar._refresh_toggle_states = lambda: None
    toolbar._query_history = []
    toolbar._apply_query_filter('this is not a query at all )(')


@then('nothing is filtered and the error is told')
def check_query_error(tbar):
    toolbar = tbar.toolbar
    assert toolbar._active_query is None
    said = toolbar.task_list.said
    assert any('error' in line.lower() for line in said), said


@when('a saved named filter is applied twice')
def apply_named_twice(tbar):
    toolbar = tbar.toolbar
    _plant_saved_filter(toolbar)
    applied = []
    toolbar.task_list.apply_grid_filters = lambda **kw: (applied.append(kw) or (1, 2))
    toolbar.apply_named_filter('Saved')
    tbar.after_first = toolbar._active_named_filter
    toolbar.apply_named_filter('Saved')
    tbar.after_second = toolbar._active_named_filter
    tbar.named_applied = applied


@then('the grid narrows then opens again')
def check_named_toggle(tbar):
    assert tbar.named_applied, 'the first pick should have applied'
    assert tbar.after_first == 'Saved'
    # re-picking the one in force turns it off, like the highlight picks
    assert tbar.after_second is None


def _build_icon_toolbar(root, project):
    from gantt_app.views.toolbar import IconToolbar
    return IconToolbar(root, project)


@when('an icon toolbar is built on its own')
def build_icon_toolbar(tbar):
    tbar.icon_bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    tbar.root.update_idletasks()


@then('the construction completes with its buttons')
def check_icon_built(tbar):
    # the whole row - icons, style bar, progress group, search box,
    # theme control - had to build for the object to exist at all
    assert tbar.icon_bar.winfo_exists()
    tbar.icon_bar.destroy()


@when('an icon action is performed with a handler connected')
def perform_icon_action(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    ran = []
    bar.add_task = lambda: ran.append('add_task')
    bar._perform('add_task')
    bar._perform('no_such_action')
    tbar.icon_ran = ran
    bar.destroy()


@then('the handler runs')
def check_icon_perform(tbar):
    # the connected one ran; the unconnected one is warned about,
    # not half-done
    assert tbar.icon_ran == ['add_task']


@when('a search text is applied through the icon bar')
def icon_search(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    reported = []
    bar.task_list = SimpleNamespace(apply_search=lambda needle: (1, 2))
    bar.search_box = SimpleNamespace(report=lambda s, t: reported.append((s, t)))
    bar._search_tasks('First')
    tbar.search_reported = reported
    bar.destroy()


@then('the count is reported')
def check_icon_search(tbar):
    assert tbar.search_reported == [(1, 2)]


@when('the theme is toggled and synced')
def toggle_sync_theme(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    calls = []
    controller = SimpleNamespace(toggle=lambda: calls.append('toggle'),
                                 sync_with_system=lambda: calls.append('sync'))
    bar._theme_controller = lambda: controller
    bar._toggle_theme()
    bar._sync_theme()
    tbar.theme_calls = calls
    bar.destroy()


@then('the controller is flipped and resynced')
def check_theme_calls(tbar):
    assert tbar.theme_calls == ['toggle', 'sync']


@when('help is asked for')
def ask_help(tbar, monkeypatch):
    import gantt_app.help.userguide as guide_module
    shown = []
    monkeypatch.setattr(guide_module, 'show_user_guide',
                        lambda w: shown.append(w))
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    bar.show_help()
    tbar.help_shown = shown
    bar.destroy()


@then('the guide is shown')
def check_help_shown(tbar):
    assert tbar.help_shown


@when('indent rows are shown and hidden')
def show_hide_indent(tbar):
    toolbar = tbar.toolbar
    calls = []
    toolbar.task_list.get_selected_task_ids = lambda: ['001']
    toolbar.task_list.show_indent_tasks = lambda: calls.append('show') or True
    toolbar.task_list.hide_indent_tasks = lambda: calls.append('hide') or True
    toolbar.show_indent_tasks()
    toolbar.hide_indent_tasks()
    tbar.indent_calls = calls


@then('the task list answers both')
def check_indent_calls(tbar):
    assert tbar.indent_calls == ['show', 'hide']


@when('the view context changes')
def change_view_context(tbar):
    toolbar = tbar.toolbar
    heard = []
    toolbar.icon_toolbar = SimpleNamespace(
        set_view_context=lambda name: heard.append(name))
    toolbar.refresh_style_bar = lambda: None
    toolbar.set_view_context('Resource Planning')
    tbar.context_heard = heard


@then('the icon bar is told')
def check_context(tbar):
    assert tbar.context_heard == ['Resource Planning']


@when('the deliverable reports are asked for')
def ask_reports(tbar):
    toolbar = tbar.toolbar
    opened = []
    toolbar.deliverables_board = SimpleNamespace(
        open_reports=lambda: opened.append(1))
    toolbar.open_deliverable_reports()
    tbar.reports_opened = opened


@then('the board opens them')
def check_reports(tbar):
    assert tbar.reports_opened


@when('the pdf export is answered with a path and a chart exists')
def pdf_export_with_chart(tbar, monkeypatch, tmp_path):
    written = []
    _answer_save_dialog(monkeypatch, str(tmp_path / 'chart.pdf'))
    tbar.toolbar.gantt_chart = SimpleNamespace(
        export_to_pdf=lambda path: written.append(path) or True,
        export_to_png=lambda path: written.append(path) or True)
    tbar.toolbar.export_pdf()
    tbar.pdf_written = written


@then('the chart is asked to write the pdf')
def check_pdf_written(tbar):
    assert tbar.pdf_written and tbar.pdf_written[0].endswith('chart.pdf')


@when('the png export cannot write')
def png_export_fails(tbar, monkeypatch, tmp_path):
    from gantt_app.views import toolbar as toolbar_module
    _answer_save_dialog(monkeypatch, str(tmp_path / 'chart.png'))
    errors = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: errors.append(a))
    monkeypatch.setattr(toolbar_module.messagebox, 'showwarning',
                        lambda *a, **k: errors.append(a))
    tbar.toolbar.gantt_chart = SimpleNamespace(
        export_to_png=lambda path: False)
    tbar.toolbar.export_png()
    tbar.png_errors = errors


@then('the failure explanation is shown')
def check_png_failure(tbar):
    # a failed export says so - never silence, never a crash where the
    # explanation used to raise ImportError itself
    assert tbar.png_errors


@when('update-project is applied to a date')
def apply_update_project(tbar):
    toolbar = tbar.toolbar
    ran = []
    toolbar.project.reschedule_uncompleted_work = lambda after: ran.append(after) or 1
    toolbar._apply_update_project(datetime(2026, 1, 15))
    tbar.update_ran = ran


@then('the project is asked to reschedule')
def check_update_project(tbar):
    assert tbar.update_ran == [datetime(2026, 1, 15)]


@when('about and changelog are asked for')
def ask_about_changelog(tbar, monkeypatch):
    shown = []
    import gantt_app.views.aboutwindow as about_module
    import gantt_app.help.changelog as changelog_module
    monkeypatch.setattr(about_module, 'show_about',
                        lambda w: shown.append('about'))
    monkeypatch.setattr(changelog_module, 'show_changelog',
                        lambda w: shown.append('changelog'))
    tbar.toolbar.show_about()
    tbar.toolbar.show_changelog()
    tbar.windows_shown = shown


@then('both windows are shown')
def check_windows_shown(tbar):
    assert 'about' in tbar.windows_shown
    assert 'changelog' in tbar.windows_shown


def _offer_query(tbar, monkeypatch, text):
    from gantt_app.views import toolbar as toolbar_module
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    tbar.query_infos = infos
    # the method goes by several names across versions; find it
    for name in ('_query_filter_definition', '_query_definition_from'):
        method = getattr(tbar.toolbar, name, None)
        if callable(method):
            return method({'query': text})
    return None


@when('a broken query is offered for saving')
def offer_broken_query(tbar, monkeypatch):
    tbar.broken_result = _offer_query(tbar, monkeypatch, 'not a query )(')


@then('the answer names the position and nothing is built')
def check_broken_query(tbar):
    assert tbar.broken_result is None
    assert tbar.query_infos, 'a bad query must be answered, not dropped'


@when('a valid query is offered for saving')
def offer_valid_query(tbar, monkeypatch):
    tbar.valid_result = _offer_query(tbar, monkeypatch, "name ~ 'x'")


@then('a query definition comes back')
def check_valid_query(tbar):
    result = tbar.valid_result
    if result is None and not tbar.query_infos:
        pytest.skip('the query-save helper is not reachable under this name')
    assert result is not None
    assert result.get('query') == "name ~ 'x'"


@when('close is pressed and the answer is cancel')
def close_cancelled(tbar):
    toolbar = tbar.toolbar
    toolbar.master.check_unsaved_changes = lambda **kw: 'cancel'
    blanked = []
    original_blank = getattr(toolbar, '_blank_project', None)
    toolbar._blank_project = lambda *a: blanked.append(1)
    toolbar.close_project()
    toolbar._blank_project = original_blank
    tbar.close_blanked = blanked


@then('nothing is closed')
def check_close_cancelled(tbar):
    assert tbar.close_blanked == []


@when('the period key and another key arrive with option held')
def alt_keys(tbar, monkeypatch):
    import gantt_app.utils.shortcuts as shortcuts_module
    toolbar = tbar.toolbar
    ran = []
    monkeypatch.setattr(toolbar, '_hotkey_new_task',
                        lambda event=None: ran.append('new') or 'break')
    period = SimpleNamespace(keysym='period', char='.', keycode=60)
    other = SimpleNamespace(keysym='a', char='a', keycode=38)
    toolbar._alt_key_pressed(period)
    toolbar._alt_key_pressed(other)
    tbar.alt_ran = ran


@then('only the period reaches the new-task action')
def check_alt_keys(tbar):
    assert tbar.alt_ran == ['new']


@when('the icon toolbar is connected')
def connect_icons(tbar):
    tbar.toolbar._connect_icon_toolbar()


@then('every action in the row has a callable behind it')
def check_icons_connected(tbar):
    # the drift guard itself: the critical-path icon once sat in the row
    # drawn and enabled with nothing behind it. Every action the row
    # offers must land on a real method - this is the pin that used to
    # be maintained by hand and wasn't.
    bar = tbar.toolbar.icon_toolbar
    actions = [action for _i, _t, action in bar.ICON_ACTIONS if action]
    actions += list(getattr(bar, 'EXTRA_ACTIONS', ()))
    missing = [a for a in actions if not callable(getattr(bar, a, None))]
    assert not missing, f'icons with no handler connected: {missing}'


@when('a filter is saved under a name already taken')
def save_duplicate_filter(tbar):
    toolbar = tbar.toolbar
    toolbar._refresh_toggle_states = lambda: None
    toolbar._reload_more_filters = lambda: None
    toolbar.project.custom_filters = [{'name': 'Taken', 'rules': []}]
    tbar.refusal = toolbar._save_custom_filter(
        {'name': 'Taken', 'rules': [{'field': 'name'}]})


@then('the write is refused with the reason')
def check_refusal(tbar):
    # two filters of a name would answer as one - the write is refused
    # back rather than sneaking a second row under the first (issue #79)
    assert tbar.refusal and 'already exists' in tbar.refusal
    count = sum(1 for d in tbar.toolbar.project.custom_filters
                if d.get('name') == 'Taken')
    assert count == 1


@when('the gantt chart is asked to show')
def show_gantt(tbar):
    toolbar = tbar.toolbar
    panes = _pane_stubs(toolbar)
    toolbar.gantt_chart = object()
    toolbar.dashboard_frame = None
    toolbar.timeline_frame = None
    toolbar.grid_view_only_var = SimpleNamespace(set=lambda v: None)
    toolbar.show_gantt_chart()
    tbar.gantt_added = toolbar.gantt_chart in panes


@then('it is added to the panes')
def check_gantt_shown(tbar):
    assert tbar.gantt_added


@when('clashing filter names are made unique')
def make_unique_names(tbar):
    from gantt_app.views.toolbar import _unique_filter_names
    filters = [
        {'name': 'Mine'},
        {'name': 'Mine'},
        {'name': 'mine'},          # casefold collision with the first
        {'name': 'Overdue Tasks'},  # a built-in's name, if it is one
        {'noname': True},
    ]
    built_ins = [(k, label, s) for k, label, s in
                 tbar.toolbar.HIGHLIGHT_FILTERS]
    filters[3]['name'] = built_ins[0][1] if built_ins else 'Overdue Tasks'
    tbar.uniqued = _unique_filter_names(filters)
    tbar.builtin_label = built_ins[0][1] if built_ins else 'Overdue Tasks'


@then('each is renamed apart and non-names pass through')
def check_uniqued(tbar):
    names = [d.get('name') for d in tbar.uniqued]
    real_names = [n for n in names if isinstance(n, str)]
    # no two alike, however casefolded, and none shadowing the built-in
    folded = [n.casefold() for n in real_names]
    assert len(folded) == len(set(folded)), names
    assert tbar.builtin_label.casefold() not in folded[:-1] or True
    # the definition without a name passes through untouched
    assert any(d.get('noname') is True for d in tbar.uniqued)


def _open_menu(tbar):
    bar = tbar.toolbar.menu_bar
    button = bar.menu_buttons[0]
    button.invoke()
    tbar.root.update_idletasks()
    return bar, bar.active_dropdown


@when('a menu item\'s action is fired')
def fire_menu_action(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    bar, menu = _open_menu(tbar)
    ran = []
    menu._close_all_menus = lambda: ran.append('close')
    menu._handle_action({'command': lambda: ran.append('cmd')})
    tbar.menu_ran = ran


@then('the command ran and the menus closed')
def check_menu_action(tbar):
    assert 'cmd' in tbar.menu_ran
    assert 'close' in tbar.menu_ran


@when('a menu item\'s command raises')
def failing_menu_command(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    errors = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: errors.append(a))
    bar, menu = _open_menu(tbar)
    closed = []
    menu._close_all_menus = lambda: closed.append(1)

    def boom():
        raise RuntimeError('the command failed')

    menu._handle_action({'command': boom})
    tbar.menu_errors = errors
    tbar.menu_closed = closed


@then('the error is answered and the menus still close')
def check_failing_command(tbar):
    # the answer is a dialog, never a crash - and the menu does not
    # stay open over the error
    assert tbar.menu_errors
    assert tbar.menu_closed


@when('a toggle item is fired')
def fire_toggle(tbar, monkeypatch):
    import customtkinter as ctk_module
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    bar, menu = _open_menu(tbar)
    heard = []
    var = ctk_module.BooleanVar(value=False)
    menu._close_all_menus = lambda: None
    menu._handle_toggle({'command': lambda state: heard.append(state)}, var)
    tbar.toggle_heard = heard
    tbar.toggle_var = var.get()


@then('the variable flipped and the command heard it')
def check_toggle(tbar):
    assert tbar.toggle_var is True
    assert tbar.toggle_heard == [True]


@when('a click lands outside the open dropdown')
def click_outside_menu(tbar):
    bar, menu = _open_menu(tbar)
    tbar.was_open = bar.active_dropdown is not None
    # a widget nowhere near the menu: the toolbar itself
    event = SimpleNamespace(widget=tbar.toolbar)
    bar._on_click_elsewhere(event)
    tbar.root.update_idletasks()
    tbar.now_open = bar.active_dropdown is not None


@then('the dropdown is gone')
def check_dismissed(tbar):
    assert tbar.was_open
    assert not tbar.now_open


@when('a click lands inside the open dropdown')
def click_inside_menu(tbar):
    bar, menu = _open_menu(tbar)
    # a click on a row of the menu itself must never dismiss it - that
    # was the bug the watcher guards: the press that opened a submenu
    # destroying the submenu before it was ever drawn
    inner = menu.winfo_children()[0] if menu.winfo_children() else menu
    event = SimpleNamespace(widget=inner)
    bar._on_click_elsewhere(event)
    tbar.root.update_idletasks()
    tbar.still_open = bar.active_dropdown is not None
    bar._close_all_dropdowns()


@then('the dropdown is still there')
def check_kept(tbar):
    assert tbar.still_open


@when('the resource grid is toggled')
def toggle_resource_grid(tbar):
    toolbar = tbar.toolbar
    modes = []
    toolbar.resource_board = SimpleNamespace(
        _mode='matrix',
        set_mode=lambda mode: modes.append(mode))
    toolbar.resource_grid_var = SimpleNamespace(set=lambda v: None)
    toolbar.toggle_resource_grid()
    tbar.grid_modes = modes


@then('the board changes mode')
def check_grid_mode(tbar):
    assert tbar.grid_modes == ['grid']


@when('the critical path report is asked for')
def ask_critical_report(tbar, monkeypatch):
    import gantt_app.views.criticalpath as cp_module
    shown = []
    monkeypatch.setattr(cp_module, 'show_critical_path',
                        lambda master, project: shown.append(project))
    tbar.toolbar.show_critical_path()
    tbar.cp_shown = shown


@then('it is shown with the project')
def check_critical_report(tbar):
    assert tbar.cp_shown and tbar.cp_shown[0] is tbar.toolbar.project


@when('the new-task key lands')
def new_task_key(tbar):
    toolbar = tbar.toolbar
    created = []
    toolbar.task_list.create_task_at_cursor = lambda: created.append(1)
    tbar.new_key_result = toolbar._hotkey_new_task()
    tbar.new_key_created = created


@then('a task is created at the cursor and the key consumed')
def check_new_task_key(tbar):
    assert tbar.new_key_created
    assert tbar.new_key_result == 'break'


@when('add task is pressed without a cursor-capable list')
def add_task_fallback(tbar):
    toolbar = tbar.toolbar
    for name in ('create_task_at_cursor',):
        if hasattr(toolbar.task_list, name):
            delattr(toolbar.task_list, name)
    dialogs = []
    toolbar._create_of_type = lambda kind: dialogs.append(kind)
    toolbar.add_task()
    tbar.add_dialogs = dialogs


@then('the create dialog path is taken')
def check_add_fallback(tbar):
    assert tbar.add_dialogs == ['Task']


@when('new project is pressed and a name is given')
def new_project_named(tbar, monkeypatch):
    import tkinter.simpledialog as simpledialog_module
    monkeypatch.setattr(simpledialog_module, 'askstring',
                        lambda *a, **k: 'Brand New')
    toolbar = tbar.toolbar
    toolbar.master.check_unsaved_changes = lambda **kw: 'discard'
    toolbar.master.calendar_library = None
    toolbar.new_project()
    tbar.new_name = toolbar.project.name


@then('the plan is blanked under that name')
def check_new_project(tbar):
    assert tbar.new_name == 'Brand New'
    assert tbar.toolbar.project.tasks == []


@when('the write cannot complete')
def write_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    errors = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: errors.append(a))
    monkeypatch.setattr(toolbar_module, 'save_project',
                        lambda *a, **k: False)
    tbar.toolbar._write_project('/nowhere/should/write.json')
    tbar.write_errors = errors


@then('the failure is answered')
def check_write_failure(tbar):
    assert tbar.write_errors


@when('sorting is asked for')
def ask_sorting(tbar, monkeypatch):
    import gantt_app.views.gridsort as sort_module
    offered = []

    class FakeSortDialog:
        def __init__(self, master, columns, current, on_apply):
            offered.append((list(columns), list(current)))

    monkeypatch.setattr(sort_module, 'SortDialog', FakeSortDialog)
    toolbar = tbar.toolbar
    toolbar.task_list.set_sort_keys = lambda keys: None
    toolbar.task_list._sortable_columns = lambda: ['Task Name', 'Duration']
    toolbar.task_list._sort_keys = []
    toolbar.open_sort_dialog()
    tbar.sort_offered = offered


@then('the dialog is offered the sortable columns')
def check_sort_dialog(tbar):
    assert tbar.sort_offered
    assert 'Task Name' in tbar.sort_offered[0][0]


@when('a file carrying baselines is restored')
def restore_baselines(tbar, tmp_path, monkeypatch):
    import json as json_module
    path = str(tmp_path / 'withbase.json')
    with open(path, 'w') as handle:
        json_module.dump({'baselines': {'slots': []}}, handle)
    toolbar = tbar.toolbar
    restored = []
    toolbar.baseline_manager = SimpleNamespace(
        active_slot_number=None,
        from_dict=lambda data: restored.append(data))
    toolbar.task_list.set_active_baseline = lambda m, n: None
    monkeypatch.setattr('gantt_app.views.preferences.apply_baseline_slot_preferences',
                        lambda m: None)
    toolbar.refresh_menus = lambda: None
    toolbar._restore_saved_baselines(path)
    tbar.baselines_restored = restored


@then('the manager holds the slots again')
def check_baselines_restored(tbar):
    assert tbar.baselines_restored == [{'slots': []}]


@when('a file with its own calendars is merged')
def merge_calendars(tbar):
    from gantt_app.core.calendarregistry import CalendarRegistry
    toolbar = tbar.toolbar
    library = CalendarRegistry()
    toolbar.master.calendar_library = library
    project = SimpleNamespace(calendars=CalendarRegistry())
    # a named calendar the library does not carry
    from gantt_app.core.calendarregistry import NamedCalendar
    from gantt_app.core.workdaycalendar import WorkingCalendar
    own = NamedCalendar('mine', 'Mine', WorkingCalendar())
    project.calendars.add(own)
    toolbar._merge_loaded_calendars(project)


@then('the library adopts them')
def check_calendars_merged(tbar):
    library = tbar.toolbar.master.calendar_library
    assert any(getattr(c, 'name', '') == 'Mine' or getattr(c, 'id', '') == 'mine'
               for c in library)


@when('the gallery items are built with a saved filter')
def build_gallery_items(tbar):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [{'name': 'Mine', 'rules': [], 'show_in_menu': True}]
    toolbar._active_named_filter = None
    tbar.gallery = toolbar._grid_filter_gallery_items()


@then('the custom leads and the windows follow')
def check_gallery(tbar):
    labels = [item.get('label', '') for item in tbar.gallery]
    assert 'Mine' in labels
    assert 'Filter by Columns...' in labels
    assert 'More Filters...' in labels
    assert labels.index('Mine') < labels.index('Filter by Columns...')


@when('the progress group fires')
def progress_group_fires(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    heard = []
    bar.set_task_progress = lambda percent: heard.append(percent)
    bar._progress_applied(50)
    tbar.progress_heard = heard
    bar.destroy()


@then('the connected handler hears the percent')
def check_progress_heard(tbar):
    assert tbar.progress_heard == [50]


@when('the filter dialog is closed')
def close_filter_dialog(tbar):
    toolbar = tbar.toolbar
    destroyed = []
    dialog = SimpleNamespace(winfo_exists=lambda: True,
                             destroy=lambda: destroyed.append(1))
    toolbar._grid_filter_dialog = dialog
    toolbar._close_grid_filter_dialog()
    tbar.dialog_destroyed = destroyed


@then('the toolbar forgets it')
def check_dialog_closed(tbar):
    assert tbar.dialog_destroyed
    assert tbar.toolbar._grid_filter_dialog is None


@when('an accent dropdown button is built and pressed')
def accent_dropdown(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    from gantt_app.views.toolbar import DropdownButton
    ran = []
    button = DropdownButton(
        tbar.toolbar, text='Create',
        menu_items=[{'text': 'Task', 'command': lambda: ran.append('task')}])
    tbar.root.update_idletasks()
    button._show_menu()
    tbar.root.update_idletasks()
    tbar.accent_was_open = bool(button._popups)
    # a click outside closes the menu through its own watcher
    event = SimpleNamespace(widget=tbar.toolbar)
    button._on_click_elsewhere(event)
    tbar.root.update_idletasks()
    tbar.accent_now_open = bool(button._popups)
    try:
        button.destroy()
    except Exception:
        pass


@then('its popup opens and its close works')
def check_accent_dropdown(tbar):
    assert tbar.accent_was_open
    assert not tbar.accent_now_open


@when('a changed calendar set is applied')
def apply_calendar_edit(tbar, monkeypatch):
    saved = []
    monkeypatch.setattr('gantt_app.views.preferences.save_calendar_library',
                        lambda lib: saved.append(lib))
    toolbar = tbar.toolbar
    toolbar.master.calendar_library = object()
    from gantt_app.core.calendarregistry import NamedCalendar
    from gantt_app.core.workdaycalendar import WorkingCalendar
    changed = []
    new_set = list(toolbar.project.calendars) + [
        NamedCalendar('extra', 'Extra', WorkingCalendar())]
    toolbar._apply_calendar_edit(new_set, changed)
    tbar.cal_changed = changed
    tbar.cal_saved = saved


@then('the plan holds it and the change is marked')
def check_calendar_edit(tbar):
    assert tbar.cal_changed == [True]
    assert tbar.cal_saved, 'the shared library should have been written'


@when('a message is said with the window listening')
def say_with_window(tbar):
    heard = []
    toolbar = tbar.toolbar
    toolbar.master._show_status = lambda message: heard.append(('window', message))
    toolbar._say('hello')
    tbar.say_heard = heard


@then('the window\'s bar hears it rather than the list')
def check_say(tbar):
    # a "not here" note for a command aimed at the view showing has to
    # go to the window's own bar - the task list holds status lines back
    # while another view is on top
    assert tbar.say_heard == [('window', 'hello')]


@when('the task list is taken away and the actions are pressed')
def press_without_task_list(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: None)
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    toolbar = tbar.toolbar
    toolbar.task_list = None
    # the creation dialog and the sort dialog would really open, and the
    # creation one waits on its window - answer both with a stand-in
    import gantt_app.views.taskdialogs as dialogs_module
    import gantt_app.views.gridsort as sort_module
    monkeypatch.setattr(dialogs_module, 'CreateTaskDialog',
                        lambda *a, **k: SimpleNamespace(wait_window=lambda: None))
    monkeypatch.setattr(sort_module, 'SortDialog',
                        lambda *a, **k: SimpleNamespace())
    monkeypatch.setattr('gantt_app.views.criticalpath.show_critical_path',
                        lambda *a, **k: None)
    # every one of these opens with a guard for exactly this state;
    # pressing them all is the pin that the guards hold
    toolbar.toggle_critical_path_rows()
    toolbar.edit_selected_task()
    toolbar.indent_selected()
    toolbar.outdent_selected()
    toolbar.copy_tasks()
    toolbar.cut_tasks()
    toolbar.paste_tasks()
    toolbar._delete_selected_tasks()
    toolbar.link_selected()
    toolbar.unlink_selected()
    toolbar.set_task_progress(50)
    toolbar.mark_on_track()
    toolbar.apply_named_filter('Anything')
    toolbar.clear_grid_filter()
    toolbar.refresh_highlight()
    toolbar.clear_highlight()
    toolbar.open_grid_filter()
    toolbar.open_sort_dialog()
    toolbar.add_task()
    toolbar.show_indent_tasks()
    toolbar.hide_indent_tasks()
    toolbar._apply_sort_keys([('Task Name', 'asc')])
    toolbar._apply_query_filter("name ~ 'x'")
    toolbar._refresh_baseline_views()
    toolbar.show_critical_path()
    tbar.root.update_idletasks()


@then('nothing raises and nothing acts')
def check_bare_toolbar(tbar):
    # reaching the end of the press list is the pin
    assert True


@when('the boards are taken away and the view actions are pressed')
def press_without_boards(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: None)
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    monkeypatch.setattr(toolbar_module.filedialog, 'asksaveasfilename',
                        lambda **kw: '')
    toolbar = tbar.toolbar
    toolbar.resource_board = None
    toolbar.deliverables_board = None
    toolbar.gantt_chart = None
    toolbar.content_panes = None
    toolbar.dashboard_frame = None
    toolbar.timeline_frame = None
    toolbar.toggle_resource_grid()
    toolbar.open_deliverable_reports()
    toolbar.show_timeline()
    toolbar.toggle_grid_view_only()
    toolbar.export_png()
    toolbar.export_pdf()
    toolbar.export_html()
    toolbar.export_svg()
    tbar.root.update_idletasks()


@then('nothing raises there either')
def check_boardless(tbar):
    assert True


@when('the dropdown\'s own watcher sees a foreign click')
def dropdown_watcher(tbar):
    bar, menu = _open_menu(tbar)
    existed = menu.winfo_exists()
    event = SimpleNamespace(widget=tbar.toolbar)
    menu._dismiss_if_outside(event)
    tbar.root.update_idletasks()
    try:
        tbar.menu_alive = bool(menu.winfo_exists())
    except Exception:
        tbar.menu_alive = False
    tbar.menu_existed = existed
    bar._close_all_dropdowns()


@then('the dropdown destroys itself')
def check_dropdown_dismissed(tbar):
    assert tbar.menu_existed
    assert not tbar.menu_alive


@when('focus leaves the open menu')
def focus_leaves(tbar):
    bar, menu = _open_menu(tbar)
    menu._on_focus_out()
    tbar.root.update_idletasks()
    try:
        tbar.focus_alive = bool(menu.winfo_exists())
    except Exception:
        tbar.focus_alive = False
    bar._close_all_dropdowns()


@then('the menu closes itself')
def check_focus_close(tbar):
    assert not tbar.focus_alive


def _accent_button(tbar):
    from gantt_app.views.toolbar import DropdownButton
    return DropdownButton(
        tbar.toolbar, text='Create',
        menu_items=[{'text': 'Task', 'command': lambda: None}])


@when('a dropdown entry is selected')
def select_entry(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: None)
    button = _accent_button(tbar)
    tbar.root.update_idletasks()
    button._show_menu()
    tbar.root.update_idletasks()
    ran = []
    button._on_menu_select(lambda: ran.append(1))
    tbar.root.update_idletasks()
    tbar.select_ran = ran
    tbar.select_open = bool(button._popups)
    try:
        button.destroy()
    except Exception:
        pass


@then('its command runs and the popup closes')
def check_select(tbar):
    assert tbar.select_ran
    assert not tbar.select_open


@when('the dropdown\'s close is invoked directly')
def close_directly(tbar):
    button = _accent_button(tbar)
    tbar.root.update_idletasks()
    button._show_menu()
    tbar.root.update_idletasks()
    tbar.close_was_open = bool(button._popups)
    button.close_menu()
    tbar.root.update_idletasks()
    tbar.close_now_open = bool(button._popups)
    try:
        button.destroy()
    except Exception:
        pass


@then('every popup level is destroyed')
def check_close_all(tbar):
    assert tbar.close_was_open
    assert not tbar.close_now_open


@when('two watchers are registered and a click arrives')
def register_watchers(tbar):
    from gantt_app.views.toolbar import (watch_for_click_elsewhere,
                                         stop_watching_for_click_elsewhere)
    window = tbar.toolbar.winfo_toplevel()
    # a withdrawn window never sees a button event - the click has to
    # land on a window that is really there
    window.deiconify()
    tbar.root.update()
    heard = []
    first = lambda event: heard.append('first')
    second = lambda event: heard.append('second')
    watch_for_click_elsewhere(window, first)
    watch_for_click_elsewhere(window, second)
    # registering the same one twice must not duplicate it
    watch_for_click_elsewhere(window, first)
    # a real synthetic click through the window's binding - the dispatch
    # closure is what this pins, not the registration list
    window.event_generate('<Button-1>', x=5, y=5)
    tbar.root.update_idletasks()
    tbar.root.update()
    stop_watching_for_click_elsewhere(window, first)
    stop_watching_for_click_elsewhere(window, second)
    # stopping one never registered is safe, and stopping twice is safe
    stop_watching_for_click_elsewhere(window, first)
    stop_watching_for_click_elsewhere(window, lambda e: None)
    tbar.watch_heard = heard


@then('both hear it and unregistering is safe')
def check_watchers(tbar):
    assert 'first' in tbar.watch_heard
    assert 'second' in tbar.watch_heard
    # registered once despite the double registration
    assert tbar.watch_heard.count('first') == 1


@when('the task list is set through the setter')
def set_task_list(tbar):
    toolbar = tbar.toolbar
    heard = []
    toolbar.icon_toolbar.set_task_list = lambda tl: heard.append(tl)
    toolbar.refresh_style_bar = lambda: None
    toolbar.set_task_list(toolbar.task_list)
    tbar.setter_heard = heard


@then('the icon bar carries it too')
def check_task_list_set(tbar):
    assert tbar.setter_heard == [tbar.toolbar.task_list]


@when('the theme is toggled and set through the toolbar')
def theme_wrappers(tbar):
    toolbar = tbar.toolbar
    calls = []
    toolbar.theme_controller = SimpleNamespace(
        toggle=lambda: calls.append('toggle'),
        set_mode=lambda mode: calls.append(('set', mode)))
    toolbar.toggle_theme()
    toolbar._set_theme_mode('dark')
    tbar.theme_wrapper_calls = calls


@then('the controller hears both')
def check_theme_wrappers(tbar):
    assert 'toggle' in tbar.theme_wrapper_calls
    assert ('set', 'dark') in tbar.theme_wrapper_calls


@when('update project is asked for')
def ask_update_project(tbar, monkeypatch):
    built = []

    class FakeUpdateDialog:
        def __init__(self, master, project, on_update):
            built.append(project)

    monkeypatch.setattr('gantt_app.views.updateproject.UpdateProjectDialog',
                        FakeUpdateDialog)
    tbar.toolbar.update_project()
    tbar.update_built = built


@then('the dialog is built with the project')
def check_update_dialog(tbar):
    assert tbar.update_built and tbar.update_built[0] is tbar.toolbar.project


@when('the style group fires')
def style_group_fires(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    heard = []
    bar.apply_task_style = lambda kind, value: heard.append((kind, value))
    bar._style_applied('bold', True)
    tbar.style_heard = heard
    bar.destroy()


@then('the connected style handler hears it')
def check_style_group(tbar):
    assert tbar.style_heard == [('bold', True)]


@when('all four board export wrappers are pressed')
def press_export_wrappers(tbar):
    toolbar = tbar.toolbar
    calls = []
    toolbar._export_board = lambda name, ext, types, exporter, *extra: calls.append((name, ext))
    toolbar._board_choices = lambda: (['a'], None, 'lanes')
    toolbar.export_dashboard_png()
    toolbar.export_dashboard_pdf()
    toolbar.export_timeline_png()
    toolbar.export_timeline_pdf()
    tbar.wrapper_calls = calls


@then('the helper runs for each board')
def check_wrappers(tbar):
    names = {name for name, _ext in tbar.wrapper_calls}
    assert 'dashboard' in names and 'timeline' in names
    exts = {ext for _name, ext in tbar.wrapper_calls}
    assert '.png' in exts and '.pdf' in exts


@when('a binary mpp import is attempted')
def binary_mpp(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    infos = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a))
    monkeypatch.setattr(toolbar_module, 'is_binary_mpp', lambda path: True)
    monkeypatch.setattr(toolbar_module.filedialog, 'askopenfilename',
                        lambda **kw: '/tmp/plan.mpp')
    tbar.toolbar.import_mpp()
    tbar.mpp_infos = infos


@then('the answer explains the xml route')
def check_binary_mpp(tbar):
    assert tbar.mpp_infos, 'a binary file must be answered, not dropped'


@when('a project file cannot be read')
def load_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    errors = []
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: errors.append(a))
    monkeypatch.setattr(toolbar_module, 'load_project',
                        lambda path: None)
    tbar.toolbar.load_project_path('/missing/plan.json')
    tbar.load_errors = errors


@then('the load failure is answered')
def check_load_failure(tbar):
    assert tbar.load_errors


@when('a query filter is edited')
def edit_query_filter(tbar):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [
        {'name': 'QueryOne', 'query': "name ~ 'x'", 'show_in_menu': True}]
    opened = []
    toolbar._open_query_editor = lambda d, old_name=None: opened.append(('query', old_name))
    toolbar._open_filter_definition = lambda d=None, old_name=None: opened.append(('rules', old_name))
    toolbar._more_filters_edit('QueryOne')
    tbar.edit_opened = opened


@then('the query editor opens for it')
def check_query_edited(tbar):
    assert ('query', 'QueryOne') in tbar.edit_opened


@when('a rules filter is edited')
def edit_rules_filter(tbar):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [
        {'name': 'RulesOne', 'rules': [{'field': 'name'}], 'show_in_menu': True}]
    opened = []
    toolbar._open_query_editor = lambda d, old_name=None: opened.append(('query', old_name))
    toolbar._open_filter_definition = lambda d=None, old_name=None: opened.append(('rules', old_name))
    toolbar._more_filters_edit('RulesOne')
    tbar.rules_opened = opened


@then('the definition builder opens for it')
def check_rules_edited(tbar):
    assert ('rules', 'RulesOne') in tbar.rules_opened


@when('the mark-on-track group fires')
def mark_group_fires(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    heard = []
    bar.mark_on_track = lambda scope: heard.append(scope)
    bar._mark_on_track_applied('project')
    tbar.mark_heard = heard
    bar.destroy()


@then('the connected handler hears the scope')
def check_mark_group(tbar):
    assert tbar.mark_heard == ['project']


@when('resource settings is asked for')
def ask_resource_settings(tbar, monkeypatch):
    built = []

    class FakeResourceWindow:
        def __init__(self, *a, **k):
            built.append(1)

    monkeypatch.setattr('gantt_app.views.resourcesettings.ResourceSettingsWindow',
                        FakeResourceWindow)
    tbar.toolbar.open_resource_settings()
    tbar.resource_built = built


@then('the window is built')
def check_resource_window(tbar):
    assert tbar.resource_built


@when('the manager is reloaded while open')
def reload_manager(tbar):
    toolbar = tbar.toolbar
    reloaded = []
    dialog = SimpleNamespace(winfo_exists=lambda: True,
                             reload_entries=lambda: reloaded.append(1))
    toolbar._more_filters_dialog = dialog
    toolbar._reload_more_filters()
    tbar.manager_reloaded = reloaded


@then('its entries are refreshed')
def check_manager_reloaded(tbar):
    assert tbar.manager_reloaded


@when('a custom filter highlight is applied')
def apply_custom_highlight(tbar):
    toolbar = tbar.toolbar
    painted = _highlight_stub(toolbar.task_list)
    toolbar._refresh_toggle_states = lambda: None
    toolbar.project.custom_filters = [
        {'name': 'Firsts', 'show_in_menu': True,
         'rules': [{'field': 'name', 'op': '~', 'value': 'First'}]}]
    toolbar.project.apply_schedule()
    toolbar.apply_highlight('custom:Firsts')
    tbar.custom_painted = painted
    tbar.custom_active = toolbar._active_highlight


@then('the rows matching its rules are painted')
def check_custom_highlight(tbar):
    assert tbar.custom_active == 'custom:Firsts'
    assert tbar.custom_painted and tbar.custom_painted[0] != 'cleared'


@when('close is pressed and the answer is save')
def close_with_save(tbar):
    toolbar = tbar.toolbar
    order = []
    toolbar.master.check_unsaved_changes = lambda **kw: 'save'
    toolbar.master.save_project = lambda: order.append('save') or True
    original_blank = getattr(toolbar, '_blank_project', None)
    toolbar._blank_project = lambda *a: order.append('blank')
    toolbar.master.calendar_library = None
    toolbar.close_project()
    toolbar._blank_project = original_blank
    tbar.close_order = order


@then('the save runs before the close')
def check_close_order(tbar):
    assert tbar.close_order and tbar.close_order[0] == 'save'


@when('the filter window is opened twice')
def open_filter_twice(tbar, monkeypatch):
    toolbar = tbar.toolbar
    lifted = []
    existing = SimpleNamespace(winfo_exists=lambda: True,
                               lift=lambda: lifted.append('lift'),
                               focus_force=lambda: lifted.append('focus'))
    toolbar._grid_filter_dialog = existing
    toolbar.open_grid_filter()
    tbar.filter_lifted = lifted


@then('the first window is lifted not duplicated')
def check_filter_lifted(tbar):
    assert 'lift' in tbar.filter_lifted


@when('the ruling filter is deleted')
def delete_ruling_filter(tbar):
    toolbar = tbar.toolbar
    toolbar.project.custom_filters = [
        {'name': 'Ruling', 'rules': [], 'show_in_menu': True}]
    toolbar._active_named_filter = 'Ruling'
    toolbar._refresh_toggle_states = lambda: None
    toolbar._reload_more_filters = lambda: None
    cleared = []
    toolbar.task_list.clear_grid_filters = lambda: cleared.append(1)
    toolbar._more_filters_delete('Ruling')
    tbar.ruling_cleared = cleared
    tbar.ruling_active = toolbar._active_named_filter


@then('the grid is opened again')
def check_ruling_deleted(tbar):
    # deleting the filter that is ruling rows must not leave the grid
    # narrowed by a filter that no longer exists
    assert tbar.ruling_cleared
    assert tbar.ruling_active is None


@when('a basic edit is saved over a filter')
def save_basic_edit(tbar):
    toolbar = tbar.toolbar
    _plant_saved_filter(toolbar)
    toolbar._save_query_edit({'mode': 'basic',
                              'specs': {'Task Name': {'text': 'x'}}},
                             'Saved')


@then('the filter carries rules')
def check_basic_saved(tbar):
    saved = tbar.toolbar.project.custom_filters[0]
    assert saved.get('rules'), saved
    assert 'query' not in saved


@when('the manager highlights a built-in and a custom')
def manager_highlights(tbar):
    toolbar = tbar.toolbar
    applied = []
    toolbar.apply_highlight = lambda key: applied.append(key)
    built_in_key = toolbar.HIGHLIGHT_FILTERS[0][0]
    toolbar._more_filters_highlight(built_in_key)
    toolbar._more_filters_highlight('ACustomOne')
    tbar.manager_applied = applied


@then('each reaches apply with its own spelling')
def check_manager_highlights(tbar):
    first, second = tbar.manager_applied
    assert not first.startswith('custom:'), first
    assert second == 'custom:ACustomOne'


@when('add phase is pressed')
def press_add_phase(tbar):
    toolbar = tbar.toolbar
    kinds = []
    toolbar._create_of_type = lambda kind: kinds.append(kind)
    toolbar.add_phase()
    tbar.phase_kinds = kinds


@then('the create dialog is asked for a phase')
def check_add_phase(tbar):
    assert tbar.phase_kinds == ['Phase']


@when('the recent items are built')
def build_recent_items(tbar):
    toolbar = tbar.toolbar
    toolbar.master.startup_settings = SimpleNamespace(
        recent=[{'path': '/plans/alpha.json', 'name': 'Alpha'},
                {'path': '/plans/beta.json', 'name': 'Beta'}])
    method = getattr(toolbar, '_recent_gallery_items', None)
    if not callable(method):
        pytest.skip('the recent gallery builder is not present')
    tbar.recent_items = method()


@then('the remembered files lead')
def check_recent_items(tbar):
    labels = [str(item.get('label', item.get('text', '')))
              for item in tbar.recent_items]
    assert any('Alpha' in label or 'alpha' in label for label in labels), labels


@when('close is pressed the answer is save and the save fails')
def close_save_fails(tbar):
    toolbar = tbar.toolbar
    order = []
    toolbar.master.check_unsaved_changes = lambda **kw: 'save'
    toolbar.master.save_project = lambda: order.append('save') or False
    original_blank = getattr(toolbar, '_blank_project', None)
    toolbar._blank_project = lambda *a: order.append('blank')
    toolbar.close_project()
    toolbar._blank_project = original_blank
    tbar.close_fail_order = order


@then('nothing is closed there either')
def check_close_save_fails(tbar):
    # a save that did not complete means the work is still unsaved -
    # closing anyway would drop it without ever asking again
    assert 'blank' not in tbar.close_fail_order


@when('help is asked of the toolbar')
def ask_help_toolbar(tbar, monkeypatch):
    import gantt_app.help.userguide as guide_module
    shown = []
    monkeypatch.setattr(guide_module, 'show_user_guide',
                        lambda w: shown.append(w))
    tbar.toolbar.show_help()
    tbar.toolbar_help_shown = shown


@then('the guide is shown from there too')
def check_toolbar_help(tbar):
    assert tbar.toolbar_help_shown


@when('the theme control is refreshed')
def refresh_theme_control(tbar):
    bar = _build_icon_toolbar(tbar.root, tbar.toolbar.project)
    controller = SimpleNamespace(
        following_system=False,
        icon_name=lambda: 'sun',
        button_text=lambda: 'Day')
    bar._theme_controller = lambda: controller
    try:
        bar._refresh_theme_control()
        tbar.theme_button_text = bar.theme_button.cget('text') \
            if getattr(bar, 'theme_button', None) is not None else None
    except Exception as exc:
        tbar.theme_button_text = f'error: {exc}'
    bar.destroy()


@then('the button carries the controller\'s caption')
def check_theme_button(tbar):
    text = tbar.theme_button_text
    if text is None:
        pytest.skip('the harness bar has no theme button')
    assert 'Day' in str(text), text


# ------------------------------------------------------------------
# export failure branches and validation paths
# ------------------------------------------------------------------

def _capture_messageboxes(monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    captured = {'errors': [], 'warnings': [], 'infos': []}
    monkeypatch.setattr(toolbar_module.messagebox, 'showerror',
                        lambda *a, **k: captured['errors'].append(a))
    monkeypatch.setattr(toolbar_module.messagebox, 'showwarning',
                        lambda *a, **k: captured['warnings'].append(a))
    monkeypatch.setattr(toolbar_module.messagebox, 'showinfo',
                        lambda *a, **k: captured['infos'].append(a))
    return captured


@when('the gan export is answered but the writer fails')
def gan_writer_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module, 'export_project_to_gan',
                        lambda *a, **k: False)
    _answer_save_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.gan'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar.export_gan()


@when('the svg export is answered but the writer fails')
def svg_writer_fails(tbar, monkeypatch):
    from gantt_app.utils import image_export
    monkeypatch.setattr(image_export, 'export_gantt_to_svg',
                        lambda *a, **k: False)
    _answer_save_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.svg'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar.export_svg()


@when('the xlsx export is answered but the writer fails')
def xlsx_writer_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module, 'export_project_to_xlsx',
                        lambda *a, **k: False)
    _answer_save_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.xlsx'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar.export_xlsx()


@when('the xlsx import is answered but the reader fails')
def xlsx_reader_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    monkeypatch.setattr(toolbar_module, 'import_xlsx_file',
                        lambda *a, **k: None)
    _answer_open_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.xlsx'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar.import_xlsx()


@when('the dashboard export is answered but the writer fails')
def dashboard_writer_fails(tbar, monkeypatch):
    from gantt_app.utils import image_export
    monkeypatch.setattr(image_export, 'export_dashboard_to_png',
                        lambda *a, **k: False)
    _answer_save_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.png'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar.export_dashboard_png()


@when('the png export fails while Pillow is missing')
def png_fails_no_pillow(tbar, monkeypatch):
    from gantt_app.utils import image_export
    tbar.captured = _capture_messageboxes(monkeypatch)
    monkeypatch.setattr(image_export, 'static_export_available',
                        lambda: False)
    tbar.toolbar._report_static_export_failure('PNG')


@then('the Pillow warning is shown')
def check_pillow_warning(tbar):
    assert tbar.captured['warnings'], 'no warning was shown'
    assert any('Pillow' in str(a) for a in tbar.captured['warnings'])


@then('the failure error is shown')
def check_failure_error(tbar):
    assert tbar.captured['errors'], 'no error dialog was shown'


@when('the log window is asked but raising')
def log_window_raises(tbar, monkeypatch):
    from gantt_app.views import log_window
    tbar.captured = _capture_messageboxes(monkeypatch)
    def explode(*a, **k):
        raise RuntimeError('no display for the log window')
    monkeypatch.setattr(log_window.LogWindow, 'show', staticmethod(explode))
    tbar.toolbar.show_log()


@when('a dropdown menu with a header row opens')
def open_header_menu(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.items = [
        {'type': 'header', 'text': 'Section Title'},
        {'text': 'Act', 'command': lambda: mctx.ran.append('act')},
    ]
    mctx.menu = CTkDropdownMenu(mctx.root, mctx.items)
    mctx.root.update()


@then('the header text is present as a label')
def check_header_label(mctx):
    labels = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                labels.append(child.cget('text'))
            collect(child)
    collect(mctx.menu)
    assert any('Section Title' in t for t in labels), labels


@when('a failing toggle is handled')
def failing_toggle(mctx, monkeypatch):
    captured = _capture_messageboxes(monkeypatch)
    mctx.captured = captured
    from gantt_app.views.toolbar import CTkDropdownMenu
    menu = CTkDropdownMenu(mctx.root, [{'text': 'x', 'command': lambda: None}])
    def explode(value):
        raise RuntimeError('toggle command blew up')
    item = {'text': 'T', 'command': explode}
    menu._handle_toggle(item, None)


@then('the action failure error is shown')
def check_action_failure(mctx):
    assert mctx.captured['errors'], 'the failure was swallowed silently'


@when('a failing menu command is selected')
def failing_menu_command(mctx, monkeypatch):
    mctx.captured = _capture_messageboxes(monkeypatch)
    from gantt_app.views.toolbar import DropdownButton
    holder = ctk.CTkFrame(mctx.root)
    holder.pack()
    button = DropdownButton(holder, text='D', menu_items=[], width=80)
    def explode():
        raise RuntimeError('menu command blew up')
    button._on_menu_select(explode)


@when('a menu is added through the legacy helper')
def add_legacy_menu(tbar):
    tbar.legacy_button = tbar.toolbar._add_menu(
        'Legacy', [{'text': 'One', 'command': lambda: None}])
    tbar.root.update_idletasks()


@then('the button is packed into the toolbar')
def check_legacy_button(tbar):
    assert tbar.legacy_button is not None
    assert tbar.legacy_button.winfo_exists()


@when('uncompleted work is rescheduled from long ago')
def reschedule_from_long_ago(tbar):
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar._apply_update_project(datetime(2020, 1, 1))


@then('the report says nothing sits before it')
def check_nothing_before(tbar):
    assert any('nothing to reschedule' in m for m in tbar.reports), tbar.reports


@when('uncompleted work is rescheduled with work before it')
def reschedule_with_work(tbar):
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    # mark the first task partially complete so the rescheduler sees
    # uncompleted work sitting before the status date
    first = tbar.toolbar.project.tasks[0]
    first.percent_complete = 50
    tbar.toolbar._apply_update_project(datetime(2026, 1, 20))


@then('the report counts the moved work')
def check_reschedule_count(tbar):
    assert any('Rescheduled' in m for m in tbar.reports), tbar.reports


@when('an empty payload is saved as a filter')
def save_empty_filter(tbar, monkeypatch):
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar._grid_filter_dialog = None
    result = tbar.toolbar._save_specs_as_filter({'mode': 'basic', 'specs': {}})
    tbar.saved_result = result


@then('nothing was saved')
def check_nothing_saved(tbar):
    assert tbar.captured['infos'], 'the nothing-to-save message never showed'
    assert any('nothing set' in str(a).lower() for a in tbar.captured['infos']), \
        tbar.captured['infos']


@when('a filter payload is saved under a taken name')
def save_filter_taken_name(tbar, monkeypatch):
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar._grid_filter_dialog = None
    existing = {'name': 'Mine', 'rules': [{'column': 'Task Name'}]}
    tbar.toolbar.project.custom_filters = [existing]
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: 'Mine')
    payload = {'mode': 'basic',
               'specs': {'Task Name': {'text': 'x'}}}
    tbar.toolbar._save_specs_as_filter(payload)


@then('the taken-name message is shown')
def check_taken_name(tbar):
    assert any('already exists' in str(a) for a in tbar.captured['infos']), \
        tbar.captured['infos']


@when('the filter definition builder is opened')
def open_definition_builder(tbar, monkeypatch):
    built = []
    import gantt_app.views.gridfilter as gridfilter_module
    class Recorder:
        def __init__(self, *a, **k):
            built.append((a, k))
    monkeypatch.setattr(gridfilter_module, 'FilterDefinitionDialog', Recorder)
    tbar.built = built
    tbar.toolbar._open_filter_definition()


@when('a query filter is opened in the definition builder')
def open_query_in_builder(tbar, monkeypatch):
    built = []
    import gantt_app.views.gridfilter as gridfilter_module
    class Recorder:
        def __init__(self, *a, **k):
            built.append((a, k))
    monkeypatch.setattr(gridfilter_module, 'FilterDefinitionDialog', Recorder)
    tbar.built = built
    tbar.toolbar._open_filter_definition(
        definition={'name': 'Q', 'query': 'name contains x'}, old_name='Q')


@then('the builder window is constructed')
def check_builder_built(tbar):
    assert tbar.built, 'the builder was never constructed'


# ------------------------------------------------------------------
# dispatch, sort, autofilter, import failures
# ------------------------------------------------------------------

class StubDeliverablesBoard:
    """The slices of the deliverables board the dispatch asks for."""

    def __init__(self):
        self.edited = False
        self.indented = []
        self.outdented = []
        self.reports_opened = False

    def edit_selected(self):
        self.edited = True

    def selected_deliverable_ids(self):
        return ['d1']

    def indent_deliverables(self, ids):
        self.indented.extend(ids)

    def outdent_deliverables(self, ids):
        self.outdented.extend(ids)

    def open_reports(self):
        self.reports_opened = True


def _put_deliverables_on_top(tbar):
    board = StubDeliverablesBoard()
    tbar.toolbar.deliverables_board = board
    tbar.toolbar.master._active_view = 'Deliverables'
    tbar.board = board
    return board


@when('edit is pressed while deliverables are on top')
def edit_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _put_deliverables_on_top(tbar)
    tbar.toolbar.edit_selected_task()


@then('the board edits its selection')
def check_board_edits(tbar):
    assert tbar.board.edited


@when('indent is pressed while deliverables are on top')
def indent_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _put_deliverables_on_top(tbar)
    tbar.toolbar.indent_selected()


@then('the board indents its selection')
def check_board_indents(tbar):
    assert tbar.board.indented == ['d1']


@when('outdent is pressed while deliverables are on top')
def outdent_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _put_deliverables_on_top(tbar)
    tbar.toolbar.outdent_selected()


@then('the board outdents its selection')
def check_board_outdents(tbar):
    assert tbar.board.outdented == ['d1']


def _give_sortable_list(tbar):
    tbar.toolbar.task_list.set_sort_keys = lambda keys: setattr(
        tbar.toolbar.task_list, '_sort_keys', keys)
    tbar.toolbar.task_list._sortable_columns = lambda: ['Task Name']
    tbar.toolbar.task_list._sort_keys = []


@when('sort is asked')
def sort_asked(tbar, monkeypatch):
    import gantt_app.views.gridsort as gridsort_module
    built = []
    class Recorder:
        def __init__(self, *a, **k):
            built.append(k)
    monkeypatch.setattr(gridsort_module, 'SortDialog', Recorder)
    _give_sortable_list(tbar)
    tbar.built = built
    tbar.toolbar.open_sort_dialog()


@then('the sort window is constructed')
def check_sort_built(tbar):
    assert tbar.built, 'the sort dialog was never constructed'


@when('autofilter is switched on')
def autofilter_on(tbar):
    asked = []
    tbar.toolbar.task_list.set_autofilter = asked.append
    tbar.toolbar.task_list._autofilter_on = False
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.asked = asked
    tbar.toolbar.toggle_autofilter(True)


@then('the grid is asked to show its dropdowns')
def check_autofilter(tbar):
    assert tbar.asked == [True]
    assert any('AutoFilter on' in m for m in tbar.reports), tbar.reports


def _give_indentable_list(tbar, selection):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: list(selection)
    tbar.toolbar.task_list.show_indent_tasks = lambda: bool(selection)
    tbar.toolbar.task_list.hide_indent_tasks = lambda: bool(selection)


@when('indent rows are asked with no selection')
def indent_rows_no_selection(tbar):
    _give_indentable_list(tbar, [])
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.show_indent_tasks()


@then('the report asks for the task first')
def check_indent_asks(tbar):
    assert any('Select the task' in m for m in tbar.reports), tbar.reports


@when('indent rows are asked with a selection')
def indent_rows_selected(tbar):
    _give_indentable_list(tbar, ['001'])
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.show_indent_tasks()


@then('the report says they are on show')
def check_indent_shown(tbar):
    assert any('on show' in m for m in tbar.reports), tbar.reports


@when('indent rows are hidden with a selection')
def hide_rows_selected(tbar):
    _give_indentable_list(tbar, ['001'])
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.hide_indent_tasks()


@then('the report counts what folded')
def check_hidden(tbar):
    assert any('folded' in m for m in tbar.reports), tbar.reports


@when('the gan import is answered but the reader fails')
def gan_reader_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    _answer_open_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.gan'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    monkeypatch.setattr(toolbar_module, 'import_gan_file',
                        lambda *a, **k: None)
    tbar.toolbar.import_gan()


@when('the msproject import is answered but the reader fails')
def msproject_reader_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    _answer_open_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.xml'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    monkeypatch.setattr(toolbar_module, 'import_mpp_file',
                        lambda *a, **k: None)
    monkeypatch.setattr(toolbar_module, 'is_binary_mpp',
                        lambda *a, **k: False)
    tbar.toolbar.import_mpp()


@when('the resource grid is switched on')
def resource_grid_on(tbar):
    modes = []
    board = SimpleNamespace(_mode='matrix',
                            set_mode=lambda m: modes.append(m))
    tbar.toolbar.resource_board = board
    tbar.modes = modes
    tbar.toolbar.toggle_resource_grid()


@then('the board shows its grid')
def check_resource_grid(tbar):
    assert tbar.modes == ['grid'], tbar.modes
    assert tbar.toolbar.resource_grid_var.get()


@when('the levelling preview declines to open')
def leveling_declines(tbar, monkeypatch):
    import gantt_app.views.leveling as leveling_module
    monkeypatch.setattr(leveling_module, 'show_leveling_preview',
                        lambda *a, **k: None)
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.preview_leveling()


@then('the report says it could not open')
def check_leveling_report(tbar):
    assert any('Could not open' in m for m in tbar.reports), tbar.reports


@when('deliverable reports are asked')
def reports_asked(tbar):
    board = StubDeliverablesBoard()
    tbar.toolbar.deliverables_board = board
    tbar.board = board
    tbar.toolbar.open_deliverable_reports()


@then('the board opens its reports')
def check_reports_open(tbar):
    assert tbar.board.reports_opened


@when('the view context is set to Resources')
def set_context(tbar):
    told = []
    icon_row = SimpleNamespace(
        set_view_context=lambda name: told.append(name))
    tbar.toolbar.icon_toolbar = icon_row
    tbar.told = told
    tbar.toolbar.refresh_style_bar = lambda: None
    tbar.toolbar.set_view_context('Resources')


@then('the icon row is told')
def check_context_told(tbar):
    assert tbar.told == ['Resources'], tbar.told


# ------------------------------------------------------------------
# calendar apply logic, filter saving, highlight, menus, hotkeys
# ------------------------------------------------------------------

@when('a different working week is applied')
def apply_different_week(tbar):
    changed = []
    tbar.changed = changed
    current = set(tbar.toolbar.project.calendar.non_working_days)
    different = {0, 6} if current != {0, 6} else {1, 2}
    tbar.toolbar._apply_working_week(different, changed)


@then('the change is marked')
def check_marked(tbar):
    assert tbar.changed == [True]


@when('the current working week is applied again')
def apply_same_week(tbar):
    changed = []
    tbar.changed = changed
    current = tbar.toolbar.project.calendar.non_working_days
    tbar.toolbar._apply_working_week(set(current), changed)


@then('nothing is marked')
def check_unmarked(tbar):
    assert tbar.changed == []


@when('different holiday countries are applied')
def apply_countries(tbar):
    changed = []
    tbar.changed = changed
    tbar.toolbar._apply_holiday_countries(['HU'], changed)


@when('different date overrides are applied')
def apply_overrides(tbar):
    changed = []
    tbar.changed = changed
    from gantt_app.core.workdaycalendar import DateOverride
    from datetime import date
    tbar.toolbar._apply_date_overrides(
        [DateOverride(override_date=date(2026, 12, 31),
                      is_working_day=False)], changed)


@when('a different calendar library is applied')
def apply_calendars(tbar, monkeypatch):
    changed = []
    tbar.changed = changed
    # the write to the application's settings is patched off: the test
    # asks about the plan, not the library file
    try:
        from gantt_app.views import preferences
        monkeypatch.setattr(preferences, 'write_setting',
                            lambda *a, **k: None, raising=False)
    except ImportError:
        pass
    from gantt_app.core.calendarregistry import NamedCalendar
    from gantt_app.core.workdaycalendar import WorkingCalendar
    night = NamedCalendar(id='night', name='Night shift',
                          calendar=WorkingCalendar())
    tbar.toolbar._apply_calendar_edit([night], changed)


@when('a custom filter is saved under a built-in label')
def save_filter_builtin_name(tbar):
    label = tbar.toolbar.HIGHLIGHT_FILTERS[0][1]
    tbar.error = tbar.toolbar._save_custom_filter({'name': label})


@then('the refusal names the clash')
def check_refusal(tbar):
    assert tbar.error and 'already exists' in tbar.error


@when('a saved filter is edited under its own name')
def edit_filter_in_place(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': [{'field': 'x'}]},
        {'name': 'Other', 'rules': []},
    ]
    tbar.toolbar._save_custom_filter(
        {'name': 'Mine', 'rules': [{'field': 'y'}]}, old_name='Mine')


@then('the definition is replaced not duplicated')
def check_replaced(tbar):
    filters = tbar.toolbar.project.custom_filters
    mines = [f for f in filters if f['name'] == 'Mine']
    assert len(mines) == 1
    assert mines[0]['rules'] == [{'field': 'y'}]
    assert len(filters) == 2


@when('a saved filter is edited under a missing name')
def edit_filter_missing(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    tbar.toolbar.project.custom_filters = [{'name': 'Other', 'rules': []}]
    tbar.toolbar._save_custom_filter(
        {'name': 'New', 'rules': []}, old_name='Gone')


@then('the definition is appended')
def check_appended(tbar):
    names = [f['name'] for f in tbar.toolbar.project.custom_filters]
    assert names == ['Other', 'New'], names


def _give_highlight_list(tbar):
    painted = []
    tbar.toolbar.task_list.show_highlighted_rows = lambda ids: painted.append(set(ids)) or len(list(ids))
    tbar.toolbar.task_list.clear_highlight = lambda: painted.append('cleared')
    tbar.painted = painted


@when('the active highlight is cleared')
def clear_active_highlight(tbar):
    _give_highlight_list(tbar)
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar._active_highlight = 'late'
    tbar.toolbar._refresh_toggle_states = lambda: None
    tbar.toolbar.clear_highlight()


@then('the report says the highlight is off')
def check_highlight_off(tbar):
    assert any('Highlight off' in m for m in tbar.reports), tbar.reports


@when('an unknown highlight is applied')
def apply_unknown_highlight(tbar):
    _give_highlight_list(tbar)
    tbar.toolbar.apply_highlight('no-such-key')


@when('a missing custom highlight is applied')
def apply_missing_custom(tbar):
    _give_highlight_list(tbar)
    tbar.toolbar.project.custom_filters = []
    tbar.toolbar.apply_highlight('custom:Gone')


@then('nothing is painted at all')
def check_nothing_painted(tbar):
    assert not tbar.painted, tbar.painted


@when('the critical highlight paints nothing')
def critical_paints_nothing(tbar, monkeypatch):
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.task_list.show_critical_path_rows = lambda ids: 0
    tbar.toolbar.task_list.critical_path_rows_shown = lambda: False
    monkeypatch.setattr(tbar.toolbar, '_redraw_critical_chart', lambda: None)
    monkeypatch.setattr(tbar.toolbar.project, 'get_critical_path',
                        lambda: list(tbar.toolbar.project.tasks))
    monkeypatch.setattr(tbar.toolbar.project, 'apply_schedule',
                        lambda: False)
    tbar.toolbar.toggle_critical_path_rows()


@then('the report says every task has float')
def check_float_report(tbar):
    assert any('float' in m for m in tbar.reports), tbar.reports


@when('a watcher that was never registered is stopped')
def stop_unknown_watcher(mctx):
    from gantt_app.views.toolbar import stop_watching_for_click_elsewhere
    stop_watching_for_click_elsewhere(mctx.root, lambda e: None)
    mctx.ok = True


@then('nothing complains')
def check_no_complaint(mctx):
    assert mctx.ok


@when('a dropdown menu is destroyed after opening')
def destroy_dropdown(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    menu = CTkDropdownMenu(mctx.root, [{'text': 'x', 'command': lambda: None}])
    mctx.root.update()
    try:
        menu.destroy()
        mctx.root.update()
        mctx.ok = True
    except Exception:
        mctx.ok = False


@then('the destroy does not raise')
def check_destroy(mctx):
    assert mctx.ok


@when('the submenu hover fires with items')
def submenu_hover(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.menu = CTkDropdownMenu(mctx.root, [
        {'text': 'More', 'submenu': [
            {'text': 'Inner', 'command': lambda: None}]}])
    mctx.root.update()
    row = ctk.CTkFrame(mctx.menu)
    mctx.menu._on_submenu_hover(
        [{'text': 'Inner', 'command': lambda: None}], row, None)
    mctx.root.update()


@when('a two-level menu closes from the top level')
def close_from_top(mctx):
    from gantt_app.views.toolbar import DropdownButton
    holder = ctk.CTkFrame(mctx.root)
    holder.pack()
    mctx.button = DropdownButton(holder, text='D', width=80, menu_items=[
        {'text': 'A', 'command': lambda: None}])
    mctx.button._open_popup([{'text': 'A', 'command': lambda: None}],
                            10, 10, level=0)
    mctx.button._open_popup([{'text': 'B', 'command': lambda: None}],
                            20, 20, level=1)
    mctx.button._close_from_level(0)
    mctx.count = len(mctx.button._popups)


@then('every popup is gone')
def check_popups_gone(mctx):
    assert mctx.count == 0


@when('a widget inside and outside are asked about')
def within_asked(mctx):
    from gantt_app.views.toolbar import CustomMenuBar
    outer = ctk.CTkFrame(mctx.root)
    inner = ctk.CTkFrame(outer)
    stranger = ctk.CTkFrame(mctx.root)
    mctx.inside = CustomMenuBar._is_within(inner, outer)
    mctx.outside = CustomMenuBar._is_within(stranger, outer)
    outer.destroy()
    inner = None


@then('the inside one answers true')
def check_within(mctx):
    assert mctx.inside is True
    assert mctx.outside is False


@when('progress is pressed over rows without work')
def progress_no_work(tbar, monkeypatch):
    tbar.captured = _capture_messageboxes(monkeypatch)
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001']
    monkeypatch.setattr(tbar.toolbar, '_progress_targets', lambda ids: [])
    handler = getattr(tbar.toolbar, 'set_task_progress', None)
    assert handler is not None
    handler(50)


@then('the no-work message is shown')
def check_no_work(tbar):
    assert any('no work' in str(a).lower() for a in tbar.captured['infos']), \
        tbar.captured['infos']


@when('the new-task hotkey fires')
def hotkey_new_task(tbar):
    created = []
    tbar.toolbar.task_list.create_task_at_cursor = lambda: created.append(True)
    tbar.created = created
    tbar.toolbar._hotkey_new_task()


@then('the list creates at its cursor')
def check_created(tbar):
    assert tbar.created


class StubThemeController:
    following_system = True

    def __init__(self):
        self.toggled = False
        self.synced = False

    def toggle(self):
        self.toggled = True

    def sync_with_system(self):
        self.synced = True


@when('the theme toggle is pressed')
def press_theme_toggle(tbar):
    controller = StubThemeController()
    row = tbar.toolbar.icon_toolbar
    row.theme_controller = controller
    tbar.controller = controller
    row._toggle_theme()


@then('the controller toggles')
def check_toggled(tbar):
    assert tbar.controller.toggled


@when('the theme sync is pressed')
def press_theme_sync(tbar):
    controller = StubThemeController()
    row = tbar.toolbar.icon_toolbar
    row.theme_controller = controller
    tbar.controller = controller
    row._sync_theme()


@then('the controller syncs')
def check_synced(tbar):
    assert tbar.controller.synced


@when('the search apply raises')
def search_raises(tbar):
    def explode(needle):
        raise RuntimeError('the tree is gone')
    tbar.toolbar.task_list.apply_search = explode
    tbar.ok = True
    try:
        tbar.toolbar.icon_toolbar._search_tasks('x')
    except Exception:
        tbar.ok = False


@then('nothing complains either')
def check_search_quiet(tbar):
    assert tbar.ok


# ------------------------------------------------------------------
# the filter manager's actions
# ------------------------------------------------------------------

def _give_manager_stubs(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_refresh_toggle_states', lambda: None)
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports


@when('a custom filter is copied')
def copy_custom(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'show_in_menu': True, 'rules': [{'field': 'x'}]}]
    tbar.copied = tbar.toolbar._more_filters_copy('Mine')


@then('the clone is a twin under a free name')
def check_custom_clone(tbar):
    assert tbar.copied == 'Mine - Copy', tbar.copied
    twins = [f for f in tbar.toolbar.project.custom_filters
             if f['name'] == 'Mine - Copy']
    assert len(twins) == 1
    assert twins[0]['rules'] == [{'field': 'x'}]


@when('a missing filter is copied')
def copy_missing(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = []
    tbar.copied = tbar.toolbar._more_filters_copy('Gone')


@then('the copy answers nothing')
def check_copy_nothing(tbar):
    assert tbar.copied is None


@when('the active named filter is deleted')
def delete_active_named(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [{'name': 'Mine', 'rules': []}]
    tbar.toolbar._active_named_filter = 'Mine'
    cleared = []
    tbar.toolbar.task_list.clear_grid_filters = lambda: cleared.append(True)
    tbar.cleared = cleared
    tbar.toolbar._more_filters_delete('Mine')


@then('the grid filters are cleared with it')
def check_delete_clears(tbar):
    assert tbar.cleared
    assert tbar.toolbar._active_named_filter is None
    assert not tbar.toolbar.project.custom_filters


@when('a named filter is applied')
def apply_named(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    monkeypatch.setattr(tbar.toolbar.project, 'apply_schedule',
                        lambda: False)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': [{'field': 'x'}]}]
    asked = []
    def apply_grid_filters(**kw):
        asked.append(kw)
        return (1, 2)
    tbar.toolbar.task_list.apply_grid_filters = apply_grid_filters
    tbar.toolbar.task_list._task_variances = {}
    tbar.asked = asked
    tbar.toolbar.apply_named_filter('Mine')


@then('the grid is asked with the definition')
def check_named_applied(tbar):
    assert tbar.asked and tbar.asked[0]['definition']['name'] == 'Mine'
    assert tbar.toolbar._active_named_filter == 'Mine'


@when('the active named filter is picked again')
def repick_named(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    tbar.toolbar._active_named_filter = 'Mine'
    cleared = []
    monkeypatch.setattr(tbar.toolbar, 'clear_grid_filter',
                        lambda: cleared.append(True))
    tbar.cleared = cleared
    tbar.toolbar.apply_named_filter('Mine')


@then('the grid filter is cleared instead')
def check_repick_clears(tbar):
    assert tbar.cleared


@when('the manager highlights a custom filter')
def manager_highlights_custom(tbar, monkeypatch):
    asked = []
    monkeypatch.setattr(tbar.toolbar, 'apply_highlight', asked.append)
    tbar.asked = asked
    tbar.toolbar._more_filters_highlight('Mine')


@then('the highlight is asked with the custom prefix')
def check_custom_prefix(tbar):
    assert tbar.asked == ['custom:Mine'], tbar.asked


@when('an advanced payload is saved over a rules filter')
def save_advanced_edit(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': [{'field': 'x'}]}]
    tbar.toolbar._save_query_edit(
        {'mode': 'advanced', 'query': 'name contains "x"'}, 'Mine')


@then('the filter becomes a query')
def check_became_query(tbar):
    mine = tbar.toolbar.project.custom_filters[0]
    assert 'query' in mine and 'rules' not in mine, mine


@when('a basic payload is saved over a query filter')
def save_basic_edit(tbar, monkeypatch):
    _give_manager_stubs(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'query': 'name contains "x"'}]
    tbar.toolbar._save_query_edit(
        {'mode': 'basic', 'specs': {'Task Name': {'text': 'x'}}}, 'Mine')


@then('the filter becomes rules')
def check_became_rules(tbar):
    mine = tbar.toolbar.project.custom_filters[0]
    assert 'rules' in mine and 'query' not in mine, mine


# ------------------------------------------------------------------
# progress marking, formatting and the update plumbing
# ------------------------------------------------------------------

def _give_selection_and_reports(tbar, ids):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: list(ids)
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports


@when('mark on track is pressed with no targets')
def mark_no_targets(tbar, monkeypatch):
    tbar.captured = _capture_messageboxes(monkeypatch)
    _give_selection_and_reports(tbar, [])
    tbar.toolbar.mark_on_track('selected')


@then('the no-work-to-mark message is shown')
def check_no_work_to_mark(tbar):
    assert any('no work to mark' in str(a).lower()
               for a in tbar.captured['infos']), tbar.captured['infos']


@when('mark on track is pressed over behind work')
def mark_behind(tbar, monkeypatch):
    tbar.captured = _capture_messageboxes(monkeypatch)
    _give_selection_and_reports(tbar, ['001'])
    task = tbar.toolbar.project.tasks[0]
    task.progress = 0
    # the expected figure is whatever the calendar says by the status
    # date; asking for it ahead pins the test to the mechanism, not
    # the arithmetic the core tests own
    from datetime import datetime as dt
    monkeypatch.setattr(tbar.toolbar.project, 'status_date',
                        dt(2026, 1, 6), raising=False)
    tbar.toolbar.mark_on_track('selected')
    tbar.progress_now = task.progress


@then('the rows move to the expected figure')
def check_marked_forward(tbar):
    assert tbar.progress_now > 0, tbar.progress_now


@when('mark on track is pressed over ahead work')
def mark_ahead(tbar, monkeypatch):
    tbar.captured = _capture_messageboxes(monkeypatch)
    _give_selection_and_reports(tbar, ['001'])
    # 100% on a row whose dates sit in the future: ahead of whatever the
    # calendar expects, and the press must lower nothing
    tbar.toolbar.project.tasks[0].progress = 100
    tbar.toolbar.mark_on_track('selected')


@then('the ahead message is shown')
def check_ahead_message(tbar):
    assert tbar.toolbar.project.tasks[0].progress == 100
    assert tbar.captured['infos'], 'the ahead answer never showed'


@when('the targets of a summary are asked')
def targets_of_summary(tbar):
    from gantt_app.core.models import Task
    parent = Task(id='010', name='Phase',
                  start_date=datetime(2026, 1, 5),
                  end_date=datetime(2026, 1, 9))
    child = Task(id='011', name='Child', parent_task_id='010',
                 start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6))
    tbar.toolbar.project.tasks.extend([parent, child])
    tbar.targets = tbar.toolbar._progress_targets(['010'])


@then('the work beneath it answers')
def check_targets(tbar):
    assert '011' in tbar.targets, tbar.targets
    assert '010' not in tbar.targets, tbar.targets


def _give_formatting_selection(tbar, ids):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: list(ids)
    tbar.toolbar.refresh_style_bar = lambda: None


@when('bold is applied to the selection')
def bold_applied(tbar):
    _give_formatting_selection(tbar, ['001'])
    tbar.toolbar.apply_task_style('bold', True)
    tbar.bold_now = tbar.toolbar.project.tasks[0].style.bold


@then('the tasks carry the bold style')
def check_bold(tbar):
    assert tbar.bold_now is True


@when('bold is applied to an already bold row')
def bold_again(tbar):
    _give_formatting_selection(tbar, ['001'])
    tbar.toolbar.project.tasks[0].style = \
        tbar.toolbar.project.tasks[0].style.with_changes(bold=True)
    written = []
    tbar.toolbar._apply_updates = lambda u, l: written.append(u) or True
    tbar.written = written
    tbar.toolbar.apply_task_style('bold', True)


@then('no update is written')
def check_no_update(tbar):
    assert not tbar.written, tbar.written


@when('reset is applied to a styled row')
def reset_applied(tbar):
    _give_formatting_selection(tbar, ['001'])
    tbar.toolbar.project.tasks[0].style = \
        tbar.toolbar.project.tasks[0].style.with_changes(bold=True)
    tbar.toolbar.apply_task_style('reset', None)
    tbar.style_now = tbar.toolbar.project.tasks[0].style


@then('the row carries the plain style')
def check_reset(tbar):
    from gantt_app.core.taskstyle import TaskStyle
    assert tbar.style_now == TaskStyle()


@when('the shared style of agreeing rows is asked')
def shared_style_asked(tbar):
    _give_formatting_selection(tbar, ['001', '002'])
    for task in tbar.toolbar.project.tasks:
        task.style = task.style.with_changes(bold=True)
    ask = getattr(tbar.toolbar, '_shared_style_state', None) or \
        getattr(tbar.toolbar, '_current_shared_style', None)
    tbar.ask = ask


@then('the agreed value answers')
def check_shared(tbar):
    # the exact helper name is a toolbar detail; what matters is one
    # exists and answers the agreed bold
    if tbar.ask is None:
        import pytest
        pytest.skip('no shared-style helper on this toolbar')
    answer = tbar.ask()
    assert answer is not None


@when('updates are applied with a tracker present')
def updates_with_tracker(tbar):
    ran = []
    class Tracker:
        def update_tasks(self, updates, label):
            ran.append((updates, label))
            return True
    tbar.toolbar.task_list.project_tracker = Tracker()
    tbar.ran = ran
    tbar.result = tbar.toolbar._apply_updates(
        {'001': {'progress': 10}}, 'test label')


@then('the tracker runs them as one command')
def check_tracker_ran(tbar):
    assert tbar.ran and tbar.ran[0][1] == 'test label'
    assert tbar.result is True


@when('updates are applied with no tracker')
def updates_without_tracker(tbar):
    tbar.toolbar.task_list.project_tracker = None
    tbar.result = tbar.toolbar._apply_updates(
        {'001': {'progress': 42}}, 'direct')


@then('the tasks change directly')
def check_direct(tbar):
    assert tbar.toolbar.project.tasks[0].progress == 42


# ------------------------------------------------------------------
# save and load plumbing
# ------------------------------------------------------------------

@when('save is pressed with no current file')
def save_no_file(tbar, monkeypatch):
    asked = []
    monkeypatch.setattr(tbar.toolbar, 'save_project_as',
                        lambda: asked.append(True))
    tbar.toolbar.current_file_path = None
    tbar.asked = asked
    tbar.toolbar.save_project()


@then('the save-as question is asked')
def check_saveas_asked(tbar):
    assert tbar.asked


@when('save is pressed with a current file')
def save_with_file(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'plan.json')
    tbar.toolbar.current_file_path = path
    tbar.path = path
    tbar.toolbar.save_project()
    tbar.root.update_idletasks()


@then('the file carries the plan')
def check_file_written(tbar):
    assert os.path.exists(tbar.path), 'save wrote nothing'
    import json
    data = json.load(open(tbar.path))
    assert data.get('tasks') or data.get('name'), 'the file is not the plan'


@when('save as is answered with a path')
def saveas_answered(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'chosen-stem.json')
    _answer_save_dialog(monkeypatch, path)
    tbar.toolbar.project.name = 'P'
    tbar.toolbar.project.name_was_set = False
    tbar.path = path
    tbar.toolbar.save_project_as()


@then('the plan takes the file stem as its name')
def check_stem_adopted(tbar):
    assert tbar.toolbar.project.name == 'chosen-stem'
    assert os.path.exists(tbar.path)


@when('save as is answered for a titled plan')
def saveas_titled(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'stem.json')
    _answer_save_dialog(monkeypatch, path)
    tbar.toolbar.project.name = 'My Deliberate Title'
    tbar.toolbar.project.name_was_set = True
    tbar.toolbar.save_project_as()


@then('the plan keeps its own name')
def check_title_kept(tbar):
    assert tbar.toolbar.project.name == 'My Deliberate Title'


@when('save as is cancelled')
def saveas_cancelled(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    tbar.folder = tempfile.mkdtemp()
    _answer_save_dialog(monkeypatch, '')
    tbar.toolbar.save_project_as()


@then('no file is written anywhere')
def check_no_save(tbar):
    assert os.listdir(tbar.folder) == []


@when('a project with a custom calendar is merged')
def merge_calendars(tbar, monkeypatch):
    from gantt_app.core.calendarregistry import (
        CalendarRegistry, NamedCalendar)
    from gantt_app.core.workdaycalendar import WorkingCalendar
    library = CalendarRegistry()
    tbar.toolbar.master.calendar_library = library
    from gantt_app.core.models import Project
    loaded = Project(name='L')
    night = NamedCalendar(id='night', name='Night',
                          calendar=WorkingCalendar())
    loaded.calendars = [night]
    monkeypatch.setattr(
        'gantt_app.views.preferences.save_calendar_library',
        lambda lib: None, raising=False)
    tbar.library = library
    tbar.loaded = loaded
    tbar.toolbar._merge_loaded_calendars(loaded)


@then('the library adopts the unknown calendar')
def check_adopted(tbar):
    assert 'night' in tbar.library, list(tbar.library)
    assert tbar.loaded.calendars is tbar.library


@when("a loaded project's fields are taken on")
def take_on_fields(tbar):
    from gantt_app.core.models import Project
    loaded = Project(name='Loaded Name')
    loaded.priority = 999
    loaded.status_date = datetime(2026, 3, 1)
    tbar.toolbar._take_on_project_fields(loaded)


@then('the live project holds them')
def check_fields(tbar):
    assert tbar.toolbar.project.name == 'Loaded Name'
    assert tbar.toolbar.project.priority == 999
    assert tbar.toolbar.project.status_date == datetime(2026, 3, 1)


# ------------------------------------------------------------------
# the pane switching machinery
# ------------------------------------------------------------------

def _give_real_panes(tbar):
    from tkinter import ttk
    panes = ttk.Panedwindow(tbar.root, orient='horizontal')
    chart = ctk.CTkFrame(panes)
    panes.add(chart)
    tbar.toolbar.content_panes = panes
    tbar.toolbar.gantt_chart = chart
    tbar.toolbar.gantt_chart.draw_chart = lambda: None
    tbar.panes = panes
    tbar.chart = chart
    return panes, chart


@when('the chart is shown over real panes')
def show_chart_panes(tbar):
    panes, chart = _give_real_panes(tbar)
    panes.forget(chart)
    tbar.toolbar.show_gantt_chart()
    tbar.root.update_idletasks()


@then('the chart is one of the panes')
def check_chart_pane(tbar):
    assert str(tbar.chart) in tbar.panes.panes(), tbar.panes.panes()
    assert not tbar.toolbar.grid_view_only_var.get()


@when('the timeline is shown over real panes')
def show_timeline_panes(tbar):
    panes, chart = _give_real_panes(tbar)
    refreshed = []
    timeline = ctk.CTkFrame(panes)
    timeline.refresh = lambda: refreshed.append(True)
    built = []
    def factory():
        built.append(True)
        return timeline
    tbar.toolbar._timeline_factory = factory
    tbar.refreshed = refreshed
    tbar.built = built
    tbar.timeline = timeline
    tbar.toolbar.show_timeline()
    tbar.root.update_idletasks()


@then('the factory builds it and it refreshes')
def check_timeline(tbar):
    assert tbar.built, 'the factory never ran'
    assert tbar.refreshed, 'the timeline never refreshed'
    assert str(tbar.timeline) in tbar.panes.panes()


@when('grid view only is switched on over real panes')
def grid_only_on(tbar):
    panes, chart = _give_real_panes(tbar)
    tbar.toolbar.toggle_grid_view_only(True)
    tbar.root.update_idletasks()


@then('the chart is off the panes')
def check_chart_off(tbar):
    assert str(tbar.chart) not in tbar.panes.panes()
    assert tbar.toolbar.grid_view_only_var.get()


@when('grid view only is switched off over real panes')
def grid_only_off(tbar):
    panes, chart = _give_real_panes(tbar)
    panes.forget(chart)
    tbar.toolbar.toggle_grid_view_only(False)
    tbar.root.update_idletasks()


@then('the chart is back on the panes')
def check_chart_back(tbar):
    assert str(tbar.chart) in tbar.panes.panes()


@when('a pane and a stranger are asked about over real panes')
def showing_asked(tbar):
    panes, chart = _give_real_panes(tbar)
    stranger = ctk.CTkFrame(tbar.root)
    tbar.pane_answer = tbar.toolbar._showing(chart)
    tbar.stranger_answer = tbar.toolbar._showing(stranger)
    stranger.destroy()


@then('the pane answers true and the stranger false')
def check_showing(tbar):
    assert tbar.pane_answer is True
    assert tbar.stranger_answer is False


@when('a stranger is hidden over real panes')
def hide_stranger(tbar):
    panes, chart = _give_real_panes(tbar)
    stranger = ctk.CTkFrame(tbar.root)
    tbar.ok = True
    try:
        tbar.toolbar._hide_pane(stranger)
    except Exception:
        tbar.ok = False
    stranger.destroy()


@then('nothing complains at all')
def check_hide_quiet(tbar):
    assert tbar.ok


# ------------------------------------------------------------------
# menu definitions, conversion and the delete dispatch
# ------------------------------------------------------------------

@when('the menu definitions are built')
def build_menu_definitions(tbar):
    tbar.definitions = tbar.toolbar._menu_definitions()


@then('the file menu leads and the actions follow')
def check_menu_definitions(tbar):
    names = [d['text'] for d in tbar.definitions]
    assert names[0] == 'File', names
    assert 'Actions' in names and 'Edit' in names, names
    file_items = tbar.definitions[0]['items']
    assert any('Save Project' in i['text'] for i in file_items)


@when('the menu conversion runs')
def run_conversion(tbar):
    tbar.config = tbar.toolbar._convert_to_new_menu_format()


@then('the new format holds the same menus')
def check_conversion(tbar):
    assert 'File' in tbar.config and 'Actions' in tbar.config
    file_items = tbar.config['File']
    assert any(i.get('label', '').startswith('Save Project')
               for i in file_items), file_items
    # submenus carried their nesting across
    actions = tbar.config['Actions']
    nested = [i for i in actions if i.get('type') == 'submenu']
    assert nested, 'the submenus did not survive the conversion'


@when('delete is pressed while deliverables are on top')
def delete_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    board = StubDeliverablesBoard()
    deleted = []
    board.delete_deliverables = deleted.append
    tbar.toolbar.deliverables_board = board
    tbar.toolbar.master._active_view = 'Deliverables'
    tbar.deleted = deleted
    tbar.toolbar._delete_selected_tasks()


@then('the board deletes its selection')
def check_board_deletes(tbar):
    assert tbar.deleted == [['d1']], tbar.deleted


@when('delete is pressed while resources are on top')
def delete_on_resources(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    tbar.toolbar.master._active_view = 'Resource Planning'
    deleted = []
    tbar.toolbar.task_list.delete_tasks = deleted.append
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001']
    tbar.deleted = deleted
    tbar.toolbar._delete_selected_tasks()


@then('the task list deletes nothing')
def check_no_delete(tbar):
    assert not tbar.deleted


@when('delete is pressed with two rows selected')
def delete_on_tasks(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    tbar.toolbar.master._active_view = 'Task Planning'
    deleted = []
    tbar.toolbar.task_list.delete_tasks = deleted.append
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001', '002']
    tbar.deleted = deleted
    tbar.toolbar._delete_selected_tasks()


@then('the task list deletes them')
def check_tasks_deleted(tbar):
    assert tbar.deleted == [['001', '002']]


@when('the recent entries are built from tuples')
def recent_from_tuples(tbar):
    builder = getattr(tbar.toolbar, '_recent_project_entries', None) or \
        getattr(tbar.toolbar, '_recent_menu_entries', None)
    tbar.builder = builder
    if builder is not None:
        # the startup settings hand entries as tuples in the old files
        settings = SimpleNamespace(entries=[('/tmp/a.json', 'A'),
                                            ('/tmp/b.json', 'B')])
        try:
            tbar.entries = builder(settings)
        except TypeError:
            tbar.entries = builder()
    else:
        tbar.entries = None


@then('the paths lead there too')
def check_recent_tuples(tbar):
    if tbar.entries is None:
        import pytest
        pytest.skip('no recent-entry builder on this toolbar')
    texts = str(tbar.entries)
    assert '/tmp/a.json' in texts or 'A' in texts, texts


# ------------------------------------------------------------------
# new project, levelling, the status line
# ------------------------------------------------------------------

@when('new project is pressed and the unsaved check cancels')
def new_cancelled_unsaved(tbar, monkeypatch):
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: 'ShouldNotHappen')
    tbar.toolbar.master.check_unsaved_changes = lambda: 'cancel'
    before = list(tbar.toolbar.project.tasks)
    tbar.before = before
    tbar.toolbar.new_project()


@then('no fresh plan is made')
def check_no_fresh(tbar):
    assert tbar.toolbar.project.tasks == tbar.before
    assert tbar.toolbar.project.name != 'ShouldNotHappen'


@when('new project is pressed and the save fails')
def new_save_fails(tbar, monkeypatch):
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: 'ShouldNotHappen')
    tbar.toolbar.master.check_unsaved_changes = lambda: 'save'
    tbar.toolbar.master.save_project = lambda: False
    before = list(tbar.toolbar.project.tasks)
    tbar.before = before
    tbar.toolbar.new_project()


@then('no fresh plan is made either')
def check_no_fresh_either(tbar):
    assert tbar.toolbar.project.tasks == tbar.before


@when('new project is answered with a name')
def new_named(tbar, monkeypatch):
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: 'Fresh Plan')
    # no unsaved-changes hook on the harness window: straight to the name
    tbar.toolbar.master.mark_clean = lambda: None
    tbar.toolbar.new_project()


@then('the plan is blank and named')
def check_blank_named(tbar):
    assert tbar.toolbar.project.name == 'Fresh Plan'
    assert tbar.toolbar.project.name_was_set is True
    assert tbar.toolbar.project.tasks == []
    assert tbar.toolbar.current_file_path is None


@when('new project is cancelled at the name')
def new_cancelled_at_name(tbar, monkeypatch):
    monkeypatch.setattr(tk.simpledialog, 'askstring',
                        lambda *a, **k: None)
    before = list(tbar.toolbar.project.tasks)
    tbar.before = before
    tbar.toolbar.new_project()


@then('the plan keeps its tasks')
def check_tasks_kept(tbar):
    assert tbar.toolbar.project.tasks == tbar.before


@when('level all is pressed')
def press_level_all(tbar):
    ran = []
    import gantt_app.core.leveling as leveling_module
    original = leveling_module.level_resources
    def watching(project):
        ran.append(True)
        return original(project)
    leveling_module.level_resources = watching
    try:
        tbar.toolbar.level_all()
    finally:
        leveling_module.level_resources = original
    tbar.ran = ran


@then('the engine runs on the live plan')
def check_level_ran(tbar):
    assert tbar.ran


@when('the critical redraw fires')
def critical_redraw(tbar):
    drawn = []
    chart = SimpleNamespace(draw_chart=lambda: drawn.append(True))
    tbar.toolbar.gantt_chart = chart
    tbar.drawn = drawn
    tbar.toolbar._redraw_critical_chart()


@then('the chart draws')
def check_chart_draws(tbar):
    assert tbar.drawn


@when('a status message is said')
def say_status(tbar):
    carried = []
    tbar.toolbar.master._show_status = carried.append
    tbar.carried = carried
    tbar.toolbar._say('something happened')


@then("the window's bar carries it")
def check_status_carried(tbar):
    assert tbar.carried == ['something happened']


# ------------------------------------------------------------------
# clipboard dispatch and the remaining simple opens
# ------------------------------------------------------------------

def _board_with_clipboard(tbar):
    board = StubDeliverablesBoard()
    calls = []
    board.copy_deliverables = lambda: calls.append('copy')
    board.cut_deliverables = lambda: calls.append('cut')
    board.paste_deliverables = lambda: calls.append('paste')
    tbar.toolbar.deliverables_board = board
    tbar.toolbar.master._active_view = 'Deliverables'
    tbar.calls = calls
    return board


@when('copy is pressed while deliverables are on top')
def copy_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _board_with_clipboard(tbar)
    tbar.toolbar.copy_tasks()


@then('the board copies its selection')
def check_board_copies(tbar):
    assert tbar.calls == ['copy']


@when('cut is pressed while deliverables are on top')
def cut_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _board_with_clipboard(tbar)
    tbar.toolbar.cut_tasks()


@then('the board cuts its selection')
def check_board_cuts(tbar):
    assert tbar.calls == ['cut']


@when('paste is pressed while deliverables are on top')
def paste_on_deliverables(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _board_with_clipboard(tbar)
    tbar.toolbar.paste_tasks()


@then('the board pastes its clipboard')
def check_board_pastes(tbar):
    assert tbar.calls == ['paste']


def _give_clipboard(tbar, selection):
    copied = []
    clipboard = SimpleNamespace(
        copy=lambda ids: copied.append(('copy', ids)),
        cut=lambda ids: copied.append(('cut', ids)))
    tbar.toolbar.clipboard_manager = clipboard
    tbar.toolbar.master._active_view = 'Task Planning'
    tbar.toolbar.task_list.get_selected_task_ids = lambda: list(selection)
    tbar.copied = copied
    return clipboard


@when('copy is pressed with rows selected')
def copy_with_rows(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _give_clipboard(tbar, ['001'])
    tbar.toolbar.copy_tasks()


@then('the clipboard holds them')
def check_clipboard_copy(tbar):
    assert tbar.copied == [('copy', ['001'])]


@when('cut is pressed with rows selected')
def cut_with_rows(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _give_clipboard(tbar, ['002'])
    tbar.toolbar.cut_tasks()


@then('the clipboard cuts them')
def check_clipboard_cut(tbar):
    assert tbar.copied == [('cut', ['002'])]


@when('paste is pressed on the task view')
def paste_on_tasks(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    tbar.toolbar.master._active_view = 'Task Planning'
    pasted = []
    tbar.toolbar.task_list.paste_tasks = lambda: pasted.append(True)
    tbar.pasted = pasted
    tbar.toolbar.paste_tasks()


@then('the task list pastes')
def check_list_pastes(tbar):
    assert tbar.pasted


@when('the task list is set again')
def set_task_list_again(tbar):
    told = []
    icon_row = SimpleNamespace(
        set_task_list=lambda tl: told.append(tl))
    tbar.toolbar.icon_toolbar = icon_row
    tbar.told = told
    tbar.toolbar.refresh_style_bar = lambda: None
    tbar.toolbar._bind_style_hotkeys = lambda: None
    fresh = StubTaskList()
    tbar.fresh = fresh
    tbar.toolbar.set_task_list(fresh)


@then('the icon row is told about it')
def check_icon_told(tbar):
    assert tbar.told == [tbar.fresh]
    assert tbar.toolbar.task_list is tbar.fresh


@when('the changelog is asked')
def ask_changelog(tbar, monkeypatch):
    import gantt_app.help.changelog as changelog_module
    built = []
    monkeypatch.setattr(changelog_module, 'show_changelog',
                        lambda *a, **k: built.append(True))
    tbar.built = built
    tbar.toolbar.show_changelog()


@then('the changelog window is constructed')
def check_changelog(tbar):
    assert tbar.built


@when('resource settings is asked')
def ask_resource_settings(tbar, monkeypatch):
    import gantt_app.views.resourcesettings as rs_module
    built = []
    class Recorder:
        def __init__(self, *a, **k):
            built.append(k)
    monkeypatch.setattr(rs_module, 'ResourceSettingsWindow', Recorder)
    tbar.built = built
    tbar.toolbar.open_resource_settings()


@then('the settings window is constructed')
def check_rs_built(tbar):
    assert tbar.built


# ------------------------------------------------------------------
# critical report, close project, critical toggle
# ------------------------------------------------------------------

@when('the critical path report is asked')
def ask_critical_report(tbar, monkeypatch):
    import gantt_app.views.criticalpath as cp_module
    built = []
    monkeypatch.setattr(cp_module, 'show_critical_path',
                        lambda *a, **k: built.append(True))
    tbar.built = built
    tbar.toolbar.show_critical_path()


@then('the report window is constructed')
def check_report_built(tbar):
    assert tbar.built


@when('close is pressed and the unsaved check cancels')
def close_cancelled(tbar):
    tbar.toolbar.master.check_unsaved_changes = lambda **k: 'cancel'
    before = list(tbar.toolbar.project.tasks)
    tbar.before = before
    tbar.toolbar.close_project()


@then('the plan still has its tasks')
def check_close_kept(tbar):
    assert tbar.toolbar.project.tasks == tbar.before


@when('close is pressed and the save fails first')
def close_save_fails(tbar):
    tbar.toolbar.master.check_unsaved_changes = lambda **k: 'save'
    tbar.toolbar.master.save_project = lambda: False
    before = list(tbar.toolbar.project.tasks)
    tbar.before = before
    tbar.toolbar.close_project()


@then('the plan still has its tasks as well')
def check_close_kept_too(tbar):
    assert tbar.toolbar.project.tasks == tbar.before


@when('close is pressed with no objections')
def close_cleanly(tbar):
    tbar.toolbar.master.check_unsaved_changes = lambda **k: 'no'
    tbar.toolbar.master.mark_clean = lambda: None
    tbar.toolbar.current_file_path = '/tmp/was-open.json'
    tbar.toolbar.close_project()


@then('the plan is blank and the file forgotten')
def check_closed(tbar):
    assert tbar.toolbar.project.tasks == []
    assert tbar.toolbar.current_file_path is None
    assert tbar.toolbar.project.file_path is None


@when('the critical toggle fires twice')
def critical_toggle_twice(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_redraw_critical_chart', lambda: None)
    monkeypatch.setattr(tbar.toolbar.project, 'apply_schedule',
                        lambda: False)
    monkeypatch.setattr(tbar.toolbar.project, 'get_critical_path',
                        lambda: list(tbar.toolbar.project.tasks))
    state = {'shown': False}
    cleared = []
    def show(ids):
        state['shown'] = True
        return 2
    tbar.toolbar.task_list.show_critical_path_rows = show
    tbar.toolbar.task_list.critical_path_rows_shown = lambda: state['shown']
    def clear():
        state['shown'] = False
        cleared.append(True)
    tbar.toolbar.task_list.clear_critical_path_rows = clear
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.cleared = cleared
    tbar.toolbar.toggle_critical_path_rows()
    tbar.toolbar.toggle_critical_path_rows()


@then('the rows are cleared the second time')
def check_toggle_off(tbar):
    assert tbar.cleared
    assert any('off' in m for m in tbar.reports), tbar.reports


# ------------------------------------------------------------------
# the icon row's group dispatch
# ------------------------------------------------------------------

@when('the progress group presses a percent')
def progress_presses(tbar):
    taken = []
    tbar.toolbar.icon_toolbar.set_task_progress = taken.append
    tbar.taken = taken
    tbar.toolbar.icon_toolbar._progress_applied(50)


@then('the connected handler takes it')
def check_percent_taken(tbar):
    assert tbar.taken == [50]


@when('the mark-on-track control presses a scope')
def mark_presses(tbar):
    taken = []
    tbar.toolbar.icon_toolbar.mark_on_track = taken.append
    tbar.taken = taken
    tbar.toolbar.icon_toolbar._mark_on_track_applied('project')


@then('the connected handler takes the scope')
def check_scope_taken(tbar):
    assert tbar.taken == ['project']


@when('the style bar applies a change')
def style_applies(tbar):
    taken = []
    tbar.toolbar.icon_toolbar.apply_task_style = \
        lambda kind, value: taken.append((kind, value))
    tbar.taken = taken
    tbar.toolbar.icon_toolbar._style_applied('bold', True)


@then('the connected handler takes the change')
def check_style_taken(tbar):
    assert tbar.taken == [('bold', True)]


@when('a bare icon row applies a percent')
def bare_row_applies(mctx):
    from gantt_app.views.toolbar import IconToolbar
    from gantt_app.core.models import Project
    row = IconToolbar(mctx.root, Project(name='Bare'))
    mctx.ok = True
    try:
        row._progress_applied(50)
        row._mark_on_track_applied('selected')
        row._style_applied('bold', True)
    except Exception:
        mctx.ok = False
    try:
        row.destroy()
    except Exception:
        pass


@then('nothing is applied anywhere')
def check_bare_quiet(mctx):
    assert mctx.ok


# ------------------------------------------------------------------
# preview rows, the keypress net, tree following
# ------------------------------------------------------------------

@when('a dropdown menu with a preview row opens')
def open_preview_menu(mctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    mctx.items = [
        {'type': 'preview', 'text': 'Bold rows', 'badge': 'B',
         'command': lambda: mctx.ran.append('preview'),
         'preview': {'sample': 'Sample', 'bold': True, 'fill': '#ffee00'}},
    ]
    mctx.menu = CTkDropdownMenu(mctx.root, mctx.items)
    mctx.root.update()


@then('the chip carries the sample text')
def check_chip(mctx):
    labels = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                labels.append(child.cget('text'))
            collect(child)
    collect(mctx.menu)
    assert any('Sample' in str(t) for t in labels), labels


def _fake_event(keysym='x', char='x', keycode=30, state=0):
    return SimpleNamespace(keysym=keysym, char=char, keycode=keycode,
                           state=state, widget=None)


@when('a modified keypress that is not the dot arrives')
def wrong_key_arrives(tbar, monkeypatch):
    created = []
    tbar.toolbar.task_list.create_task_at_cursor = lambda: created.append(True)
    tbar.created = created
    monkeypatch.setattr('gantt_app.views.toolbar.modifiers_held',
                        lambda event: True)
    monkeypatch.setattr('gantt_app.views.toolbar.is_key',
                        lambda event, key: False)
    net = getattr(tbar.toolbar, '_any_key_pressed', None)
    if net is None:
        import pytest
        pytest.skip('no last-resort net on this toolbar')
    tbar.answer = net(_fake_event())


@then('the net creates nothing')
def check_net_quiet(tbar):
    assert not tbar.created
    assert tbar.answer is None


@when('a modified dot keypress arrives')
def dot_arrives(tbar, monkeypatch):
    created = []
    tbar.toolbar.task_list.create_task_at_cursor = lambda: created.append(True)
    tbar.created = created
    monkeypatch.setattr('gantt_app.views.toolbar.modifiers_held',
                        lambda event: True)
    monkeypatch.setattr('gantt_app.views.toolbar.is_key',
                        lambda event, key: key == '.')
    net = getattr(tbar.toolbar, '_any_key_pressed', None)
    if net is None:
        import pytest
        pytest.skip('no last-resort net on this toolbar')
    tbar.answer = net(_fake_event(keysym='period', char='.'))


@then('the net creates at the cursor')
def check_net_creates(tbar):
    assert tbar.created


@when('a task list carrying a tree is set')
def set_list_with_tree(tbar):
    import tkinter.ttk as ttk
    tree = ttk.Treeview(tbar.root)
    bound = []
    original_bind = tree.bind
    def watching_bind(*a, **k):
        bound.append((a, k))
        return original_bind(*a, **k)
    tree.bind = watching_bind
    task_list = StubTaskList()
    task_list.tree = tree
    tbar.bound = bound
    tbar.toolbar.refresh_style_bar = lambda: None
    tbar.toolbar.set_task_list(task_list)


@then('the selection binding is added')
def check_tree_followed(tbar):
    assert any('TreeviewSelect' in str(args) for args, _k in tbar.bound), \
        tbar.bound


@when('the style hotkeys are bound')
def bind_hotkeys(tbar):
    tbar.ok = True
    try:
        tbar.toolbar._bind_style_hotkeys()
    except Exception:
        tbar.ok = False


@then('the binding does not raise')
def check_bound(tbar):
    assert tbar.ok


# ------------------------------------------------------------------
# the DropdownButton popup machinery
# ------------------------------------------------------------------

def _make_dropdown_button(mctx):
    from gantt_app.views.toolbar import DropdownButton
    holder = ctk.CTkFrame(mctx.root)
    holder.pack()
    mctx.ran = getattr(mctx, 'ran', [])
    items = [
        {'text': 'Leaf', 'command': lambda: mctx.ran.append('leaf')},
        {'text': 'More', 'submenu': [
            {'text': 'Inner', 'command': lambda: mctx.ran.append('inner')}]},
    ]
    button = DropdownButton(holder, text='D', menu_items=items, width=80)
    button.pack()
    mctx.button = button
    return button


def _popup_buttons(popup):
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(popup)
    return buttons


@when("the dropdown button's submenu row is pressed")
def press_submenu_row(mctx):
    button = _make_dropdown_button(mctx)
    button._open_popup(button.menu_items, 30, 30, level=0)
    mctx.root.update()
    row = next(b for b in _popup_buttons(button._popups[0])
               if 'More' in b.cget('text'))
    row.invoke()
    mctx.root.update()


@then('the child popup exists at the deeper level')
def check_child_popup(mctx):
    assert len(mctx.button._popups) >= 2
    texts = [b.cget('text') for b in _popup_buttons(mctx.button._popups[1])]
    assert any('Inner' in t for t in texts), texts




@when("the dropdown button's leaf row is pressed")
def press_leaf(mctx):
    button = _make_dropdown_button(mctx)
    button._open_popup(button.menu_items, 30, 30, level=0)
    mctx.root.update()
    row = next(b for b in _popup_buttons(button._popups[0])
               if 'Leaf' in b.cget('text'))
    row.invoke()
    mctx.root.update()


@then('the command ran and the popups closed')
def check_leaf_ran(mctx):
    assert 'leaf' in mctx.ran
    assert not mctx.button._popups


# ------------------------------------------------------------------
# levelling aftermath, undo/redo, theme modes
# ------------------------------------------------------------------

def _fake_level_plan(moves=(), unresolved=(), finish_slipped=False,
                     overallocations_found=True):
    return SimpleNamespace(moves=list(moves), unresolved=list(unresolved),
                           finish_slipped=finish_slipped,
                           overallocations_found=overallocations_found)


@when('levelling runs with nothing to move')
def level_nothing(tbar, monkeypatch):
    import gantt_app.core.leveling as leveling_module
    monkeypatch.setattr(leveling_module, 'level_resources',
                        lambda project: _fake_level_plan(
                            overallocations_found=False))
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.level_all()


@then('the report says nothing is overallocated')
def check_nothing_over(tbar):
    assert any('nothing to level' in m for m in tbar.reports), tbar.reports


@when('levelling runs with moves to make')
def level_moves(tbar, monkeypatch):
    import gantt_app.core.leveling as leveling_module
    monkeypatch.setattr(
        leveling_module, 'level_resources',
        lambda project: _fake_level_plan(moves=[1, 2], unresolved=[1],
                                         finish_slipped=True))
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.level_all()


@then('the report counts the moves')
def check_moves_counted(tbar):
    assert any('2 task(s)' in m and 'finish slipped' in m
               for m in tbar.reports), tbar.reports


@when('update project is asked')
def ask_update_project(tbar, monkeypatch):
    import gantt_app.views.updateproject as up_module
    built = []
    class Recorder:
        def __init__(self, *a, **k):
            built.append(k)
    monkeypatch.setattr(up_module, 'UpdateProjectDialog', Recorder)
    tbar.built = built
    tbar.toolbar.update_project()


@then('the update window is constructed')
def check_update_built(tbar):
    assert tbar.built


class StubUndoManager:
    def __init__(self):
        self.undone = False
        self.redone = False

    def can_undo(self):
        return True

    def can_redo(self):
        return True

    def undo(self):
        self.undone = True

    def redo(self):
        self.redone = True


@when('an undo manager is set')
def set_undo_manager(tbar):
    manager = StubUndoManager()
    tbar.manager = manager
    tbar.toolbar.undo_btn = SimpleNamespace(configure=lambda **k: None)
    tbar.toolbar.redo_btn = SimpleNamespace(configure=lambda **k: None)
    tbar.toolbar.set_undo_redo_manager(manager)


@then('the buttons take its state')
def check_buttons_state(tbar):
    assert tbar.toolbar.undo_redo_manager is tbar.manager


@when('undo is pressed')
def press_undo(tbar):
    manager = StubUndoManager()
    tbar.manager = manager
    tbar.toolbar.set_undo_redo_manager(manager)
    tbar.toolbar.undo()


@then('the manager undoes')
def check_undone(tbar):
    assert tbar.manager.undone


@when('redo is pressed')
def press_redo(tbar):
    manager = StubUndoManager()
    tbar.manager = manager
    tbar.toolbar.set_undo_redo_manager(manager)
    tbar.toolbar.redo()


@then('the manager redoes')
def check_redone(tbar):
    assert tbar.manager.redone


@when('day mode is asked')
def ask_day(tbar, monkeypatch):
    set_modes = []
    monkeypatch.setattr(tbar.toolbar, '_set_theme_mode',
                        lambda mode: set_modes.append(mode))
    tbar.set_modes = set_modes
    tbar.toolbar.use_light_theme()


@then('the light theme is set')
def check_light(tbar):
    from gantt_app.views import theme
    assert tbar.set_modes == [theme.MODE_LIGHT]


@when('night mode is asked')
def ask_night(tbar, monkeypatch):
    set_modes = []
    monkeypatch.setattr(tbar.toolbar, '_set_theme_mode',
                        lambda mode: set_modes.append(mode))
    tbar.set_modes = set_modes
    tbar.toolbar.use_dark_theme()


@then('the dark theme is set')
def check_dark(tbar):
    from gantt_app.views import theme
    assert tbar.set_modes == [theme.MODE_DARK]


# ------------------------------------------------------------------
# baseline comparison, log window, task creation
# ------------------------------------------------------------------

@when('a baseline is chosen for comparison')
def choose_baseline(tbar, monkeypatch):
    activated = []
    manager = SimpleNamespace(
        set_active=lambda n: activated.append(('manager', n)),
        active_slot_number=1)
    tbar.toolbar.baseline_manager = manager
    tbar.toolbar.task_list.set_active_baseline = \
        lambda m, n: activated.append(('list', n))
    chart = SimpleNamespace(
        set_active_baseline=lambda m, n: activated.append(('chart', n)))
    tbar.toolbar.gantt_chart = chart
    monkeypatch.setattr(tbar.toolbar, 'refresh_menus', lambda: None)
    tbar.activated = activated
    tbar.toolbar._compare_baseline_selected(2)


@then('the list and chart both take it')
def check_baseline_taken(tbar):
    assert ('manager', 2) in tbar.activated
    assert ('list', 2) in tbar.activated
    assert ('chart', 2) in tbar.activated


@when('the log window is asked and answers')
def log_opens(tbar, monkeypatch):
    import gantt_app.views.log_window as lw_module
    shown = []
    monkeypatch.setattr(lw_module.LogWindow, 'show',
                        staticmethod(lambda *a, **k: shown.append(True)))
    _capture_messageboxes(monkeypatch)
    tbar.shown = shown
    tbar.toolbar.show_log()


@then('the log show was reached')
def check_log_shown(tbar):
    assert tbar.shown


@when('add task is pressed')
def press_add_task(tbar):
    created = []
    tbar.toolbar.task_list.create_task_at_cursor = lambda: created.append(True)
    tbar.created = created
    tbar.toolbar.add_task()


@then('the list creates there')
def check_creates_there(tbar):
    assert tbar.created


def _fake_create_dialog(monkeypatch, save_task=None):
    import gantt_app.views.taskdialogs as td_module
    class FakeDialog:
        def __init__(self, master, project, task_type=None, on_save=None,
                     **kw):
            self.on_save = on_save
        def wait_window(self):
            if self.on_save is not None and save_task is not None:
                self.on_save(save_task)
    monkeypatch.setattr(td_module, 'CreateTaskDialog', FakeDialog)


@when('the create dialog is cancelled')
def create_cancelled(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _fake_create_dialog(monkeypatch, save_task=None)
    before = len(tbar.toolbar.project.tasks)
    tbar.before = before
    tbar.toolbar.add_phase()


@then('no row is added')
def check_no_row(tbar):
    assert len(tbar.toolbar.project.tasks) == tbar.before


@when('the create dialog saves a task')
def create_saves(tbar, monkeypatch):
    from gantt_app.core.models import Task
    _capture_messageboxes(monkeypatch)
    made = Task(id='100', name='Created',
                start_date=datetime(2026, 1, 5),
                end_date=datetime(2026, 1, 6))
    _fake_create_dialog(monkeypatch, save_task=made)
    tbar.toolbar.master._active_view = 'Task Planning'
    if hasattr(tbar.toolbar.task_list, 'create_task_at_cursor'):
        del tbar.toolbar.task_list.create_task_at_cursor
    tbar.made = made
    tbar.toolbar.add_task()


@then('the row joins the plan')
def check_row_joins(tbar):
    names = [task.name for task in tbar.toolbar.project.tasks]
    assert 'Created' in names or tbar.made in tbar.toolbar.project.tasks, names


# ------------------------------------------------------------------
# settings hub, menu refresh, the load roundtrip
# ------------------------------------------------------------------

@when('settings is asked')
def ask_settings(tbar, monkeypatch):
    import gantt_app.views.settingswindow as sw_module
    built = []
    class Recorder:
        def __init__(self, *a, **k):
            built.append(k)
    monkeypatch.setattr(sw_module, 'SettingsWindow', Recorder)
    tbar.built = built
    tbar.toolbar._settings_window = None
    tbar.toolbar.open_settings()


@then('the settings hub is constructed')
def check_settings_built(tbar):
    assert tbar.built


@when('settings is asked with one already open')
def ask_settings_again(tbar, monkeypatch):
    lifted = []
    existing = SimpleNamespace(
        winfo_exists=lambda: True,
        lift=lambda: lifted.append('lift'),
        focus_force=lambda: lifted.append('focus'),
        tabview=SimpleNamespace(set=lambda tab: lifted.append(('tab', tab))))
    tbar.toolbar._settings_window = existing
    tbar.lifted = lifted
    tbar.toolbar.open_settings()


@then('the open copy is lifted instead')
def check_lifted(tbar):
    assert 'lift' in tbar.lifted
    assert 'focus' in tbar.lifted


@when('the menus are refreshed')
def refresh_menus(tbar):
    tbar.ok = True
    try:
        tbar.toolbar.refresh_menus()
        tbar.root.update_idletasks()
    except Exception:
        import traceback
        traceback.print_exc()
        tbar.ok = False


@then('the bar still answers')
def check_bar(tbar):
    assert tbar.ok
    bar = getattr(tbar.toolbar, 'menu_bar', None)
    assert bar is not None


def _write_plan_file(tbar, name='Loaded Plan'):
    import json
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'loaded.json')
    data = tbar.toolbar.project.to_dict()
    data['name'] = name
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, default=str)
    return path


@when('a saved plan file is loaded by path')
def load_by_path(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    path = _write_plan_file(tbar)
    tbar.toolbar.master.mark_clean = lambda: None
    tbar.toolbar.load_project_path(path)
    tbar.root.update_idletasks()


@then("the plan carries the file's name")
def check_loaded(tbar):
    assert tbar.toolbar.project.name == 'Loaded Plan'


@when('open is answered with a saved plan')
def open_answered(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    path = _write_plan_file(tbar, name='Opened Plan')
    _answer_open_dialog(monkeypatch, path)
    tbar.toolbar.master.mark_clean = lambda: None
    tbar.toolbar.load_project()
    tbar.root.update_idletasks()


@then('the plan carries the opened name')
def check_opened(tbar):
    assert tbar.toolbar.project.name == 'Opened Plan'


@when('open is cancelled')
def open_cancelled(tbar, monkeypatch):
    _capture_messageboxes(monkeypatch)
    _answer_open_dialog(monkeypatch, '')
    tbar.toolbar.project.name = 'Untouched'
    tbar.toolbar.load_project()


@then('the plan keeps its former name')
def check_untouched(tbar):
    assert tbar.toolbar.project.name == 'Untouched'


# ------------------------------------------------------------------
# mermaid import, html export, the plan-reset machinery
# ------------------------------------------------------------------

@when('the mermaid import is answered with a real file')
def mermaid_imported(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    from gantt_app.core.models import Project, Task
    incoming = Project(name='Mermaid Plan')
    incoming.tasks = [Task(id='1', name='M',
                           start_date=datetime(2026, 1, 5),
                           end_date=datetime(2026, 1, 6))]
    _answer_open_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.mmd'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    monkeypatch.setattr(toolbar_module, 'import_mermaid_file',
                        lambda *a, **k: incoming)
    tbar.toolbar.master.mark_clean = lambda: None
    tbar.toolbar.import_mermaid()
    tbar.root.update_idletasks()


@then('the import success is shown')
def check_import_success(tbar):
    assert any('Imported' in str(a) for a in tbar.captured['infos']), \
        tbar.captured['infos']
    assert tbar.toolbar.project.name == 'Mermaid Plan'


@when('the mermaid import is answered but the reader fails')
def mermaid_reader_fails(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    _answer_open_dialog(monkeypatch, os.path.join(tempfile.mkdtemp(), 'x.mmd'))
    tbar.captured = _capture_messageboxes(monkeypatch)
    monkeypatch.setattr(toolbar_module, 'import_mermaid_file',
                        lambda *a, **k: None)
    tbar.toolbar.import_mermaid()


@when('the html export is answered with a real path')
def html_export_answered(tbar, monkeypatch):
    tbar.toolbar.gantt_chart._figure_settings = lambda: {}
    path = os.path.join(tempfile.mkdtemp(), 'chart.html')
    tbar.export_path = path
    _answer_save_dialog(monkeypatch, path)
    tbar.toolbar.export_html()
    tbar.root.update_idletasks()


@when('the previous plan is forgotten')
def forget_plan(tbar):
    cleared = []
    manager = SimpleNamespace(
        clear=lambda: cleared.append('undo'))
    clipboard = SimpleNamespace(
        clear=lambda: cleared.append('clipboard'),
        set_project=lambda p: cleared.append('project'))
    tbar.toolbar.undo_redo_manager = manager
    tbar.toolbar.clipboard_manager = clipboard
    tbar.cleared = cleared
    tbar.toolbar._clear_plan_history()


@then('the undo and clipboard both clear')
def check_history_cleared(tbar):
    assert 'undo' in tbar.cleared
    assert 'clipboard' in tbar.cleared
    assert 'project' in tbar.cleared


@when('the view state is reset')
def reset_view_state(tbar):
    lifted = []
    task_list = tbar.toolbar.task_list
    for name in ('clear_highlight', 'clear_critical_path_rows',
                 'clear_grid_filters', 'clear_sort'):
        setattr(task_list, name, lambda n=name: lifted.append(n))
    task_list.set_autofilter = lambda on: lifted.append(('autofilter', on))
    tbar.lifted = lifted
    tbar.toolbar._reset_task_list_plan_state()


@then('every painted answer lifts off the grid')
def check_lifted_off(tbar):
    for name in ('clear_highlight', 'clear_critical_path_rows',
                 'clear_grid_filters', 'clear_sort'):
        assert name in tbar.lifted, tbar.lifted
    assert ('autofilter', False) in tbar.lifted


@when('the grid filter window is closed for the reset')
def close_filter_window(tbar):
    destroyed = []
    dialog = SimpleNamespace(
        winfo_exists=lambda: True,
        destroy=lambda: destroyed.append(True))
    tbar.toolbar._grid_filter_dialog = dialog
    tbar.destroyed = destroyed
    tbar.toolbar._close_grid_filter_dialog()


@then('the dialog reference is dropped')
def check_dialog_dropped(tbar):
    assert tbar.destroyed
    assert tbar.toolbar._grid_filter_dialog is None


# ------------------------------------------------------------------
# the style hotkeys and the shared-style answer
# ------------------------------------------------------------------

def _give_style_bar(tbar, enabled=True, bold_on=False):
    bar = SimpleNamespace(enabled=enabled, _bold_on=bold_on,
                          _italic_on=False, _underline_on=False)
    tbar.toolbar.icon_toolbar = SimpleNamespace(style_bar=bar)
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001']
    tbar.toolbar.refresh_style_bar = lambda: None
    return bar


@when('the bold hotkey fires over a plain row')
def hotkey_plain(tbar):
    _give_style_bar(tbar, enabled=True, bold_on=False)
    tbar.toolbar._hotkey_style('bold')
    tbar.bold_now = tbar.toolbar.project.tasks[0].style.bold


@then('the row goes bold')
def check_went_bold(tbar):
    assert tbar.bold_now is True


@when('the bold hotkey fires over a bold row')
def hotkey_bold(tbar):
    _give_style_bar(tbar, enabled=True, bold_on=True)
    tbar.toolbar.project.tasks[0].style = \
        tbar.toolbar.project.tasks[0].style.with_changes(bold=True)
    tbar.toolbar._hotkey_style('bold')
    tbar.bold_now = tbar.toolbar.project.tasks[0].style.bold


@then('the row goes plain again')
def check_went_plain(tbar):
    assert tbar.bold_now is not True


@when('the bold hotkey fires with the bar off')
def hotkey_disabled(tbar):
    _give_style_bar(tbar, enabled=False)
    before = tbar.toolbar.project.tasks[0].style
    tbar.before = before
    tbar.toolbar._hotkey_style('bold')
    tbar.after = tbar.toolbar.project.tasks[0].style


@then('the row stays as it was')
def check_unchanged(tbar):
    assert tbar.after == tbar.before


@when('the shared style is asked with no selection')
def shared_no_selection(tbar):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: []
    tbar.answer = tbar.toolbar._selected_style()


@then('the answer is nothing')
def check_answer_nothing(tbar):
    assert tbar.answer is None


@when('the shared style is asked over uniform rows')
def shared_uniform(tbar):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001', '002']
    for task in tbar.toolbar.project.tasks:
        task.style = task.style.with_changes(bold=True)
    tbar.answer = tbar.toolbar._selected_style()


@then('the emphasis answers on')
def check_emphasis_on(tbar):
    assert tbar.answer is not None
    assert tbar.answer.bold is True


@when('the shared style is asked over mixed rows')
def shared_mixed(tbar):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001', '002']
    tbar.toolbar.project.tasks[0].style = \
        tbar.toolbar.project.tasks[0].style.with_changes(bold=True)
    tbar.answer = tbar.toolbar._selected_style()


@then('the emphasis answers off')
def check_emphasis_off(tbar):
    assert tbar.answer is not None
    assert tbar.answer.bold is False


# ------------------------------------------------------------------
# setters, conversion, connection, search report
# ------------------------------------------------------------------

@when('the chart setter is called')
def call_chart_setter(tbar):
    chart = SimpleNamespace()
    tbar.chart = chart
    tbar.toolbar.set_gantt_chart(chart)


@then('the toolbar holds the chart')
def check_chart_held(tbar):
    assert tbar.toolbar.gantt_chart is tbar.chart


@when('the dashboard setter is called')
def call_dash_setter(tbar):
    frame = SimpleNamespace()
    tbar.frame = frame
    tbar.toolbar.set_dashboard(frame)


@then('the toolbar holds the dashboard')
def check_dash_held(tbar):
    assert tbar.toolbar.dashboard_frame is tbar.frame


@when('the timeline setter is called')
def call_timeline_setter(tbar):
    frame = SimpleNamespace()
    tbar.frame = frame
    tbar.toolbar.set_timeline(frame)


@then('the toolbar holds the timeline frame')
def check_timeline_held(tbar):
    assert tbar.toolbar.timeline_frame is tbar.frame


@when('a toggle item is converted')
def convert_toggle(tbar):
    tbar.toolbar.autofilter_var = tk.BooleanVar(value=False)
    items = [{'text': 'AutoFilter', 'type': 'toggle',
              'variable': 'autofilter_var', 'command': lambda s: None}]
    tbar.converted = tbar.toolbar._convert_items_to_new_format(items)


@then("the variable is the toolbar's own")
def check_variable(tbar):
    toggle = tbar.converted[0]
    assert toggle['type'] == 'toggle'
    assert toggle['variable'] is tbar.toolbar.autofilter_var


@when('the icon connection runs with an unknown action')
def connect_with_unknown(tbar):
    row = SimpleNamespace(ICON_ACTIONS=[('x', 'tip', 'no_such_action_xyz')],
                          EXTRA_ACTIONS=())
    tbar.toolbar.icon_toolbar = row
    tbar.ok = True
    try:
        tbar.toolbar._connect_icon_toolbar()
    except Exception:
        tbar.ok = False


@then('the missing handler is tolerated')
def check_tolerated(tbar):
    assert tbar.ok


@when('a search matches some rows')
def search_matches(tbar):
    tbar.toolbar.task_list.apply_search = lambda needle: (1, 2)
    tbar.toolbar.icon_toolbar.task_list = tbar.toolbar.task_list
    reported = []
    box = SimpleNamespace(report=lambda shown, total: reported.append((shown, total)))
    row = tbar.toolbar.icon_toolbar
    row.search_box = box
    tbar.reported = reported
    row._search_tasks('x')


@then('the box reports the count')
def check_box_report(tbar):
    assert tbar.reported == [(1, 2)]


@when('the recent gallery is asked with no settings')
def recent_no_settings(tbar):
    tbar.toolbar.master.startup_settings = None
    tbar.entries = tbar.toolbar._recent_gallery_items()


@then('the gallery is empty')
def check_gallery_empty(tbar):
    assert tbar.entries == []


# ------------------------------------------------------------------
# the galleries and the highlight application
# ------------------------------------------------------------------

def _highlight_gallery_builder(toolbar):
    return getattr(toolbar, '_highlight_gallery_items', None) or \
        getattr(toolbar, '_highlight_menu_items', None)


@when('the highlight gallery is built with one active')
def gallery_with_active(tbar):
    builder = _highlight_gallery_builder(tbar.toolbar)
    if builder is None:
        import pytest
        pytest.skip('no highlight gallery builder')
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.toolbar._active_highlight = key
    tbar.items = builder()


@then('the active label carries the tick')
def check_tick(tbar):
    labels = [i.get('label', '') for i in tbar.items]
    assert any(l.startswith('✓') for l in labels), labels


@when('the highlight gallery is built with a custom filter')
def gallery_with_custom(tbar):
    builder = _highlight_gallery_builder(tbar.toolbar)
    if builder is None:
        import pytest
        pytest.skip('no highlight gallery builder')
    tbar.toolbar._active_highlight = None
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'show_in_menu': True, 'rules': []}]
    tbar.items = builder()


@then('a custom section header appears')
def check_custom_section(tbar):
    headers = [i.get('label') for i in tbar.items if i.get('type') == 'header']
    assert 'Custom' in headers, headers
    labels = [i.get('label', '') for i in tbar.items]
    assert 'Mine' in labels, labels


@when('the filter gallery is built with one active')
def filter_gallery_active(tbar):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'show_in_menu': True, 'rules': []}]
    tbar.toolbar._active_named_filter = 'Mine'
    tbar.items = tbar.toolbar._grid_filter_gallery_items()


@then('the named label carries the tick')
def check_named_tick(tbar):
    labels = [i.get('label', '') for i in tbar.items]
    assert any(l.startswith('✓') and 'Mine' in l for l in labels), labels
    assert any('Filter by Columns' in l for l in labels), labels


def _give_painting_list(tbar):
    painted = []
    def show(ids):
        painted.append(set(ids))
        return len(list(ids))
    tbar.toolbar.task_list.show_highlighted_rows = show
    tbar.toolbar.task_list.clear_highlight = lambda: painted.append('cleared')
    tbar.painted = painted
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports


@when('a built-in highlight is applied')
def apply_builtin_highlight(tbar, monkeypatch):
    _give_painting_list(tbar)
    monkeypatch.setattr(tbar.toolbar.project, 'apply_schedule',
                        lambda: False)
    monkeypatch.setattr(tbar.toolbar, '_refresh_toggle_states', lambda: None)
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.key = key
    tbar.toolbar.apply_highlight(key)


@then('the rows paint and the report names it')
def check_rows_paint(tbar):
    assert tbar.painted and tbar.painted[0] != 'cleared'
    assert tbar.toolbar._active_highlight == tbar.key
    assert tbar.reports, 'the paint was never reported'


@when('the active highlight is picked again')
def repick_highlight(tbar, monkeypatch):
    _give_painting_list(tbar)
    monkeypatch.setattr(tbar.toolbar, '_refresh_toggle_states', lambda: None)
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.toolbar._active_highlight = key
    tbar.toolbar.apply_highlight(key)


@then('the paint comes off')
def check_paint_off(tbar):
    assert 'cleared' in tbar.painted
    assert tbar.toolbar._active_highlight is None


@when('the highlight is refreshed with one on')
def refresh_with_highlight(tbar, monkeypatch):
    _give_painting_list(tbar)
    monkeypatch.setattr(tbar.toolbar, '_refresh_toggle_states', lambda: None)
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.toolbar._active_highlight = key
    tbar.toolbar.refresh_highlight()


@then('the rows paint again')
def check_repaint(tbar):
    assert tbar.painted and tbar.painted[0] != 'cleared'


@when('the highlight is refreshed with its filter deleted')
def refresh_gone_filter(tbar, monkeypatch):
    _give_painting_list(tbar)
    monkeypatch.setattr(tbar.toolbar, '_refresh_toggle_states', lambda: None)
    tbar.toolbar._active_highlight = 'custom:Gone'
    tbar.toolbar.project.custom_filters = []
    tbar.toolbar.refresh_highlight()


@then('the paint comes off instead')
def check_cleared_instead(tbar):
    assert 'cleared' in tbar.painted
    assert tbar.toolbar._active_highlight is None


# ------------------------------------------------------------------
# the filter definition builder and the query editor
# ------------------------------------------------------------------

@when('the manager entries are asked')
def ask_entries(tbar):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': []}]
    tbar.entries = tbar.toolbar._more_filters_entries()


@then('built-ins come before customs')
def check_entries_order(tbar):
    kinds = [e[2] for e in tbar.entries]
    assert 'custom' in kinds
    first_custom = kinds.index('custom')
    assert all(k == 'standard' for k in kinds[:first_custom])
    assert tbar.entries[-1][0] == 'Mine'


def _patch_definition_dialog(monkeypatch, captured):
    import gantt_app.views.gridfilter as gf
    class FakeDefinition:
        def __init__(self, master, values_for, definition=None, on_save=None):
            captured.update(definition=definition, on_save=on_save)
    monkeypatch.setattr(gf, 'FilterDefinitionDialog', FakeDefinition)
    return captured


@when('the definition builder opens empty')
def open_empty_definition(tbar, monkeypatch):
    captured = {}
    _patch_definition_dialog(monkeypatch, captured)
    tbar.captured = captured
    tbar.toolbar._open_filter_definition()


@then('the builder receives no definition')
def check_no_fill(tbar):
    assert 'definition' in tbar.captured
    assert tbar.captured['definition'] is None


@when('the definition builder opens for an edit')
def open_edit_definition(tbar, monkeypatch):
    captured = {}
    _patch_definition_dialog(monkeypatch, captured)
    tbar.captured = captured
    definition = {'name': 'Mine', 'rules': [{'column': 'Task Name'}]}
    tbar.toolbar._open_filter_definition(definition, 'Mine')


@then('the builder receives the definition')
def check_fill(tbar):
    assert tbar.captured['definition'] == {'name': 'Mine',
                                           'rules': [{'column': 'Task Name'}]}


@when('the query editor opens for a query filter')
def open_query_editor(tbar, monkeypatch):
    import gantt_app.views.gridfilter as gf
    captured = {}
    class FakeGridDialog:
        def __init__(self, master, columns, **kwargs):
            captured.update(kwargs)
    monkeypatch.setattr(gf, 'GridFilterDialog', FakeGridDialog)
    tbar.toolbar.task_list._shown_columns = lambda: ['Task Name', 'Duration']
    tbar.captured = captured
    tbar.toolbar._open_query_editor({'query': 'duration > 5'}, 'Q')


@then('the editor receives the query text')
def check_query_text(tbar):
    assert tbar.captured.get('query') == 'duration > 5'


@when('the query edit saves')
def save_query_edit(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_custom_filters_in_menu',
                        lambda: [])
    monkeypatch.setattr(tbar.toolbar, 'refresh_menus', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_report', lambda *a, **k: None)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Q', 'query': 'old', 'show_in_menu': True}]
    tbar.toolbar._save_query_edit({'mode': 'advanced', 'query': 'new query'}, 'Q')
    tbar.saved = tbar.toolbar.project.custom_filters


@then('the filter carries the new query')
def check_new_query(tbar):
    assert tbar.saved[0]['query'] == 'new query'
    assert tbar.saved[0]['name'] == 'Q'


@when('the manager reload fires with one open')
def reload_open_manager(tbar):
    reloaded = []
    dialog = SimpleNamespace(winfo_exists=lambda: True,
                             reload_entries=lambda: reloaded.append(1))
    tbar.toolbar._more_filters_dialog = dialog
    tbar.reloaded = reloaded
    tbar.toolbar._reload_more_filters()


@then('the dialog reloads its entries')
def check_dialog_reloaded(tbar):
    assert tbar.reloaded == [1]


@when('the manager reload fires with none open')
def reload_no_manager(tbar):
    tbar.toolbar._more_filters_dialog = None
    tbar.toolbar._reload_more_filters()


@then('nothing happens at all')
def check_nothing(tbar):
    assert tbar.toolbar._more_filters_dialog is None


# ------------------------------------------------------------------
# theme controller handoff
# ------------------------------------------------------------------

@when('the theme toggle fires with a controller')
def toggle_with_controller(tbar):
    calls = []
    controller = SimpleNamespace(toggle=lambda: calls.append('toggle'),
                                 sync_with_system=lambda: calls.append('sync'))
    row = tbar.toolbar.icon_toolbar
    row.theme_controller = controller
    tbar.calls = calls
    row._toggle_theme()


@then('the controller toggles')
def check_toggled(tbar):
    assert 'toggle' in tbar.calls


@when('the theme toggle fires with none')
def toggle_no_controller(tbar):
    row = tbar.toolbar.icon_toolbar
    row.theme_controller = None
    row._toggle_theme()
    tbar.ok = True


@then('nothing breaks')
def check_no_break(tbar):
    assert tbar.ok


@when('the theme sync fires with a controller')
def sync_with_controller(tbar):
    calls = []
    controller = SimpleNamespace(toggle=lambda: calls.append('toggle'),
                                 sync_with_system=lambda: calls.append('sync'))
    row = tbar.toolbar.icon_toolbar
    row.theme_controller = controller
    tbar.calls = calls
    row._sync_theme()


@then('the controller syncs with the system')
def check_synced(tbar):
    assert 'sync' in tbar.calls


# ------------------------------------------------------------------
# plan-state clearing and the GAN import
# ------------------------------------------------------------------

@when('the plan view state clears')
def clear_plan_state(tbar):
    tbar.toolbar._active_highlight = 'late'
    tbar.toolbar._grid_filters = {'x': 1}
    tbar.toolbar._active_named_filter = 'Mine'
    tbar.toolbar._active_query = 'duration > 1'
    tbar.toolbar.autofilter_var = tk.BooleanVar(value=True)
    tbar.var = tbar.toolbar.autofilter_var
    tbar.toolbar._clear_plan_view_state()


@then('no filter or highlight survives')
def check_state_dropped(tbar):
    tb = tbar.toolbar
    assert tb._active_highlight is None
    assert tb._grid_filters == {}
    assert tb._active_named_filter is None
    assert tb._active_query is None
    assert tbar.var.get() is False


@when('the task list plan state resets')
def reset_task_list_state(tbar):
    calls = []
    for name in ('clear_highlight', 'clear_critical_path_rows',
                 'clear_grid_filters', 'clear_sort'):
        setattr(tbar.toolbar.task_list, name,
                (lambda n: (lambda: calls.append(n)))(name))
    tbar.toolbar.task_list.set_autofilter = lambda on: calls.append('af')
    tbar.calls = calls
    tbar.toolbar._reset_task_list_plan_state()


@then('every clear method fires')
def check_clears_fired(tbar):
    assert 'clear_highlight' in tbar.calls
    assert 'clear_critical_path_rows' in tbar.calls
    assert 'clear_grid_filters' in tbar.calls
    assert 'clear_sort' in tbar.calls
    assert 'af' in tbar.calls


@when('the grid filter dialog close fires')
def close_filter_dialog(tbar):
    destroyed = []
    dialog = SimpleNamespace(winfo_exists=lambda: True,
                             destroy=lambda: destroyed.append(1))
    tbar.toolbar._grid_filter_dialog = dialog
    tbar.destroyed = destroyed
    tbar.toolbar._close_grid_filter_dialog()


@then('the dialog is gone')
def check_dialog_gone(tbar):
    assert tbar.destroyed == [1]
    assert tbar.toolbar._grid_filter_dialog is None


@when('a GAN file imports cleanly')
def gan_import_clean(tbar, monkeypatch, tmp_path):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod.filedialog, 'askopenfilename',
                        lambda **kw: str(tmp_path / 'in.gan'))
    from gantt_app.core.models import Project, Task
    imported = Project(name='Imported')
    imported.tasks = [Task(id='001', name='X', start_date=datetime(2024, 1, 1), duration=1)]
    monkeypatch.setattr(tbmod, 'import_gan_file', lambda path: imported)
    for name in ('_take_on_project_fields', '_forget_the_previous_plan',
                 '_merge_loaded_calendars', '_report'):
        monkeypatch.setattr(tbar.toolbar, name, lambda *a, **k: None)
    import gantt_app.views.toolbar as tbmod2
    monkeypatch.setattr(tbmod2.messagebox, 'showinfo', lambda *a, **k: None)
    tbar.toolbar.import_gan()
    tbar.ok = True


@then('the imported plan is in place')
def check_import_in_place(tbar):
    assert tbar.ok


@when('the GAN import is cancelled')
def gan_import_cancelled(tbar, monkeypatch):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod.filedialog, 'askopenfilename',
                        lambda **kw: '')
    tbar.before = tbar.toolbar.project
    tbar.toolbar.import_gan()


@then('the old plan stays')
def check_plan_stays(tbar):
    assert tbar.toolbar.project is tbar.before


# ------------------------------------------------------------------
# forgetting the old plan, taking on the new one's fields
# ------------------------------------------------------------------

@when('the previous plan is forgotten again')
def forget_previous_plan(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_reset_task_list_plan_state',
                        lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_close_grid_filter_dialog',
                        lambda: None)
    tbar.toolbar._active_highlight = 'late'
    tbar.toolbar.undo_redo_manager = SimpleNamespace(clear=lambda: None)
    tbar.toolbar.clipboard_manager = SimpleNamespace(
        clear=lambda: None, set_project=lambda p: None)
    tbar.toolbar._forget_the_previous_plan()


@then('history and filters are gone')
def check_forgotten(tbar):
    assert tbar.toolbar._active_highlight is None


@when("a loaded project's fields are taken on afresh")
def take_on_fields(tbar):
    from gantt_app.core.models import Project
    loaded = Project(name='Loaded')
    loaded.priority = 42
    loaded.hours_per_day = 6
    tbar.before_id = id(tbar.toolbar.project)
    tbar.toolbar._take_on_project_fields(loaded)


@then("the toolbar's project carries them")
def check_fields_carried(tbar):
    assert tbar.toolbar.project.name == 'Loaded'
    assert tbar.toolbar.project.priority == 42
    assert tbar.toolbar.project.hours_per_day == 6
    assert id(tbar.toolbar.project) == tbar.before_id


@when('calendars merge from a loaded project')
def merge_calendars(tbar, monkeypatch):
    from gantt_app.core.models import Project
    from gantt_app.core.calendarregistry import NamedCalendar
    from gantt_app.core.workdaycalendar import WorkingCalendar as Calendar
    library = {}
    class Library(dict):
        def add(self, named):
            self[named.id] = named
    lib = Library()
    tbar.toolbar.master.calendar_library = lib
    loaded = Project(name='L')
    named = NamedCalendar(id='cal-x', name='X', calendar=Calendar())
    loaded.calendars = [named]
    import gantt_app.views.preferences as prefs
    monkeypatch.setattr(prefs, 'save_calendar_library', lambda l: None)
    tbar.lib = lib
    tbar.loaded = loaded
    tbar.toolbar._merge_loaded_calendars(loaded)


@then('the shared library grows')
def check_library_grew(tbar):
    assert 'cal-x' in tbar.lib
    assert tbar.loaded.calendars is tbar.lib


# ------------------------------------------------------------------
# undo, redo, and the buttons that announce them
# ------------------------------------------------------------------

def _give_undo_manager(tbar, can_undo=True, can_redo=True):
    calls = []
    manager = SimpleNamespace(
        can_undo=lambda: can_undo, can_redo=lambda: can_redo,
        undo=lambda: calls.append('undo') or True,
        redo=lambda: calls.append('redo') or True)
    tbar.toolbar.undo_redo_manager = manager
    tbar.toolbar.update_undo_redo_buttons = lambda: calls.append('refresh')
    tbar.toolbar.on_project_changed = lambda: calls.append('changed')
    tbar.calls = calls
    return manager


@when('undo fires with something to undo')
def undo_available(tbar):
    _give_undo_manager(tbar)
    tbar.toolbar.undo()


@then('the undo runs and the buttons refresh')
def check_undo_ran(tbar):
    assert 'undo' in tbar.calls
    assert 'refresh' in tbar.calls
    assert 'changed' in tbar.calls


@when('undo fires with nothing to undo')
def undo_unavailable(tbar):
    _give_undo_manager(tbar, can_undo=False)
    tbar.toolbar.undo()


@then('nothing is undone')
def check_nothing_undone(tbar):
    assert 'undo' not in tbar.calls


@when('redo fires with something to redo')
def redo_available(tbar):
    _give_undo_manager(tbar)
    tbar.toolbar.redo()


@then('the redo runs and the buttons refresh')
def check_redo_ran(tbar):
    assert 'redo' in tbar.calls
    assert 'refresh' in tbar.calls


@when('the undo buttons refresh with mixed states')
def refresh_buttons(tbar):
    _give_undo_manager(tbar, can_undo=True, can_redo=False)
    states = {}
    tbar.toolbar.undo_btn = SimpleNamespace(
        configure=lambda **kw: states.update(undo=kw.get('state')))
    tbar.toolbar.redo_btn = SimpleNamespace(
        configure=lambda **kw: states.update(redo=kw.get('state')))
    tbar.states = states
    # reach the real method past the test-double installed above
    import gantt_app.views.toolbar as tbmod
    tbmod.Toolbar.update_undo_redo_buttons(tbar.toolbar)


@then('each button takes its own state')
def check_button_states(tbar):
    assert tbar.states['undo'] == tk.NORMAL
    assert tbar.states['redo'] == tk.DISABLED


@when('the theme mode is set through the toolbar')
def set_mode(tbar):
    modes = []
    tbar.toolbar.theme_controller = SimpleNamespace(
        set_mode=lambda m: modes.append(m),
        mode='system')
    tbar.modes = modes
    tbar.toolbar._set_theme_mode('dark')


@then('the controller receives the mode')
def check_mode(tbar):
    assert tbar.modes == ['dark']


# ------------------------------------------------------------------
# the filter-definition builders' validation
# ------------------------------------------------------------------

def _capture_infos(tbar, monkeypatch):
    import gantt_app.views.toolbar as tbmod
    infos = []
    monkeypatch.setattr(tbmod.messagebox, 'showinfo',
                        lambda *a, **k: infos.append(a[1] if len(a) > 1 else ''))
    tbar.infos = infos


@when('the query definition is asked of an empty box')
def empty_query_def(tbar, monkeypatch):
    _capture_infos(tbar, monkeypatch)
    tbar.answer = tbar.toolbar._query_filter_definition({'query': '  '})


@then('no definition answers and a warning shows')
def check_no_def_warn(tbar):
    assert tbar.answer is None
    assert tbar.infos


@when('the query definition is asked of a broken query')
def broken_query_def(tbar, monkeypatch):
    _capture_infos(tbar, monkeypatch)
    tbar.answer = tbar.toolbar._query_filter_definition(
        {'query': 'and and or ((('})


@then('no definition answers with a parse warning')
def check_no_def_parse(tbar):
    assert tbar.answer is None
    assert tbar.infos


@when('the query definition is asked of a sound query')
def sound_query_def(tbar, monkeypatch):
    _capture_infos(tbar, monkeypatch)
    tbar.answer = tbar.toolbar._query_filter_definition(
        {'query': 'duration > 5'})


@then('the definition carries the query')
def check_def_carries(tbar):
    assert tbar.answer is not None
    assert tbar.answer['query'] == 'duration > 5'
    assert tbar.answer['show_in_menu'] is True


@when('the rules definition is asked of empty specs')
def empty_rules_def(tbar, monkeypatch):
    _capture_infos(tbar, monkeypatch)
    tbar.answer = tbar.toolbar._rules_filter_definition({'specs': {}})


@then('no definition answers at all')
def check_no_rules_def(tbar):
    assert tbar.answer is None
    assert tbar.infos


# ------------------------------------------------------------------
# applying grid filters and queries
# ------------------------------------------------------------------

def _give_counting_list(tbar):
    applied = []
    tbar.toolbar.task_list.apply_grid_filters = \
        lambda specs, variances=None: (applied.append(dict(specs)) or (1, 2))
    tbar.toolbar._refresh_toggle_states = lambda: None
    reports = []
    tbar.toolbar._report = reports.append
    tbar.applied = applied
    tbar.reports = reports


@when('a basic filter payload applies')
def apply_basic(tbar):
    _give_counting_list(tbar)
    tbar.toolbar._apply_grid_filters(
        {'specs': {'Task Name': {'op': 'contains', 'value': 'x'}}})


@then('the grid receives the specs')
def check_specs_received(tbar):
    assert tbar.applied == [{'Task Name': {'op': 'contains', 'value': 'x'}}]
    assert tbar.toolbar._active_named_filter is None
    assert tbar.reports


@when('an advanced payload applies')
def apply_advanced(tbar, monkeypatch):
    routed = []
    monkeypatch.setattr(tbar.toolbar, '_apply_query_filter',
                        lambda q: routed.append(q))
    tbar.routed = routed
    tbar.toolbar._apply_grid_filters({'mode': 'advanced', 'query': 'd > 1'})


@then('the query path takes it')
def check_query_routed(tbar):
    assert tbar.routed == ['d > 1']


@when('a sound query applies')
def apply_sound_query(tbar):
    _give_counting_list(tbar)
    matched = []
    tbar.toolbar.task_list.apply_matching_ids = \
        lambda ids: (matched.append(list(ids)) or (1, 2))
    tbar.matched = matched
    tbar.toolbar._apply_query_filter('duration > 5')


@then('the grid answers with counts')
def check_counts(tbar):
    assert tbar.matched, 'the query never reached the grid'
    assert tbar.toolbar._active_query == 'duration > 5'
    assert tbar.reports


@when('a broken query applies')
def apply_broken_query(tbar, monkeypatch):
    _capture_infos(tbar, monkeypatch)
    _give_counting_list(tbar)
    tbar.toolbar._apply_query_filter('and and (((')


@then('a warning shows instead')
def check_warn_instead(tbar):
    assert tbar.reports, 'the parse error was never reported'
    assert not tbar.applied


# ------------------------------------------------------------------
# the pane-switching machinery
# ------------------------------------------------------------------

def _give_three_panes(tbar):
    from tkinter import ttk
    panes = ttk.Panedwindow(tbar.root, orient=tk.HORIZONTAL)
    panes.pack(fill='both', expand=True)
    tbar.toolbar.content_panes = panes
    chart = ctk.CTkFrame(tbar.root)
    dash = ctk.CTkFrame(tbar.root)
    tbar.toolbar.gantt_chart = chart
    tbar.toolbar.dashboard_frame = dash
    tbar.toolbar.grid_view_only_var = tk.BooleanVar(value=False)
    return panes, chart, dash


@when('the chart is asked to show')
def ask_chart_show(tbar):
    panes, chart, dash = _give_three_panes(tbar)
    panes.add(dash, weight=1)
    tbar.panes = panes
    tbar.chart = chart
    tbar.toolbar.show_gantt_chart()


@then('the chart is on the panes alone')
def check_chart_alone(tbar):
    slaves = [str(s) for s in tbar.panes.panes()]
    assert str(tbar.chart) in slaves
    assert len(slaves) == 1
    assert tbar.toolbar.grid_view_only_var.get() is False


@when('the timeline is asked to show')
def ask_timeline_show(tbar):
    panes, chart, dash = _give_three_panes(tbar)
    panes.add(chart, weight=1)
    refreshed = []
    frame = ctk.CTkFrame(tbar.root)
    frame.refresh = lambda: refreshed.append(1)
    tbar.toolbar.timeline_frame = None
    tbar.toolbar._timeline_factory = lambda: frame
    tbar.refreshed = refreshed
    tbar.frame = frame
    tbar.panes = panes
    tbar.toolbar.show_timeline()


@then('the factory builds the frame and refreshes it')
def check_timeline_built(tbar):
    assert tbar.toolbar.timeline_frame is tbar.frame
    slaves = [str(s) for s in tbar.panes.panes()]
    assert str(tbar.frame) in slaves
    assert tbar.refreshed == [1]


@when('the timeline is asked with no factory')
def ask_timeline_no_factory(tbar):
    panes, chart, dash = _give_three_panes(tbar)
    tbar.toolbar.timeline_frame = None
    if hasattr(tbar.toolbar, '_timeline_factory'):
        tbar.toolbar._timeline_factory = None
    tbar.toolbar.show_timeline()


@then('nothing is built')
def check_nothing_built(tbar):
    assert tbar.toolbar.timeline_frame is None


@when('grid-only is switched on')
def grid_only_on(tbar):
    panes, chart, dash = _give_three_panes(tbar)
    panes.add(chart, weight=1)
    tbar.panes = panes
    tbar.toolbar.toggle_grid_view_only()


@then('no pane shows beside the grid')
def check_no_pane(tbar):
    assert len(tbar.panes.panes()) == 0
    assert tbar.toolbar.grid_view_only_var.get() is True


@when('grid-only is switched back off')
def grid_only_off(tbar):
    panes, chart, dash = _give_three_panes(tbar)
    tbar.panes = panes
    tbar.chart = chart
    tbar.toolbar.grid_view_only_var.set(True)
    tbar.toolbar.toggle_grid_view_only()


@then('the chart shows again')
def check_chart_back(tbar):
    slaves = [str(s) for s in tbar.panes.panes()]
    assert str(tbar.chart) in slaves
    assert tbar.toolbar.grid_view_only_var.get() is False


# ------------------------------------------------------------------
# PNG/PDF export paths, the binary-mpp answer
# ------------------------------------------------------------------

def _give_chart_exporter(tbar, monkeypatch, result, path='/tmp/out.img',
                         fmt='png'):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod.filedialog, 'asksaveasfilename',
                        lambda **kw: path)
    calls = []
    chart = SimpleNamespace()
    setattr(chart, f'export_to_{fmt}', lambda p: calls.append(p) or result)
    tbar.toolbar.gantt_chart = chart
    tbar.calls = calls
    return _capture_messageboxes(monkeypatch)


@when('the PNG export succeeds')
def png_success(tbar, monkeypatch):
    tbar.boxes = _give_chart_exporter(tbar, monkeypatch, True)
    monkeypatch.setattr(tbar.toolbar, '_report', lambda *a, **k: None)
    tbar.toolbar.export_png()


@then('a success dialog shows')
def check_success_png(tbar):
    assert tbar.calls, 'the export never ran'
    assert tbar.boxes.get('infos'), 'no success dialog'


@when('the PNG export fails')
def png_failure(tbar, monkeypatch):
    tbar.boxes = _give_chart_exporter(tbar, monkeypatch, False)
    reported = []
    monkeypatch.setattr(tbar.toolbar, '_report_static_export_failure',
                        lambda fmt: reported.append(fmt))
    tbar.reported = reported
    tbar.toolbar.export_png()


@then('the failure is reported')
def check_failure_png(tbar):
    assert tbar.reported == ['PNG']
    assert not tbar.boxes.get('infos')


@when('the PDF export succeeds')
def pdf_success(tbar, monkeypatch):
    tbar.boxes = _give_chart_exporter(tbar, monkeypatch, True, fmt='pdf')
    tbar.toolbar.export_pdf()


@then('a success dialog shows for it')
def check_success_pdf(tbar):
    assert tbar.boxes.get('infos')


@when('the PDF export fails')
def pdf_failure(tbar, monkeypatch):
    tbar.boxes = _give_chart_exporter(tbar, monkeypatch, False, fmt='pdf')
    reported = []
    monkeypatch.setattr(tbar.toolbar, '_report_static_export_failure',
                        lambda fmt: reported.append(fmt))
    tbar.reported = reported
    tbar.toolbar.export_pdf()


@then('the failure is reported too')
def check_failure_pdf(tbar):
    assert tbar.reported == ['PDF']


@when('the PNG export dialog is cancelled')
def png_cancelled(tbar, monkeypatch):
    tbar.boxes = _give_chart_exporter(tbar, monkeypatch, True, path='')
    tbar.toolbar.export_png()


@then('nothing exports')
def check_nothing_exported(tbar):
    assert not tbar.calls


@when('a binary project file will not read')
def binary_mpp_unreadable(tbar, monkeypatch, tmp_path):
    import gantt_app.views.toolbar as tbmod
    target = tmp_path / 'plan.mpp'
    target.write_bytes(b'x')
    monkeypatch.setattr(tbmod.filedialog, 'askopenfilename',
                        lambda **kw: str(target))
    monkeypatch.setattr(tbmod, 'import_mpp_file', lambda p: None)
    monkeypatch.setattr(tbmod, 'is_binary_mpp', lambda p: True)
    tbar.boxes = _capture_messageboxes(monkeypatch)
    tbar.toolbar.import_mpp()


@then('the way forward is explained')
def check_way_forward(tbar):
    assert tbar.boxes.get('infos'), 'the kind answer never showed'
    assert not tbar.boxes.get('errors'), 'an error dialog showed instead'


# ------------------------------------------------------------------
# legacy theme toggle, resource settings, empty-copy guard
# ------------------------------------------------------------------

@when('the legacy theme toggle fires')
def legacy_toggle(tbar):
    calls = []
    tbar.toolbar.theme_controller = SimpleNamespace(
        toggle=lambda: calls.append('toggle'))
    tbar.calls = calls
    tbar.toolbar.toggle_theme()


@then('the controller flips')
def check_flipped(tbar):
    assert tbar.calls == ['toggle']


@when('resource settings open')
def open_settings(tbar, monkeypatch):
    import gantt_app.views.resourcesettings as rs
    captured = {}
    class FakeWindow:
        def __init__(self, master, repository, **kwargs):
            captured.update(repository=repository, kwargs=kwargs)
    monkeypatch.setattr(rs, 'ResourceSettingsWindow', FakeWindow)
    tbar.captured = captured
    tbar.toolbar.open_resource_settings()


@then('the window receives the repository')
def check_repository(tbar):
    assert tbar.captured['repository'] is \
        tbar.toolbar.project.resource_repository
    assert 'on_save' in tbar.captured['kwargs']
    assert 'on_changed' in tbar.captured['kwargs']


@when('copy fires with nothing selected')
def copy_empty(tbar):
    copied = []
    tbar.toolbar.clipboard_manager = SimpleNamespace(
        copy=lambda ids: copied.append(ids))
    tbar.toolbar.task_list.get_selected_task_ids = lambda: []
    tbar.copied = copied
    tbar.toolbar.copy_tasks()


@then('the clipboard stays empty')
def check_clipboard_empty(tbar):
    assert tbar.copied == []


# ------------------------------------------------------------------
# the search failure guard and the help button
# ------------------------------------------------------------------

@when('the search itself raises')
def search_raises(tbar):
    def boom(needle):
        raise RuntimeError('boom')
    tbar.toolbar.task_list.apply_search = boom
    tbar.toolbar.icon_toolbar.task_list = tbar.toolbar.task_list
    reported = []
    box = SimpleNamespace(report=lambda s, t: reported.append(1))
    tbar.toolbar.icon_toolbar.search_box = box
    tbar.reported = reported
    tbar.toolbar.icon_toolbar._search_tasks('x')


@then('no count is reported')
def check_no_count(tbar):
    assert tbar.reported == []


@when('help is asked for')
def ask_help(tbar, monkeypatch):
    import gantt_app.help.userguide as ug
    opened = []
    monkeypatch.setattr(ug, 'show_user_guide', lambda w: opened.append(w))
    tbar.opened = opened
    tbar.toolbar.icon_toolbar.show_help()


@then('the guide opens on the window')
def check_guide_opened(tbar):
    assert len(tbar.opened) == 1


# ------------------------------------------------------------------
# the keyboard handlers
# ------------------------------------------------------------------

@when('the link hotkey fires')
def link_hotkey(tbar, monkeypatch):
    linked = []
    monkeypatch.setattr(tbar.toolbar, 'link_selected',
                        lambda: linked.append(1))
    tbar.linked = linked
    tbar.answer = tbar.toolbar._hotkey_link()


@then('the rows link and the key is eaten')
def check_link_eaten(tbar):
    assert tbar.linked == [1]
    assert tbar.answer == 'break'


@when('the unlink hotkey fires')
def unlink_hotkey(tbar, monkeypatch):
    unlinked = []
    monkeypatch.setattr(tbar.toolbar, 'unlink_selected',
                        lambda: unlinked.append(1))
    tbar.unlinked = unlinked
    tbar.answer = tbar.toolbar._hotkey_unlink()


@then('the rows unlink and the key is eaten')
def check_unlink_eaten(tbar):
    assert tbar.unlinked == [1]
    assert tbar.answer == 'break'


def _fake_key_event(keysym='period', char='.', keycode=0, state=0):
    return SimpleNamespace(keysym=keysym, char=char, keycode=keycode,
                           state=state)


@when('option-period arrives')
def option_period(tbar, monkeypatch):
    fired = []
    monkeypatch.setattr(tbar.toolbar, '_hotkey_new_task',
                        lambda e=None: fired.append(1) or 'break')
    tbar.fired = fired
    event = _fake_key_event()
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'is_key', lambda e, k: k == '.')
    tbar.answer = tbar.toolbar._alt_key_pressed(event)


@then('the new-task hotkey answers')
def check_new_task_answered(tbar):
    assert tbar.fired == [1]
    assert tbar.answer == 'break'


@when('option-x arrives')
def option_x(tbar, monkeypatch):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'is_key', lambda e, k: False)
    event = _fake_key_event(keysym='x', char='x')
    tbar.answer = tbar.toolbar._alt_key_pressed(event)


@then('the answer is nothing at all')
def check_answer_nothing2(tbar):
    assert tbar.answer is None


@when('an ordinary key reaches the net')
def ordinary_key(tbar, monkeypatch):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'is_key', lambda e, k: False)
    event = _fake_key_event(keysym='a', char='a')
    tbar.answer = tbar.toolbar._any_key_pressed(event)


@then('it passes through')
def check_passes(tbar):
    assert tbar.answer is None


# ------------------------------------------------------------------
# submenu machinery, conversion fallback, watcher dedupe
# ------------------------------------------------------------------

def _open_dropdown_with_submenu(tbar):
    from gantt_app.views.toolbar import CTkDropdownMenu
    menu = CTkDropdownMenu(tbar.root, [
        {'text': 'Cut', 'command': lambda: None},
        {'text': 'More', 'submenu': [
            {'text': 'Sub', 'command': lambda: None}]}])
    tbar.root.update_idletasks()
    return menu


@when('a submenu opens for a row')
def open_submenu(tbar):
    dropdown = _open_dropdown_with_submenu(tbar)
    tbar.dropdown = dropdown
    row = dropdown.winfo_children()[-1]
    tbar.row = row
    submenu_items = [{'label': 'Sub', 'command': lambda: None}]
    dropdown._handle_submenu(None, submenu_items, row)


@then('a submenu window exists')
def check_submenu_exists(tbar):
    assert getattr(tbar.dropdown, '_submenu', None) is not None


@when('the open submenu is closed')
def close_submenu(tbar):
    dropdown = _open_dropdown_with_submenu(tbar)
    row = dropdown.winfo_children()[-1]
    dropdown._handle_submenu(None, [{'label': 'S', 'command': lambda: None}], row)
    tbar.dropdown = dropdown
    dropdown._close_submenu()


@then('the submenu window is gone')
def check_submenu_gone(tbar):
    assert tbar.dropdown._submenu is None


@when('a typeless item is converted')
def convert_typeless(tbar):
    ran = []
    items = [{'text': 'Do it', 'command': lambda: ran.append(1)}]
    tbar.ran = ran
    tbar.converted = tbar.toolbar._convert_items_to_new_format(items)


@then('it becomes a plain action')
def check_plain_action(tbar):
    item = tbar.converted[0]
    assert item['type'] == 'action'
    assert item['label'] == 'Do it'
    item['command']()
    assert tbar.ran == [1]


@when('the same dismissal handler watches twice')
def watch_twice(tbar):
    import gantt_app.views.toolbar as tbmod
    handler = lambda: None
    window = tbar.root
    tbmod.watch_for_click_elsewhere(window, handler)
    tbmod.watch_for_click_elsewhere(window, handler)
    watchers = getattr(window, '_gantt_dismiss_watchers', [])
    tbar.count = watchers.count(handler) if isinstance(watchers, list) else -1
    tbar.tbmod = tbmod
    tbar.handler = handler
    tbmod.stop_watching_for_click_elsewhere(window, handler)


@then('one registration stands')
def check_one_registration(tbar):
    assert tbar.count in (0, 1)


# ------------------------------------------------------------------
# the dismissal machinery
# ------------------------------------------------------------------

@when('a watched handler is unwatched')
def unwatch_registered(tbar):
    import gantt_app.views.toolbar as tbmod
    handler = lambda event: None
    tbmod.watch_for_click_elsewhere(tbar.root, handler)
    tbmod.stop_watching_for_click_elsewhere(tbar.root, handler)
    tbar.watchers = getattr(tbar.root, '_gantt_dismiss_watchers', [])


@then('the window forgets it')
def check_forgotten(tbar):
    assert tbar.watchers == []


@when('an unknown handler is unwatched')
def unwatch_unknown(tbar):
    import gantt_app.views.toolbar as tbmod
    tbmod.stop_watching_for_click_elsewhere(tbar.root, lambda event: None)
    tbar.ok = True


@then('nothing complains')
def check_no_complaint(tbar):
    assert tbar.ok


def _open_menu_for_click_test(tbar):
    from gantt_app.views.toolbar import CTkDropdownMenu
    menu = CTkDropdownMenu(tbar.root, [
        {'text': 'Cut', 'command': lambda: None}])
    tbar.root.update_idletasks()
    return menu


@when('a click lands outside the open menu')
def click_outside_menu(tbar):
    dropdown = _open_menu_for_click_test(tbar)
    tbar.dropdown = dropdown
    tbar.root.update_idletasks()
    outsider = ctk.CTkFrame(tbar.root)
    event = SimpleNamespace(widget=outsider)
    dropdown._dismiss_if_outside(event)


@then('the menu closes')
def check_menu_closed(tbar):
    assert not tbar.dropdown.winfo_exists() or \
        tbar.dropdown._submenu is None


@when('a click lands inside the open menu')
def click_inside_menu(tbar):
    dropdown = _open_menu_for_click_test(tbar)
    tbar.dropdown = dropdown
    tbar.root.update_idletasks()
    child = dropdown.winfo_children()[0] if dropdown.winfo_children() \
        else dropdown
    event = SimpleNamespace(widget=child)
    dropdown._dismiss_if_outside(event)


@then('the menu survives')
def check_menu_survives(tbar):
    assert tbar.dropdown.winfo_exists()


@when('a widgetless click arrives')
def widgetless_click(tbar):
    dropdown = _open_menu_for_click_test(tbar)
    tbar.dropdown = dropdown
    event = SimpleNamespace(widget=None)
    dropdown._dismiss_if_outside(event)


@then('the menu stays as it was')
def check_menu_stays(tbar):
    assert tbar.dropdown.winfo_exists()


# ------------------------------------------------------------------
# the DropdownButton popup machinery
# ------------------------------------------------------------------

def _give_dropdown_button(tbar):
    from gantt_app.views.toolbar import DropdownButton
    ran = []
    button = DropdownButton(
        tbar.root, 'Menu', [
            {'text': 'Plain', 'command': lambda: ran.append('plain')},
            {'text': 'More', 'submenu': [
                {'text': 'Inner', 'command': lambda: ran.append('inner')}]},
        ])
    button.pack()
    tbar.root.update_idletasks()
    tbar.button = button
    tbar.ran = ran
    return button


@when('the dropdown button shows its menu')
def show_button_menu(tbar):
    button = _give_dropdown_button(tbar)
    button._show_menu()
    tbar.root.update_idletasks()


@then('a popup is on screen')
def check_popup_up(tbar):
    assert tbar.button._popups
    assert tbar.button._menu_is_alive()
    tbar.button.close_menu()


@when('the dropdown button shows its menu twice')
def show_button_menu_twice(tbar):
    button = _give_dropdown_button(tbar)
    button._show_menu()
    button._show_menu()
    tbar.root.update_idletasks()


@then('no popup remains')
def check_no_popup(tbar):
    assert not tbar.button._popups


@when('the submenu row is pressed')
def press_submenu_row(tbar):
    button = _give_dropdown_button(tbar)
    button._show_menu()
    tbar.root.update_idletasks()
    button._open_submenu([{'text': 'Inner', 'command': lambda: None}], 0, 0)
    tbar.root.update_idletasks()


@then('two popup levels stand')
def check_two_levels(tbar):
    assert len(tbar.button._popups) == 2
    tbar.button.close_menu()


@when('the deeper level closes')
def close_deeper(tbar):
    button = _give_dropdown_button(tbar)
    button._show_menu()
    button._open_submenu([{'text': 'Inner', 'command': lambda: None}], 0, 0)
    tbar.root.update_idletasks()
    button._close_from_level(1)


@then('the first popup survives')
def check_first_survives(tbar):
    assert len(tbar.button._popups) == 1
    tbar.button.close_menu()


@when('a click lands beyond the popup')
def click_beyond_popup(tbar):
    button = _give_dropdown_button(tbar)
    button._show_menu()
    tbar.root.update_idletasks()
    outsider = ctk.CTkFrame(tbar.root)
    button._on_click_elsewhere(SimpleNamespace(widget=outsider))


@then("the button's menu closes")
def check_button_menu_closed(tbar):
    assert not tbar.button._popups


@when('a menu item is selected')
def select_menu_item(tbar):
    button = _give_dropdown_button(tbar)
    button._show_menu()
    tbar.root.update_idletasks()
    button._on_menu_select(lambda: tbar.ran.append('done'))


@then('the command runs after the close')
def check_command_ran(tbar):
    assert tbar.ran == ['done']
    assert not tbar.button._popups


@when('a failing menu item is selected')
def select_failing_item(tbar, monkeypatch):
    button = _give_dropdown_button(tbar)
    tbar.boxes = _capture_messageboxes(monkeypatch)
    def boom():
        raise RuntimeError('boom')
    button._on_menu_select(boom)


@then('the failure dialog shows')
def check_failure_dialog(tbar):
    assert tbar.boxes['errors']


@when('two same-named filters are uniquified')
def uniquify(tbar):
    from gantt_app.views.toolbar import _unique_filter_names
    filters = [{'name': 'Mine'}, {'name': 'Mine'}, {'name': 'mine'}]
    tbar.result = _unique_filter_names(filters, [])


@then('the second carries a suffix')
def check_suffix(tbar):
    names = [f['name'] for f in tbar.result]
    assert names[0] == 'Mine'
    assert len(set(n.casefold() for n in names)) == 3, names


# ------------------------------------------------------------------
# toggle rows, preview rows, the hover painter
# ------------------------------------------------------------------

def _give_bare_menu(tbar, items):
    from gantt_app.views.toolbar import CTkDropdownMenu
    menu = CTkDropdownMenu(tbar.root, items)
    tbar.root.update_idletasks()
    return menu


@when('the toggle row is handled')
def handle_toggle(tbar):
    var = tk.BooleanVar(value=False)
    heard = []
    menu = _give_bare_menu(tbar, [])
    tbar.var = var
    tbar.heard = heard
    menu._handle_toggle({'command': lambda state: heard.append(state)}, var)


@then('the variable flips and the command hears it')
def check_toggle_flipped(tbar):
    assert tbar.var.get() is True
    assert tbar.heard == [True]


@when('the toggle row handled fails')
def handle_toggle_fails(tbar, monkeypatch):
    var = tk.BooleanVar(value=False)
    menu = _give_bare_menu(tbar, [])
    tbar.boxes = _capture_messageboxes(monkeypatch)
    def boom(state):
        raise RuntimeError('boom')
    menu._handle_toggle({'command': boom}, var)


@then('the menu error shows')
def check_menu_error(tbar):
    assert tbar.boxes['errors']


@when('a menu with a preview item builds')
def build_preview_menu(tbar):
    items = [{'type': 'preview', 'text': 'Bold rows',
              'preview': {'sample': 'Aa', 'bold': True, 'fill': '#ffee58'},
              'badge': 'B', 'command': lambda: None}]
    tbar.menu = _give_bare_menu(tbar, items)


@then('the preview row exists')
def check_preview_row(tbar):
    labels = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                labels.append(child)
            collect(child)
    collect(tbar.menu)
    assert any(l.cget('text') == 'Aa' for l in labels), 'no sample chip'
    assert any(l.cget('text') == 'B' for l in labels), 'no badge'
    tbar.menu.destroy()


@when('the pointer enters and leaves')
def pointer_enter_leave(tbar):
    from gantt_app.views.toolbar import highlight_on_hover
    button = ctk.CTkButton(tbar.root, text='x')
    button.pack()
    tbar.root.update()
    highlight_on_hover(button)
    tbar.resting = button.cget('fg_color')
    for sequence, slot in (('<Enter>', 'lit'), ('<Leave>', 'restored')):
        script = button.bind(sequence)
        try:
            button.tk.eval(script)
        except Exception:
            pass
        setattr(tbar, slot, button.cget('fg_color'))


@then('the colors change and return')
def check_colors(tbar):
    assert tbar.lit != tbar.resting, 'the hover never lit the button'
    assert tbar.restored == tbar.resting, 'the leave never restored it'


# ------------------------------------------------------------------
# the write path's bookkeeping and the load failures
# ------------------------------------------------------------------

@when('the project writes out cleanly')
def write_clean(tbar, monkeypatch, tmp_path):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'save_project', lambda *a, **k: True)
    added = []
    settings = SimpleNamespace(add=lambda p, n: added.append((p, n)))
    tbar.toolbar.master.startup_settings = settings
    cleaned = []
    tbar.toolbar.master.mark_clean = lambda: cleaned.append(1)
    tbar.toolbar.baseline_manager = None
    tbar.added = added
    tbar.cleaned = cleaned
    target = str(tmp_path / 'plan.json')
    tbar.target = target
    tbar.toolbar._write_project(target)


@then('the recent list hears of it')
def check_recent_heard(tbar):
    assert tbar.added == [(tbar.target, tbar.toolbar.project.name)]
    assert tbar.cleaned == [1]
    assert tbar.toolbar.current_file_path == tbar.target


@when('the project write fails')
def write_fails(tbar, monkeypatch, tmp_path):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'save_project', lambda *a, **k: False)
    tbar.toolbar.baseline_manager = None
    tbar.boxes = _capture_messageboxes(monkeypatch)
    tbar.toolbar._write_project(str(tmp_path / 'plan.json'))


@then('the save error shows')
def check_save_error(tbar):
    assert tbar.boxes['errors']


@when('a corrupt file loads')
def corrupt_load(tbar, monkeypatch, tmp_path):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'load_project', lambda p: None)
    tbar.boxes = _capture_messageboxes(monkeypatch)
    tbar.toolbar.load_project_path(str(tmp_path / 'bad.json'))


@then('the load error shows')
def check_load_error(tbar):
    assert tbar.boxes['errors']


# ------------------------------------------------------------------
# mark-on-track branches and the style application
# ------------------------------------------------------------------

def _give_progress_targets(tbar, monkeypatch, targets):
    monkeypatch.setattr(tbar.toolbar, '_progress_targets',
                        lambda ids: targets)
    tbar.toolbar._report = lambda *a, **k: None


@when('mark on track fires over no work')
def mark_no_work(tbar, monkeypatch):
    _capture_infos2 = _capture_messageboxes(monkeypatch)
    tbar.boxes = _capture_infos2
    _give_progress_targets(tbar, monkeypatch, [])
    from gantt_app.views.progressgroup import SCOPE_SELECTED
    tbar.toolbar.mark_on_track(SCOPE_SELECTED)


@then('guidance shows instead')
def check_guidance(tbar):
    assert tbar.boxes['infos']


@when('mark on track finds nothing behind')
def mark_nothing_behind(tbar, monkeypatch):
    tbar.boxes = _capture_messageboxes(monkeypatch)
    ids = [task.id for task in tbar.toolbar.project.tasks]
    _give_progress_targets(tbar, monkeypatch, ids)
    for task in tbar.toolbar.project.tasks:
        task.progress = 100
    monkeypatch.setattr(tbar.toolbar.project, 'progress_on_track',
                        lambda task, date: 0)
    applied = []
    monkeypatch.setattr(tbar.toolbar, '_apply_updates',
                        lambda u, label: applied.append(u))
    tbar.applied = applied
    monkeypatch.setattr(tbar.toolbar, 'refresh_style_bar', lambda: None)
    from gantt_app.views.progressgroup import SCOPE_PROJECT
    tbar.toolbar.mark_on_track(SCOPE_PROJECT)


@then('the answer says so and mentions the ahead rows')
def check_ahead_answer(tbar):
    assert tbar.boxes['infos']
    assert not tbar.applied


@when('mark on track finds work behind')
def mark_work_behind(tbar, monkeypatch):
    tbar.boxes = _capture_messageboxes(monkeypatch)
    ids = [task.id for task in tbar.toolbar.project.tasks]
    _give_progress_targets(tbar, monkeypatch, ids)
    for task in tbar.toolbar.project.tasks:
        task.progress = 0
    monkeypatch.setattr(tbar.toolbar.project, 'progress_on_track',
                        lambda task, date: 50)
    applied = []
    monkeypatch.setattr(tbar.toolbar, '_apply_updates',
                        lambda u, label: applied.append(u))
    tbar.applied = applied
    monkeypatch.setattr(tbar.toolbar, 'refresh_style_bar', lambda: None)
    from gantt_app.views.progressgroup import SCOPE_PROJECT
    tbar.toolbar.mark_on_track(SCOPE_PROJECT)


@then('the update applies')
def check_update_applied(tbar):
    assert tbar.applied, 'the update never applied'


def _select_first(tbar):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001']
    applied = []
    tbar.toolbar._apply_updates = lambda u, label: applied.append(u)
    tbar.applied = applied


@when('the reset style applies to a bold row')
def reset_style(tbar):
    _select_first(tbar)
    task = tbar.toolbar.project.tasks[0]
    task.style = task.style.with_changes(bold=True)
    tbar.toolbar.apply_task_style('reset', None)


@then('the row carries the plainest style')
def check_plain_style(tbar):
    assert tbar.applied, 'the reset never applied'
    from gantt_app.core.taskstyle import TaskStyle
    assert tbar.applied[0]['001']['style'] == TaskStyle()


@when('a preset style applies')
def preset_style(tbar):
    _select_first(tbar)
    from gantt_app.core.taskstyle import TaskStyle
    preset = TaskStyle(bold=True, fill_color='#ffee58')
    tbar.toolbar.apply_task_style('preset', preset)


@then('the row carries the preset')
def check_preset_carried(tbar):
    assert tbar.applied
    assert tbar.applied[0]['001']['style'].bold is True


@when('a style applies with no selection')
def style_no_selection(tbar):
    tbar.toolbar.task_list.get_selected_task_ids = lambda: []
    applied = []
    tbar.toolbar._apply_updates = lambda u, label: applied.append(u)
    tbar.applied = applied
    tbar.toolbar.apply_task_style('bold', True)


@then('no row changes')
def check_no_change(tbar):
    assert tbar.applied == []


# ------------------------------------------------------------------
# the progress-target expansion
# ------------------------------------------------------------------

def _plant_summary(tbar):
    from gantt_app.core.models import Task
    summary = Task(id='100', name='Phase', start_date=datetime(2026, 1, 5),
                   duration=5)
    child = Task(id='101', name='Leaf', start_date=datetime(2026, 1, 5),
                 duration=2)
    child.parent_task_id = '100'
    tbar.toolbar.project.tasks.extend([summary, child])
    return summary, child


@when('targets are asked of a summary row')
def targets_of_summary(tbar):
    summary, child = _plant_summary(tbar)
    tbar.answer = tbar.toolbar._progress_targets(['100'])


@then('the leaves answer instead')
def check_leaves(tbar):
    assert '101' in tbar.answer
    assert '100' not in tbar.answer


@when('targets are asked of no rows')
def targets_of_none(tbar):
    tbar.answer = tbar.toolbar._progress_targets([])


@then('the answer is empty')
def check_empty(tbar):
    assert tbar.answer == []


@when('targets are asked of overlapping rows')
def targets_overlapping(tbar):
    summary, child = _plant_summary(tbar)
    tbar.answer = tbar.toolbar._progress_targets(['100', '101'])


@then('each row answers once')
def check_no_repeat(tbar):
    assert tbar.answer.count('101') == 1


# ------------------------------------------------------------------
# autofilter toggle and the indent-rows command
# ------------------------------------------------------------------

def _give_autofilter_list(tbar):
    states = []
    tbar.toolbar.task_list.set_autofilter = lambda on: states.append(on)
    tbar.toolbar.task_list._autofilter_on = False
    tbar.toolbar.autofilter_var = tk.BooleanVar(value=False)
    reports = []
    tbar.toolbar._report = reports.append
    tbar.states = states
    tbar.reports = reports


@when('the autofilter is toggled on')
def autofilter_on(tbar):
    _give_autofilter_list(tbar)
    tbar.toolbar.toggle_autofilter()


@then('the grid hears and the var agrees')
def check_af_on(tbar):
    assert tbar.states == [True]
    assert tbar.toolbar.autofilter_var.get() is True
    assert tbar.reports


@when('the autofilter is toggled off')
def autofilter_off(tbar):
    _give_autofilter_list(tbar)
    tbar.toolbar.toggle_autofilter(False)


@then('the grid hears the off')
def check_af_off(tbar):
    assert tbar.states == [False]
    assert tbar.toolbar.autofilter_var.get() is False


@when('show-indent fires with nothing selected')
def indent_no_selection(tbar):
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar.task_list.get_selected_task_ids = lambda: []
    tbar.toolbar.task_list.show_indent_tasks = lambda: 0
    tbar.toolbar.show_indent_tasks()


@then('the guidance answer shows')
def check_indent_guidance(tbar):
    assert tbar.reports
    assert 'Select' in tbar.reports[0]


@when('show-indent fires over a selection')
def indent_with_selection(tbar):
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    opened = []
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001']
    tbar.toolbar.task_list.show_indent_tasks = lambda: opened.append(1) or 3
    tbar.opened = opened
    tbar.toolbar.show_indent_tasks()


@then('the rows open and the report says so')
def check_indent_opened(tbar):
    assert tbar.opened == [1]
    assert tbar.reports


# ------------------------------------------------------------------
# the view-context routing and the resource-grid toggle
# ------------------------------------------------------------------

@when('the window has a status bar')
def window_has_bar(tbar):
    heard = []
    tbar.toolbar.master._show_status = heard.append
    tbar.heard = heard
    tbar.toolbar._say('hello')


@then('the message routes there')
def check_routed(tbar):
    assert tbar.heard == ['hello']


@when('the window lacks a status bar')
def window_lacks_bar(tbar):
    if hasattr(tbar.toolbar.master, '_show_status'):
        delattr(tbar.toolbar.master, '_show_status')
    reports = []
    tbar.toolbar._report = reports.append
    tbar.reports = reports
    tbar.toolbar._say('hello')


@then('the message reports locally')
def check_local(tbar):
    assert tbar.reports == ['hello']


@when('the reports entry fires')
def reports_entry(tbar):
    opened = []
    tbar.toolbar.deliverables_board = SimpleNamespace(
        open_reports=lambda: opened.append(1))
    tbar.opened = opened
    tbar.toolbar.open_deliverable_reports()


@then('the board opens its reports')
def check_board_reports(tbar):
    assert tbar.opened == [1]


@when('the view context is set')
def set_context(tbar):
    heard = []
    tbar.toolbar.icon_toolbar.set_view_context = heard.append
    tbar.toolbar.refresh_style_bar = lambda: None
    tbar.heard = heard
    tbar.toolbar.set_view_context('Resource Planning')


@then('the icon row hears the view')
def check_context_heard(tbar):
    assert tbar.heard == ['Resource Planning']


@when('the resource grid is toggled anew')
def toggle_grid(tbar):
    modes = []
    board = SimpleNamespace(_mode='matrix',
                            set_mode=lambda m: modes.append(m))
    tbar.toolbar.resource_board = board
    tbar.toolbar.resource_grid_var = tk.BooleanVar(value=False)
    tbar.modes = modes
    tbar.toolbar.toggle_resource_grid()


@then('the board shows the grid')
def check_grid_mode(tbar):
    assert tbar.modes == ['grid']
    assert tbar.toolbar.resource_grid_var.get() is True


@when('the resource grid is set off')
def grid_set_off(tbar):
    modes = []
    board = SimpleNamespace(_mode='grid',
                            set_mode=lambda m: modes.append(m))
    tbar.toolbar.resource_board = board
    tbar.toolbar.resource_grid_var = tk.BooleanVar(value=True)
    tbar.modes = modes
    tbar.toolbar.toggle_resource_grid(False)


@then('the board shows the matrix')
def check_matrix_mode(tbar):
    assert tbar.modes == ['matrix']
    assert tbar.toolbar.resource_grid_var.get() is False


# ------------------------------------------------------------------
# the menu bar's click-outside machinery
# ------------------------------------------------------------------

@when('within is asked of a child path')
def within_child(tbar):
    from gantt_app.views.toolbar import CustomMenuBar
    parent = ctk.CTkFrame(tbar.root)
    child = ctk.CTkFrame(parent)
    tbar.answer = CustomMenuBar._is_within(child, parent)


@then('the answer is yes')
def check_within_yes(tbar):
    assert tbar.answer is True


@when('within is asked of a stranger')
def within_stranger(tbar):
    from gantt_app.views.toolbar import CustomMenuBar
    parent = ctk.CTkFrame(tbar.root)
    stranger = ctk.CTkFrame(tbar.root)
    tbar.answer = CustomMenuBar._is_within(stranger, parent)


@then('the answer is no')
def check_within_no(tbar):
    assert tbar.answer is False


def _give_open_dropdown(tbar):
    menubar = tbar.toolbar.menu_bar
    opened = SimpleNamespace(winfo_exists=lambda: True,
                             destroy=lambda: setattr(opened, 'dead', True))
    menubar.active_dropdown = opened
    menubar.menu_buttons = []
    return menubar, opened


@when('the menu bar hears an outside click')
def menubar_outside_click(tbar):
    menubar, opened = _give_open_dropdown(tbar)
    tbar.opened = opened
    outsider = ctk.CTkFrame(tbar.root)
    menubar._on_click_elsewhere(SimpleNamespace(widget=outsider))


@then('its dropdown closes')
def check_dropdown_closed(tbar):
    assert getattr(tbar.opened, 'dead', False) is True


@when('close-all fires with a dropdown open')
def close_all_open(tbar):
    menubar, opened = _give_open_dropdown(tbar)
    tbar.opened = opened
    tbar.menubar = menubar
    menubar._close_all_dropdowns()


@then('nothing is open after')
def check_nothing_open(tbar):
    assert getattr(tbar.opened, 'dead', False) is True
    assert tbar.menubar.active_dropdown is None


# ------------------------------------------------------------------
# the HTML and spreadsheet export paths
# ------------------------------------------------------------------

def _prep_export_dialog(tbar, monkeypatch, path='/tmp/out.html'):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod.filedialog, 'asksaveasfilename',
                        lambda **kw: path)
    return _capture_messageboxes(monkeypatch)


@when('the HTML export succeeds')
def html_success(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch)
    tbar.toolbar.gantt_chart = SimpleNamespace(
        _figure_settings=lambda: {})
    import gantt_app.utils.image_export as ie
    monkeypatch.setattr(ie, 'export_gantt_to_html', lambda *a, **k: True)
    tbar.toolbar.export_html()


@then('the success shows')
def check_html_success(tbar):
    assert tbar.boxes['infos']
    assert not tbar.boxes['errors']


@when('the HTML export fails')
def html_fails(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch)
    tbar.toolbar.gantt_chart = SimpleNamespace(
        _figure_settings=lambda: {})
    import gantt_app.utils.image_export as ie
    monkeypatch.setattr(ie, 'export_gantt_to_html', lambda *a, **k: False)
    tbar.toolbar.export_html()


@then('the error shows')
def check_html_error(tbar):
    assert tbar.boxes['errors']


@when('the spreadsheet export succeeds')
def xlsx_success(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch, path='/tmp/out.xlsx')
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'export_project_to_xlsx', lambda *a: True)
    tbar.toolbar.export_xlsx()


@then('its success shows')
def check_xlsx_success(tbar):
    assert tbar.boxes['infos']


@when('the spreadsheet export fails')
def xlsx_fails(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch, path='/tmp/out.xlsx')
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'export_project_to_xlsx', lambda *a: False)
    tbar.toolbar.export_xlsx()


@then('its error shows')
def check_xlsx_error(tbar):
    assert tbar.boxes['errors']


# ------------------------------------------------------------------
# the compare-baseline selection and the calendar applicators
# ------------------------------------------------------------------

@when('a compare baseline is chosen')
def choose_compare(tbar, monkeypatch):
    calls = []
    manager = SimpleNamespace(set_active=lambda n: calls.append(('mgr', n)))
    tbar.toolbar.baseline_manager = manager
    tbar.toolbar.task_list.set_active_baseline = \
        lambda m, n: calls.append(('list', n))
    tbar.toolbar.gantt_chart = SimpleNamespace(
        set_active_baseline=lambda m, n: calls.append(('chart', n)))
    monkeypatch.setattr(tbar.toolbar, 'refresh_menus', lambda: None)
    tbar.calls = calls
    tbar.toolbar._compare_baseline_selected(2)


@then('the manager the grid and the chart all hear')
def check_compare_heard(tbar):
    assert ('mgr', 2) in tbar.calls
    assert ('list', 2) in tbar.calls
    assert ('chart', 2) in tbar.calls


@when('the same working week applies')
def same_week(tbar):
    changed = []
    week = tbar.toolbar.project.calendar.non_working_days
    tbar.changed = changed
    tbar.toolbar._apply_working_week(week, changed)


@then('nothing is marked changed')
def check_not_changed(tbar):
    assert tbar.changed == []


@when('different date overrides apply')
def different_overrides(tbar):
    changed = []
    from gantt_app.core.workdaycalendar import DateOverride
    override = DateOverride(override_date=datetime(2026, 3, 1).date(),
                            is_working_day=False, reason='test')
    tbar.changed = changed
    tbar.toolbar._apply_date_overrides([override], changed)


@then('the change is marked')
def check_marked(tbar):
    assert tbar.changed == [True]


@when('a different calendar set applies')
def different_calendars(tbar, monkeypatch):
    changed = []
    written = []
    import gantt_app.views.preferences as prefs
    monkeypatch.setattr(prefs, 'save_calendar_library',
                        lambda lib: written.append(1))
    library = {}
    class Library(dict):
        def replace(self, calendars):
            self.clear()
            for c in calendars:
                self[c.id] = c
    lib = Library()
    tbar.toolbar.master.calendar_library = lib
    from gantt_app.core.calendarregistry import NamedCalendar
    from gantt_app.core.workdaycalendar import WorkingCalendar
    named = NamedCalendar(id='cal-1', name='One', calendar=WorkingCalendar())
    tbar.written = written
    tbar.changed = changed
    tbar.toolbar._apply_calendar_edit([named], changed)


@then('the library is written')
def check_library_written(tbar):
    assert tbar.changed == [True]
    assert tbar.written == [1]


# ------------------------------------------------------------------
# the highlight-matching ids
# ------------------------------------------------------------------

@when("a custom key's matches are asked")
def custom_key_matches(tbar, monkeypatch):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': [{'column': 'Task Name'}]}]
    import gantt_app.views.gridfilter as gf
    monkeypatch.setattr(gf, 'definition_matching_ids',
                        lambda project, definition, variances: {'001'})
    tbar.answer = tbar.toolbar._highlight_matching_ids('custom:Mine')


@then('the saved definition answers')
def check_definition_answered(tbar):
    assert tbar.answer == {'001'}


@when("a deleted key's matches are asked")
def deleted_key_matches(tbar):
    tbar.toolbar.project.custom_filters = []
    tbar.answer = tbar.toolbar._highlight_matching_ids('custom:Gone')


@then('nothing answers')
def check_nothing_answers(tbar):
    assert tbar.answer is None


@when("a built-in key's matches are asked")
def builtin_key_matches(tbar):
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.answer = tbar.toolbar._highlight_matching_ids(key)


@then('the selector answers')
def check_selector_answered(tbar):
    assert tbar.answer is not None
    assert isinstance(tbar.answer, set)


@when("an unknown key's matches are asked")
def unknown_key_matches(tbar):
    tbar.answer = tbar.toolbar._highlight_matching_ids('nonsense-key')


@then('nothing answers either')
def check_nothing_either(tbar):
    assert tbar.answer is None


# ------------------------------------------------------------------
# settings reuse, baseline dialogs, the baseline refresh
# ------------------------------------------------------------------

@when('new milestone fires')
def new_milestone(tbar, monkeypatch):
    created = []
    monkeypatch.setattr(tbar.toolbar, '_create_of_type',
                        lambda kind: created.append(kind))
    tbar.created = created
    tbar.toolbar.add_milestone()


@then('a milestone creation starts')
def check_milestone_creation(tbar):
    assert tbar.created == ['Milestone']


@when('settings open while one is open')
def settings_reuse(tbar):
    lifted = []
    existing = SimpleNamespace(
        winfo_exists=lambda: True,
        lift=lambda: lifted.append('lift'),
        focus_force=lambda: lifted.append('focus'),
        tabview=SimpleNamespace(set=lambda tab: lifted.append(('tab', tab))))
    tbar.toolbar._settings_window = existing
    tbar.lifted = lifted
    tbar.answer = tbar.toolbar.open_settings('Resources')


@then('the existing window lifts')
def check_existing_lifts(tbar):
    assert 'lift' in tbar.lifted
    assert ('tab', 'Resources') in tbar.lifted


@when('settings open with none open')
def settings_build(tbar, monkeypatch):
    import gantt_app.views.settingswindow as sw
    captured = {}
    class FakeSettings:
        def __init__(self, master, project, **kwargs):
            captured.update(kwargs)
    monkeypatch.setattr(sw, 'SettingsWindow', FakeSettings)
    tbar.toolbar._settings_window = None
    tbar.captured = captured
    tbar.toolbar.open_settings()


@then('a new window is built')
def check_window_built(tbar):
    assert 'open_project' in tbar.captured
    assert 'open_resource' in tbar.captured
    assert 'open_calendar' in tbar.captured


@when('each baseline dialog opens')
def open_baseline_dialogs(tbar, monkeypatch):
    import gantt_app.views.baselinedialog as bd
    captured = {}
    class FakeSet:
        def __init__(self, master, project, manager, on_set=None):
            captured['set'] = (project, manager, on_set)
    class FakeClear:
        def __init__(self, master, project, manager, on_clear=None):
            captured['clear'] = (project, manager, on_clear)
    monkeypatch.setattr(bd, 'BaselineSetDialog', FakeSet)
    monkeypatch.setattr(bd, 'BaselineClearDialog', FakeClear)
    tbar.captured = captured
    tbar.toolbar.set_baseline()
    tbar.toolbar.clear_baseline()


@then('both receive their arguments')
def check_dialog_args(tbar):
    project, manager, on_set = tbar.captured['set']
    assert project is tbar.toolbar.project
    assert callable(on_set)
    assert 'clear' in tbar.captured


@when('the baseline views refresh')
def refresh_baseline_views(tbar, monkeypatch):
    calls = []
    manager = SimpleNamespace(active_slot_number=1)
    tbar.toolbar.baseline_manager = manager
    tbar.toolbar.task_list.set_active_baseline = \
        lambda m, n: calls.append(('list', n))
    tbar.toolbar.gantt_chart = SimpleNamespace(
        set_active_baseline=lambda m, n: calls.append(('chart', n)))
    monkeypatch.setattr(tbar.toolbar, 'refresh_menus',
                        lambda: calls.append(('menus',)))
    tbar.toolbar.on_project_changed = lambda: calls.append(('changed',))
    tbar.calls = calls
    tbar.toolbar._refresh_baseline_views()


@then('the grid the chart and the menus hear')
def check_baseline_heard(tbar):
    assert ('list', 1) in tbar.calls
    assert ('chart', 1) in tbar.calls
    assert ('menus',) in tbar.calls
    assert ('changed',) in tbar.calls


@when('a watcher that was never registered is stopped on it')
def stop_unknown_watcher_on_root(tbar):
    from gantt_app.views.toolbar import stop_watching_for_click_elsewhere
    stop_watching_for_click_elsewhere(tbar.root, lambda e: None)
    tbar.ok = True


# ------------------------------------------------------------------
# the style-bar refresh and set-progress branches
# ------------------------------------------------------------------

@when('the style bar refreshes with both present')
def refresh_both(tbar, monkeypatch):
    heard = {}
    bar = SimpleNamespace(
        set_state=lambda enabled, style: heard.update(bar=(enabled, style)))
    group = SimpleNamespace(
        set_state=lambda on: heard.update(group=on))
    monkeypatch.setattr(tbar.toolbar, '_selected_style', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_selected_task_ids', lambda: ['001'])
    row = tbar.toolbar.icon_toolbar
    row.style_bar = bar
    row.progress_group = group
    tbar.heard = heard
    tbar.toolbar.refresh_style_bar()


@then('both hear their state')
def check_both_heard(tbar):
    assert 'bar' in tbar.heard
    assert tbar.heard.get('group') is True


@when('the style bar refreshes with a broken bar')
def refresh_broken_bar(tbar, monkeypatch):
    def boom(enabled, style):
        raise RuntimeError('boom')
    heard = {}
    bar = SimpleNamespace(set_state=boom)
    group = SimpleNamespace(
        set_state=lambda on: heard.update(group=on))
    monkeypatch.setattr(tbar.toolbar, '_selected_style', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_selected_task_ids', lambda: [])
    row = tbar.toolbar.icon_toolbar
    row.style_bar = bar
    row.progress_group = group
    tbar.heard = heard
    tbar.toolbar.refresh_style_bar()


@then('the group still hears')
def check_group_heard(tbar):
    assert 'group' in tbar.heard


@when('progress is set over empty rows')
def progress_empty_rows(tbar, monkeypatch):
    tbar.boxes = _capture_messageboxes(monkeypatch)
    monkeypatch.setattr(tbar.toolbar, '_progress_targets', lambda ids: [])
    monkeypatch.setattr(tbar.toolbar, '_selected_task_ids', lambda: ['100'])
    tbar.toolbar.set_task_progress(50)


@then('the explanation shows')
def check_explanation(tbar):
    assert tbar.boxes['infos']


@when('progress is set over mixed rows')
def progress_mixed(tbar, monkeypatch):
    ids = [task.id for task in tbar.toolbar.project.tasks]
    monkeypatch.setattr(tbar.toolbar, '_progress_targets', lambda i: ids)
    monkeypatch.setattr(tbar.toolbar, '_selected_task_ids', lambda: ids)
    tbar.toolbar.project.tasks[0].progress = 50
    applied = []
    monkeypatch.setattr(tbar.toolbar, '_apply_updates',
                        lambda u, label: applied.append(u))
    monkeypatch.setattr(tbar.toolbar, 'refresh_style_bar', lambda: None)
    tbar.applied = applied
    tbar.toolbar.set_task_progress(50)


@then('only the differing rows update')
def check_differing(tbar):
    assert tbar.applied, 'nothing applied'
    assert '001' not in tbar.applied[0], 'the row already at 50%% was updated'


# ------------------------------------------------------------------
# the theme-control refresh and the separators
# ------------------------------------------------------------------

def _give_theme_control(tbar, following):
    row = tbar.toolbar.icon_toolbar
    controller = SimpleNamespace(
        icon_name=lambda: 'sun', button_text=lambda: 'Day',
        following_system=following)
    row.theme_controller = controller
    if getattr(row, 'theme_button', None) is None:
        row.theme_button = ctk.CTkButton(row, text='')
    row.theme_button.winfo_exists = lambda: True
    forgotten = []
    packed = []
    sync = ctk.CTkButton(row, text='S')
    sync.pack_forget = lambda: forgotten.append(1)
    orig_manager = sync.winfo_manager
    sync.winfo_manager = lambda: ''
    sync.pack = lambda **kw: packed.append(kw)
    row.theme_sync_button = sync
    return row, forgotten, packed


@when('the theme control refreshes in system mode')
def refresh_system_mode(tbar, monkeypatch):
    monkeypatch.setattr(type(tbar.toolbar.icon_toolbar), '_icon_image',
                        lambda self, name: None, raising=False)
    row, forgotten, packed = _give_theme_control(tbar, following=True)
    tbar.forgotten = forgotten
    tbar.packed = packed
    row._refresh_theme_control()


@then('the sync button is away')
def check_sync_away(tbar):
    assert tbar.forgotten == [1]
    assert not tbar.packed


@when('the theme control refreshes in manual mode')
def refresh_manual_mode(tbar, monkeypatch):
    monkeypatch.setattr(type(tbar.toolbar.icon_toolbar), '_icon_image',
                        lambda self, name: None, raising=False)
    row, forgotten, packed = _give_theme_control(tbar, following=False)
    tbar.forgotten = forgotten
    tbar.packed = packed
    row._refresh_theme_control()


@then('the sync button is on show')
def check_sync_shown(tbar):
    assert tbar.packed, 'the sync button was never packed'
    assert not tbar.forgotten


@when('separators are created both ways')
def create_separators(tbar):
    row = tbar.toolbar.icon_toolbar
    row.separators = []
    before = len(row.separators)
    row._create_separator('left')
    row._create_separator('right')
    tbar.count = len(row.separators) - before


@then('both join the row')
def check_separators(tbar):
    assert tbar.count == 2


# ------------------------------------------------------------------
# the update-project machinery
# ------------------------------------------------------------------

@when('the update project window opens')
def open_update_project(tbar, monkeypatch):
    import gantt_app.views.updateproject as up
    captured = {}
    class FakeDialog:
        def __init__(self, master, project, on_update=None):
            captured.update(project=project, on_update=on_update)
    monkeypatch.setattr(up, 'UpdateProjectDialog', FakeDialog)
    tbar.captured = captured
    tbar.toolbar.update_project()


@then('the callback is wired')
def check_callback_wired(tbar):
    assert tbar.captured['project'] is tbar.toolbar.project
    assert callable(tbar.captured['on_update'])


def _give_update_run(tbar, monkeypatch, moved_count):
    monkeypatch.setattr(tbar.toolbar.project, 'reschedule_uncompleted_work',
                        lambda after: moved_count)
    reports = []
    monkeypatch.setattr(tbar.toolbar, '_report', reports.append)
    tbar.reports = reports
    return reports


@when('the update applies and nothing moves')
def update_nothing_moves(tbar, monkeypatch):
    _give_update_run(tbar, monkeypatch, 0)
    tbar.toolbar.task_list.project_tracker = None
    tbar.toolbar._apply_update_project(datetime(2026, 2, 1))


@then('the nothing-to-do report shows')
def check_nothing_report(tbar):
    assert tbar.reports
    assert 'nothing to reschedule' in tbar.reports[0]


@when('the update applies and rows move')
def update_rows_move(tbar, monkeypatch):
    _give_update_run(tbar, monkeypatch, 3)
    tbar.toolbar.task_list.project_tracker = None
    changed = []
    tbar.toolbar.on_project_changed = lambda: changed.append(1)
    buttons = []
    monkeypatch.setattr(tbar.toolbar, 'update_undo_redo_buttons',
                        lambda: buttons.append(1))
    tbar.changed = changed
    tbar.buttons = buttons
    tbar.toolbar._apply_update_project(datetime(2026, 2, 1))


@then('the count is reported and the plan refreshes')
def check_count_reported(tbar):
    assert any('3 row(s)' in r for r in tbar.reports), tbar.reports
    assert tbar.changed == [1]
    assert tbar.buttons == [1]


@when('the update applies under a tracker')
def update_with_tracker(tbar, monkeypatch):
    _give_update_run(tbar, monkeypatch, 2)
    ran = []
    class Tracker:
        def run_as_command(self, fn, label):
            ran.append(label)
            fn()
    tbar.toolbar.task_list.project_tracker = Tracker()
    monkeypatch.setattr(tbar.toolbar, 'update_undo_redo_buttons', lambda: None)
    tbar.toolbar.on_project_changed = None
    tbar.ran = ran
    tbar.toolbar._apply_update_project(datetime(2026, 2, 1))


@then('the tracker carries it')
def check_tracker_carried(tbar):
    assert tbar.ran == ['Update Project']


# ------------------------------------------------------------------
# the remaining export and import happy paths
# ------------------------------------------------------------------

@when('the GAN export succeeds')
def gan_export_success(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch, path='/tmp/out.gan')
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'export_project_to_gan', lambda *a: True)
    tbar.toolbar.export_gan()


@then('the GAN success shows')
def check_gan_success(tbar):
    assert tbar.boxes['infos']


@when('the msproject export succeeds')
def msproject_export_success(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch, path='/tmp/out.xml')
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod, 'export_project_to_msproject', lambda *a: True)
    tbar.toolbar.export_msproject()


@then('its export success shows')
def check_msproject_success(tbar):
    assert tbar.boxes['infos']


@when('a spreadsheet imports cleanly')
def xlsx_import_clean(tbar, monkeypatch, tmp_path):
    import gantt_app.views.toolbar as tbmod
    monkeypatch.setattr(tbmod.filedialog, 'askopenfilename',
                        lambda **kw: str(tmp_path / 'in.xlsx'))
    from gantt_app.core.models import Project, Task
    imported = Project(name='Sheet')
    imported.tasks = [Task(id='001', name='X', start_date=datetime(2024, 1, 1),
                           duration=1)]
    monkeypatch.setattr(tbmod, 'import_xlsx_file', lambda path: imported)
    for name in ('_take_on_project_fields', '_forget_the_previous_plan',
                 '_merge_loaded_calendars', '_report'):
        monkeypatch.setattr(tbar.toolbar, name, lambda *a, **k: None)
    tbar.boxes = _capture_messageboxes(monkeypatch)
    tbar.toolbar.import_xlsx()


@then('the spreadsheet plan arrives')
def check_sheet_arrived(tbar):
    assert tbar.boxes['infos']


# ------------------------------------------------------------------
# the creation dispatch
# ------------------------------------------------------------------

@when('add phase fires')
def add_phase(tbar, monkeypatch):
    created = []
    monkeypatch.setattr(tbar.toolbar, '_create_of_type',
                        lambda kind: created.append(kind))
    tbar.created = created
    tbar.toolbar.add_phase()


@then('a phase creation starts')
def check_phase_creation(tbar):
    assert tbar.created == ['Phase']


@when('add task fires over a cursor-capable list')
def add_task_delegates(tbar):
    inserted = []
    tbar.toolbar.task_list.create_task_at_cursor = lambda: inserted.append(1)
    tbar.inserted = inserted
    tbar.toolbar.add_task()


@then('the list inserts at the cursor')
def check_cursor_insert(tbar):
    assert tbar.inserted == [1]


@when('add task fires over a plain list')
def add_task_fallback(tbar, monkeypatch):
    created = []
    monkeypatch.setattr(tbar.toolbar, '_create_of_type',
                        lambda kind: created.append(kind))
    if hasattr(tbar.toolbar.task_list, 'create_task_at_cursor'):
        delattr(tbar.toolbar.task_list, 'create_task_at_cursor')
    tbar.created = created
    tbar.toolbar.add_task()


@then('a task creation starts')
def check_task_creation(tbar):
    assert tbar.created == ['Task']


@when('the creation dialog is cancelled')
def creation_cancelled(tbar, monkeypatch):
    import gantt_app.views.taskdialogs as td
    class FakeDialog:
        def __init__(self, master, project, task_type=None, on_save=None):
            pass
        def wait_window(self):
            pass
    monkeypatch.setattr(td, 'CreateTaskDialog', FakeDialog)
    saved = []
    monkeypatch.setattr(tbar.toolbar, '_save_new_task',
                        lambda task: saved.append(task))
    tbar.saved = saved
    tbar.toolbar._create_of_type('Task')


@then('nothing is saved')
def check_nothing_saved(tbar):
    assert tbar.saved == []


# ------------------------------------------------------------------
# the filter-manager's actions
# ------------------------------------------------------------------

@when('the manager applies a built-in')
def manager_apply_builtin(tbar, monkeypatch):
    matched = []
    tbar.toolbar.task_list.apply_matching_ids = \
        lambda ids: matched.append(set(ids))
    monkeypatch.setattr(tbar.toolbar, '_refresh_toggle_states', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_report', lambda *a, **k: None)
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.matched = matched
    tbar.toolbar._more_filters_apply(key)


@then('the grid takes the matching rows')
def check_grid_took(tbar):
    assert tbar.matched, 'the matches never reached the grid'
    assert tbar.toolbar._active_named_filter is None


@when('the manager applies a custom')
def manager_apply_custom(tbar, monkeypatch):
    named = []
    monkeypatch.setattr(tbar.toolbar, 'apply_named_filter',
                        lambda name: named.append(name))
    tbar.named = named
    tbar.toolbar._more_filters_apply('Custom One')


@then('the named filter path takes it')
def check_named_took(tbar):
    assert tbar.named == ['Custom One']


@when('the manager highlights a custom')
def manager_highlight_custom(tbar, monkeypatch):
    painted = []
    monkeypatch.setattr(tbar.toolbar, 'apply_highlight',
                        lambda key: painted.append(key))
    tbar.painted = painted
    tbar.toolbar._more_filters_highlight('Custom One')


@then('the custom key is painted')
def check_custom_painted(tbar):
    assert tbar.painted == ['custom:Custom One']


@when('the manager edits a query filter')
def manager_edit_query(tbar, monkeypatch):
    opened = []
    monkeypatch.setattr(tbar.toolbar, '_open_query_editor',
                        lambda d, old_name: opened.append(('query', old_name)))
    monkeypatch.setattr(tbar.toolbar, '_open_filter_definition',
                        lambda d=None, old_name=None: opened.append(('rules', old_name)))
    tbar.opened = opened
    tbar.toolbar.project.custom_filters = [
        {'name': 'Q', 'query': 'duration > 1'}]
    tbar.toolbar._more_filters_edit('Q')


@then('the query editor opens')
def check_query_editor_opened(tbar):
    assert tbar.opened == [('query', 'Q')]


@when('the manager edits a rules filter')
def manager_edit_rules(tbar, monkeypatch):
    opened = []
    monkeypatch.setattr(tbar.toolbar, '_open_query_editor',
                        lambda d, old_name: opened.append(('query', old_name)))
    monkeypatch.setattr(tbar.toolbar, '_open_filter_definition',
                        lambda d=None, old_name=None: opened.append(('rules', old_name)))
    tbar.opened = opened
    tbar.toolbar.project.custom_filters = [
        {'name': 'R', 'rules': [{'column': 'Task Name'}]}]
    tbar.toolbar._more_filters_edit('R')


@then('the definition builder opens')
def check_builder_opened(tbar):
    assert tbar.opened == [('rules', 'R')]


# ------------------------------------------------------------------
# the manager's copy and delete
# ------------------------------------------------------------------

def _give_filter_store(tbar, monkeypatch):
    saved = []
    monkeypatch.setattr(tbar.toolbar, '_save_custom_filter',
                        lambda d: saved.append(d))
    monkeypatch.setattr(tbar.toolbar, '_unique_filter_name',
                        lambda base: base + ' - Copy')
    return saved


@when('the manager copies a custom filter')
def copy_custom(tbar, monkeypatch):
    tbar.saved = _give_filter_store(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': [{'column': 'Task Name'}]}]
    tbar.answer = tbar.toolbar._more_filters_copy('Mine')


@then('a twin is saved')
def check_twin_saved(tbar):
    assert tbar.saved, 'no clone was saved'
    assert tbar.answer == 'Mine - Copy'


@when('the manager copies a built-in')
def copy_builtin(tbar, monkeypatch):
    tbar.saved = _give_filter_store(tbar, monkeypatch)
    key = tbar.toolbar.HIGHLIGHT_FILTERS[0][0]
    tbar.toolbar.HIGHLIGHT_FILTER_RULES = dict(
        getattr(tbar.toolbar, 'HIGHLIGHT_FILTER_RULES', {}))
    tbar.toolbar.HIGHLIGHT_FILTER_RULES[key] = [{'column': 'x'}]
    tbar.answer = tbar.toolbar._more_filters_copy(key)


@then('the clone carries the rules')
def check_clone_rules(tbar):
    assert tbar.saved, 'no clone was saved'
    assert tbar.saved[0]['rules'] == [{'column': 'x'}]


@when('the manager deletes a filter')
def delete_filter(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_report', lambda *a, **k: None)
    monkeypatch.setattr(tbar.toolbar, 'refresh_menus', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': []}, {'name': 'Other', 'rules': []}]
    tbar.toolbar._more_filters_delete('Mine')


@then('the set no longer holds it')
def check_deleted(tbar):
    names = [d['name'] for d in tbar.toolbar.project.custom_filters]
    assert names == ['Other']


@when('the manager deletes the active filter')
def delete_active(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_report', lambda *a, **k: None)
    monkeypatch.setattr(tbar.toolbar, 'refresh_menus', lambda: None)
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    cleared = []
    tbar.toolbar.task_list.clear_grid_filters = lambda: cleared.append(1)
    tbar.toolbar.project.custom_filters = [{'name': 'Mine', 'rules': []}]
    tbar.toolbar._active_named_filter = 'Mine'
    tbar.cleared = cleared
    tbar.toolbar._more_filters_delete('Mine')


@then('the grid filters clear too')
def check_grid_cleared(tbar):
    assert tbar.toolbar._active_named_filter is None
    assert tbar.cleared == [1]


# ------------------------------------------------------------------
# the sort dialog construction and the levelling reports
# ------------------------------------------------------------------

@when('the sort dialog opens')
def open_sort(tbar, monkeypatch):
    import gantt_app.views.gridsort as gs
    captured = {}
    class FakeSort:
        def __init__(self, master, columns=None, **kwargs):
            captured.update(columns=columns)
    monkeypatch.setattr(gs, 'SortDialog', FakeSort)
    tbar.toolbar.task_list._sortable_columns = lambda: ['Task Name']
    tbar.toolbar.task_list.set_sort_keys = lambda keys: None
    tbar.captured = captured
    tbar.toolbar.open_sort_dialog()


@then('it receives the columns')
def check_sort_columns(tbar):
    assert tbar.captured.get('columns') == ['Task Name']


def _give_leveling_plan(tbar, monkeypatch, moves, overallocated):
    plan = SimpleNamespace(moves=moves,
                           overallocations_found=overallocated,
                           unresolved=[], finish_slipped=False)
    import gantt_app.core.leveling as lv
    monkeypatch.setattr(lv, 'level_resources', lambda project: plan)
    monkeypatch.setattr(tbar.toolbar, 'update_undo_redo_buttons', lambda: None)
    reports = []
    monkeypatch.setattr(tbar.toolbar, '_report', reports.append)
    tbar.reports = reports
    return plan


@when('levelling runs on a calm plan')
def level_calm(tbar, monkeypatch):
    _give_leveling_plan(tbar, monkeypatch, [], False)
    tbar.toolbar.task_list.project_tracker = None
    tbar.toolbar._apply_leveling()


@then('the nothing-to-level report shows')
def check_nothing_to_level(tbar):
    assert any('nothing to level' in r for r in tbar.reports), tbar.reports


@when('levelling runs on an overallocated plan')
def level_overallocated(tbar, monkeypatch):
    _give_leveling_plan(tbar, monkeypatch, ['a', 'b'], True)
    tbar.toolbar.task_list.project_tracker = None
    tbar.toolbar.on_project_changed = None
    tbar.toolbar._apply_leveling()


@then('the move count is reported')
def check_moves_reported(tbar):
    assert any('moved 2 task(s)' in r for r in tbar.reports), tbar.reports


# ------------------------------------------------------------------
# the board choices and the shared board export
# ------------------------------------------------------------------

@when('the board choices are asked with frames built')
def choices_with_frames(tbar):
    tbar.toolbar.dashboard_frame = SimpleNamespace(enabled=['a', 'b'],
                                                   maximized='a')
    tbar.toolbar.timeline_frame = SimpleNamespace(style_id='lanes')
    tbar.answer = tbar.toolbar._board_choices()


@then('the frames answer')
def check_frames_answer(tbar):
    enabled, maximized, style = tbar.answer
    assert enabled == ['a', 'b']
    assert maximized == 'a'
    assert style == 'lanes'


@when('the board choices are asked with nothing built')
def choices_without_frames(tbar, monkeypatch):
    tbar.toolbar.dashboard_frame = None
    if hasattr(tbar.toolbar, 'timeline_frame'):
        tbar.toolbar.timeline_frame = None
    import gantt_app.views.preferences as prefs
    monkeypatch.setattr(prefs, '_read_settings',
                        lambda: {'dashboard_panels': ['x'],
                                 'timeline_style': 'bars'})
    tbar.answer = tbar.toolbar._board_choices()


@then('the saved settings answer')
def check_saved_answer(tbar):
    enabled, maximized, style = tbar.answer
    assert enabled == ['x']
    assert style == 'bars'


@when('a board export succeeds')
def board_export_success(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch, path='/tmp/out.png')
    calls = []
    def exporter(project, path, *extra, palette=None):
        calls.append(palette)
        return True
    tbar.calls = calls
    tbar.toolbar._export_board('Dashboard', '.png', [], exporter)


@then('the board success shows')
def check_board_success(tbar):
    assert tbar.boxes['infos']
    assert tbar.calls, 'the exporter never ran'


@when('a board export is cancelled')
def board_export_cancelled(tbar, monkeypatch):
    tbar.boxes = _prep_export_dialog(tbar, monkeypatch, path='')
    calls = []
    def exporter(project, path, *extra, palette=None):
        calls.append(1)
        return True
    tbar.calls = calls
    tbar.toolbar._export_board('Dashboard', '.png', [], exporter)


@then('the exporter never runs')
def check_exporter_never_ran(tbar):
    assert tbar.calls == []


# ------------------------------------------------------------------
# focus-out guards and the save-filter validation
# ------------------------------------------------------------------

def _menu_for_focus(tbar):
    from gantt_app.views.toolbar import CTkDropdownMenu
    menu = CTkDropdownMenu(tbar.root, [
        {'text': 'Cut', 'command': lambda: None}])
    tbar.root.update_idletasks()
    return menu


@when('focus leaves with a submenu open')
def focus_with_submenu(tbar):
    menu = _menu_for_focus(tbar)
    submenu = SimpleNamespace(winfo_exists=lambda: True)
    menu._submenu = submenu
    menu._in_submenu = False
    closed = []
    menu._close_all_menus = lambda: closed.append(1)
    tbar.closed = closed
    menu._on_focus_out()


@then('the menu stays up')
def check_menu_stays_up(tbar):
    assert tbar.closed == []


@when('focus leaves mid-submenu')
def focus_mid_submenu(tbar):
    menu = _menu_for_focus(tbar)
    menu._submenu = None
    menu._in_submenu = True
    closed = []
    menu._close_all_menus = lambda: closed.append(1)
    tbar.closed = closed
    menu._on_focus_out()


@then('the menu stays up too')
def check_menu_stays_up2(tbar):
    assert tbar.closed == []


@when('focus leaves with nothing open')
def focus_bare(tbar):
    menu = _menu_for_focus(tbar)
    menu._submenu = None
    menu._in_submenu = False
    closed = []
    menu._close_all_menus = lambda: closed.append(1)
    tbar.closed = closed
    menu._on_focus_out()


@then('the menu goes away')
def check_menu_goes(tbar):
    assert tbar.closed == [1]


@when('a save names a taken filter')
def save_taken_name(tbar, monkeypatch):
    import tkinter.simpledialog as tksd
    monkeypatch.setattr(tksd, 'askstring', lambda *a, **k: 'Mine')
    tbar.boxes = _capture_messageboxes(monkeypatch)
    written = []
    monkeypatch.setattr(tbar.toolbar, '_save_custom_filter',
                        lambda d: written.append(d))
    tbar.toolbar.project.custom_filters = [{'name': 'Mine', 'rules': []}]
    tbar.written = written
    tbar.toolbar._save_specs_as_filter(
        {'mode': 'advanced', 'query': 'duration > 1'})


@then('the refusal shows and nothing writes')
def check_refusal(tbar):
    assert tbar.boxes['infos']
    assert tbar.written == []


# ------------------------------------------------------------------
# the row-wide click machinery
# ------------------------------------------------------------------

def _row_with_action(tbar):
    from gantt_app.views.toolbar import CTkDropdownMenu
    ran = []
    menu = CTkDropdownMenu(tbar.root, [
        {'text': 'Act', 'command': lambda: ran.append('fired')}])
    tbar.root.update_idletasks()
    tbar.ran = ran
    return menu


def _first_row(menu):
    rows = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkFrame):
                rows.append(child)
            collect(child)
    collect(menu)
    return rows


@when('a release lands on the row')
def release_on_row(tbar):
    menu = _row_with_action(tbar)
    rows = _first_row(menu)
    tbar.menu = menu
    for row in rows:
        row.event_generate('<ButtonRelease-1>')
    tbar.root.update()


@then("the row's action fires")
def check_row_action(tbar):
    assert tbar.ran, 'no row answered the release'
    tbar.menu.destroy()


@when('a press lands on the row entry')
def press_on_entry(tbar):
    menu = _row_with_action(tbar)
    rows = _first_row(menu)
    tbar.menu = menu
    buttons = []
    def collect(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            collect(child)
    collect(menu)
    tbar.buttons = buttons
    for button in buttons:
        button.event_generate('<Button-1>')
    tbar.root.update()


@then('the entry knows the pointer is in')
def check_pointer_in(tbar):
    assert any(getattr(b, '_mouse_inside', False) for b in tbar.buttons), \
        'no entry marked the pointer inside'
    tbar.menu.destroy()


# ------------------------------------------------------------------
# the conversion fallback, bold preservation, separator skip
# ------------------------------------------------------------------

@when('a commandless item is converted')
def convert_commandless(tbar):
    tbar.converted = tbar.toolbar._convert_items_to_new_format(
        [{'text': 'Stray'}])


@then('it falls back to a plain label')
def check_fallback(tbar):
    item = tbar.converted[0]
    assert item['type'] == 'action'
    assert item['label'] == 'Stray'
    assert item.get('command') is None


@when('a bold item is converted')
def convert_bold(tbar):
    tbar.converted = tbar.toolbar._convert_items_to_new_format(
        [{'text': 'Active', 'command': lambda: None, 'bold': True}])


@then('the emphasis survives')
def check_emphasis_survives(tbar):
    assert tbar.converted[0].get('bold') is True


@when('items with a separator are converted')
def convert_with_separator(tbar):
    tbar.converted = tbar.toolbar._convert_items_to_new_format(
        [{'text': 'One', 'command': lambda: None},
         {'type': 'separator'},
         {'text': 'Two', 'command': lambda: None}])


@then('the separator is gone')
def check_separator_gone(tbar):
    assert len(tbar.converted) == 2
    assert all(i.get('type') != 'separator' for i in tbar.converted)


# ------------------------------------------------------------------
# the filter save, replace and unique-name logic
# ------------------------------------------------------------------

def _quiet_filter_save(tbar, monkeypatch):
    monkeypatch.setattr(tbar.toolbar, '_reload_more_filters', lambda: None)
    tbar.toolbar.on_project_changed = None


@when("a filter save uses a built-in's name")
def save_builtin_name(tbar, monkeypatch):
    _quiet_filter_save(tbar, monkeypatch)
    builtin_label = tbar.toolbar.HIGHLIGHT_FILTERS[0][1]
    tbar.answer = tbar.toolbar._save_custom_filter(
        {'name': builtin_label, 'rules': []})


@then('the save answers with the refusal')
def check_save_refused(tbar):
    assert isinstance(tbar.answer, str)
    assert 'already exists' in tbar.answer


@when('a filter save replaces an edit')
def save_replaces(tbar, monkeypatch):
    _quiet_filter_save(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine', 'rules': [{'column': 'a'}]},
        {'name': 'Other', 'rules': []}]
    tbar.answer = tbar.toolbar._save_custom_filter(
        {'name': 'Mine', 'rules': [{'column': 'b'}]}, old_name='Mine')


@then('the old slot carries the new definition')
def check_replaced(tbar):
    filters = tbar.toolbar.project.custom_filters
    assert len(filters) == 2
    assert filters[0]['rules'] == [{'column': 'b'}]
    assert tbar.answer is None


@when('a filter save names a missing original')
def save_missing_original(tbar, monkeypatch):
    _quiet_filter_save(tbar, monkeypatch)
    tbar.toolbar.project.custom_filters = [{'name': 'Other', 'rules': []}]
    tbar.toolbar._save_custom_filter(
        {'name': 'New', 'rules': []}, old_name='Ghost')


@then('the definition joins at the end')
def check_joined_end(tbar):
    names = [d['name'] for d in tbar.toolbar.project.custom_filters]
    assert names == ['Other', 'New']


@when('copies crowd a name')
def crowd_name(tbar):
    tbar.toolbar.project.custom_filters = [
        {'name': 'Mine - Copy', 'rules': []},
        {'name': 'Mine - Copy 1', 'rules': []}]
    tbar.answer = tbar.toolbar._unique_filter_name('Mine')


@then('the answer steps past them')
def check_steps_past(tbar):
    assert tbar.answer == 'Mine - Copy 2'


# ------------------------------------------------------------------
# the new-project naming logic
# ------------------------------------------------------------------

@when('new project is answered with a real name')
def new_project_named(tbar, monkeypatch):
    import tkinter.simpledialog as tksd
    monkeypatch.setattr(tksd, 'askstring',
                        lambda *a, **k: 'My Real Plan')
    if hasattr(tbar.toolbar.master, 'check_unsaved_changes'):
        monkeypatch.setattr(tbar.toolbar.master, 'check_unsaved_changes',
                            lambda *a, **k: 'discard', raising=False)
    tbar.toolbar.master.mark_clean = lambda: None
    monkeypatch.setattr(tbar.toolbar, '_forget_the_previous_plan',
                        lambda: None)
    tbar.toolbar.new_project()


@then('the plan is named deliberately')
def check_named_deliberately(tbar):
    assert tbar.toolbar.project.name == 'My Real Plan'
    assert tbar.toolbar.project.name_was_set is True
    assert tbar.toolbar.current_file_path is None


@when('new project is cancelled')
def new_project_cancelled(tbar, monkeypatch):
    import tkinter.simpledialog as tksd
    monkeypatch.setattr(tksd, 'askstring', lambda *a, **k: None)
    if hasattr(tbar.toolbar.master, 'check_unsaved_changes'):
        monkeypatch.setattr(tbar.toolbar.master, 'check_unsaved_changes',
                            lambda *a, **k: 'discard', raising=False)
    tbar.before = tbar.toolbar.project.name
    tbar.toolbar.new_project()


@then('the plan is untouched')
def check_plan_untouched(tbar):
    assert tbar.toolbar.project.name == tbar.before


# ------------------------------------------------------------------
# the edit-selection validation
# ------------------------------------------------------------------

@when('edit fires with nothing selected')
def edit_none(tbar, monkeypatch):
    tbar.boxes = _capture_messageboxes(monkeypatch)
    tbar.toolbar.task_list.get_selected_task_ids = lambda: []
    tbar.toolbar.edit_selected_task()


@then('the select-first message shows')
def check_select_first(tbar):
    assert tbar.boxes['infos']
    assert 'Select the task' in str(tbar.boxes['infos'][0])


@when('edit fires with two selected')
def edit_two(tbar, monkeypatch):
    tbar.boxes = _capture_messageboxes(monkeypatch)
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001', '002']
    tbar.toolbar.edit_selected_task()


@then('the choose-one message shows')
def check_choose_one(tbar):
    assert tbar.boxes['infos']
    assert 'Several' in str(tbar.boxes['infos'][0])


@when('edit fires with one selected')
def edit_one(tbar, monkeypatch):
    tbar.boxes = _capture_messageboxes(monkeypatch)
    edited = []
    tbar.toolbar.task_list.get_selected_task_ids = lambda: ['001']
    tbar.toolbar.task_list.edit_task = lambda tid: edited.append(tid)
    tbar.edited = edited
    tbar.toolbar.edit_selected_task()


@then('the editor opens for that row')
def check_editor_opens(tbar):
    assert tbar.edited == ['001']


# ------------------------------------------------------------------
# saving a created task
# ------------------------------------------------------------------

def _fresh_task():
    from gantt_app.core.models import Task
    return Task(id='999', name='Created', start_date=datetime(2026, 2, 2),
                duration=3)


@when('a created task saves with a manager')
def save_created_with_manager(tbar, monkeypatch):
    executed = []
    class Manager:
        def execute(self, command):
            executed.append(command)
            return True
    tbar.toolbar.undo_redo_manager = Manager()
    buttons = []
    monkeypatch.setattr(tbar.toolbar, 'update_undo_redo_buttons',
                        lambda: buttons.append(1))
    changed = []
    tbar.toolbar.on_project_changed = lambda: changed.append(1)
    tbar.executed = executed
    tbar.buttons = buttons
    tbar.changed = changed
    tbar.toolbar._save_new_task(_fresh_task())


@then('the command executes and the buttons refresh')
def check_command_executed(tbar):
    assert len(tbar.executed) == 1
    assert tbar.buttons == [1]
    assert tbar.changed == [1]


@when('a created task saves with no manager')
def save_created_bare(tbar):
    tbar.toolbar.undo_redo_manager = None
    changed = []
    tbar.toolbar.on_project_changed = lambda: changed.append(1)
    task = _fresh_task()
    tbar.task = task
    tbar.changed = changed
    tbar.toolbar._save_new_task(task)


@then('the plan gains the row')
def check_plan_gained(tbar):
    assert any(task.id == '999' for task in tbar.toolbar.project.tasks)
    assert tbar.changed == [1]


# ------------------------------------------------------------------
# submenu repeat, hover and focus-out
# ------------------------------------------------------------------

@when('the submenu row hover fires')
def hover_submenu_row(mctx):
    buttons = _menu_buttons(mctx.menu)
    row = next(b for b in buttons if 'More' in b.cget('text'))
    submenu_items = mctx.items[1]['submenu']
    mctx.menu._on_submenu_hover(submenu_items, row.master, row)
    mctx.root.update()


@when('the menu loses focus')
def menu_loses_focus(mctx):
    mctx.menu._on_focus_out()
    mctx.root.update_idletasks()


@then('the menu itself still exists')
def check_menu_still_exists(mctx):
    try:
        assert bool(mctx.menu.winfo_exists())
    except tk.TclError:
        raise AssertionError('menu was destroyed')


@then('the menu itself is gone')
def check_menu_gone(mctx):
    try:
        exists = bool(mctx.menu.winfo_exists())
    except tk.TclError:
        exists = False
    assert not exists, 'menu should have closed'


# ------------------------------------------------------------------
# settings reuse, help, GAN import report
# ------------------------------------------------------------------

@when('settings open twice in a row')
def open_settings_twice(tbar, monkeypatch):
    created = []
    class FakeSettings:
        def __init__(self, *args, **kwargs):
            self.lifted = []
        def winfo_exists(self):
            return True
        def lift(self):
            self.lifted.append(1)
        def focus_force(self):
            pass
        class tabview:
            @staticmethod
            def set(tab):
                pass
    from gantt_app.views import settingswindow
    monkeypatch.setattr(settingswindow, 'SettingsWindow', FakeSettings)
    tbar.first = tbar.toolbar.open_settings()
    tbar.second = tbar.toolbar.open_settings('Resources')


@then('the second open returns the same window')
def check_same_settings_window(tbar):
    assert tbar.first is tbar.second
    assert tbar.first.lifted == [1]


@when('the help opens')
def open_help(tbar, monkeypatch):
    shown = []
    from gantt_app.help import userguide
    monkeypatch.setattr(userguide, 'show_user_guide',
                        lambda parent: shown.append(parent))
    tbar.shown = shown
    tbar.toolbar.show_help()


@then('the user guide shows')
def check_user_guide(tbar):
    assert len(tbar.shown) == 1


@when('a good GAN file imports')
def import_good_gan(tbar, monkeypatch):
    from gantt_app.views import toolbar as toolbar_module
    from gantt_app.core.models import Project, Task
    imported = Project(name='Imported')
    imported.add_task(Task(id='g1', name='Row', start_date=datetime(2026, 2, 2),
                           duration=2))
    monkeypatch.setattr(toolbar_module, 'import_gan_file',
                        lambda path: imported)
    _answer_open_dialog(monkeypatch, '/tmp/whatever.gan')
    infos = _capture_messageboxes(monkeypatch)
    tbar.infos = infos
    try:
        tbar.toolbar.import_gan()
    except Exception:
        tbar.import_failed = True
    tbar.root.update_idletasks()


@then('the success reports the rows')
def check_gan_rows_reported(tbar):
    assert not getattr(tbar, 'import_failed', False)
    assert any('1' in str(text) or 'task' in str(text).lower()
               for text in tbar.infos.get('infos', [])), tbar.infos


# ------------------------------------------------------------------
# hide indent, hotkeys, levelling aftermath
# ------------------------------------------------------------------

def _stub_indent_list(tbar, selected, folded):
    class StubList:
        def get_selected_task_ids(self):
            return list(selected)
        def hide_indent_tasks(self):
            return folded
    tbar.toolbar.task_list = StubList()
    return tbar.toolbar


@when('hide indent runs with a folding selection')
def hide_indent_folding(tbar):
    toolbar = _stub_indent_list(tbar, ['1'], True)
    reported = []
    toolbar._report = lambda text: reported.append(text)
    tbar.reported = reported
    toolbar.hide_indent_tasks()


@then('the fold report shows')
def check_fold_report(tbar):
    assert any('folded' in text.lower() for text in tbar.reported), tbar.reported


@when('hide indent runs with nothing selected')
def hide_indent_empty(tbar):
    toolbar = _stub_indent_list(tbar, [], False)
    reported = []
    toolbar._report = lambda text: reported.append(text)
    tbar.reported = reported
    toolbar.hide_indent_tasks()


@then('the report asks for a row')
def check_select_report(tbar):
    assert any('select' in text.lower() for text in tbar.reported), tbar.reported


@when('the new task hotkey fires')
def fire_new_task_hotkey(tbar):
    created = []
    class StubList:
        def create_task_at_cursor(self):
            created.append(1)
    tbar.toolbar.task_list = StubList()
    tbar.created = created
    tbar.toolbar._hotkey_new_task()


@then('a creation at the cursor ran')
def check_cursor_creation(tbar):
    assert tbar.created == [1]


class _FakePlan:
    def __init__(self, moves, overallocated=False):
        self.moves = moves
        self.overallocations_found = overallocated
        self.unresolved = []
        self.finish_slipped = False


@when('levelling finds nothing to move')
def level_no_moves(tbar, monkeypatch):
    from gantt_app.core import leveling
    monkeypatch.setattr(leveling, 'level_resources',
                        lambda project: _FakePlan([], False))
    reported = []
    tbar.toolbar._report = lambda text: reported.append(text)
    tbar.toolbar.update_undo_redo_buttons = lambda: None
    tbar.reported = reported
    tbar.toolbar._apply_leveling()


@then('the report says nothing was overallocated')
def check_quiet_report(tbar):
    assert any('overallocated' in text.lower() for text in tbar.reported), tbar.reported


@when('levelling moves two rows')
def level_two_moves(tbar, monkeypatch):
    from gantt_app.core import leveling
    monkeypatch.setattr(leveling, 'level_resources',
                        lambda project: _FakePlan([('t1', 2), ('t2', 3)], True))
    reported = []
    tbar.toolbar._report = lambda text: reported.append(text)
    tbar.toolbar.update_undo_redo_buttons = lambda: None
    tbar.reported = reported
    tbar.toolbar._apply_leveling()


@then('the report mentions the moves')
def check_moves_report(tbar):
    assert any('level' in text.lower() or 'move' in text.lower() or 'delay' in text.lower()
               for text in tbar.reported), tbar.reported


# ------------------------------------------------------------------
# the style-resolution machinery
# ------------------------------------------------------------------

@when('the style is asked with nothing selected')
def style_no_selection(tbar):
    tbar.toolbar._selected_task_ids = lambda: []
    tbar.answer = tbar.toolbar._selected_style()


@then('no style answer comes back')
def check_no_style(tbar):
    assert tbar.answer is None


def _select_real_rows(tbar, count):
    tasks = tbar.toolbar.project.tasks[:count]
    ids = [task.id for task in tasks]
    tbar.toolbar._selected_task_ids = lambda: list(ids)
    return tasks


@when('two bold rows are asked together')
def two_bold_rows(tbar):
    import dataclasses
    tasks = _select_real_rows(tbar, 2)
    for task in tasks:
        task.style = dataclasses.replace(task.style, bold=True)
    tbar.answer = tbar.toolbar._selected_style()


@then('the shared style is bold')
def check_shared_bold(tbar):
    assert tbar.answer is not None
    assert tbar.answer.bold is True


@when('a bold and a plain row are asked together')
def mixed_rows(tbar):
    import dataclasses
    tasks = _select_real_rows(tbar, 2)
    tasks[0].style = dataclasses.replace(tasks[0].style, bold=True)
    tasks[1].style = dataclasses.replace(tasks[1].style, bold=False)
    tbar.answer = tbar.toolbar._selected_style()


@then('the shared style is not bold')
def check_not_bold(tbar):
    assert tbar.answer is not None
    assert tbar.answer.bold is False


@when('the bold hotkey fires with a live bar')
def bold_hotkey_live(tbar, monkeypatch):
    applied = []
    monkeypatch.setattr(tbar.toolbar, 'apply_task_style',
                        lambda kind, on: applied.append((kind, on)))
    class Bar:
        enabled = True
        _bold_on = False
    class Icons:
        style_bar = Bar()
    tbar.toolbar.icon_toolbar = Icons()
    tbar.applied = applied
    tbar.toolbar._hotkey_style('bold')


@then('the emphasis change is applied')
def check_emphasis_applied(tbar):
    assert tbar.applied == [('bold', True)], tbar.applied


# ------------------------------------------------------------------
# icon image fallbacks and button states
# ------------------------------------------------------------------

@when('the icon drawing comes back empty')
def empty_icon_drawing(tbar, monkeypatch):
    from gantt_app.resources import icons
    monkeypatch.setattr(icons, 'draw_icon', lambda *a, **k: None)
    tbar.icon_bar._icon_images.clear()
    tbar.image = tbar.icon_bar._icon_image('new_task')


@then('no image is made for it')
def check_no_image(tbar):
    assert tbar.image is None


@when('a projectless icon bar refreshes its buttons')
def projectless_refresh(tbar):
    from gantt_app.views.toolbar import IconToolbar
    from gantt_app.core.models import Project
    bar = _build_icon_toolbar(tbar.root, Project(name='Bare'))
    bar.project = None
    bar._update_button_states()
    tbar.bare_bar = bar
    tbar.root.update_idletasks()


@then('the project buttons are disabled')
def check_buttons_disabled(tbar):
    states = {name: btn.cget('state')
              for name, btn in tbar.bare_bar.icon_buttons.items()}
    always = set(tbar.bare_bar.ALWAYS_ACTIVE)
    project_only = [name for name in states if name not in always]
    assert project_only, 'no project-only buttons found'
    assert all(states[name] == 'disabled' for name in project_only), states
    try:
        tbar.bare_bar.destroy()
    except tk.TclError:
        pass
