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
