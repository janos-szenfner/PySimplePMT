"""
pytest-bdd tests for the About PySimplePMT window.

Run with:
    python3 -m pytest tests/test_about_window_bdd.py -v
"""

from pytest_bdd import given, parsers, scenarios, then, when
import pytest

from gantt_app import __version__


scenarios("features/about_window.feature")


def _display_available() -> bool:
    """Whether a usable Tk display is present."""
    try:
        import tkinter
        root = tkinter.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

pytestmark = pytest.mark.skipif(not HAVE_DISPLAY, reason="needs a display")


def _all_label_text(widget):
    """Every label string in the window, walked recursively."""
    texts = []
    try:
        text = widget.cget('text')
        if isinstance(text, str) and text:
            texts.append(text)
    except Exception:
        pass
    for child in widget.winfo_children():
        texts.extend(_all_label_text(child))
    return texts


@given("a Tk root window", target_fixture="tk_root")
def tk_root():
    import customtkinter as ctk

    root = ctk.CTk()
    root.withdraw()
    yield root
    # Drop any About window still open, then the root.
    from gantt_app.views.aboutwindow import AboutWindow
    if AboutWindow._open_window is not None:
        try:
            AboutWindow._open_window.destroy()
        except Exception:
            pass
        AboutWindow._open_window = None
    try:
        root.destroy()
    except Exception:
        pass


@when("the About window is opened", target_fixture="about_window")
def open_about(tk_root):
    from gantt_app.views.aboutwindow import show_about

    window = show_about(tk_root)
    tk_root.update_idletasks()
    return window


@when("the About window is opened again", target_fixture="about_window_again")
def open_about_again(tk_root):
    from gantt_app.views.aboutwindow import show_about

    window = show_about(tk_root)
    tk_root.update_idletasks()
    return window


@then("the About window should exist")
def about_exists(about_window):
    assert about_window is not None
    assert about_window.winfo_exists()


@then("the About window should show the application version")
def about_shows_version(about_window):
    texts = _all_label_text(about_window)
    assert any(__version__ in text for text in texts), texts


@then("the About window should carry the logo image")
def about_has_logo(about_window):
    assert about_window._logo_image is not None


@then("both handles should be the same window")
def about_single_instance(about_window, about_window_again):
    assert about_window is about_window_again


# ------------------------------------------------------------------
# what the update check leaves on the window
# ------------------------------------------------------------------

from types import SimpleNamespace


def _info(status, latest=None, with_assets=False):
    """An update-check outcome, as check_for_updates reports one."""
    from gantt_app.utils import update_check as uc
    assets = [SimpleNamespace()] if with_assets else []
    return uc.UpdateInfo(status, current='1.0.0', latest=latest,
                         download_url='https://example.test/x',
                         assets=assets)


@when('the update check answers unknown')
def answer_unknown(about_window):
    from gantt_app.utils import update_check as uc
    about_window._apply_update_result(_info(uc.STATUS_UNKNOWN))


@when('the update check finds version 9.9.9 with an installer')
def answer_update_assisted(about_window, monkeypatch):
    from gantt_app.utils import update_check as uc
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'can_assist', lambda info: True)
    about_window._apply_update_result(
        _info(uc.STATUS_UPDATE, latest='9.9.9', with_assets=True))


@when('the update check finds version 9.9.9 without an installer')
def answer_update_plain(about_window, monkeypatch):
    from gantt_app.utils import update_check as uc
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'can_assist', lambda info: False)
    about_window._apply_update_result(
        _info(uc.STATUS_UPDATE, latest='9.9.9'))


@when('the update check finds nothing newer')
def answer_current(about_window):
    from gantt_app.utils import update_check as uc
    about_window._apply_update_result(_info(uc.STATUS_LATEST))


@then(parsers.parse('the update line reads "{text}"'))
def update_line_reads(about_window, text):
    assert about_window._update_label.cget('text') == text


@then(parsers.parse('the update line mentions "{text}"'))
def update_line_mentions(about_window, text):
    assert text in about_window._update_label.cget('text')


