"""
pytest-bdd tests for the drawing pens (gantt_app/utils/drawpen.py).

Run with:
    python3 -m pytest tests/test_drawpen_bdd.py -q

The canvas pen needs a display and skips where there is none; the
image pen draws into memory and runs anywhere.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.utils.drawpen import BasePen, CanvasPen, ImagePen

scenarios('features/drawpen.feature')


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
    return SimpleNamespace(root=None, canvas=None, pen=None, error=None,
                           image=None)


# ---- the contract -----------------------------------------------------------

@when('a base pen is asked to draw a rectangle')
def base_draws(ctx):
    try:
        BasePen().rect(0, 0, 10, 10)
    except NotImplementedError as error:
        ctx.error = error


@then('the answer is NotImplementedError')
def check_not_implemented(ctx):
    assert ctx.error is not None


# ---- the canvas pen ----------------------------------------------------------

@given('a Tk canvas with a canvas pen')
def canvas_pen(ctx):
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    ctx.root = tk.Tk()
    ctx.root.withdraw()
    ctx.canvas = tk.Canvas(ctx.root, width=200, height=120)
    ctx.canvas.pack()
    ctx.pen = CanvasPen(ctx.canvas)


@when('one of each primitive is drawn')
def draw_all(ctx):
    ctx.pen.rect(2, 2, 20, 12, fill='#ff0000')
    ctx.pen.round_rect(24, 2, 44, 12, fill='#ff0000')
    ctx.pen.line((2, 20, 30, 20), fill='#000000')
    ctx.pen.oval(2, 26, 18, 40, fill='#ff0000')
    ctx.pen.arc(22, 26, 38, 40, 0, 180, '#000000')
    ctx.pen.wedge(42, 26, 58, 40, 0, 180, '#ff0000')
    ctx.pen.polygon((2, 46, 10, 46, 6, 52), fill='#ff0000')
    ctx.pen.text(60, 60, 'hi', '#000000')
    ctx.root.update_idletasks()


@then(parsers.parse('the canvas holds at least {n:d} items'))
def check_items(ctx, n):
    assert len(ctx.canvas.find_all()) >= n


@when('a rounded rectangle is drawn')
def draw_round(ctx):
    ctx.pen.round_rect(10, 10, 60, 40, radius=8, fill='#ff0000')


@then('the item is a polygon')
def check_polygon(ctx):
    types = [ctx.canvas.type(item) for item in ctx.canvas.find_all()]
    assert types == ['polygon']


@when('a rounded rectangle with radius zero is drawn')
def draw_round_zero(ctx):
    ctx.pen.round_rect(10, 10, 60, 40, radius=0, fill='#ff0000')


@then('the item is a rectangle')
def check_rect(ctx):
    types = [ctx.canvas.type(item) for item in ctx.canvas.find_all()]
    assert types == ['rectangle']


@when('a label of ten characters is measured')
def measure_one(ctx):
    ctx.width = ctx.pen.text_width('x' * 10, 10)


@when('two labels of different lengths are measured')
def measure_two(ctx):
    ctx.short = ctx.pen.text_width('x' * 5, 12)
    ctx.long = ctx.pen.text_width('x' * 15, 12)


@then('the width is a positive number')
def check_positive(ctx):
    assert ctx.width > 0


@then('the longer one measures wider')
def check_wider(ctx):
    assert ctx.long > ctx.short


# ---- the image pen ------------------------------------------------------------

def _image(size=120):
    from PIL import Image
    return Image.new('RGB', (size, size), '#ffffff')


@given('an image pen')
def image_pen(ctx):
    ctx.image = _image()
    ctx.pen = ImagePen(ctx.image)


@given('an image pen scaled twice over')
def scaled_pen(ctx):
    ctx.image = _image(240)
    ctx.pen = ImagePen(ctx.image, scale=2.0)


@when('a dashed filled rectangle is drawn')
def draw_dashed_rect(ctx):
    ctx.pen.rect(10, 10, 60, 40, fill='#ff0000', outline='#000000',
                 dash=(4, 4))


@then('the fill colour lands inside')
def check_fill(ctx):
    assert ctx.image.getpixel((30, 20))[:3] == (255, 0, 0)


@then('the border pixels are not one unbroken run')
def check_dashed_border(ctx):
    row = [ctx.image.getpixel((x, 10))[:3] == (0, 0, 0)
           for x in range(10, 61)]
    # a dashed top edge holds both black and blank pixels
    assert any(row) and not all(row)


@when('a dashed line is drawn across the image')
def draw_dashed(ctx):
    ctx.pen.line((0, 60, 100, 60), fill='#000000', dash=(6, 6))


@then('some pixels along the line stay blank')
def check_gaps(ctx):
    painted = [ctx.image.getpixel((x, 60))[:3] == (0, 0, 0)
               for x in range(0, 100)]
    assert any(painted) and not all(painted)


@when('a solid line is drawn across the image')
def draw_solid(ctx):
    ctx.pen.line((0, 60, 100, 60), fill='#000000')


@then('every pixel along the line is painted')
def check_solid(ctx):
    assert all(ctx.image.getpixel((x, 60))[:3] == (0, 0, 0)
               for x in range(1, 100))


@when('a small rectangle is drawn')
def draw_small(ctx):
    ctx.pen.rect(10, 10, 20, 20, fill='#000000')


@then('the painted region is twice as wide')
def check_scaled(ctx):
    # logical x1-x0 is 10; at scale 2 the painted span is 20 pixels wide
    black = [x for x in range(240)
             if ctx.image.getpixel((x, 30))[:3] == (0, 0, 0)]
    assert black and max(black) - min(black) >= 18


@when('a label is measured')
def measure_image(ctx):
    ctx.width = ctx.pen.text_width('hello', 10)


@pytest.fixture(autouse=True)
def _teardown(ctx):
    yield
    if ctx.root is not None:
        try:
            ctx.root.destroy()
        except Exception:
            pass
