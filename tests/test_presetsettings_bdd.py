"""
pytest-bdd tests for the style presets settings tab
(gantt_app/views/presetsettings.py).

Run with:
    python3 -m pytest tests/test_presetsettings_bdd.py -q

The manager is pinned in test_preset_manager_bdd.py; what is pinned
here is the tab itself. Needs a display; skips where there is none.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

from gantt_app.views.presets import PresetManager

scenarios('features/presetsettings.feature')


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
    return SimpleNamespace(root=None, tab=None, manager=None)


def _style():
    """A plain task style for the custom presets."""
    from gantt_app.core.taskstyle import TaskStyle
    return TaskStyle(fill_color='#ff0000')


@given('a Tk root and an isolated preset manager')
def root_and_manager(ctx, tmp_path):
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    ctx.manager = PresetManager(settings_path=str(tmp_path / 's.json'))


@given('a custom preset "Mine"')
def add_custom(ctx):
    ctx.manager.add_custom('Mine', _style(), '*', '#ff0000')


@when('the presets tab is built')
def build_tab(ctx):
    from gantt_app.views.presetsettings import StylePresetsTab
    ctx.tab = StylePresetsTab(ctx.root, ctx.manager)
    ctx.root.update_idletasks()


def _grid_labels(ctx):
    """Every label text in the grid, row by row as a flat list."""
    return [w.cget('text') for w in ctx.tab.grid_frame.winfo_children()
            if isinstance(w, ctk.CTkLabel)]


def _rows(ctx):
    """The grid's widgets grouped by their grid row number."""
    rows = {}
    for widget in ctx.tab.grid_frame.winfo_children():
        row = widget.grid_info().get('row')
        rows.setdefault(row, []).append(widget)
    return rows


def _buttons(widgets):
    return [w for w in widgets if isinstance(w, ctk.CTkButton)]


def _row_of_preset(ctx, name):
    for row, widgets in _rows(ctx).items():
        for widget in widgets:
            if isinstance(widget, ctk.CTkLabel) and widget.cget('text') == name:
                return row, widgets
    return None, []


def _flatten(widgets):
    """A widget list plus everything inside the frames in it."""
    out = []
    for widget in widgets:
        out.append(widget)
        if isinstance(widget, ctk.CTkFrame):
            out.extend(_flatten(widget.winfo_children()))
    return out


@then('the grid shows a row per preset')
def check_row_count(ctx):
    total = len(ctx.manager.all())
    rows = [row for row in _rows(ctx) if row != 0]
    assert len(rows) == total


@then('the built-in rows read locked')
def check_locked(ctx):
    texts = []
    for row, widgets in _rows(ctx).items():
        texts.extend(w.cget('text') for w in _flatten(widgets)
                     if isinstance(w, ctk.CTkLabel))
    assert any('Locked' in text for text in texts)


@then('the built-in rows carry no Edit button')
def check_builtin_no_edit(ctx):
    for row, widgets in _rows(ctx).items():
        labels = [w.cget('text') for w in _flatten(widgets)
                  if isinstance(w, ctk.CTkLabel)]
        if 'Built-in (Locked)' in labels:
            buttons = [b.cget('text') for b in _buttons(_flatten(widgets))]
            assert 'Edit' not in buttons
            assert 'Delete' not in buttons


@then('the custom row carries an Edit button')
def check_custom_edit(ctx):
    _row, widgets = _row_of_preset(ctx, 'Mine')
    buttons = [b.cget('text') for b in _buttons(_flatten(widgets))]
    assert 'Edit' in buttons


@then('the custom row carries a Delete button')
def check_custom_delete(ctx):
    _row, widgets = _row_of_preset(ctx, 'Mine')
    buttons = [b.cget('text') for b in _buttons(_flatten(widgets))]
    assert 'Delete' in buttons


@when("the custom row's Delete is pressed")
def press_delete(ctx):
    _row, widgets = _row_of_preset(ctx, 'Mine')
    for button in _buttons(_flatten(widgets)):
        if button.cget('text') == 'Delete':
            button.invoke()
            return
    raise AssertionError('no Delete button found')


@then('the manager holds no custom presets')
def check_deleted(ctx):
    assert ctx.manager.custom() == []


@when('a custom preset arrives afterwards')
def late_custom(ctx):
    ctx.manager.add_custom('Late', _style(), '+', '#00ff00')


@then("the grid shows the new preset's row")
def check_new_row(ctx):
    row, _widgets = _row_of_preset(ctx, 'Late')
    assert row is not None


@when('the tab is destroyed')
def destroy_tab(ctx):
    ctx.tab.destroy()
    ctx.tab = None