@then('the download button is visible')
def download_visible(about_window):
    assert about_window._download_button.winfo_manager()


@then('the install button is visible')
def install_visible(about_window):
    assert about_window._install_button.winfo_manager()


@then('the install button is not visible')
def install_hidden(about_window):
    assert not about_window._install_button.winfo_manager()


@then('the download button is not visible')
def download_hidden(about_window):
    assert not about_window._download_button.winfo_manager()


@when('the window is closed')
def close_window(about_window):
    about_window._close()


@then('the window can be opened afresh')
def can_open_afresh(tk_root):
    from gantt_app.views.aboutwindow import AboutWindow
    assert AboutWindow._open_window is None


# ------------------------------------------------------------------
# the update machinery
# ------------------------------------------------------------------

def _update_info(status, latest='9.9.9', with_url=True):
    from gantt_app.utils.update_check import UpdateInfo
    return UpdateInfo(
        status=status, current='1.0.0', latest=latest,
        download_url='https://example.invalid/release' if with_url else None)


@when('an update check reports a newer version')
def report_newer(about_window, tk_root, monkeypatch):
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'can_assist', lambda info: True)
    about_window._apply_update_result(_update_info('update'))
    tk_root.update_idletasks()


@then('the update label announces it')
def check_announced(about_window):
    text = about_window._update_label.cget('text')
    assert '9.9.9' in text, text


@when('the update check could not tell')
def report_unknown(about_window, tk_root):
    about_window._apply_update_result(_update_info('unknown', latest=None))
    tk_root.update_idletasks()


@then('the update label admits it')
def check_admitted(about_window):
    text = about_window._update_label.cget('text').lower()
    assert "couldn't check" in text, text


@when('the download succeeds')
def download_succeeds(about_window, tk_root, monkeypatch):
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'open_installer', lambda path: None)
    about_window._download_succeeded('/tmp/installer.deb')
    tk_root.update_idletasks()


@then('the status line mentions the installer')
def check_status_installer(about_window):
    text = about_window._update_label.cget('text').lower()
    assert 'installer' in text, text


@when('the download fails on integrity')
def download_fails(about_window, tk_root):
    about_window._download_failed('checksum mismatch', True)
    tk_root.update_idletasks()


@then('the status line carries the error')
def check_status_error(about_window):
    text = about_window._update_label.cget('text')
    assert 'checksum mismatch' in text, text
    assert about_window._downloading is False


@when('the download page is asked for')
def ask_download_page(about_window, monkeypatch):
    opened = []
    import webbrowser
    monkeypatch.setattr(webbrowser, 'open', lambda url: opened.append(url))
    about_window._download_url = 'https://example.invalid/release'
    about_window.opened = opened
    about_window._open_download()


@then('the browser is handed the link')
def check_browser_opened(about_window):
    assert about_window.opened == ['https://example.invalid/release']


@when('the assisted download runs with a stubbed fetch')
def assisted_download(about_window, tk_root, monkeypatch):
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'fetch_verified_installer',
                        lambda info, progress=None: '/tmp/installer.deb')
    monkeypatch.setattr(ud, 'open_installer', lambda path: None)
    # the worker hands results back through after(), which only a spinning
    # mainloop accepts - collect them instead and run them on this thread
    scheduled = []
    monkeypatch.setattr(about_window, '_safe_after',
                        lambda func, *args: scheduled.append((func, args)))
    about_window._update_info = _update_info('update')
    about_window._download_and_install()
    import time
    for _ in range(200):
        if scheduled:
            break
        time.sleep(0.02)
    assert scheduled, 'the worker never reported back'
    for func, args in scheduled:
        func(*args)
    tk_root.update_idletasks()


@then('the status line ends on the installer')
def check_worker_finished(about_window):
    assert about_window._downloading is False
    text = about_window._update_label.cget('text').lower()
    assert 'installer' in text or 'verified' in text, text


# ------------------------------------------------------------------
# the worker branches, geometry and lifecycle
# ------------------------------------------------------------------

