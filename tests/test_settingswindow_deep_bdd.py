"""
pytest-bdd tests deep-driving the settings window internals.

Run with:
    python3 -m pytest tests/test_settingswindow_deep_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/settingswindow_deep.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def sctx():
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    yield SimpleNamespace()


def _shut_down(root):
    try:
        for child in list(root.children.values()):
            try:
                child.destroy()
            except Exception:
                pass
        root.destroy()
    except Exception:
        pass


@given('a settings window with a baseline manager')
def settings_window(sctx):
    from gantt_app.core.baselines import BaselineManager
    from gantt_app.core.models import Project
    from gantt_app.views.settingswindow import SettingsWindow
    root = ctk.CTk()
    root.withdraw()
    root.mark_dirty = lambda: None
    sctx.root = root
    sctx.manager = BaselineManager()
    sctx.opened = []
    sctx.window = SettingsWindow(
        root, Project(name='P'),
        open_project=lambda: sctx.opened.append('Project'),
        open_resource=lambda: sctx.opened.append('Resource'),
        open_calendar=lambda: sctx.opened.append('Calendar'),
        baseline_manager=sctx.manager)
    sctx.window.withdraw()
    root.update_idletasks()
    yield sctx.window
    _shut_down(root)


@when('baseline names are edited and saved')
def edit_save_baselines(sctx):
    entry = sctx.window._baseline_entries[1]
    entry.delete(0, tk.END)
    entry.insert(0, 'Tender Baseline')
    sctx.window._save_baseline_settings()


@then('the manager carries the new name')
def manager_has_name(sctx):
    assert sctx.manager.get_slot(1).display_name == 'Tender Baseline'


@then('the save is confirmed')
def save_confirmed(sctx):
    assert 'saved' in sctx.window._baseline_error.cget('text').lower()


@when('two baselines are named the same and saved')
def duplicate_names(sctx):
    for number in (1, 2):
        entry = sctx.window._baseline_entries[number]
        entry.delete(0, tk.END)
        entry.insert(0, 'Same Name')
    sctx.window._save_baseline_settings()


@then('the duplicate error shows')
def duplicate_error(sctx):
    assert 'Duplicate' in sctx.window._baseline_error.cget('text')


@when('a colour is picked for slot one')
def pick_colour(sctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.settingswindow.colorchooser.askcolor',
        lambda **kw: ((255, 0, 0), '#ff0000'))
    sctx.window._pick_baseline_color(1)


@then('the slot colour is remembered')
def colour_remembered(sctx):
    assert sctx.window._baseline_color_vars.get(1) == '#ff0000'


@when('the colour pick is cancelled')
def cancel_colour(sctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.settingswindow.colorchooser.askcolor',
        lambda **kw: None)
    before = sctx.window._baseline_color_vars.get(1)
    sctx.window._pick_baseline_color(1)
    sctx.after = sctx.window._baseline_color_vars.get(1)
    sctx.before = before


@then('the slot colour is unchanged')
def colour_unchanged(sctx):
    assert sctx.after == sctx.before


@then('clearing slot one does not raise')
def clear_slot(sctx):
    sctx.window._clear_baseline_data(1)


@when('a column is hidden and saved')
def hide_and_save(sctx):
    tree = sctx.window._grid_columns_tree
    rows = tree.get_children()
    assert rows
    first = rows[0]
    values = list(tree.item(first, 'values'))
    tree.item(first, values=('Hidden',) + tuple(values[1:]))
    sctx.hidden_column = values[-1] if values else None
    sctx.window._save_grid_columns()


@then('the project carries the hidden column')
def hidden_carried(sctx):
    hidden = sctx.window.project.hidden_grid_columns
    assert hidden
    assert 'saved' in sctx.window._grid_columns_status.cget('text').lower()


@when('the layout is reset')
def reset_layout(sctx):
    sctx.window._reset_grid_layout()


@then('the reset is confirmed')
def reset_confirmed(sctx):
    assert 'reset' in sctx.window._grid_columns_status.cget('text').lower()


@when('the visibility is reset')
def reset_visibility(sctx):
    sctx.window._reset_grid_visibility()


@then('only Label is hidden')
def only_label_hidden(sctx):
    assert sctx.window.project.hidden_grid_columns == ['Label']


@then('switching the theme does not raise')
def theme_switch(sctx):
    sctx.window._on_theme_switch()
    sctx.window._on_sync_system()


@when('the project editor is opened')
def open_project_editor(sctx):
    sctx.window.open_editor('Project')


@then('the opener fired')
def opener_fired(sctx):
    assert 'Project' in sctx.opened


@then('the grid column names are a list')
def grid_names(sctx):
    names = sctx.window._grid_column_names()
    assert isinstance(names, (list, tuple))
    assert names


@then('refreshing the system tab does not raise')
def refresh_system(sctx):
    sctx.window._refresh_system_ui()


# ---------------------------------------------------------------------------
# The grid column visibility editor
# ---------------------------------------------------------------------------

def _fire_binding(widget, pattern):
    """Run the production callback bound to a key pattern.
    Synthetic key events do not dispatch to bindings under this Tk build
    (mouse ones do), so the registered python callback is invoked the way
    Tk itself would - the production closures all default their event.
    """
    import re
    script = widget.bind(pattern)
    match = re.search(r'(\d+<%s[^>]*)' % '', script)
    match = re.search(r'(\d+<\w+>)', script)
    assert match, f'no python binding on {pattern}'
    widget.tk.eval(match.group(1))


def _show_grid_tab(window):
    window.tabview.set('Task Grid')
    window.deiconify()
    window.update_idletasks()
    window.update()


def _click_cell(window, row_index=0):
    tree = window._grid_columns_tree
    rows = tree.get_children()
    row = rows[row_index]
    box = tree.bbox(row, '#1')
    assert box, 'the visibility cell has no geometry'
    x, y, width, height = box
    return SimpleNamespace(x=x + width // 2, y=y + height // 2)


@when('the grid tree is clicked on empty space')
def click_empty(sctx):
    window = sctx.window
    _show_grid_tab(window)
    tree = window._grid_columns_tree
    window._grid_columns_click(SimpleNamespace(x=2, y=2))


@then('no grid editor is open')
def no_grid_editor(sctx):
    assert getattr(sctx.window, '_grid_columns_editor', None) is None


@when('the first visibility cell is clicked')
def click_first_cell(sctx):
    window = sctx.window
    _show_grid_tab(window)
    window._grid_columns_click(_click_cell(window))
    window.update_idletasks()


@then('a grid editor is open')
def grid_editor_open(sctx):
    assert getattr(sctx.window, '_grid_columns_editor', None) is not None


@when('the editor is committed as Hidden')
def commit_editor(sctx):
    combo = sctx.window._grid_columns_editor
    combo.set('Hidden')
    _fire_binding(combo, '<Return>')
    sctx.window.update_idletasks()


@then('the row reads Hidden')
def row_reads_hidden(sctx):
    tree = sctx.window._grid_columns_tree
    first = tree.get_children()[0]
    assert tree.item(first, 'values')[0] == 'Hidden'


@when('focus leaves the editor for good')
def focus_leaves(sctx):
    combo = sctx.window._grid_columns_editor
    sctx.window.focus_set()
    sctx.window._grid_editor_focus_left(combo)
    sctx.window.update()


@when('escape is pressed in the editor')
def escape_editor(sctx):
    combo = sctx.window._grid_columns_editor
    _fire_binding(combo, '<Escape>')
    sctx.window.update_idletasks()