@then('the manager holds no refresh listener')
def check_unsubscribed(ctx):
    listeners = getattr(ctx.manager, '_listeners',
                        getattr(ctx.manager, '_subscribers', []))
    assert len(listeners) == 0


@pytest.fixture(autouse=True)
def _teardown(ctx):
    yield
    if ctx.tab is not None:
        try:
            ctx.tab.destroy()
        except Exception:
            pass
    if ctx.root is not None:
        try:
            ctx.root.destroy()
        except Exception:
            pass


# ------------------------------------------------------------------
# the preset editor dialog
# ------------------------------------------------------------------

def _editors(ctx):
    found = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkToplevel):
                try:
                    if child.winfo_exists():
                        found.append(child)
                except tk.TclError:
                    pass
            walk(child)
    walk(ctx.root)
    return found


@when('the add button is pressed')
def press_add(ctx):
    buttons = [w for w in ctx.tab.winfo_children()
               if isinstance(w, ctk.CTkButton) and 'Add' in w.cget('text')]
    assert buttons, 'no add button'
    buttons[0].invoke()
    ctx.root.update_idletasks()


@then('an editor dialog opens with the default seed')
def check_editor_open(ctx):
    editors = _editors(ctx)
    assert editors, 'no editor opened'
    ctx.editor = editors[0]
    assert ctx.editor.name_entry.get() == 'Custom preset'


@when("the custom row's Edit is pressed")
def press_edit(ctx):
    _row, widgets = _row_of_preset(ctx, 'Mine')
    for button in _buttons(_flatten(widgets)):
        if button.cget('text') == 'Edit':
            button.invoke()
            return
    raise AssertionError('no Edit button found')


@then('the editor is seeded with "Mine"')
def check_editor_seed(ctx):
    editors = _editors(ctx)
    assert editors, 'no editor opened'
    ctx.editor = editors[0]
    assert ctx.editor.name_entry.get() == 'Mine'


@when('an editor dialog is built directly')
def build_editor(ctx):
    from gantt_app.views.presetsettings import PresetEditorDialog
    ctx.saved = []
    ctx.editor = PresetEditorDialog(
        ctx.root,
        on_save=lambda name, style, badge, colour:
        ctx.saved.append((name, style, badge, colour)))
    ctx.root.update_idletasks()


@when('the save is pressed with a name typed')
def save_with_name(ctx):
    ctx.editor.name_entry.delete(0, tk.END)
    ctx.editor.name_entry.insert(0, 'Typed name')
    ctx.editor._save()
    ctx.root.update_idletasks()


@then('the save callback receives the fields')
def check_saved_fields(ctx):
    assert len(ctx.saved) == 1
    name, style, badge, colour = ctx.saved[0]
    assert name == 'Typed name'
    assert badge
    assert colour


@when('the save is pressed with everything empty')
def save_empty(ctx):
    ctx.editor.name_entry.delete(0, tk.END)
    ctx.editor.badge_entry.delete(0, tk.END)
    ctx.editor._save()
    ctx.root.update_idletasks()


@then('the callback receives the fallback values')
def check_fallbacks(ctx):
    assert len(ctx.saved) == 1
    name, style, badge, colour = ctx.saved[0]
    assert name == 'Custom preset'
    assert badge
    assert colour


@when('the save callback raises')
def save_raises(ctx):
    def boom(*args):
        raise ValueError('broken')
    ctx.editor.on_save = boom
    ctx.editor._save()
    ctx.root.update_idletasks()


@then('the dialog closes anyway')
def check_dialog_closed(ctx):
    try:
        exists = bool(ctx.editor.winfo_exists())
    except tk.TclError:
        exists = False
    assert not exists


@when('the bold switch is flicked')
def flick_bold(ctx):
    ctx.editor.bold._value_var.set(True)
    ctx.editor._repaint_preview()
    ctx.root.update_idletasks()


@then('the preview font is bold')
def check_preview_bold(ctx):
    font = ctx.editor.preview.cget('font')
    assert 'bold' in str(font).lower() or font.cget('weight') == 'bold'


@when('the seed preset is asked for')
def ask_seed(ctx):
    from gantt_app.views.presetsettings import _seed_preset
    ctx.seed = _seed_preset()


@then('it is a custom with a badge and a fill')
def check_seed(ctx):
    assert ctx.seed.is_builtin is False
    assert ctx.seed.badge
    assert ctx.seed.style.fill_color == '#fff2cc'


@pytest.fixture(autouse=True)
def _close_editors(ctx):
    yield
    if ctx.root is not None:
        try:
            for stray in ctx.root.winfo_children():
                if isinstance(stray, ctk.CTkToplevel):
                    stray.destroy()
        except Exception:
            pass
