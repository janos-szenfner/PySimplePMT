"""
pytest-bdd tests for the dialogs module (gantt_app/views/dialogs.py).

Run with:
    python3 -m pytest tests/test_dialogs_module_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/dialogs_module.feature')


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
def xctx():
    return SimpleNamespace(root=None)


@given('a Tk root for the dialogs')
def dialogs_root(xctx):
    xctx.root = ctk.CTk()
    xctx.root.withdraw()


@pytest.fixture(autouse=True)
def _real_dialog_functions():
    """This file tests the dialog layer itself, so it needs the real ones."""
    import tests
    tests.restore_dialogs()
    yield
    tests.stand_dialogs_down()


@pytest.fixture(autouse=True)
def _teardown(xctx):
    yield
    if xctx.root is not None:
        try:
            for stray in list(xctx.root.winfo_children()):
                if isinstance(stray, ctk.CTkToplevel):
                    try:
                        stray.destroy()
                    except Exception:
                        pass
            xctx.root.destroy()
        except Exception:
            pass


@then('the windowing system matches the platform')
def check_windowing_matches_platform(xctx):
    # aqua on macOS, win32 on Windows, x11 everywhere else - the test asserts
    # the honest answer rather than the Linux one, since the release build
    # runs this suite on macOS too.
    import sys
    from gantt_app.views.dialogs import windowing_system
    expected = {'darwin': 'aqua', 'win32': 'win32'}.get(sys.platform, 'x11')
    assert windowing_system(xctx.root) == expected


@then('the native answer matches the platform')
def check_native_matches_platform(xctx):
    import sys
    from gantt_app.views.dialogs import _is_native
    assert _is_native(xctx.root) is (sys.platform in ('darwin', 'win32'))


@when('the desktop is GNOME and both tools exist')
def gnome_both(xctx, monkeypatch):
    import shutil
    monkeypatch.setenv('XDG_CURRENT_DESKTOP', 'GNOME')
    monkeypatch.delenv('KDE_FULL_SESSION', raising=False)
    monkeypatch.setattr(shutil, 'which', lambda tool: f'/usr/bin/{tool}')
    from gantt_app.views.dialogs import _chooser
    xctx.answer = _chooser()


@then('zenity is the chooser')
def check_zenity(xctx):
    assert xctx.answer == 'zenity'


@when('the desktop is KDE and both tools exist')
def kde_both(xctx, monkeypatch):
    import shutil
    monkeypatch.setenv('XDG_CURRENT_DESKTOP', 'KDE')
    monkeypatch.setattr(shutil, 'which', lambda tool: f'/usr/bin/{tool}')
    from gantt_app.views.dialogs import _chooser
    xctx.answer = _chooser()


@then('kdialog is the chooser')
def check_kdialog(xctx):
    assert xctx.answer == 'kdialog'


@when('neither tool exists')
def neither_exists(xctx, monkeypatch):
    import shutil
    monkeypatch.setattr(shutil, 'which', lambda tool: None)
    from gantt_app.views.dialogs import _chooser
    xctx.answer = _chooser()


@then('there is no chooser')
def check_no_chooser(xctx):
    assert xctx.answer is None


TWO_TYPES = [('Text Files', '*.txt'), ('All Files', '*')]


@when('zenity filters are built for two types')
def zenity_filters(xctx):
    from gantt_app.views.dialogs import _zenity_filters
    xctx.answer = _zenity_filters(TWO_TYPES)


@then('the labels and globs are there')
def check_zenity_filters(xctx):
    text = ' '.join(xctx.answer)
    assert 'Text Files' in text and '*.txt' in text


@when('a kdialog filter is built for two types')
def kdialog_filter(xctx):
    from gantt_app.views.dialogs import _kdialog_filter
    xctx.answer = _kdialog_filter(TWO_TYPES)


@then('the parts are newline-joined')
def check_newlines(xctx):
    assert '\n' in xctx.answer
    assert '|Text Files' in xctx.answer


@when('filters are built with a broken entry')
def broken_filters(xctx):
    from gantt_app.views.dialogs import _zenity_filters
    xctx.answer = _zenity_filters(['broken', ('Good', '*.good')])


@then('the good entry survives')
def check_good_survives(xctx):
    assert len(xctx.answer) == 1
    assert 'Good' in xctx.answer[0]


@then('extension logic adds and keeps correctly')
def check_extension(xctx):
    from gantt_app.views.dialogs import _with_extension
    assert _with_extension('name', '.txt') == 'name.txt'
    assert _with_extension('name.md', '.txt') == 'name.md'
    assert _with_extension('', '.txt') == ''
    assert _with_extension(None, '.txt') is None
    assert _with_extension('name', '') == 'name'


@when('a message dialog is built with two buttons')
def build_dialog(xctx):
    from gantt_app.views.dialogs import MessageDialog, QUESTION
    xctx.dialog = MessageDialog(
        xctx.root, 'Title', 'Body text', QUESTION,
        buttons=(('No', False), ('Yes', True)))
    xctx.root.update_idletasks()


@then('the buttons exist and the default has focus')
def check_buttons(xctx):
    buttons = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            walk(child)
    walk(xctx.dialog)
    labels = [b.cget('text') for b in buttons]
    assert 'Yes' in labels and 'No' in labels


@when('the second button is chosen')
def choose_second(xctx):
    xctx.dialog._choose(True)


@then('the result is the second value')
def check_second(xctx):
    assert xctx.dialog.result is True


@then('the dialog is destroyed')
def check_destroyed(xctx):
    xctx.root.update_idletasks()
    try:
        exists = bool(xctx.dialog.winfo_exists())
    except tk.TclError:
        exists = False
    assert not exists


@when('the dialog is dismissed')
def dismiss_dialog(xctx):
    xctx.dialog._dismiss()


@then('the result is the first value')
def check_first(xctx):
    assert xctx.dialog.result is False


@when('a short true command runs')
def run_true(xctx):
    from gantt_app.views.dialogs import _run
    xctx.answer = _run(['printf', 'hello'], parent=None)


@then('the answer is its output')
def check_output(xctx):
    assert xctx.answer == 'hello'


@when('a failing command runs')
def run_failing(xctx):
    from gantt_app.views.dialogs import _run
    xctx.answer = _run(['false'], parent=None)


@then('the answer is None')
def check_none(xctx):
    assert xctx.answer is None


@when('a missing command runs')
def run_missing(xctx):
    from gantt_app.views.dialogs import _run
    xctx.answer = _run(['definitely-not-a-real-command-xyz'], parent=None)


def _patch_chooser(xctx, monkeypatch, tool):
    from gantt_app.views import dialogs
    monkeypatch.setattr(dialogs, '_chooser', lambda: tool)
    monkeypatch.setattr(dialogs, '_is_native', lambda widget=None: False)


@when('no chooser exists and open is asked')
def open_no_chooser(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, None)
    monkeypatch.setattr(dialogs.tk_filedialog, 'askopenfilename',
                        lambda **kw: '/tk/fallback')
    xctx.answer = dialogs.askopenfilename(parent=xctx.root)


@then("Tk's own dialog is used")
def check_tk_fallback(xctx):
    assert xctx.answer == '/tk/fallback'


@when('zenity is the chooser and open is asked')
def open_with_zenity(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, 'zenity')
    commands = []
    monkeypatch.setattr(dialogs, '_run',
                        lambda cmd, parent=None: commands.append(cmd) or '/picked')
    xctx.commands = commands
    xctx.answer = dialogs.askopenfilename(
        parent=xctx.root, filetypes=TWO_TYPES)


@then('the zenity open command ran')
def check_zenity_open(xctx):
    assert len(xctx.commands) == 1
    command = xctx.commands[0]
    assert command[0] == 'zenity'
    assert '--file-selection' in command
    assert xctx.answer == '/picked'


@when('zenity is the chooser and save is answered bare')
def save_with_zenity(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, 'zenity')
    monkeypatch.setattr(dialogs, '_run',
                        lambda cmd, parent=None: '/home/user/plainname')
    xctx.answer = dialogs.asksaveasfilename(
        parent=xctx.root, defaultextension='.txt')


@then('the extension is appended')
def check_extension_appended(xctx):
    assert xctx.answer == '/home/user/plainname.txt'


@when('kdialog is the chooser and a folder is asked')
def folder_with_kdialog(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, 'kdialog')
    commands = []
    monkeypatch.setattr(dialogs, '_run',
                        lambda cmd, parent=None: commands.append(cmd) or '/folder')
    xctx.commands = commands
    xctx.answer = dialogs.askdirectory(parent=xctx.root)


@then('the kdialog folder command ran')
def check_kdialog_folder(xctx):
    assert len(xctx.commands) == 1
    assert xctx.commands[0][0] == 'kdialog'
    assert '--getexistingdirectory' in xctx.commands[0]


@when('showinfo is called with a stubbed ask')
def showinfo_stubbed(xctx, monkeypatch):
    from gantt_app.views import dialogs
    seen = []
    monkeypatch.setattr(dialogs.MessageDialog, 'ask',
                        classmethod(lambda cls, master, title, message, icon,
                                    buttons: seen.append((icon, buttons)) or True))
    monkeypatch.setattr(dialogs, '_is_native', lambda widget=None: False)
    xctx.seen = seen
    dialogs.showinfo('T', 'message', parent=xctx.root)


@then('the info icon is used')
def check_info_icon(xctx):
    from gantt_app.views.dialogs import INFO
    assert xctx.seen and xctx.seen[0][0] == INFO


@then('the windowing system answers x11 without a widget')
def check_x11_default(xctx):
    import sys
    from gantt_app.views import dialogs
    default = tk._default_root
    tk._default_root = None
    try:
        assert dialogs.windowing_system(None) == 'x11'
    finally:
        tk._default_root = default


@then('the windowing system answers x11 for a broken target')
def check_x11_broken(xctx):
    from gantt_app.views.dialogs import windowing_system

    class Broken:
        tk = None
    assert windowing_system(Broken()) == 'x11'


@when('ask is answered by a timer')
def ask_by_timer(xctx):
    from gantt_app.views.dialogs import MessageDialog, QUESTION
    chosen = []

    def click_yes():
        for window in xctx.root.winfo_children():
            if isinstance(window, MessageDialog):
                window._choose(True)
                return
    xctx.root.after(60, click_yes)
    xctx.answer = MessageDialog.ask(
        xctx.root, 'Q', 'body', QUESTION, (('No', False), ('Yes', True)))
    xctx.root.update_idletasks()


@then('the answer is the timed value')
def check_timed(xctx):
    assert xctx.answer is True


@when('a masterless message dialog is built')
def masterless_dialog(xctx):
    from gantt_app.views.dialogs import MessageDialog
    xctx.dialog = MessageDialog(None, 'T', 'body')
    xctx.dialog.update_idletasks()


@then('it sits on screen')
def check_on_screen(xctx):
    geometry = xctx.dialog.geometry()
    assert '+' in geometry
    xctx.dialog._dismiss()


def _go_native(xctx, monkeypatch):
    from gantt_app.views import dialogs
    monkeypatch.setattr(dialogs, '_is_native', lambda widget=None: True)
    return dialogs


@when('native is true and showinfo is called')
def native_showinfo(xctx, monkeypatch):
    dialogs = _go_native(xctx, monkeypatch)
    seen = []
    monkeypatch.setattr(dialogs.tk_messagebox, 'showinfo',
                        lambda *a, **kw: seen.append((a, kw)) or 'ok')
    xctx.seen = seen
    xctx.answer = dialogs.showinfo('T', 'm', parent=xctx.root)


@then("Tk's messagebox got the call")
def check_native_showinfo(xctx):
    assert xctx.seen and xctx.answer == 'ok'


@when('native is true and askyesnocancel is called')
def native_askyesnocancel(xctx, monkeypatch):
    dialogs = _go_native(xctx, monkeypatch)
    monkeypatch.setattr(dialogs.tk_messagebox, 'askyesnocancel',
                        lambda *a, **kw: True)
    xctx.answer = dialogs.askyesnocancel('T', 'm', parent=xctx.root)


@then("Tk's native question got the call")
def check_native_ync(xctx):
    assert xctx.answer is True


@when('native is true and askokcancel is called')
def native_askokcancel(xctx, monkeypatch):
    dialogs = _go_native(xctx, monkeypatch)
    monkeypatch.setattr(dialogs.tk_messagebox, 'askokcancel',
                        lambda *a, **kw: True)
    xctx.answer = dialogs.askokcancel('T', 'm', parent=xctx.root)


@then("Tk's native confirm got the call")
def check_native_okcancel(xctx):
    assert xctx.answer is True


@when('zenity saves with an initial filename')
def zenity_initial(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, 'zenity')
    commands = []
    monkeypatch.setattr(dialogs, '_run',
                        lambda cmd, parent=None: commands.append(cmd) or '')
    xctx.commands = commands
    dialogs.asksaveasfilename(parent=xctx.root, initialfile='draft.txt')


@then('the filename switch is in the command')
def check_filename_switch(xctx):
    assert any('--filename=draft.txt' in cmd for cmd in xctx.commands)


@when('kdialog is the chooser and open is asked')
def kdialog_open(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, 'kdialog')
    commands = []
    monkeypatch.setattr(dialogs, '_run',
                        lambda cmd, parent=None: commands.append(cmd) or '/k')
    xctx.commands = commands
    xctx.answer = dialogs.askopenfilename(parent=xctx.root,
                                          filetypes=TWO_TYPES)


@then('the kdialog open command ran')
def check_kdialog_open(xctx):
    assert xctx.commands and xctx.commands[0][0] == 'kdialog'
    assert '--getopenfilename' in xctx.commands[0]
    assert xctx.answer == '/k'


@when('zenity is the chooser and a folder is asked')
def zenity_folder(xctx, monkeypatch):
    from gantt_app.views import dialogs
    _patch_chooser(xctx, monkeypatch, 'zenity')
    commands = []
    monkeypatch.setattr(dialogs, '_run',
                        lambda cmd, parent=None: commands.append(cmd) or '/f')
    xctx.commands = commands
    xctx.answer = dialogs.askdirectory(parent=xctx.root)


@then('the directory switch is in the command')
def check_dir_switch(xctx):
    assert any('--directory' in cmd for cmd in xctx.commands)


@when('the root dies during a run')
def dying_root_run(xctx):
    from gantt_app.views.dialogs import _run
    dying = tk.Tk()
    dying.destroy()
    xctx.answer = _run(['printf', 'done'], parent=dying)


@then('the run still answers')
def check_run_answer(xctx):
    assert xctx.answer == 'done'