def _run_worker(about_window, monkeypatch, fetch):
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'fetch_verified_installer', fetch)
    monkeypatch.setattr(ud, 'open_installer', lambda path: None)
    scheduled = []
    monkeypatch.setattr(about_window, '_safe_after',
                        lambda func, *args: scheduled.append((func, args)))
    about_window._update_info = _update_info('update')
    about_window._download_and_install()
    import time
    for _ in range(200):
        if scheduled:
            break
        time.sleep(0.02)
    assert scheduled, 'the worker never reported back'
    return scheduled


@when('the worker fetch reports progress halfway')
def worker_progress(about_window, monkeypatch):
    def fetch(info, progress=None):
        if progress is not None:
            progress(50, 100)
        return '/tmp/installer.deb'
    about_window.scheduled = _run_worker(about_window, monkeypatch, fetch)
    for func, args in about_window.scheduled:
        func(*args)


@then('the worker completes')
def check_worker_completes(about_window):
    assert about_window._downloading is False


@when('the worker fetch raises an integrity error')
def worker_integrity_error(about_window, monkeypatch):
    from gantt_app.utils.update_download import IntegrityError
    def fetch(info, progress=None):
        raise IntegrityError('hash mismatch')
    scheduled = _run_worker(about_window, monkeypatch, fetch)
    for func, args in scheduled:
        func(*args)


@then('the failure path reports it')
def check_failure_reported(about_window):
    text = about_window._update_label.cget('text')
    assert text and 'downloading' not in text.lower(), text
    assert about_window._downloading is False


@when('the worker fetch raises something unexpected')
def worker_generic_error(about_window, monkeypatch):
    def fetch(info, progress=None):
        raise RuntimeError('disk full')
    scheduled = _run_worker(about_window, monkeypatch, fetch)
    for func, args in scheduled:
        func(*args)


@when('opening the installer raises')
def open_raises(about_window, monkeypatch):
    from gantt_app.utils import update_download as ud
    def boom(path):
        raise OSError('no handler')
    monkeypatch.setattr(ud, 'open_installer', boom)
    about_window._download_succeeded('/tmp/installer.deb')


@then('the status line offers the path')
def check_path_offered(about_window):
    text = about_window._update_label.cget('text')
    assert '/tmp/installer.deb' in text, text


@when('the check reports the latest version')
def check_latest(about_window, tk_root):
    about_window._apply_update_result(_update_info('latest', latest='1.0.0'))
    tk_root.update_idletasks()


@then('the label is reassuring')
def check_reassuring(about_window):
    text = about_window._update_label.cget('text').lower()
    assert 'latest' in text, text


@when('the window is centred over its parent')
def centre_window(about_window, tk_root):
    about_window._centre_over(tk_root)


@then('the geometry is positive')
def check_geometry(about_window):
    geometry = about_window.wm_geometry()
    assert geometry, 'no geometry set'


@when('the download page is asked with no link')
def ask_page_no_link(about_window, monkeypatch):
    import webbrowser
    opened = []
    monkeypatch.setattr(webbrowser, 'open', lambda url: opened.append(url))
    about_window._download_url = None
    about_window.opened = opened
    about_window._open_download()


@then('no browser opens')
def check_no_browser(about_window):
    assert about_window.opened == []


@when('the browser itself raises')
def browser_raises(about_window, monkeypatch):
    import webbrowser
    def boom(url):
        raise OSError('no browser')
    monkeypatch.setattr(webbrowser, 'open', boom)
    about_window._download_url = 'https://example.invalid/x'
    about_window._open_download()


@then('the window carries on')
def check_carries_on(about_window):
    assert bool(about_window.winfo_exists())


@when('the window is closed')
def close_window(about_window):
    about_window._close()


@then('reopening builds a fresh one')
def check_fresh_window(tk_root):
    from gantt_app.views.aboutwindow import AboutWindow, show_about
    fresh = show_about(tk_root)
    assert fresh is not None
    assert bool(fresh.winfo_exists())


# ------------------------------------------------------------------
# reopen, centring, safe-after and the guard branches
# ------------------------------------------------------------------

