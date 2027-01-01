"""
pytest-bdd tests for the Gantt chart settings dialog
(gantt_app/views/ganttsettingsw.py).

Run with:
    python3 -m pytest tests/test_ganttsettingsw_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/ganttsettingsw.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

pytestmark = pytest.mark.skipif(not HAVE_DISPLAY, reason='needs a display')


@pytest.fixture
def gctx():
    return SimpleNamespace(root=None, dialog=None, chart=None, received=[])


class _StubChart:
    def __init__(self):
        self.task_color = '#aaaaaa'
        self.milestone_color = '#bbbbbb'
        self.dependency_color = '#cccccc'
        self.chart_settings = {
            'task_color': '#aaaaaa', 'milestone_color': '#bbbbbb',
            'dependency_color': '#cccccc', 'bg_color': '#dddddd',
            'grid_color': '#eeeeee', 'font_size': 12, 'theme': 'Default',
        }
        self.draws = 0
    def current_settings(self):
        return dict(self.chart_settings)
    def draw_chart(self):
        self.draws += 1


@given('a Tk root for the chart settings')
def settings_root(gctx):
    gctx.root = ctk.CTk()
    gctx.root.withdraw()
    gctx.chart = _StubChart()


@pytest.fixture(autouse=True)
def _teardown(gctx):
    yield
    if gctx.root is not None:
        try:
            for stray in list(gctx.root.winfo_children()):
                if isinstance(stray, ctk.CTkToplevel):
                    try:
                        stray.destroy()
                    except Exception:
                        pass
            gctx.root.destroy()
        except Exception:
            pass


@when('the settings dialog is built')
def build_dialog(gctx):
    from gantt_app.views.ganttsettingsw import GanttChartSettingsDialog
    gctx.received = []
    gctx.dialog = GanttChartSettingsDialog(
        gctx.root, gctx.chart,
        on_settings_changed=lambda s: gctx.received.append(s))
    gctx.root.update_idletasks()


@when('the settings dialog is built without a callback')
def build_dialog_no_callback(gctx):
    from gantt_app.views.ganttsettingsw import GanttChartSettingsDialog
    gctx.received = []
    gctx.dialog = GanttChartSettingsDialog(gctx.root, gctx.chart)
    gctx.root.update_idletasks()


@then("the entries show the chart's colours")
def check_entries(gctx):
    assert gctx.dialog.task_color_entry.get() == '#aaaaaa'
    assert gctx.dialog.milestone_color_entry.get() == '#bbbbbb'


@when('a colour is edited and applied')
def edit_and_apply(gctx):
    gctx.dialog.task_color_entry.delete(0, tk.END)
    gctx.dialog.task_color_entry.insert(0, '#123456')
    gctx.dialog.apply()
    gctx.root.update_idletasks()


@then('the chart carries the new colour')
def check_chart_colour(gctx):
    assert gctx.chart.task_color == '#123456'


@then('the chart is redrawn')
def check_redrawn(gctx):
    assert gctx.chart.draws == 1


@then('the callback receives the settings')
def check_callback(gctx):
    assert len(gctx.received) == 1
    assert gctx.received[0]['task_color'] == '#123456'


@then('the dialog is gone')
def check_dialog_gone(gctx):
    try:
        exists = bool(gctx.dialog.winfo_exists())
    except tk.TclError:
        exists = False
    assert not exists


@when('the settings are applied')
def apply_settings(gctx):
    gctx.dialog.apply()
    gctx.root.update_idletasks()


@when('the reset is pressed')
def press_reset(gctx):
    gctx.dialog.reset_to_default()
    gctx.root.update_idletasks()


@then('the theme reads Default')
def check_theme_default(gctx):
    assert gctx.dialog.theme_var.get() == 'Default'
    assert gctx.dialog.settings['font_size'] == 12


@when('the cancel is pressed')
def press_cancel(gctx):
    gctx.dialog.cancel()
    gctx.root.update_idletasks()


@then('the chart is unchanged')
def check_unchanged(gctx):
    assert gctx.chart.task_color == '#aaaaaa'
    assert gctx.chart.draws == 0


@when('a different theme is chosen')
def choose_theme(gctx):
    from gantt_app.views.ganttsettingsw import MERMAID_THEMES
    other = next(name for name in MERMAID_THEMES if name != 'Default')
    gctx.other_theme = other
    gctx.dialog.theme_var.set(other)
    gctx.dialog._update_theme_preview()
    gctx.root.update_idletasks()


@then("the entries take the theme's colours")
def check_theme_entries(gctx):
    from gantt_app.views.ganttsettingsw import MERMAID_THEMES
    theme = MERMAID_THEMES[gctx.other_theme]
    assert gctx.dialog.task_color_entry.get() == theme['task_color']


@then('the preview has a colour')
def check_preview(gctx):
    colour = gctx.dialog.theme_preview.cget('fg_color')
    assert colour


@when('the task colour picker answers a colour')
def picker_answers(gctx, monkeypatch):
    monkeypatch.setattr(gctx.dialog, '_pick_color', lambda current: '#ff0000')
    gctx.dialog._pick_task_color()
    gctx.root.update_idletasks()


@then('the task entry holds it')
def check_task_entry(gctx):
    assert gctx.dialog.task_color_entry.get() == '#ff0000'
    assert gctx.dialog.settings['task_color'] == '#ff0000'


@when('the task colour picker is cancelled')
def picker_cancelled(gctx, monkeypatch):
    monkeypatch.setattr(gctx.dialog, '_pick_color', lambda current: None)
    gctx.dialog._pick_task_color()
    gctx.root.update_idletasks()


@then('the task entry is unchanged')
def check_entry_unchanged(gctx):
    assert gctx.dialog.task_color_entry.get() == '#aaaaaa'


@when('the font slider moves')
def move_slider(gctx):
    gctx.dialog.font_size_slider.set(18)
    gctx.dialog._update_font_label()
    gctx.root.update_idletasks()


@then('the font label follows')
def check_font_label(gctx):
    assert '18' in gctx.dialog.font_size_label.cget('text')


# ------------------------------------------------------------------
# the remaining pickers
# ------------------------------------------------------------------

@when('every picker answers a colour')
def all_pickers_answer(gctx, monkeypatch):
    monkeypatch.setattr(gctx.dialog, '_pick_color', lambda current: '#010203')
    gctx.dialog._pick_task_color()
    gctx.dialog._pick_milestone_color()
    gctx.dialog._pick_dependency_color()
    gctx.dialog._pick_bg_color()
    gctx.dialog._pick_grid_color()
    gctx.root.update_idletasks()


@then('every entry holds its colour')
def check_all_entries(gctx):
    for entry in (gctx.dialog.task_color_entry,
                  gctx.dialog.milestone_color_entry,
                  gctx.dialog.dependency_color_entry,
                  gctx.dialog.bg_color_entry,
                  gctx.dialog.grid_color_entry):
        assert entry.get() == '#010203', entry.get()


@when('the platform chooser answers a colour')
def platform_answers(gctx, monkeypatch):
    from tkinter import colorchooser
    monkeypatch.setattr(colorchooser, 'askcolor',
                        lambda **kw: ((100, 50, 200), '#6432c8'))
    gctx.result = gctx.dialog._pick_color('#aaaaaa')


@then('the chosen colour comes back')
def check_colour_back(gctx):
    assert gctx.result == '#6432c8'
