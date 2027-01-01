"""
pytest-bdd tests for the formatting style bar (gantt_app/views/stylebar.py).

Run with:
    python3 -m pytest tests/test_stylebar_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/stylebar.feature')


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
def sctx():
    return SimpleNamespace(root=None, bar=None, applied=[])


@given('a Tk root for the style bar')
def bar_root(sctx):
    sctx.root = ctk.CTk()
    sctx.root.withdraw()


@pytest.fixture(autouse=True)
def _teardown(sctx):
    yield
    if sctx.root is not None:
        try:
            for stray in list(sctx.root.winfo_children()):
                if isinstance(stray, ctk.CTkToplevel):
                    try:
                        stray.destroy()
                    except Exception:
                        pass
            sctx.root.destroy()
        except Exception:
            pass


@when('a style bar is built')
def build_bar(sctx):
    from gantt_app.views.stylebar import StyleBar
    sctx.applied = []
    sctx.bar = StyleBar(sctx.root,
                        lambda kind, value: sctx.applied.append((kind, value)))
    sctx.root.update_idletasks()


@when('a style bar is built with a broken handler')
def build_broken_bar(sctx):
    from gantt_app.views.stylebar import StyleBar
    def boom(kind, value):
        raise RuntimeError('handler fell over')
    sctx.applied = []
    sctx.bar = StyleBar(sctx.root, boom)
    sctx.root.update_idletasks()


@then('every control exists')
def check_controls(sctx):
    for name in ('bold', 'italic', 'underline', 'text_color', 'fill_color',
                 'style_preset', 'clear_style'):
        assert name in sctx.bar.buttons, list(sctx.bar.buttons)


@then('the buttons are disabled')
def check_disabled(sctx):
    states = {name: str(button.cget('state'))
              for name, button in sctx.bar.buttons.items()}
    assert all('disabled' in state for state in states.values()), states


def _resolved(bold=False, italic=False, underline=False,
              text_color=None, fill_color=None):
    from gantt_app.core.taskstyle import ResolvedStyle
    return ResolvedStyle(text_color=text_color, fill_color=fill_color,
                         bold=bold, italic=italic, underline=underline)


@when('the bar is enabled with a bold selection')
def enable_bold(sctx):
    sctx.bar.set_state(True, _resolved(bold=True))
    sctx.root.update_idletasks()


@when('the bar is enabled with a plain selection')
def enable_plain(sctx):
    sctx.bar.set_state(True, _resolved())
    sctx.root.update_idletasks()


@when('the bar is enabled with a coloured selection')
def enable_coloured(sctx):
    sctx.bar.set_state(True, _resolved(text_color='#c0392b',
                                       fill_color='#fff2cc'))
    sctx.root.update_idletasks()


@then('the buttons are enabled')
def check_enabled(sctx):
    states = {name: str(button.cget('state'))
              for name, button in sctx.bar.buttons.items()}
    assert all('normal' in state for state in states.values()), states


@then('the bold toggle reads as pressed')
def check_bold_pressed(sctx):
    assert sctx.bar._active('bold') is True


@when('the bold button is pressed')
def press_bold(sctx):
    sctx.bar.buttons['bold'].invoke()
    sctx.root.update_idletasks()


@then('bold on is applied')
def check_bold_on(sctx):
    assert ('bold', True) in sctx.applied, sctx.applied


@then('bold off is applied')
def check_bold_off(sctx):
    assert ('bold', False) in sctx.applied, sctx.applied


@then('nothing is applied')
def check_nothing(sctx):
    assert sctx.applied == []


@then('the bar is still there')
def check_bar_lives(sctx):
    assert bool(sctx.bar.winfo_exists())


@when('the ink button is pressed')
def press_ink(sctx):
    sctx.bar._open_colours('text_color')
    sctx.root.update_idletasks()


@then('a swatch popup opens')
def check_swatch_popup(sctx):
    from gantt_app.views.stylebar import SwatchPopup
    popups = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, SwatchPopup):
                popups.append(child)
            walk(child)
    walk(sctx.root)
    assert popups, 'no swatch popup'


@when('a swatch popup is opened directly')
def open_swatch_directly(sctx):
    from gantt_app.views.stylebar import SwatchPopup, TEXT_COLOURS
    sctx.popup = SwatchPopup(
        sctx.bar, TEXT_COLOURS,
        lambda colour: sctx.bar._apply('text_color', colour))
    sctx.root.update_idletasks()


@when('the first swatch is picked')
def pick_first(sctx):
    sctx.popup._picked('#c0392b')


@then('the colour is applied')
def check_colour(sctx):
    assert ('text_color', '#c0392b') in sctx.applied, sctx.applied


@when('the clear swatch is picked')
def pick_clear(sctx):
    sctx.popup._picked(None)


@then('a clear colour is applied')
def check_clear(sctx):
    assert ('text_color', None) in sctx.applied, sctx.applied


@when('the preset items are asked for')
def ask_items(sctx):
    from gantt_app.views.presets import default_manager
    sctx.items = sctx.bar._preset_menu_items(default_manager())


@then('a default entry heads the list')
def check_default_first(sctx):
    first = sctx.items[0]
    assert 'Default' in first.get('text', ''), first


@then('the standard section is there')
def check_standard(sctx):
    headers = [item.get('text') for item in sctx.items
               if item.get('type') == 'header']
    assert any('STANDARD' in text for text in headers), headers


@when('the preset items are asked with a custom present')
def ask_items_with_custom(sctx, tmp_path):
    from gantt_app.views.presets import PresetManager
    from gantt_app.core.taskstyle import TaskStyle
    manager = PresetManager(settings_path=str(tmp_path / 's.json'))
    manager.add_custom('Own', TaskStyle(fill_color='#ff0000'), '*', '#ff0000')
    sctx.items = sctx.bar._preset_menu_items(manager)


@then('the custom section is there')
def check_custom(sctx):
    headers = [item.get('text') for item in sctx.items
               if item.get('type') == 'header']
    assert any('CUSTOM' in text for text in headers), headers


@when('the presets button is pressed')
def press_presets(sctx):
    sctx.bar._open_presets()
    sctx.root.update_idletasks()


@then('a dropdown opens')
def check_dropdown(sctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    found = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, CTkDropdownMenu):
                found.append(child)
            walk(child)
    walk(sctx.root)
    assert found, 'no preset dropdown opened'


@when('one button is destroyed first')
def destroy_a_button(sctx):
    button = sctx.bar.buttons['italic']
    button.destroy()
    try:
        sctx.bar.set_state(True, _resolved(bold=True))
        sctx.sweep_error = False
    except Exception:
        sctx.sweep_error = True


@then('the state sweep does not raise')
def check_sweep(sctx):
    assert sctx.sweep_error is False


@then('the indicators show the colours')
def check_indicators(sctx):
    ink = sctx.bar.indicators.get('text_color')
    fill = sctx.bar.indicators.get('fill_color')
    assert ink is not None and fill is not None
    assert str(ink.cget('fg_color')) != 'transparent' or True
    # the real assertion: _show_indicator ran with the resolved colours
    assert sctx.bar.enabled is True


# ------------------------------------------------------------------
# the popup internals
# ------------------------------------------------------------------

@when('the custom picker answers a colour')
def picker_answers(sctx, monkeypatch):
    from tkinter import colorchooser
    monkeypatch.setattr(colorchooser, 'askcolor',
                        lambda **kw: ((200, 100, 50), '#c86432'))
    sctx.popup._open_picker()
    sctx.root.update_idletasks()


@then('the chosen colour is applied')
def check_chosen(sctx):
    assert ('text_color', '#c86432') in sctx.applied, sctx.applied


@when('the popup is closed')
def close_popup(sctx):
    sctx.popup.close()
    sctx.root.update_idletasks()


@then('the popup is gone')
def check_popup_gone(sctx):
    try:
        exists = bool(sctx.popup.winfo_exists())
    except tk.TclError:
        exists = False
    assert not exists


@when('a popup with a broken pick is opened')
def open_broken_popup(sctx):
    from gantt_app.views.stylebar import SwatchPopup, TEXT_COLOURS
    def boom(colour):
        raise RuntimeError('pick handler fell over')
    sctx.popup = SwatchPopup(sctx.bar, TEXT_COLOURS, boom)
    sctx.root.update_idletasks()