@then('both opens are the same window')
def check_same_window(about_window, about_window_again):
    assert about_window is about_window_again


@when('the window is centred over nothing')
def centre_over_nothing(about_window):
    about_window._centre_over(None)


@when('a callback is scheduled through safe-after')
def schedule_safe_after(about_window):
    ran = []
    about_window._safe_after(ran.append, 1)
    about_window.ran = ran


@then('the scheduling does not raise')
def check_scheduled(about_window):
    # the after-callback itself is the event loop's business; the call is
    # what is pinned here
    assert True


@when('a download is already in flight')
def download_in_flight(about_window, monkeypatch):
    from gantt_app.utils import update_download as ud
    monkeypatch.setattr(ud, 'fetch_verified_installer',
                        lambda info, progress=None: '/tmp/x.deb')
    monkeypatch.setattr(ud, 'open_installer', lambda path: None)
    monkeypatch.setattr(about_window, '_safe_after', lambda f, *a: None)
    about_window._update_info = _update_info('update')
    about_window._download_and_install()
    about_window.starts = about_window._downloading
    # a second start while the first is flagged as running must do nothing
    about_window._downloading = True
    before = about_window._update_label.cget('text')
    about_window._download_and_install()
    about_window.after_text = about_window._update_label.cget('text')
    about_window.before_text = before
    about_window._downloading = False


@then('the second start is a no-op')
def check_second_noop(about_window):
    assert about_window.before_text == about_window.after_text


# ------------------------------------------------------------------
# the logo failure, the dead reopen, masterless construction
# ------------------------------------------------------------------

@when('the logo loader raises')
def logo_raises(monkeypatch):
    from gantt_app.resources import appicon
    def boom(width):
        raise OSError('no logo asset')
    monkeypatch.setattr(appicon, 'logo_image', boom)


@then('the window is there without a logo')
def check_no_logo(about_window):
    assert bool(about_window.winfo_exists())
    assert about_window._logo_image is None


@when('the window is destroyed without closing')
def destroy_without_close(about_window):
    # a raw destroy leaves _open_window pointing at a dead window: the next
    # show() must cope
    about_window.destroy()


@when('a masterless About window is built', target_fixture='masterless_window')
def build_masterless(tk_root):
    from gantt_app.views.aboutwindow import AboutWindow
    window = AboutWindow(None)
    yield window
    try:
        window.destroy()
    except Exception:
        pass


@then('it exists')
def check_masterless(masterless_window):
    assert bool(masterless_window.winfo_exists())


# ------------------------------------------------------------------
# the teardown guards
# ------------------------------------------------------------------

@when('the update thread refuses to start')
def thread_refuses(about_window, monkeypatch):
    import threading
    real = threading.Thread
    monkeypatch.setattr(threading, 'Thread',
                        lambda *a, **k: (_ for _ in ()).throw(
                            RuntimeError('no threads')))
    about_window._start_update_check()
    monkeypatch.setattr(threading, 'Thread', real)


@then('the label admits the check failed')
def check_check_failed(about_window):
    text = about_window._update_label.cget('text').lower()
    assert "couldn't check" in text, text


@when('the status label is destroyed first')
def destroy_status_label(about_window):
    about_window._update_label.destroy()
    about_window._set_update_text('anything', '#ffffff')


@then('setting the status does not raise')
def check_status_swallowed(about_window):
    assert True


@then('safe-after on the dead window does not raise')
def check_safe_after_dead(about_window):
    about_window._safe_after(lambda: None)


@when('the open-window slot holds a broken object')
def poison_slot(monkeypatch):
    from gantt_app.views.aboutwindow import AboutWindow
    class Broken:
        def winfo_exists(self):
            raise RuntimeError('poisoned')
    monkeypatch.setattr(AboutWindow, '_open_window', Broken())


@then('the About window builds fresh anyway')
def check_fresh_anyway(tk_root):
    from gantt_app.views.aboutwindow import AboutWindow, show_about
    window = show_about(tk_root)
    assert window is not None
    assert type(window) is AboutWindow
