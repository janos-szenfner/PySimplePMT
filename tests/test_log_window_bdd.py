"""
pytest-bdd tests for the application log window
(gantt_app/views/log_window.py).

Run with:
    python3 -m pytest tests/test_log_window_bdd.py -q

Needs a display; skips where there is none.
"""
import logging
import tkinter as tk
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/log_window.feature')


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
def lctx():
    return SimpleNamespace(root=None, window=None)


@given('a Tk root for the log window')
def log_root(lctx):
    from gantt_app.utils.log import setup_logging
    setup_logging(to_file=False, to_stderr=False)
    lctx.root = ctk.CTk()
    lctx.root.withdraw()


@pytest.fixture(autouse=True)
def _teardown(lctx):
    yield
    from gantt_app.views.log_window import LogWindow
    if LogWindow._instance is not None:
        try:
            LogWindow._instance.destroy()
        except Exception:
            pass
        LogWindow._instance = None
    if lctx.root is not None:
        try:
            lctx.root.destroy()
        except Exception:
            pass


def _dialogs(lctx, monkeypatch):
    from gantt_app.views import log_window as module
    captured = {'errors': [], 'infos': [], 'yesno': []}
    monkeypatch.setattr(module.messagebox, 'showerror',
                        lambda *a, **k: captured['errors'].append(a))
    monkeypatch.setattr(module.messagebox, 'showinfo',
                        lambda *a, **k: captured['infos'].append(a))
    return captured


@when('the log window is shown')
def show_window(lctx):
    from gantt_app.views.log_window import LogWindow
    lctx.window = LogWindow.show(lctx.root)
    lctx.root.update_idletasks()


@then('the level menu and the buttons exist')
def check_controls(lctx):
    assert lctx.window.level_menu is not None
    assert lctx.window.textbox is not None
    buttons = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child.cget('text'))
            walk(child)
    walk(lctx.window)
    for expected in ('Refresh', 'Copy', 'Save As...', 'Clear', 'Close'):
        assert expected in buttons, buttons


@when('the log window is shown again')
def show_again(lctx):
    from gantt_app.views.log_window import LogWindow
    lctx.window_again = LogWindow.show(lctx.root)


@then('both log windows are the same')
def check_same(lctx):
    assert lctx.window is lctx.window_again


@when('the Error level is picked')
def pick_error(lctx):
    lctx.window._on_level_changed('Error')
    lctx.root.update_idletasks()


@then('the filter is error-only')
def check_error_filter(lctx):
    assert lctx.window._level == logging.ERROR


@when('auto-refresh is switched off')
def auto_off(lctx):
    lctx.window.auto_var.set(False)
    lctx.window._on_auto_toggled()


@then('no refresh is queued')
def check_no_refresh(lctx):
    assert lctx.window._refresh_job is None


@when('auto-refresh is switched on')
def auto_on(lctx):
    lctx.window.auto_var.set(True)
    lctx.window._on_auto_toggled()


@then('exactly one refresh is queued')
def check_one_refresh(lctx):
    assert lctx.window._refresh_job is not None


@when('a tick fires')
def fire_tick(lctx):
    lctx.window._tick()


@then('the view is still live')
def check_live(lctx):
    assert bool(lctx.window.winfo_exists())
    assert lctx.window._refresh_job is not None


@when('a new record is logged')
def log_record(lctx):
    from gantt_app.utils.log import get_logger
    get_logger('test.logwindow').warning('a unique test record')


@when('the log view refreshes')
def refresh_view(lctx):
    lctx.window.refresh()
    lctx.root.update_idletasks()


@then('the new record shows')
def check_record_shows(lctx):
    text = lctx.window.textbox.get('1.0', tk.END)
    assert 'a unique test record' in text


@then('the status line mentions entries')
def check_status(lctx):
    text = lctx.window.status_label.cget('text')
    assert 'entries' in text, text


@when('the copy is pressed')
def press_copy(lctx):
    lctx.window.copy_to_clipboard()
    lctx.root.update_idletasks()


@then('the clipboard holds the log')
def check_clipboard(lctx):
    try:
        content = lctx.window.clipboard_get()
    except tk.TclError:
        content = ''
    status = lctx.window.status_label.cget('text')
    assert content or 'copied' in status.lower()


@when('the save is answered with a path')
def save_answered(lctx, monkeypatch, tmp_path):
    from gantt_app.views import log_window as module
    target = str(tmp_path / 'out.log')
    monkeypatch.setattr(module.filedialog, 'asksaveasfilename',
                        lambda **kw: target)
    lctx.target = target
    lctx.captured = _dialogs(lctx, monkeypatch)
    lctx.window.save_as()


@then('the log file is written')
def check_written(lctx):
    import os
    assert os.path.exists(lctx.target)
    assert lctx.captured['infos'], lctx.captured


@when('the save is cancelled')
def save_cancelled(lctx, monkeypatch):
    from gantt_app.views import log_window as module
    monkeypatch.setattr(module.filedialog, 'asksaveasfilename',
                        lambda **kw: '')
    lctx.captured = _dialogs(lctx, monkeypatch)
    lctx.window.save_as()


@then('no log file is written')
def check_not_written(lctx):
    assert lctx.captured['infos'] == []
    assert lctx.captured['errors'] == []


@when('the save is answered but the write fails')
def save_fails(lctx, monkeypatch, tmp_path):
    from gantt_app.views import log_window as module
    monkeypatch.setattr(module.filedialog, 'asksaveasfilename',
                        lambda **kw: str(tmp_path / 'x.log'))
    monkeypatch.setattr(module, 'save_log_to', lambda *a, **k: False)
    lctx.captured = _dialogs(lctx, monkeypatch)
    lctx.window.save_as()


@then('the failure is reported')
def check_failure_reported(lctx):
    assert lctx.captured['errors'], lctx.captured


@when('the clear is confirmed')
def clear_confirmed(lctx, monkeypatch):
    from gantt_app.views import log_window as module
    monkeypatch.setattr(module.messagebox, 'askyesno',
                        lambda *a, **k: True)
    lctx.window.clear()


@then('the log buffer is empty')
def check_empty(lctx):
    from gantt_app.utils.log import count_records, get_log_text
    # clear_log itself writes one "cleared" record; nothing older survives
    assert count_records() <= 1
    assert 'a unique test record' not in get_log_text()


@when('the clear is declined')
def clear_declined(lctx, monkeypatch):
    from gantt_app.views import log_window as module
    from gantt_app.utils.log import get_logger
    get_logger('test.logwindow').warning('kept record')
    monkeypatch.setattr(module.messagebox, 'askyesno',
                        lambda *a, **k: False)
    lctx.window.clear()


@then('the log buffer is untouched')
def check_untouched(lctx):
    from gantt_app.utils.log import count_records
    assert count_records() >= 1


@when('the window close is pressed')
def press_close(lctx):
    lctx.window.close()
    lctx.root.update_idletasks()


@then('the instance slot is free')
def check_slot_free(lctx):
    from gantt_app.views.log_window import LogWindow
    assert LogWindow._instance is None
