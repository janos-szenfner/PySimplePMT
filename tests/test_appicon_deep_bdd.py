"""
pytest-bdd tests for the application icon drawing.

Run with:
    python3 -m pytest tests/test_appicon_deep_bdd.py -q
"""
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/appicon_deep.feature')


@pytest.fixture
def actx():
    return SimpleNamespace()


@then('drawing the icon answers images')
def draw_icons(actx):
    pytest.importorskip('PIL')
    from gantt_app.resources.appicon import draw_icon
    for size in (16, 32, 64):
        image = draw_icon(size)
        assert image is not None
        assert image.size == (size, size)


@given('the logo cannot be read')
def broken_logo(actx, monkeypatch):
    pytest.importorskip('PIL')
    monkeypatch.setattr('gantt_app.resources.appicon.load_logo',
                        lambda: (_ for _ in ()).throw(OSError('missing')))


@then('the icon still answers an image')
def blank_tile(actx):
    from gantt_app.resources.appicon import draw_icon
    image = draw_icon(32)
    assert image is not None
    assert image.size == (32, 32)


@then('the photo conversion answers something or nothing cleanly')
def photo_conversion(actx):
    pytest.importorskip('PIL')
    import tkinter as tk
    try:
        root = tk.Tk()
    except Exception:
        pytest.skip('needs a display')
    root.withdraw()
    try:
        from gantt_app.resources.appicon import icon_photo
        photo = icon_photo(root, 32)
        # on a real Tk it should convert; None is acceptable only if Tk
        # refuses both formats, which a healthy Tk does not
        assert photo is not None
    finally:
        root.destroy()


@given('the draw itself is broken')
def broken_draw(actx, monkeypatch):
    pytest.importorskip('PIL')
    monkeypatch.setattr('gantt_app.resources.appicon.draw_icon',
                        lambda size: (_ for _ in ()).throw(RuntimeError('x')))


@then('the photo conversion answers None')
def photo_none(actx):
    import tkinter as tk
    try:
        root = tk.Tk()
    except Exception:
        pytest.skip('needs a display')
    root.withdraw()
    try:
        from gantt_app.resources.appicon import icon_photo
        assert icon_photo(root, 32) is None
    finally:
        root.destroy()
