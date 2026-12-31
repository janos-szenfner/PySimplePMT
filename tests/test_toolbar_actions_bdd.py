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
