"""
Toolbar for the Gantt Project Management Tool.

Contains action buttons for managing the project.
"""

import json
import os
import re
import tkinter as tk
from datetime import datetime
from functools import partial
from pathlib import Path
# Message boxes and file choosers that stay native on every desktop:
# Tk's own are native on macOS and Windows but drawn by Tk on X11.
# Aliased so the call sites below read exactly as they always have.
from gantt_app.views import dialogs as messagebox
from gantt_app.views import dialogs as filedialog
from typing import Optional, Callable, List, Dict

import customtkinter as ctk

from gantt_app.core.models import Task, Project
from gantt_app.core.calendarregistry import PROJECT_DEFAULT_LABEL
from gantt_app.utils.file_io import save_project, load_project
from gantt_app.utils.gan_importer import import_gan_file
from gantt_app.utils.mpp_importer import (
    BINARY_MPP_MESSAGE, import_mpp_file, is_binary_mpp,
)
from gantt_app.utils.mermaid_importer import import_mermaid_file
from gantt_app.utils.xlsx_importer import import_xlsx_file
from gantt_app.utils.xlsx_exporter import export_project_to_xlsx
from gantt_app.utils.gan_exporter import export_project_to_gan
from gantt_app.utils.msproject_exporter import export_project_to_msproject
from gantt_app.utils.undoredo import UndoRedoManager
from gantt_app.utils.shortcuts import accelerator
from gantt_app.utils.shortcuts import any_key_with, is_key
from gantt_app.utils.shortcuts import IS_MACOS, modifiers_held
from gantt_app.utils.shortcuts import bind_all as bind_shortcut
from gantt_app.views import tooltip as tooltips
from gantt_app.views.tooltip import attach as attach_tooltip
from gantt_app.views import theme
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


CUSTOM_FILTER_PREFIX = 'custom:'
ACTION_FAILED_DETAIL = ("That action could not be completed. "
                        "See the Log window for details.")


ENTER_SEQUENCE = '<Enter>'
MENU_ACTION_FAILED_MESSAGE = 'Menu action failed'
ACTION_FAILED_TITLE = 'Action Failed'
MS_PROJECT_IMPORT_LABEL = 'MS Project...'
GAN_IMPORT_LABEL = 'GAN...'
MERMAID_IMPORT_LABEL = 'Mermaid...'
XLSX_IMPORT_LABEL = 'XLSX...'
SAVE_FILTER_LABEL = 'Save Filter'
ALL_FILES_LABEL = 'All Files'
IMPORTED_TASKS_MESSAGE = 'Imported %d task(s) from %s'
NEW_PROJECT_LABEL = 'New Project'
GANTT_EXPORT_UNAVAILABLE_MESSAGE = 'Gantt chart not available for export'
PNG_FILES_LABEL = 'PNG Files'
PNG_FILE_PATTERN = '*.png'
PDF_FILES_LABEL = 'PDF Files'
PDF_FILE_PATTERN = '*.pdf'
MARK_ON_TRACK_LABEL = 'Mark on Track'

#: Toolbar palette. A single standard blue with white text, rather than the
#: pure #0000FF buttons and dark green menu rows used previously - saturated
#: primaries read as unfinished and gave poor contrast against the dark menu
#: background.
ACCENT = "#1f6aa5"          # buttons and menu rows
ACCENT_HOVER = "#17537f"    # hover / pressed
ACCENT_TEXT = "#ffffff"
MENU_BG = "#1f2937"         # menu panel behind the rows
MENU_BORDER = "#3b4759"
LOG_ACCENT = "#b8860b"      # the Log button stays distinct
LOG_ACCENT_HOVER = "#966d09"

# The menu bar and its dropdowns. Every one is a (light, dark) pair from
# gantt_app.views.theme: written as single colours the whole bar stayed light on a
# dark desktop, which is why the window used to be half one thing and half
# the other.
WIN_MENU_BG = theme.MENU_BG
WIN_MENU_HOVER = theme.MENU_HOVER
WIN_MENU_TEXT = theme.MENU_TEXT
WIN_DROPDOWN_BG = theme.DROPDOWN_BG
SEPARATOR_COLOR = theme.ICON_SEPARATOR

#: What a menu entry looks like under the pointer: the application's own
#: blue, which is what every other selected thing here uses. The grey it
#: used to take barely showed which row was about to be chosen.
MENU_HIGHLIGHT = ACCENT
MENU_HIGHLIGHT_TEXT = ACCENT_TEXT


def highlight_on_hover(button, resting_text_color=WIN_MENU_TEXT):
    """
    Make a menu entry light up in blue while the pointer is over it.

    PARAMETERS:
    -----------
    button : ctk.CTkButton
        The entry.
    resting_text_color : str
        What its text goes back to when the pointer leaves.

    DEVELOPMENT NOTES:
    ------------------
    Both colours are set together, in one configure, rather than leaving the
    background to CustomTkinter's own hover and only changing the text.

    Its hover paints the button's inner parts straight onto the canvas, and
    any configure() afterwards redraws the button - which, on a button whose
    fg_color is transparent, paints those same parts back to the background
    colour. Setting only the text therefore rubbed out the very highlight it
    was meant to sit on, and the entry under the pointer turned white on
    white: the row the user was pointing at was the one they could not read.

    hover_color is set to the same blue so that CustomTkinter's own hover,
    which fires first, agrees with what is painted a moment later.
    """
    resting_fg = button.cget("fg_color")

    def enter(_event=None):
        """Light the entry up, background and text in one go."""
        button.configure(fg_color=MENU_HIGHLIGHT,
                         text_color=MENU_HIGHLIGHT_TEXT)

    def leave(_event=None):
        """Put both back."""
        button.configure(fg_color=resting_fg,
                         text_color=resting_text_color)

    button.configure(hover_color=MENU_HIGHLIGHT)
    button.bind(ENTER_SEQUENCE, enter, add="+")
    button.bind("<Leave>", leave, add="+")

    # Kept on the button so the effect can be driven without a pointer:
    # a window that is never shown receives no crossing events, so a test
    # cannot hover one.
    button.highlight_enter = enter
    button.highlight_leave = leave


#: Where a window keeps the list of things watching for a click outside
#: themselves. An attribute on the window rather than a module-level map, so
#: it goes when the window goes.
DISMISS_WATCHERS = '_gantt_dismiss_watchers'


def watch_for_click_elsewhere(window, handler) -> None:
    """
    Have a handler called when a click lands anywhere in a window.

    PARAMETERS:
    -----------
    window : tkinter widget
        Usually the main window, which is where clicks that should dismiss a
        popup land.
    handler : callable
        Given the event. It decides for itself whether the click was outside
        whatever it is guarding.

    DEVELOPMENT NOTES:
    ------------------
    One binding per window, however many popups are watching, and it is
    never removed. That is the whole point.

    Every popup used to bind <Button-1> on the window and unbind it on
    close, and tkinter's unbind(sequence, funcid) does not remove one
    binding - it clears every binding for that sequence on the widget and
    then deletes the one command. Two popups open at once meant the first to
    close took the second's dismissal with it, and the second could then
    never be dismissed by clicking away from it. Being borderless and
    always-on-top, it stayed on screen with nothing able to close it, and
    dropped behind the main window the next time that was raised.

    Registering and unregistering is list mutation now, so nothing touches
    Tk's binding table after the first popup.
    """
    watchers = getattr(window, DISMISS_WATCHERS, None)
    if watchers is None:
        watchers = []
        setattr(window, DISMISS_WATCHERS, watchers)

        def dispatch(event):
            """Give the click to everything currently watching."""
            for watching in tuple(getattr(window, DISMISS_WATCHERS, ())):
                try:
                    watching(event)
                except Exception:
                    logger.exception("A dismissal handler failed")

        try:
            window.bind("<Button-1>", dispatch, add="+")
        except tk.TclError:
            logger.debug("Could not watch %s for clicks", window)
            return

    if handler not in watchers:
        watchers.append(handler)


def stop_watching_for_click_elsewhere(window, handler) -> None:
    """
    Stop calling a handler. Nothing is unbound; see the note above.

    Safe to call for a handler that was never registered, and for a window
    being torn down - both happen while a menu closes.
    """
    watchers = getattr(window, DISMISS_WATCHERS, None)
    if not watchers:
        return
    try:
        watchers.remove(handler)
    except ValueError:
        pass


def compare_baseline_menu_entries(manager, handler) -> List[Dict]:
    """
    The Compare Baseline list: None (Current Only), then every slot.

    A plain function rather than a Toolbar method, because the same list
    feeds both the ribbon's Compare gallery and the Actions > Baseline
    sub-menu, and _menu_definitions is also asked for the menu tree on a
    stand-in where a bound method would not be one - the handler itself is
    taken as an argument and only referenced, never called here.

    Each entry carries "bold" for the row that states what the chart is
    compared against - the active slot, or None when nothing is (issue
    #88) - so the list answers "which one" at a glance rather than through
    the [Active] suffix alone.
    """
    items = [{"label": "None (Current Only)",
              "command": partial(handler, None),
              "bold": manager is None
                      or manager.active_slot_number is None}]
    for slot in (manager.slots if manager is not None else []):
        items.append({
            "label": slot.status_label(),
            "command": partial(handler, slot.number),
            "bold": slot.active,
        })
    return items


class CTkDropdownMenu(ctk.CTkToplevel):
    """Floating dropdown menu window for CustomTkinter with Windows-style appearance."""
    
    ITEM_HEIGHT = 28
    MENU_PADDING = 4
    
    def __init__(self, master, items: List[Dict], opener=None, **kwargs):
        super().__init__(master, **kwargs)

        #: The widget whose click opened this menu, if it is known.
        #:
        #: A click dismisses a menu it landed outside of, and the click that
        #: opens one lands outside it by definition - the button or the row
        #: is not part of the menu it brings up. Without knowing what opened
        #: it, a menu takes its own opening click as the signal to go.
        self._opener = opener
        
        # Window setup for floating overlay
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=WIN_DROPDOWN_BG, corner_radius=8)
        
        self.items = items
        #: The submenu this menu has open, if any, and the row that asked
        #: for it - so asking twice for the same row leaves it alone.
        #: See _handle_submenu.
        self._submenu = None
        self._submenu_row = None

        #: Hover text is held back while this menu is open, and let through
        #: once - however many times destroy is called. See tooltip.hold_back
        #: for what was being read across the Actions menu.
        self._holding_tooltips_back = True
        tooltips.hold_back()
        self._create_widgets()
        
        self.bind("<FocusOut>", lambda e: self._on_focus_out())
        self.bind("<Escape>", lambda e: self.destroy())

        # A borderless always-on-top window with nothing able to close it is
        # the fault this guards against: it stays on screen and drops behind
        # the main window the next time that is raised. FocusOut is not
        # enough on its own - an overrideredirect window does not reliably
        # take focus on macOS, so the event never comes.
        #
        # Menus opened from the menu row and from a DropdownButton are also
        # watched by those, which is harmless: closing an already-closed
        # menu does nothing. The ones opened from the formatting bar and the
        # progress group had no dismissal at all before this.
        self._watched_window = None
        try:
            self._watched_window = master.winfo_toplevel()
            watch_for_click_elsewhere(self._watched_window,
                                      self._dismiss_if_outside)
            self.lift()
        except (AttributeError, tk.TclError):
            logger.debug("Could not watch for clicks outside the menu")
        
        # Track if we're in a submenu operation to prevent premature closing
        self._in_submenu = False
        
    def _dismiss_if_outside(self, event):
        """
        Close when the click landed on something that is not this menu.

        DEVELOPMENT NOTES:
        ------------------
        The row that opened this menu counts as part of it. A submenu is
        watched by the window it is opened over - master.winfo_toplevel() of
        a menu is that menu, not the application window - so the press on
        Create, Import or Export was delivered to the submenu it had just
        brought up, landed on a row belonging to the parent menu rather than
        to the submenu, and the submenu destroyed itself before it was ever
        drawn. The options were built, all five of them, and thrown away
        between one click and the next.

        The same is true one level up, where CustomMenuBar guards its own
        buttons in _on_click_elsewhere; this is that guard, for every menu
        rather than for the row of them along the top.
        """
        widget = getattr(event, 'widget', None)
        if widget is None:
            return
        for part in (self, self._submenu, self._opener):
            if part is None:
                continue
            path = str(widget)
            if path == str(part) or path.startswith(f"{part}."):
                return
        self.destroy()

    def destroy(self):
        """Stop being watched, let hover text through again, then go."""
        watched, self._watched_window = getattr(self, '_watched_window', None), None
        if watched is not None:
            try:
                stop_watching_for_click_elsewhere(watched,
                                                  self._dismiss_if_outside)
            except tk.TclError:
                pass

        # Once, whatever route got here: close_menu, the click watcher and
        # the parent tearing its child down all call this
        if getattr(self, '_holding_tooltips_back', False):
            self._holding_tooltips_back = False
            tooltips.let_through()

        super().destroy()

    def _create_widgets(self):
        container = ctk.CTkFrame(self, fg_color="transparent", corner_radius=8)
        container.pack(fill="both", expand=True, padx=self.MENU_PADDING, pady=self.MENU_PADDING)

        for item in self.items:
            self._create_menu_item(container, item)
            
    def _answer_across_the_row(self, row, button, action):
        """
        Make every pixel of a menu row answer to a click.

        PARAMETERS:
        -----------
        row : ctk.CTkFrame
            The row holding the entry.
        button : ctk.CTkButton
            The entry itself.
        action : callable
            What the row does, taking no arguments.

        DEVELOPMENT NOTES:
        ------------------
        Two things stopped a click on a menu row doing anything, and both of
        them depended on where in the row it landed.

        CustomTkinter runs a button's command from <ButtonRelease-1>, and
        only if _mouse_inside is set - which _on_enter sets and _on_leave
        clears. _on_release clears it as well, before running the command,
        so a button that has been clicked once does not answer again until
        the pointer has left it and come back:

            after the pointer enters   : True
            command fired              : 1
            _mouse_inside after release: False
            a second click fires       : False

        In a menu, where the window arrives under a pointer that then barely
        moves, that is a row which ignores clicks for no reason the user can
        see. A press on the entry says the pointer is on the entry, whatever
        the flag currently holds, so the press sets it and the release that
        follows counts. The command is left in place rather than replaced,
        so invoke() still works and CustomTkinter still draws the press.

        The other half is that a row is bigger than the button in it. The
        chevron on a row that opens a submenu is a label, with nothing bound
        to it at all, so the right-hand end of every such row was dead - and
        so is any padding around the button. Those parts carry the action
        themselves. A click lands on exactly one widget, so nothing here can
        fire twice.
        """
        def pressed(_event=None):
            """A press on the entry is the pointer being on the entry."""
            button._mouse_inside = True

        button.bind("<Button-1>", pressed, add="+")

        def released(_event=None):
            """Run the row's action for a click that missed the entry."""
            action()
            return "break"

        row.bind("<ButtonRelease-1>", released, add="+")
        for part in row.winfo_children():
            if part is button:
                continue
            for widget in (part, *part.winfo_children()):
                try:
                    widget.bind("<ButtonRelease-1>", released, add="+")
                except tk.TclError:
                    logger.debug("Could not make %s answer a click", widget)

    def _create_menu_item(self, container, item: Dict):
        """Create a single menu item based on its type."""
        item_type = self._menu_item_type(item)
        label_text = item.get("label", item.get("text", ""))

        row = ctk.CTkFrame(container, fg_color="transparent", corner_radius=6, height=self.ITEM_HEIGHT)
        row.pack(fill="x", pady=1)

        if item_type == "separator":
            separator = ctk.CTkFrame(row, height=1, fg_color=theme.SEPARATOR, corner_radius=0)
            separator.pack(fill="x", pady=4)
        elif item_type == "header":
            self._create_header_item(row, label_text)
        elif item_type == "toggle":
            self._create_toggle_item(row, item, label_text)
        elif item_type == "action":
            self._create_action_item(row, item, label_text)
        elif item_type == "preview":
            self._build_preview_row(row, item)
        elif item_type == "submenu":
            self._create_submenu_item(row, item, label_text)

    @staticmethod
    def _menu_item_type(item: Dict) -> str:
        """The menu row shape an item description asks for."""
        if item.get("type") in ("separator", "header", "preview"):
            return item["type"]
        if "submenu" in item or "items" in item:
            return "submenu"
        if item.get("type") == "toggle":
            return "toggle"
        return "action"

    @staticmethod
    def _create_header_item(row, label_text: str) -> None:
        """A section title, muted and answering no click."""
        ctk.CTkLabel(
            row, text=label_text, anchor="w",
            text_color=theme.MUTED_TEXT,
            font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(fill="x", padx=10)

    def _create_toggle_item(self, row, item: Dict, label_text: str) -> None:
        """Create the checkable row a toggle item describes."""
        var = item.get("variable")
        # The tick stands in the same four-character gutter the action and
        # submenu rows leave, whether the row is ticked or not.
        check_str = "✓" if (var and var.get()) else " "

        def make_toggle_handler(i, v):
            return lambda: self._handle_toggle(i, v)

        handler = make_toggle_handler(item, var)
        btn = ctk.CTkButton(
            row,
            text=f"{check_str}   {label_text}",
            anchor="w",
            fg_color="transparent",
            text_color=WIN_MENU_TEXT,
            hover_color=WIN_MENU_HOVER,
            height=self.ITEM_HEIGHT - 2,
            corner_radius=6,
            command=handler
        )
        highlight_on_hover(btn)
        btn.pack(fill="x", expand=True)
        self._answer_across_the_row(row, btn, handler)

    def _create_action_item(self, row, item: Dict, label_text: str) -> None:
        """Create the plain clickable row an action item describes."""
        def make_action_handler(i):
            return lambda: self._handle_action(i)

        handler = make_action_handler(item)
        btn = ctk.CTkButton(
            row,
            text=f"    {label_text}",
            anchor="w",
            fg_color="transparent",
            text_color=WIN_MENU_TEXT,
            hover_color=WIN_MENU_HOVER,
            height=self.ITEM_HEIGHT - 2,
            corner_radius=6,
            # A row flagging "bold" draws its label in the menu's own face
            # at the heavier weight - the emphasis the compare list gives
            # the baseline being compared against (issue #88).
            font=ctk.CTkFont(weight="bold") if item.get("bold") else None,
            command=handler
        )
        highlight_on_hover(btn)
        btn.pack(fill="x", expand=True)
        self._answer_across_the_row(row, btn, handler)

    def _create_submenu_item(self, row, item: Dict, label_text: str) -> None:
        """Create the row and hover arrow a submenu item describes."""
        submenu_items = item.get("submenu", item.get("items", []))

        def make_submenu_handler(i, submenu, menu_row):
            return lambda: self._handle_submenu(i, submenu, menu_row)

        handler = make_submenu_handler(item, submenu_items, row)
        btn = ctk.CTkButton(
            row,
            text=f"    {label_text}",
            anchor="w",
            fg_color="transparent",
            text_color=WIN_MENU_TEXT,
            hover_color=WIN_MENU_HOVER,
            height=self.ITEM_HEIGHT - 2,
            corner_radius=6,
            command=handler
        )
        highlight_on_hover(btn)
        btn.pack(side="left", fill="x", expand=True)

        arrow = ctk.CTkLabel(row, text=">", text_color=theme.SEPARATOR, width=20)
        arrow.pack(side="right", padx=5)

        btn.submenu_items = submenu_items
        btn.row_frame = row
        self._bind_submenu_hover(row, btn, arrow, submenu_items)
        self._answer_across_the_row(row, btn, handler)

    def _bind_submenu_hover(self, row, btn, arrow, submenu_items) -> None:
        """Make every part of a submenu row open it on hover."""
        def make_hover_handler(items, menu_row, menu_button):
            return lambda _event: self._on_submenu_hover(
                items, menu_row, menu_button)

        handler = make_hover_handler(submenu_items, row, btn)
        btn.bind(ENTER_SEQUENCE, handler)
        row.bind(ENTER_SEQUENCE, handler)
        arrow.bind(ENTER_SEQUENCE, handler)

    #: The width of a preview row's badge and its live chip, in pixels.
    PREVIEW_BADGE_WIDTH = 22
    PREVIEW_CHIP_WIDTH = 92

    def _build_preview_row(self, row, item: Dict):
        """
        A menu row that shows what a style preset looks like.

        PARAMETERS:
        -----------
        row : ctk.CTkFrame
            The row to fill, already packed by _create_menu_item.
        item : Dict
            A "preview" item: "text" for the name, "badge" and "badge_color"
            for the glyph beside it, "preview" for the sample's look (fill,
            text_color, bold, italic, underline), and "command" for the
            click.

        DEVELOPMENT NOTES:
        ------------------
        Three columns: a coloured badge to recognise the preset by, its name,
        and a chip drawn in the preset's own colours and emphasis - so the
        reader sees what applying it does rather than reading a name and
        guessing. See issue #9.

        The chip is built from the style itself rather than from a second
        description of it, so the preview cannot drift from what a click
        actually applies. A fill of None leaves the chip on the menu's own
        background, which is what a row with no fill looks like in the grid.

        The whole row answers a click, badge and chip included, through the
        same _answer_across_the_row every other menu row uses.
        """
        preview = item.get("preview", {})

        badge = ctk.CTkLabel(
            row, text=item.get("badge", ""),
            text_color=item.get("badge_color", WIN_MENU_TEXT),
            width=self.PREVIEW_BADGE_WIDTH, anchor="center")
        badge.pack(side="left", padx=(6, 4))

        name = ctk.CTkButton(
            row, text=item.get("text", ""), anchor="w",
            fg_color="transparent", text_color=WIN_MENU_TEXT,
            hover_color=WIN_MENU_HOVER, height=self.ITEM_HEIGHT - 2,
            corner_radius=6,
            command=lambda i=item: self._handle_action(i))
        highlight_on_hover(name)
        name.pack(side="left", fill="x", expand=True)

        chip_text = str(preview.get("sample", "Sample"))
        fill = preview.get("fill")
        font = ctk.CTkFont(
            weight="bold" if preview.get("bold") else "normal",
            slant="italic" if preview.get("italic") else "roman",
            underline=bool(preview.get("underline")))
        chip = ctk.CTkLabel(
            row, text=chip_text, font=font,
            text_color=preview.get("text_color") or WIN_MENU_TEXT,
            fg_color=fill if fill else "transparent",
            corner_radius=4, width=self.PREVIEW_CHIP_WIDTH, anchor="center")
        chip.pack(side="right", padx=(4, 6))

        self._answer_across_the_row(row, name,
                                    lambda i=item: self._handle_action(i))

    def _handle_toggle(self, item: Dict, var: Optional[ctk.BooleanVar]):
        if var is not None:
            var.set(not var.get())
        if "command" in item and callable(item["command"]):
            try:
                item["command"](var.get() if var else None)
            except Exception:
                logger.exception(MENU_ACTION_FAILED_MESSAGE)
                messagebox.showerror(
                    ACTION_FAILED_TITLE,
                    ACTION_FAILED_DETAIL
                )
        self._close_all_menus()

    def _handle_action(self, item: Dict):
        if "command" in item and callable(item["command"]):
            try:
                item["command"]()
            except Exception:
                logger.exception(MENU_ACTION_FAILED_MESSAGE)
                messagebox.showerror(
                    ACTION_FAILED_TITLE,
                    ACTION_FAILED_DETAIL
                )
        self._close_all_menus()

    def _handle_submenu(self, item: Optional[Dict],
                        submenu_items: List[Dict], row):
        """
        Open a submenu beside the row that asks for it.

        DEVELOPMENT NOTES:
        ------------------
        Where it goes is worked out before anything is torn down. This began
        by calling _close_all_menus, which destroys this menu, and then
        asked the destroyed menu where it was: every press of Create, Import
        or Export raised "bad window path name" and no submenu ever opened.

        Only the submenu already showing is closed. Destroying this menu
        would take the row that was just clicked with it, and the submenu
        being opened is this menu's child.

        Asking twice for the same row does nothing the second time. Both
        hovering a row and clicking it come through here, so a click on a
        row the pointer had already opened used to tear the submenu down and
        build it again - and with the pointer then over neither window, and
        a focus event arriving between the two, what the user saw was a
        click that did nothing. The submenu a row opened stays open until
        another row asks for one.
        """
        if not submenu_items:
            return

        if self._submenu_row is row and self._submenu is not None:
            try:
                if self._submenu.winfo_exists():
                    return
            except tk.TclError:
                pass

        x = self.winfo_rootx() + self.winfo_width() - 4
        y = row.winfo_rooty()

        self._close_submenu()

        self._in_submenu = True
        self._submenu = CTkDropdownMenu(self, items=submenu_items, opener=row)
        self._submenu_row = row
        self._submenu.geometry(f"+{x}+{y}")
        self._submenu.focus_set()
        self._in_submenu = False

    def _close_submenu(self):
        """Close the submenu this menu has open, if any."""
        submenu = getattr(self, '_submenu', None)
        self._submenu = None
        self._submenu_row = None
        if submenu is None:
            return
        try:
            submenu.destroy()
        except tk.TclError:
            pass

    def _on_submenu_hover(self, submenu_items: List[Dict], row, button):
        """Handle hover to open submenu after a short delay."""
        if not submenu_items:
            return
            
        self._handle_submenu(None, submenu_items, row)

    def _on_focus_out(self):
        """
        Close the menu when the focus leaves it - unless a submenu has it.

        DEVELOPMENT NOTES:
        ------------------
        Whether a submenu is open is asked of the submenu, not of a flag set
        while one is being built. _in_submenu was set True around the two
        lines that make one and cleared immediately afterwards, but the
        focus-out it was guarding against arrives from the event queue after
        those lines have run - so the flag was always False again by the
        time it was read.

        This menu then closed itself the instant its submenu took focus,
        and the submenu went with it, being its child. Opening File or
        Actions looked as though it did nothing at all.
        """
        submenu = getattr(self, '_submenu', None)
        if submenu is not None:
            try:
                if submenu.winfo_exists():
                    return
            except tk.TclError:
                pass
        if self._in_submenu:
            return
        self._close_all_menus()

    def _close_all_menus(self):
        """Close this menu and any submenu under it."""
        self._close_submenu()
        try:
            self.destroy()
        except tk.TclError:
            pass


class CustomMenuBar(ctk.CTkFrame):
    """Horizontal navigation bar holding root menu triggers with Windows-style appearance."""
    
    def __init__(self, master, menu_config: Dict[str, List[Dict]], **kwargs):
        super().__init__(master, height=35, corner_radius=0, fg_color=WIN_MENU_BG, **kwargs)
        self.menu_config = menu_config
        self.active_dropdown: Optional[CTkDropdownMenu] = None
        
        # Store references to all menu buttons for state management
        self.menu_buttons = []
        self._build_bar()
        
    def _build_bar(self):
        for title, items in self.menu_config.items():
            btn_frame = ctk.CTkFrame(self, fg_color="transparent")
            btn_frame.pack(side="left", padx=2, pady=4)
            
            # Create a bound method for this specific button and items
            def create_handler(btn_title, menu_items):
                def handler():
                    # Find the button by title
                    for btn in self.menu_buttons:
                        if btn.cget("text") == btn_title:
                            self._show_dropdown(btn, menu_items)
                            break
                return handler
            
            btn = ctk.CTkButton(
                btn_frame,
                text=title,
                width=60,
                height=26,
                fg_color="transparent",
                text_color=WIN_MENU_TEXT,
                hover_color=WIN_MENU_HOVER,
                corner_radius=6,
                command=create_handler(title, items)
            )
            highlight_on_hover(btn)
            btn.pack(side="left", padx=5, pady=5)
            self.menu_buttons.append(btn)
            
    def _show_dropdown(self, button_widget: ctk.CTkButton, items: List[Dict]):
        # Close any existing dropdown
        self._close_all_dropdowns()
        
        # Calculate position directly below root button
        x = button_widget.winfo_rootx()
        y = button_widget.winfo_rooty() + button_widget.winfo_height() + 2
        
        self.active_dropdown = CTkDropdownMenu(self, items=items,
                                               opener=button_widget)
        self.active_dropdown.geometry(f"+{x}+{y}")
        self.active_dropdown.focus_set()
        
        # Store reference to the button that opened this menu
        self.active_dropdown.opener_button = button_widget
        
        # A menu opened over another one must not fall behind it
        try:
            self.active_dropdown.lift()
        except tk.TclError:
            pass

        # Watched rather than bound; see watch_for_click_elsewhere for why
        # unbinding one of these used to take the other menu's with it
        watch_for_click_elsewhere(self.winfo_toplevel(),
                                  self._on_click_elsewhere)
        
    def _on_click_elsewhere(self, event):
        """
        Close the menu when the click lands outside it.

        DEVELOPMENT NOTES:
        ------------------
        Whether the click was inside is answered from the widget's place in
        the tree. This asked winfo_containing, which takes a point on the
        screen and answers which widget is under it - it was handed a window
        id as its only argument, so every click anywhere in the application
        while a menu was open raised TypeError, and the menu did not close.

        A widget's path names its ancestors, so a click inside the dropdown
        or on the button that opened it has that widget's path as a prefix.
        """
        if not self.active_dropdown or not self.active_dropdown.winfo_exists():
            return

        widget = getattr(event, 'widget', None)
        if widget is None or widget is self:
            return

        inside = [self.active_dropdown, *getattr(self, 'menu_buttons', [])]
        if any(self._is_within(widget, part) for part in inside):
            return

        self._close_all_dropdowns()

    @staticmethod
    def _is_within(widget, container) -> bool:
        """Whether a widget is the given one, or sits inside it."""
        try:
            return str(widget) == str(container) or \
                str(widget).startswith(f"{container}.")
        except tk.TclError:
            return False

    def _close_all_dropdowns(self):
        """Close all open dropdown menus."""
        try:
            stop_watching_for_click_elsewhere(self.winfo_toplevel(),
                                              self._on_click_elsewhere)
        except tk.TclError:
            pass

        if self.active_dropdown and self.active_dropdown.winfo_exists():
            try:
                self.active_dropdown.destroy()
            except tk.TclError:
                pass
        self.active_dropdown = None
        
        # Reset button states
        for btn in self.menu_buttons:
            btn.configure(fg_color="transparent")


class DropdownButton(ctk.CTkButton):
    """Custom dropdown button that shows a menu when clicked."""
    
    def __init__(self, master, text: str, menu_items: List[Dict], 
                 width: int = 100, fg_color: str = None, hover_color: str = None,
                 **kwargs):
        """
        Create a dropdown button.
        
        PARAMETERS:
        -----------
        master : widget
            Parent widget
        text : str
            Button text
        menu_items : List[Dict]
            List of menu item dictionaries with 'text' and 'command' keys
        width : int
            Button width
        fg_color : str
            Button foreground color
        hover_color : str
            Button hover color
        **kwargs : dict
            Additional keyword arguments for CTkButton
        """
        # Set the command before calling super().__init__
        kwargs['command'] = self._show_menu
        
        super().__init__(master, text=text, width=width, 
                        fg_color=fg_color, hover_color=hover_color, **kwargs)
        
        self.menu_items = menu_items
        self._popups = []
    
    #: The dropdown currently showing its menu, if any. Only one opens at a
    #: time, so clicking a second button dismisses the first.
    _open_menu_owner = None

    ITEM_HEIGHT = 34
    MENU_WIDTH = 220
    MENU_PADDING = 8

    def _show_menu(self):
        """
        Show the dropdown menu, or close it if it is already open.

        DEVELOPMENT NOTES:
        ------------------
        The whole build runs inside a try/except that tears the popup down on
        failure. An earlier version passed an unsupported argument to
        CTkButton; the exception escaped part-way through, leaving an empty,
        undecorated, always-on-top window with no bindings and no way to
        dismiss it. Every click on a menu button added another one.
        """
        if self._popups:
            self.close_menu()
            return

        DropdownButton.close_open_menu()

        try:
            DropdownButton._open_menu_owner = self
            x = self.winfo_rootx()
            y = self.winfo_rooty() + self.winfo_height()
            self._open_popup(self.menu_items, x, y, level=0)

            watch_for_click_elsewhere(self.winfo_toplevel(),
                                      self._on_click_elsewhere)
        except Exception:
            logger.exception("Could not build the %r menu", self.cget("text"))
            self.close_menu()

    def _open_popup(self, items, x, y, level):
        """
        Open one level of the menu at the given screen position.

        PARAMETERS:
        -----------
        items : List[Dict]
            Entries for this level. An entry with a 'submenu' key opens a
            further level instead of running a command.
        x, y : int
            Screen coordinates for the top left of the popup.
        level : int
            Nesting depth; 0 is the menu directly under the button.

        DEVELOPMENT NOTES:
        ------------------
        Opening a level closes anything already open at that depth or below,
        which is what lets the pointer move between sibling submenus without
        leaving orphaned popups behind.
        """
        self._close_from_level(level)

        popup = ctk.CTkToplevel(self.master)
        popup.title("")
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)

        height = len(items) * self.ITEM_HEIGHT + self.MENU_PADDING * 2
        popup.geometry(f"{self.MENU_WIDTH}x{height}+{x}+{y}")

        frame = ctk.CTkFrame(popup, fg_color=MENU_BG, corner_radius=0,
                             border_width=1, border_color=MENU_BORDER)
        frame.pack(fill=tk.BOTH, expand=True)

        for index, item in enumerate(items):
            submenu = item.get('submenu')
            label = item['text'] + ('   >' if submenu else '')

            if submenu:
                command = (lambda entries=submenu, row=index, lvl=level:
                           self._open_submenu(entries, row, lvl))
            else:
                command = (lambda cmd=item.get('command'):
                           self._on_menu_select(cmd))

            button = ctk.CTkButton(
                frame, text=label, command=command,
                height=self.ITEM_HEIGHT - 4,
                fg_color=ACCENT, hover_color=ACCENT_HOVER,
                text_color=ACCENT_TEXT, anchor="w", corner_radius=0
            )
            button.pack(fill=tk.X, padx=self.MENU_PADDING, pady=2)

        popup.bind("<Escape>", lambda _e: self.close_menu())
        self._popups.append(popup)
        popup.focus_set()
        return popup

    def _open_submenu(self, items, row, level):
        """Open a child menu beside the row that owns it."""
        parent = self._popups[level]
        x = parent.winfo_rootx() + self.MENU_WIDTH - 4
        y = parent.winfo_rooty() + self.MENU_PADDING + row * self.ITEM_HEIGHT
        self._open_popup(items, x, y, level + 1)

    def _close_from_level(self, level):
        """Destroy every popup at or below a nesting depth."""
        while len(self._popups) > level:
            popup = self._popups.pop()
            try:
                popup.destroy()
            except tk.TclError:
                pass

    def _menu_is_alive(self) -> bool:
        """Check whether any part of the menu is still open."""
        return bool(self._popups)

    def _on_click_elsewhere(self, event):
        """Close the menu when the click lands outside it."""
        if not self._popups:
            return
        if event.widget is self:
            # Handled by the toggle in _show_menu
            return
        self.close_menu()

    def close_menu(self):
        """
        Dismiss every level of the menu and release its bindings.

        DEVELOPMENT NOTES:
        ------------------
        Safe to call when no menu is open, and never raises: it runs from
        window teardown, where a half-destroyed widget tree is normal.
        """
        try:
            stop_watching_for_click_elsewhere(self.winfo_toplevel(),
                                              self._on_click_elsewhere)
        except tk.TclError:
            pass

        self._close_from_level(0)

        if DropdownButton._open_menu_owner is self:
            DropdownButton._open_menu_owner = None

    @classmethod
    def close_open_menu(cls):
        """Close whichever dropdown is currently showing a menu."""
        owner = cls._open_menu_owner
        if owner is not None:
            owner.close_menu()

    def _on_menu_select(self, command):
        """Handle menu item selection."""
        self.close_menu()

        if command:
            try:
                command()
            except Exception:
                logger.exception(MENU_ACTION_FAILED_MESSAGE)
                messagebox.showerror(
                    ACTION_FAILED_TITLE,
                    ACTION_FAILED_DETAIL
                )


def _unique_filter_names(filters, built_in_labels=None):
    """
    The loaded filters, with every name made one-of-a-kind.

    A name a menu is going to list has to point at one filter: a saved
    file can carry two of a name, or one named like a built-in - the
    guards refuse both at save time now, but files written before the
    guards (or by hand) still arrive, and they drew as two identical
    menu rows where only the first answered (issue #80). The first of
    a name keeps it; each repeat earns a " (2)", " (3)", ... suffix,
    the same convention Project._read_custom_filters applies between
    customs in the file itself.
    """
    taken = {label.casefold() for _k, label, _s in
             (built_in_labels if built_in_labels is not None
              else Toolbar.HIGHLIGHT_FILTERS)}
    unique = []
    for definition in filters or []:
        name = definition.get('name')
        if not isinstance(name, str):
            unique.append(definition)
            continue
        candidate = name
        suffix = 2
        while candidate.casefold() in taken:
            candidate = f"{name} ({suffix})"
            suffix += 1
        if candidate != name:
            logger.info("Renaming filter %r to %r: the name was taken",
                        name, candidate)
            definition = dict(definition, name=candidate)
        taken.add(candidate.casefold())
        unique.append(definition)
    return unique


def _file_name_for(project_name: str) -> str:
    """
    The file name a project name suggests, without the extension.

    Spaces and every character a file system would refuse or a script
    would parse are written as underscores, so "My Plan: v2" saves as
    "My_Plan__v2.json". A blank name has nothing to offer - a plan
    with no name still needs a file, so it falls back to "untitled".
    """
    cleaned = re.sub(r'[\\/:*?"<>|]+', '_', project_name.strip())
    return cleaned.replace(' ', '_') or 'untitled'


class Toolbar(ctk.CTkFrame):
    """
    Toolbar with action buttons for the Gantt application.
    """
    
    def __init__(self, master, project: Project,
                 on_project_changed: Callable[[], None] = None,
                 gantt_chart=None,
                 undo_redo_manager: UndoRedoManager = None,
                 clipboard_manager=None,
                 theme_controller=None,
                 baseline_manager=None):
        super().__init__(master)

        self.master = master
        self.project = project
        self.on_project_changed = on_project_changed
        self.gantt_chart = gantt_chart
        self.baseline_manager = baseline_manager
        self.undo_redo_manager = undo_redo_manager
        self.clipboard_manager = clipboard_manager
        #: Who decides light or dark; see gantt_app.views.theme. Set before the
        #: menus are built, because the View menu is ticked from it. A
        #: toolbar built without one - which the tests do - simply has no
        #: theme entries that do anything.
        self.theme_controller = (
            theme_controller
            or theme.ThemeController(apply=lambda _a: None, persist=False))

        # Set by set_task_list once the list exists, which is after this
        # runs. Left unset, every action that asks what is selected -
        # Copy, Cut, Paste, Delete - raised AttributeError instead of
        # finding nothing selected.
        self.task_list = None

        #: Where the plan was last saved or loaded from, so Save can write
        #: back to it rather than asking every time - which is what it used
        #: to do, making it a second Save As with a different name on it.
        #: None until a file has been chosen; see save_project.
        self.current_file_path = None

        #: Whether the file name is one the user picked themselves - a Save
        #: As answer, or the file the plan was opened from - rather than
        #: one the app derived from the project name. A picked name is
        #: locked: renaming the plan in settings moves the save only while
        #: the name was still derived. See save_project.
        self._file_name_locked = False
        
        #: The right-hand pane's three views and the paned window they
        #: sit in; see show_gantt_chart, show_dashboard and
        #: show_timeline. Set by the application once each exists.
        self.dashboard_frame = None
        #: The timeline view, built lazily the first time it is asked
        #: for - see _timeline_factory and show_timeline (issue #83).
        self.timeline_frame = None
        self.content_panes = None
        #: How to build the dashboard when it is first asked for; see
        #: set_dashboard_factory
        self._dashboard_factory = None
        #: The same for the timeline; see set_timeline_factory.
        self._timeline_factory = None
        #: Tracks View > Grid View Only; toggled from the menu.
        self.grid_view_only_var = ctk.BooleanVar(value=False)
        #: Tracks View > AutoFilter - the heading dropdowns the task grid
        #: shows while it is on (issue #81).
        self.autofilter_var = ctk.BooleanVar(value=False)
        #: Tracks the Resources group's Usage Grid toggle, on the View
        #: page while the Resource Planning tab is on top.
        self.resource_grid_var = ctk.BooleanVar(value=False)
        #: The Resource Planning board, once the window hands it over;
        #: toggle_resource_grid asks it to swap faces. See
        #: set_resource_board.
        self.resource_board = None
        #: The Deliverables board, once the window hands it over;
        #: Copy/Cut/Paste route to it while its tab is on top and the
        #: Reports button asks it for the panel. See set_deliverables_board.
        self.deliverables_board = None
        #: Which highlight filter is painting rows, by its key in
        #: HIGHLIGHT_FILTERS; None while none is on. Kept beside the paint
        #: rather than in it - the list holds the ids, this holds which
        #: question they answer - so the gallery can tick the entry and a
        #: second pick of the same one knows to clear. See apply_highlight.
        self._active_highlight = None
        #: The column-filter specs in force, held so reopening the filter
        #: window shows what is set rather than a fresh form. The list's
        #: _filter_visible is the state; this is its echo for the dialog.
        self._grid_filters = {}
        self._grid_filter_dialog = None
        #: The named filter applied as a grid filter, by name; None while
        #: the grid is ruled by the column specs (or nothing). Kept apart
        #: from _grid_filters because a definition is not column specs -
        #: it has And/Or rows and tests the per-column window cannot draw.
        self._active_named_filter = None
        #: The query text ruling the grid from the Advanced tab, and the
        #: recent queries the window's history offers. Neither persists -
        #: a query worth keeping is saved as a named filter.
        self._active_query = None
        self._query_history = []

        # Create UI
        self._create_ui()

    def _create_ui(self):
        """
        Create the toolbar user interface.

        DEVELOPMENT NOTES:
        ------------------
        The menus are declared in one place, in the order they appear, so the
        arrangement can be read at a glance instead of being spread across a
        builder per menu. An entry with a 'submenu' opens a nested level.
        """
        # Two rows, one above the other.
        #
        # They used to be packed side by side down one row, each asking to
        # expand, so the menus took half the width and the icons were
        # squeezed into what was left - a strip of empty space with the
        # buttons crushed at one end of it.
        #
        # They are different things and read as different things: the menu
        # bar names everything the application can do, the way a menu bar on
        # any desktop does, and the action bar under it carries the handful
        # of actions worth reaching for without opening a menu.
        menu_config = self._convert_to_new_menu_format()

        # The ribbon took the menu row's place, but the menu bar is still
        # built - into a row that is never packed. Everything that asks the
        # menus what the application can do - the baseline's active slot,
        # the tests that read menu_config - reads this, and it answers
        # without drawing a second bar over the ribbon.
        self.menu_row = ctk.CTkFrame(self, fg_color=WIN_MENU_BG,
                                     corner_radius=0)

        self.menu_bar = CustomMenuBar(self.menu_row, menu_config=menu_config)
        self.menu_bar.pack(side=tk.LEFT)

        # The Log button was built for the end of the menu row; the ribbon
        # carries it under View > Window now. Still made, so anything
        # holding the reference finds a button - in a row nobody packs.
        self._create_theme_log_buttons()

        from gantt_app.views.ribbon import RibbonBar
        self.icon_toolbar = RibbonBar(
            self, self.project,
            on_project_changed=self.on_project_changed,
            undo_redo_manager=self.undo_redo_manager,
            clipboard_manager=self.clipboard_manager,
            theme_controller=self.theme_controller,
            galleries=self._ribbon_galleries(),
        )
        self.icon_toolbar.pack(side=tk.TOP, fill=tk.X)

        self._connect_icon_toolbar()
        #: The Grid Only button reads its pressed look off the same
        #: variable the View menu ticks.
        self.icon_toolbar.grid_view_only_var = self.grid_view_only_var
        self.icon_toolbar.resource_grid_var = self.resource_grid_var
    
    #: Icon actions whose handler is not a method of this class by that name.
    ICON_HANDLER_OVERRIDES = {
        'delete_selected': '_delete_selected_tasks',
    }

    #: The standard highlight filters the View tab's gallery offers, in the
    #: order the gallery lists them. Each entry is (key, menu label,
    #: selector); the selector is asked of the whole project and answers
    #: the ids of the rows to paint, so a filter that needs the whole plan
    #: at once - Late asks which tasks are at risk - costs one pass rather
    #: than one per row. Modelled on MS Project's Highlight list (issue
    #: #51); the Critical entry that leads it there already has its own
    #: button, so it is not repeated here, and the custom filter its menu
    #: ends with is a later feature - the New and More entries hold its
    #: place.
    HIGHLIGHT_FILTERS = (
        ('incomplete', "Incomplete Tasks",
         lambda p: (t.id for t in p.tasks if t.progress < 100)),
        ('unstarted', "Unstarted Tasks",
         lambda p: (t.id for t in p.tasks if t.progress == 0)),
        ('in_progress', "In Progress Tasks",
         lambda p: (t.id for t in p.tasks if 0 < t.progress < 100)),
        ('complete', "Complete Tasks",
         lambda p: (t.id for t in p.tasks if t.progress >= 100)),
        ('milestones', "Milestones",
         lambda p: (t.id for t in p.tasks if t.effective_milestone)),
        ('summary', "Summary Tasks",
         lambda p: ({t.id for t in p.tasks if t.is_container}
                    | p.get_summary_task_ids())),
        ('deadlines', "Tasks With Deadlines",
         lambda p: (t.id for t in p.tasks if t.deadline is not None)),
        ('late', "Late Tasks",
         lambda p: p.late_task_ids()),
        ('estimated', "Estimated Tasks",
         lambda p: (t.id for t in p.tasks if t.status == 'Estimated')),
        ('inactive', "Inactive Tasks",
         lambda p: (t.id for t in p.tasks if t.status == 'Inactive')),
        ('own_calendar', "Tasks With a Named Calendar",
         lambda p: (t.id for t in p.tasks
                    if t.calendar_id is not None
                    and p.calendars.get(t.calendar_id) is not None)),
        ('unassigned', "Tasks With No Resources",
         lambda p: (t.id for t in p.tasks
                    if not p.task_resource_names(t))),
    )

    #: Each built-in filter said in the rule language a saved filter
    #: speaks - what the More Filters dialog's Copy carries into the new
    #: definition, the way MS Project's built-ins are themselves saved
    #: rules. The table is checked against the selectors above, so a copy
    #: of "Late Tasks" paints exactly what Late Tasks paints.
    HIGHLIGHT_FILTER_RULES = {
        'incomplete': [{'field': 'Progress', 'test': 'lt',
                        'value': '100'}],
        'unstarted': [{'field': 'Progress', 'test': 'equals',
                       'value': '0'}],
        'in_progress': [{'field': 'Progress', 'test': 'gt', 'value': '0'},
                        {'join': 'and', 'field': 'Progress', 'test': 'lt',
                         'value': '100'}],
        'complete': [{'field': 'Progress', 'test': 'gte',
                      'value': '100'}],
        'milestones': [{'field': 'Milestone', 'test': 'equals',
                        'value': 'Yes'}],
        'summary': [{'field': 'Summary', 'test': 'equals',
                     'value': 'Yes'}],
        'deadlines': [{'field': 'Deadline', 'test': 'is_not_empty'}],
        'late': [{'field': 'Late', 'test': 'equals', 'value': 'Yes'}],
        'estimated': [{'field': 'Status', 'test': 'equals',
                       'value': 'Estimated'}],
        'inactive': [{'field': 'Status', 'test': 'equals',
                      'value': 'Inactive'}],
        'own_calendar': [{'field': 'Task Calendar',
                          'test': 'does_not_equal',
                          'value': PROJECT_DEFAULT_LABEL}],
        'unassigned': [{'field': 'Resources', 'test': 'is_empty'}],
    }

    def _connect_icon_toolbar(self):
        """
        Give every icon in the row the handler it names.

        DEVELOPMENT NOTES:
        ------------------
        Driven from IconToolbar.ICON_ACTIONS rather than from a list written
        out here. The two were maintained by hand and drifted the first time
        an icon was added: the critical path icon was in the row, drawn and
        enabled, and nothing was connected behind it - so pressing it logged
        a line and did nothing while the same action worked from the menu.

        An action with no method to connect is reported rather than passed
        over, since that is exactly the failure this replaced.
        """
        if not hasattr(self, 'icon_toolbar'):
            return

        actions = [action for _icon, _tooltip, action
                   in self.icon_toolbar.ICON_ACTIONS if action]
        #: The ribbon's buttons name actions beyond the icon row's; a plain
        #: icon toolbar has no EXTRA_ACTIONS and this adds nothing.
        actions += list(getattr(self.icon_toolbar, 'EXTRA_ACTIONS', ()))

        missing = []
        for action in actions:
            name = self.ICON_HANDLER_OVERRIDES.get(action, action)
            handler = getattr(self, name, None)
            if not callable(handler):
                missing.append(action)
                continue
            setattr(self.icon_toolbar, action, handler)

        if missing:
            logger.error("Icon actions with no handler on the toolbar: %s",
                         ', '.join(missing))

        # The formatting bar and the progress group are not in ICON_ACTIONS
        # - they are groups of controls rather than one icon each - so their
        # handlers are connected here
        self.icon_toolbar.apply_task_style = self.apply_task_style
        self.icon_toolbar.set_task_progress = self.set_task_progress
        self.icon_toolbar.mark_on_track = self.mark_on_track

    def _ribbon_galleries(self):
        """
        The item lists the ribbon's galleries open, keyed by name.

        The imports and exports are fixed lists - the formats the
        application reads and writes do not change between presses. The
        compare list and the recent projects are callables instead: which
        baselines exist and which files were opened last is different every
        time the gallery opens, so the list is built then rather than kept.
        """
        return {
            'import': [
                {"label": MS_PROJECT_IMPORT_LABEL, "command": self.import_mpp},
                {"label": GAN_IMPORT_LABEL, "command": self.import_gan},
                {"label": MERMAID_IMPORT_LABEL, "command": self.import_mermaid},
                {"label": XLSX_IMPORT_LABEL, "command": self.import_xlsx},
            ],
            'export': [
                {"label": GAN_IMPORT_LABEL, "command": self.export_gan},
                {"label": MS_PROJECT_IMPORT_LABEL, "command": self.export_msproject},
                {"label": MERMAID_IMPORT_LABEL, "command": self.export_mermaid},
                {"label": "HTML...", "command": self.export_html},
                {"label": "SVG...", "command": self.export_svg},
                {"label": "PNG...", "command": self.export_png},
                {"label": "PDF...", "command": self.export_pdf},
                {"label": XLSX_IMPORT_LABEL, "command": self.export_xlsx},
                # The two boards export what they are showing: the
                # dashboard its current panels (or the maximized one),
                # the timeline its picked style (issues #66, #83).
                {"label": "Dashboard PNG...",
                 "command": self.export_dashboard_png},
                {"label": "Dashboard PDF...",
                 "command": self.export_dashboard_pdf},
                {"label": "Timeline PNG...",
                 "command": self.export_timeline_png},
                {"label": "Timeline PDF...",
                 "command": self.export_timeline_pdf},
            ],
            'compare': self._compare_gallery_items,
            'recent': self._recent_gallery_items,
            'highlight': self._highlight_gallery_items,
            'grid_filter': self._grid_filter_gallery_items,
        }

    def _compare_gallery_items(self):
        """
        What Compare Baseline drops: None, then every baseline slot.

        The same entries the Baseline submenu builds - slot.status_label()
        carries both the slot's name and whether it is the one being
        compared against, and the "bold" flag draws that row in the heavier
        weight - built on demand so the list is never stale.
        """
        return compare_baseline_menu_entries(
            getattr(self, 'baseline_manager', None),
            self._compare_baseline_selected)

    def _recent_gallery_items(self):
        """The recent projects, one entry per file the list still holds."""
        settings = getattr(self.master, 'startup_settings', None)
        recent = settings.recent if settings is not None else []
        return [
            {"label": entry.get("name") or entry.get("path", ""),
             "command": partial(self.load_project_path, entry["path"])}
            for entry in recent if entry.get("path")
        ]
    
    def _delete_selected_tasks(self):
        """
        Delete the selected rows through the front view's own multi-delete.

        Routes to DragDropTaskList.delete_tasks when the Task Planning tab is
        on top, and to the Deliverables board's delete when the Deliverables
        tab is showing, so the keyboard, icon-bar and menu Delete all behave
        like the right-click one for whichever grid is active. Every selected
        row goes as a single undoable step, with one confirmation and a
        refresh (issue #17, issue #109).
        """
        if self._deliverables_on_top() and self.deliverables_board:
            selected_ids = self.deliverables_board.selected_deliverable_ids()
            if selected_ids:
                self.deliverables_board.delete_deliverables(selected_ids)
            return

        # On a view that has no rows to delete the shortcut does nothing
        # rather than reaching the hidden task list's stale selection.
        if not self._task_planning_on_top():
            return

        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'delete_tasks'):
            return
        selected_ids = task_list.get_selected_task_ids()
        if selected_ids:
            task_list.delete_tasks(selected_ids)

    def _convert_to_new_menu_format(self):
        """
        Convert the existing menu definitions to the new Windows-style format.
        
        RETURNS:
        --------
        Dict[str, List[Dict]]
            Menu configuration for CustomMenuBar with 'label', 'type', etc.
        """
        config = {}
        
        for definition in self._menu_definitions():
            menu_name = definition['text']
            config[menu_name] = self._convert_items_to_new_format(definition['items'])
        
        return config
        
    def _convert_items_to_new_format(self, items):
        """
        Convert a list of menu items from old format to new format.
        
        PARAMETERS:
        -----------
        items : List[Dict]
            List of menu items in old format
            
        RETURNS:
        --------
        List[Dict]
            List of menu items in new format
        """
        new_items = []
        
        for item in items:
            # Skip separator items in the old format - they're handled differently
            if item.get('type') == 'separator':
                continue
                
            new_item = {}
            
            if 'submenu' in item:
                # This is a submenu item
                new_item['label'] = item['text']
                new_item['type'] = 'submenu'
                new_item['items'] = self._convert_items_to_new_format(item['submenu'])
            elif item.get('type') == 'toggle':
                # A checkable menu item; its variable is needed for the
                # checkmark and for the command to read the new state. The
                # variable is named as a string so the menu definition can be
                # read without instantiating the toolbar.
                new_item['label'] = item['text']
                new_item['type'] = 'toggle'
                variable = item.get('variable')
                if isinstance(variable, str):
                    variable = getattr(self, variable, None)
                new_item['variable'] = variable
                new_item['command'] = item.get('command')
            elif 'command' in item:
                # This is an action item
                new_item['label'] = item['text']
                new_item['type'] = 'action'
                new_item['command'] = item['command']
                if item.get('bold'):
                    # Emphasis survives the conversion - the compare list's
                    # active row would lose it here (issue #88).
                    new_item['bold'] = True
            else:
                # Fallback - treat as action
                new_item['label'] = item.get('text', item.get('label', ''))
                new_item['type'] = 'action'
                new_item['command'] = item.get('command')
                
            new_items.append(new_item)
            
        return new_items

    def _menu_definitions(self):
        """
        Describe every toolbar menu, left to right.

        RETURNS:
        --------
        List[Dict]
            One entry per top-level menu, each with its text and items.

        DEVELOPMENT NOTES:
        ------------------
        File is what a file menu is called. It held the imports and exports
        while a second menu called Project held the new/open/save that every
        other application puts under File, so the one place a reader looks
        first for Save was the one place it was not. The imports and exports
        are the menu that needed the other name: they are things done to a
        plan rather than the plan's own file, which is Actions.

        Critical Path is under View because it changes what the window shows
        rather than what the plan says - as does the icon beside it, which
        paints the critical rows in the list instead of opening the report.
        """
        return [
            {
                'text': 'File',
                'items': [
                    {"text": "New Project...", "command": self.new_project},
                    {"text": "Open Project...", "command": self.load_project},
                    {"text": "Save Project...", "command": self.save_project},
                    {"text": "Save Project As...", "command": self.save_project_as},
                    {"text": "Close Project", "command": self.close_project},
                    {"text": "Project Info...", "command": self.open_settings},
                ],
            },
            {
                'text': 'Actions',
                'items': [
                    {"text": "Update Project...",
                     "command": self.update_project},
                    {"text": "Baseline", "submenu": [
                        {"text": "Set Baseline...", "command": self.set_baseline},
                        {"text": "Clear Baseline...", "command": self.clear_baseline},
                        {"text": "Compare Baseline", "submenu": [
                            # The same entries the ribbon's Compare gallery
                            # drops - one builder keeps the labels and the
                            # active row's bold identical on both surfaces.
                            # Built through the module function: this tree is
                            # also asked of a stand-in where a bound method
                            # would not be one.
                            {**entry, "text": entry["label"]}
                            for entry in compare_baseline_menu_entries(
                                getattr(self, 'baseline_manager', None),
                                self._compare_baseline_selected)
                        ]},
                    ]},
                    {"text": "Import", "submenu": [
                        {"text": MS_PROJECT_IMPORT_LABEL, "command": self.import_mpp},
                        {"text": GAN_IMPORT_LABEL, "command": self.import_gan},
                        {"text": MERMAID_IMPORT_LABEL, "command": self.import_mermaid},
                        {"text": XLSX_IMPORT_LABEL, "command": self.import_xlsx},
                    ]},
                    {"text": "Export", "submenu": [
                        {"text": GAN_IMPORT_LABEL, "command": self.export_gan},
                        {"text": MS_PROJECT_IMPORT_LABEL, "command": self.export_msproject},
                        {"text": MERMAID_IMPORT_LABEL, "command": self.export_mermaid},
                        {"text": "HTML...", "command": self.export_html},
                        {"text": "SVG...", "command": self.export_svg},
                        {"text": "PNG...", "command": self.export_png},
                        {"text": "PDF...", "command": self.export_pdf},
                        {"text": XLSX_IMPORT_LABEL, "command": self.export_xlsx},
                        {"text": "Dashboard PNG...",
                         "command": self.export_dashboard_png},
                        {"text": "Dashboard PDF...",
                         "command": self.export_dashboard_pdf},
                        {"text": "Timeline PNG...",
                         "command": self.export_timeline_png},
                        {"text": "Timeline PDF...",
                         "command": self.export_timeline_pdf},
                    ]},
                ],
            },
            {
                'text': 'Edit',
                'items': [
                    # Creating a row is an edit to the plan, and it sits
                    # first because everything under it acts on a row that
                    # has to exist already
                    {"text": "Create", "submenu": [
                        {"text": "Phase...", "command": self.add_phase},
                        {"text": "Task...", "command": self.add_task},
                        {"text": "Milestone...", "command": self.add_milestone},
                    ]},
                    {"text": f"Undo  ({accelerator('Z')})",
                     "command": self.undo},
                    {"text": f"Redo  ({accelerator('Z', shift=True)})",
                     "command": self.redo},
                    # The key each one answers to, written the way this
                    # platform writes it: Cmd on a Mac, Ctrl elsewhere. See
                    # gantt_app.utils.shortcuts, which also binds them
                    {"text": f"Cut  ({accelerator('X')})",
                     "command": self.cut_tasks},
                    {"text": f"Copy  ({accelerator('C')})",
                     "command": self.copy_tasks},
                    {"text": f"Paste  ({accelerator('V')})",
                     "command": self.paste_tasks},
                    {"text": f"Delete  ({accelerator('BackSpace')})",
                     "command": self._delete_selected_tasks},
                ],
            },
            {
                'text': 'View',
                'items': [
                    {"text": "Grid View Only", "type": "toggle",
                     "variable": "grid_view_only_var",
                     "command": self.toggle_grid_view_only},
                    {"text": "Charts", "submenu": [
                        {"text": "Gantt Chart", "command": self.show_gantt_chart},
                        {"text": "Dashboard", "command": self.show_dashboard},
                        # The timeline - the flagged rows in a picked
                        # style - is the third chart view (issue #83).
                        {"text": "Timeline", "command": self.show_timeline},
                    ]},
                    # Sort By is the multi-level question (issue #45);
                    # the plain sort a heading click gives - and the
                    # heading dropdowns AutoFilter turns on - are the
                    # grid's own (issues #46 and #81).
                    {"text": "Sort By...", "command": self.open_sort_dialog},
                    {"text": "AutoFilter", "type": "toggle",
                     "variable": "autofilter_var",
                     "command": self.toggle_autofilter},
                    # The outline pair MS Project calls Show/Hide
                    # Subtasks - the app has no sub-task type, only
                    # indented rows, so that is what the entries say
                    # (issue #113)
                    {"text": "Show Indent Tasks",
                     "command": self.show_indent_tasks},
                    {"text": "Hide Indent Tasks",
                     "command": self.hide_indent_tasks},
                    # The full report. The icon on the bar paints the
                    # critical rows in the list instead; see
                    # highlight_critical_path
                    {"text": "Critical Path...", "command": self.show_critical_path},
                ],
            },
            {
                'text': 'About',
                'items': [
                    {"text": "Help", "command": self.show_help},
                    {"text": "About PySimplePMT", "command": self.show_about},
                    {"text": "Changelog", "command": self.show_changelog},
                ],
            },
        ]

    def _add_menu(self, text, items):
        """Add one top-level menu button to the toolbar."""
        frame = ctk.CTkFrame(self)
        frame.pack(side=tk.LEFT, padx=5, pady=5)

        button = DropdownButton(
            frame,
            text=text,
            menu_items=items,
            width=100,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=ACCENT_TEXT
        )
        button.pack(side=tk.LEFT, padx=5, pady=5)
        return button

    def _compare_baseline_selected(self, number):
        """Set the active baseline for comparison and refresh the views."""
        if self.baseline_manager is None:
            return
        self.baseline_manager.set_active(number)
        if self.task_list is not None:
            self.task_list.set_active_baseline(self.baseline_manager, number)
        if self.gantt_chart is not None:
            self.gantt_chart.set_active_baseline(self.baseline_manager, number)
        # Rebuild the menu so the [Active] marker moves to the slot now being
        # compared - and off the one that was. Saving a baseline no longer
        # activates it, so this menu is the one place the marker changes.
        self.refresh_menus()
        logger.info("Compare with Baseline %s selected", number)

    def _create_theme_log_buttons(self):
        """Create the log button, at the far end of the menu row."""
        theme_frame = ctk.CTkFrame(self.menu_row, fg_color='transparent')
        theme_frame.pack(side=tk.RIGHT, padx=5)

        # Log viewer
        self.log_button = ctk.CTkButton(
            theme_frame, text="Log",
            command=self.show_log, width=70,
            fg_color=LOG_ACCENT,
            hover_color=LOG_ACCENT_HOVER,
            text_color="white"
        )
        self.log_button.pack(side=tk.LEFT, padx=5, pady=5)
        self.log_button.tooltip_widget = attach_tooltip(
            self.log_button, "Log - what the application has been doing")

    def show_log(self):
        """Open the application log window."""
        try:
            from gantt_app.views.log_window import LogWindow
            LogWindow.show(self.winfo_toplevel())
            logger.debug("Log window opened")
        except Exception as e:
            logger.exception("Could not open the log window")
            messagebox.showerror(
                "Log Unavailable",
                f"Could not open the log window:\n{e}"
            )

    def _create_of_type(self, task_type: str):
        """
        Open the create dialog for one kind of work item.

        PARAMETERS:
        -----------
        task_type : str
            One of models.TASK_TYPES, or 'Milestone' - a creation mode that
            opens the form with the milestone switch on, not a type the
            created row carries (issue #73).
        """
        from gantt_app.views.taskdialogs import CreateTaskDialog

        saved = []

        def on_save(task):
            saved.append(task)
            self._save_new_task(task)

        dialog = CreateTaskDialog(
            self.master, self.project,
            task_type=task_type,
            on_save=on_save
        )
        dialog.wait_window()
        if not saved:
            logger.info("New %s cancelled", task_type.lower())

    def add_phase(self):
        """Add a phase: the outermost grouping, bracketing its tasks."""
        if self._off_task_view("New phase"):
            return
        self._create_of_type("Phase")

    def add_task(self):
        """
        Add a new task where the cursor is, with undo support.

        DEVELOPMENT NOTES:
        ------------------
        A task made from the menu used to land at the end of the plan no
        matter which row was selected - see _save_created for the placing
        itself. With a task list wired it asks the list for the same insert
        the keyboard shortcut makes, so both routes put the new row above
        the selected one; before the list exists it falls back to appending
        at the top level.
        """
        if self._off_task_view("New task"):
            return
        if self.task_list is not None and \
                hasattr(self.task_list, 'create_task_at_cursor'):
            self.task_list.create_task_at_cursor()
            return
        self._create_of_type("Task")


    def _save_new_task(self, task: Task):
        """Handle saving a newly created task with undo support."""
        # Use undo/redo if available
        if self.undo_redo_manager:
            from gantt_app.utils.undoredo import create_add_task_command
            command = create_add_task_command(self.project, task)
            logger.info("Created %s %s %r starting %s",
                        "milestone" if task.is_milestone else task.task_type.lower(),
                        task.id, task.name, task.start_date.date())
            if self.undo_redo_manager.execute(command):
                self.update_undo_redo_buttons()
                if self.on_project_changed:
                    self.on_project_changed()
        else:
            # Fallback to direct addition
            self.project.add_task(task)
            if self.on_project_changed:
                self.on_project_changed()
    
    def add_milestone(self):
        """Add a new milestone to the project with undo support."""
        if self._off_task_view("New milestone"):
            return
        self._create_of_type("Milestone")

    def open_settings(self, initial_tab="Project"):
        """Open the unified tabbed settings hub."""
        from gantt_app.views.settingswindow import SettingsWindow

        existing = getattr(self, '_settings_window', None)
        try:
            if existing is not None and existing.winfo_exists():
                existing.lift()
                existing.focus_force()
                existing.tabview.set(initial_tab)
                logger.info("Focused existing Settings window on %s", initial_tab)
                return existing
        except tk.TclError:
            pass

        logger.info("Opening unified Settings window on %s", initial_tab)
        self._settings_window = SettingsWindow(
            self.winfo_toplevel(),
            self.project,
            open_project=self.edit_project_info,
            open_resource=self.open_resource_settings,
            open_calendar=self.edit_holidays,
            baseline_manager=self.baseline_manager,
            initial_tab=initial_tab,
            on_baseline_changed=self.refresh_menus,
            theme_controller=self.theme_controller,
            task_list=self.task_list,
        )
        return self._settings_window

    def set_baseline(self):
        """Open the Set Baseline dialog."""
        from gantt_app.views.baselinedialog import BaselineSetDialog
        logger.info("Opening the Set Baseline dialog")
        BaselineSetDialog(
            self.winfo_toplevel(), self.project, self.baseline_manager,
            on_set=self._refresh_baseline_views,
        )

    def clear_baseline(self):
        """Open the Clear Baseline dialog."""
        from gantt_app.views.baselinedialog import BaselineClearDialog
        logger.info("Opening the Clear Baseline dialog")
        BaselineClearDialog(
            self.winfo_toplevel(), self.project, self.baseline_manager,
            on_clear=self._refresh_baseline_views,
        )

    def _refresh_baseline_views(self):
        """Update task list, Gantt chart and menus for the active baseline."""
        if self.baseline_manager is None:
            return
        active = self.baseline_manager.active_slot_number
        if self.task_list is not None:
            self.task_list.set_active_baseline(self.baseline_manager, active)
        if self.gantt_chart is not None:
            self.gantt_chart.set_active_baseline(self.baseline_manager, active)
        self.refresh_menus()
        if self.on_project_changed:
            self.on_project_changed()

    def refresh_menus(self):
        """Rebuild the menu bar so baseline labels stay up to date."""
        if self.menu_bar is None:
            return
        self.menu_bar.destroy()
        menu_config = self._convert_to_new_menu_format()
        self.menu_bar = CustomMenuBar(self.menu_row, menu_config=menu_config)
        self.menu_bar.pack(side=tk.LEFT)
        self.menu_bar.update_idletasks()
        logger.debug("Toolbar menus refreshed")

    def edit_project_info(self):
        """
        Open the settings that apply to the whole plan.

        DEVELOPMENT NOTES:
        ------------------
        This asked for a title and nothing else. The title is still here, on
        a panel with the rest of what a plan is built from - the date it
        starts, the date it has to finish, which end it is scheduled from,
        its calendar and its priority. See views/projectsettings.py.

        The name is no longer changed through the undo history. The panel
        applies several settings at once and most of them - the scheduling
        direction, the deadline, moving the whole plan - have no command
        behind them, so recording one of the six and not the others would be
        an undo that put the title back and left the plan where the settings
        had moved it.
        """
        from gantt_app.views.projectsettings import edit_project_settings

        logger.info("Opening the project settings")
        edit_project_settings(self.winfo_toplevel(), self.project,
                              on_apply=self.on_project_changed)
    
    def edit_holidays(self):
        """
        Choose which days the plan works: the countries, and dates by hand.

        DEVELOPMENT NOTES:
        ------------------
        The dialog hands back country codes and date rulings and nothing else;
        what either means is the calendar's - see gantt_app.core.workdaycalendar.
        Setting them on the project's calendar is enough to change every date
        in the plan, because every date in the plan is worked out through it.

        Applied through Project.set_working_week, set_holiday_countries and
        set_date_overrides rather than by writing to the calendar directly, so
        every task keeps the work it holds and its finish moves instead - see
        those methods. The chart is redrawn afterwards through
        on_project_changed, once, however many of the three actually changed.
        """
        from gantt_app.views.holidaydialog import choose_holidays

        #: Whether any tab moved the plan, so the chart is redrawn once.
        changed = []
        logger.info("Opening the working week and holidays dialog")
        choose_holidays(
            self.master,
            sorted(self.project.calendar.countries),
            lambda codes: self._apply_holiday_countries(codes, changed),
            self.project.calendar.sorted_overrides(),
            lambda overrides: self._apply_date_overrides(overrides, changed),
            self.project.calendar.non_working_days,
            lambda week: self._apply_working_week(week, changed),
            lambda: self._holiday_edit_applied(changed),
            self.project.calendars,
            lambda calendars: self._apply_calendar_edit(calendars, changed))

    def _apply_working_week(self, week, changed) -> None:
        """Change which weekdays are worked at all."""
        if week == self.project.calendar.non_working_days:
            return
        if self.project.set_working_week(week):
            logger.info("Project %r now works a %d-day week",
                        self.project.name, 7 - len(week))
            changed.append(True)

    def _apply_holiday_countries(self, codes, changed) -> None:
        """Observe the chosen countries, and settle the plan on them."""
        if set(codes) == self.project.calendar.countries:
            return
        self.project.set_holiday_countries(codes)
        logger.info("Project %r now observes holidays for %s",
                    self.project.name,
                    ', '.join(sorted(codes)) if codes else 'no countries')
        changed.append(True)

    def _apply_date_overrides(self, overrides, changed) -> None:
        """Take the hand-made rulings, and settle the plan on them."""
        if list(overrides) == self.project.calendar.sorted_overrides():
            return
        self.project.set_date_overrides(overrides)
        logger.info("Project %r now carries %d manual date override(s)",
                    self.project.name, len(overrides))
        changed.append(True)

    def _apply_calendar_edit(self, calendars, changed) -> None:
        """
        Take the edited named calendars, and settle the plan on them.

        The set is stored centrally as well as on the plan: named calendars
        are a library shared by every project rather than a preference
        rebuilt per file, so the change is written to the application's own
        settings and offered to the next plan too (issue #92).
        """
        if list(calendars) == list(self.project.calendars):
            return
        self.project.set_calendars(calendars)
        logger.info("Project %r now holds %d named calendar(s)",
                    self.project.name, len(calendars))

        library = getattr(self.master, 'calendar_library', None)
        if library is not None:
            from gantt_app.views.preferences import save_calendar_library
            self.master.calendar_library = self.project.calendars
            save_calendar_library(self.project.calendars)
        changed.append(True)

    def _holiday_edit_applied(self, changed) -> None:
        """Redraw once, if any of the tabs actually moved the plan."""
        if changed and self.on_project_changed:
            self.on_project_changed()

    def show_critical_path(self):
        """
        Open the critical path analysis.

        DEVELOPMENT NOTES:
        ------------------
        The plan is settled first. The analysis measures float against the
        dates as scheduled, so reporting on a plan with an unapplied link in
        it would give float that disappears the moment anything else touches
        the project - and the reader would have no way of telling which
        numbers were which.
        """
        from gantt_app.views.criticalpath import show_critical_path

        logger.info("Opening the critical path report")
        if self.project.apply_schedule() and self.on_project_changed:
            self.on_project_changed()

        show_critical_path(self.master, self.project)

    def toggle_critical_path_rows(self):
        """
        Paint the critical rows into the task list, or stop painting them.

        DEVELOPMENT NOTES:
        ------------------
        The icon answers in the list; View > Critical Path opens the full
        report. They are two different questions - "which of these rows
        cannot slip" is asked while reading the plan, and having to read it
        off a table in a window covering that plan was the long way round to
        an answer the list itself could give.

        A press with the highlight already on turns it off. There is no
        other way back: the highlight outlives the edits that redraw the
        list, by design, so it has to be something the reader can put down.

        The plan is settled first, for the reason the report settles it -
        float is measured against the dates as scheduled, so an unapplied
        link would give an answer that changes the moment anything else
        touches the project.
        """
        if self._off_task_view("Critical path rows"):
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'show_critical_path_rows'):
            return

        if task_list.critical_path_rows_shown():
            task_list.clear_critical_path_rows()
            self._redraw_critical_chart()
            logger.info("Critical path highlight cleared")
            self._report("Critical path highlight off.")
            return

        if self.project.apply_schedule() and self.on_project_changed:
            self.on_project_changed()

        painted = task_list.show_critical_path_rows(
            task.id for task in self.project.get_critical_path())
        self._redraw_critical_chart()

        if painted:
            logger.info("Critical path highlight on: %d row(s)", painted)
            self._report(f"{painted} rows on the critical path "
                         f"are highlighted.")
        else:
            logger.info("Critical path highlight on; every task has float")
            self._report("Nothing is on the critical path: "
                         "every task has float.")

    def _custom_filters_in_menu(self):
        """The saved filters marked Show in menu, in file order."""
        return [d for d in getattr(self.project, 'custom_filters', [])
                if d.get('show_in_menu')]

    def _highlight_gallery_items(self):
        """
        What the Highlight button drops: the standard filters, then the
        entries MS Project keeps at the bottom of the same menu.

        The entry whose filter is painting rows carries a tick, the way the
        compare gallery names its active slot; Clear Highlight is always
        there because the paint is a state to leave, not only to enter.
        Custom filters marked Show in menu list after the standard set, and
        New/More open the definition builder and the filter manager.
        """
        items = [{"type": "header", "label": "Built-in"}]
        for key, label, _selector in self.HIGHLIGHT_FILTERS:
            active = "✓ " if self._active_highlight == key else ""
            items.append({"label": f"{active}{label}",
                          "command": partial(self.apply_highlight, key)})
        custom = self._custom_filters_in_menu()
        if custom:
            # The saved set is a separate section, not more of the
            # built-in list - the distinction the manager window draws
            # with its (Built-in) marks, drawn here too (issue #78).
            items.append({"type": "header", "label": "Custom"})
        for definition in custom:
            key = f"{CUSTOM_FILTER_PREFIX}{definition['name']}"
            active = "✓ " if self._active_highlight == key else ""
            items.append({"label": f"{active}{definition['name']}",
                          "command": partial(self.apply_highlight, key)})
        items += [
            {"type": "separator"},
            {"label": "Clear Highlight", "command": self.clear_highlight},
            {"label": "New Highlight Filter...",
             "command": self.new_highlight_filter},
            {"label": "More Highlight Filters...",
             "command": self.more_highlight_filters},
        ]
        return items

    def _grid_filter_gallery_items(self):
        """
        What the Filter button drops: the saved filters marked Show in
        menu, applied as grid filters rather than paint.

        The list is MS Project's filter dropdown: the named entries apply
        on a click and tick while they are ruling rows, and the window the
        main button opens sits at the bottom for the per-column rules.
        """
        items = []
        for definition in self._custom_filters_in_menu():
            name = definition['name']
            active = "✓ " if self._active_named_filter == name else ""
            items.append({"label": f"{active}{name}",
                          "command": partial(self.apply_named_filter, name)})
        if items:
            items.append({"type": "separator"})
        items += [
            {"label": "Filter by Columns...",
             "command": self.open_grid_filter},
            {"label": "More Filters...",
             "command": self.more_highlight_filters},
        ]
        return items

    def apply_highlight(self, which: str):
        """
        Paint the rows the named filter matches, in the highlight yellow.

        A second pick of the filter already painting rows turns it off -
        the same convention the critical-path button follows. Only one
        filter is on at a time: a new pick replaces the old set of rows
        rather than adding to it, because two yellows say no more than one.

        The plan is settled first, as the critical path is settled: Late
        reads finish dates, and a finish read before the links are applied
        is a finish that changes the moment anything else touches the plan.
        """
        if self._off_task_view("Row highlight"):
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'show_highlighted_rows'):
            return

        if self._active_highlight == which:
            self.clear_highlight()
            return

        label = None
        if which.startswith(CUSTOM_FILTER_PREFIX):
            name = which[len(CUSTOM_FILTER_PREFIX):]
            definition = self._find_custom_filter(name)
            if definition is None:
                return
            label = name
        else:
            entry = next((e for e in self.HIGHLIGHT_FILTERS
                          if e[0] == which), None)
            if entry is None:
                return
            _key, label, _selector = entry

        if self.project.apply_schedule() and self.on_project_changed:
            self.on_project_changed()

        ids = self._highlight_matching_ids(which)
        painted = task_list.show_highlighted_rows(ids)
        self._active_highlight = which
        self._refresh_toggle_states()

        logger.info("Highlight %s: %d row(s) painted", label, painted)
        self._report(f"Highlight: {label} - {painted} row(s) painted.")

    def _highlight_matching_ids(self, which: str):
        """
        The rows a filter key matches against the plan as it stands.

        The same question apply_highlight asks when a filter is picked and
        refresh_highlight asks on every rebuild: a built-in runs its
        selector, a CUSTOM_FILTER_PREFIX name runs its saved definition. None when
        the key names nothing - a custom filter deleted while it was on.
        """
        if which.startswith(CUSTOM_FILTER_PREFIX):
            definition = self._find_custom_filter(which[len(CUSTOM_FILTER_PREFIX):])
            if definition is None:
                return None
            from gantt_app.views.gridfilter import definition_matching_ids
            task_list = getattr(self, 'task_list', None)
            return definition_matching_ids(
                self.project, definition,
                getattr(task_list, '_task_variances', None))
        entry = next((e for e in self.HIGHLIGHT_FILTERS
                      if e[0] == which), None)
        if entry is None:
            return None
        return set(entry[2](self.project))

    def refresh_highlight(self):
        """
        Repaint the active highlight against the plan as it now stands.

        The painted set is recomputed, not remembered: a task that stops
        qualifying - progress typed onto a row under Unstarted Tasks - is
        out of the yellow the moment the plan settles, and one that starts
        qualifying is in. Called by the main window's refresh, after the
        task list has rebuilt its rows (issue #67).
        """
        which = getattr(self, '_active_highlight', None)
        if which is None:
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list,
                                          'show_highlighted_rows'):
            return
        ids = self._highlight_matching_ids(which)
        if ids is None:
            # The filter is gone - a custom definition deleted under it,
            # or undone back out of the plan. Nothing to paint is a
            # clearer answer than paint that no longer means anything.
            self.clear_highlight()
            return
        task_list.show_highlighted_rows(ids)

    def clear_highlight(self):
        """Take the highlight off, if one is on; a no-op pick otherwise."""
        task_list = getattr(self, 'task_list', None)
        was_on = self._active_highlight is not None
        self._active_highlight = None
        if task_list is not None and hasattr(task_list, 'clear_highlight'):
            task_list.clear_highlight()
        self._refresh_toggle_states()
        if was_on:
            logger.info("Highlight cleared")
            self._report("Highlight off.")

    def _find_custom_filter(self, name: str):
        """The saved filter of a name, or None where the plan has none."""
        return next((d for d in getattr(self.project, 'custom_filters', [])
                     if d.get('name') == name), None)

    def _save_custom_filter(self, definition: dict, old_name: str = None):
        """
        Put a definition into the plan's saved filters.

        An old_name means the definition is an edit of that filter and
        replaces it in place rather than joining at the end. Saving marks
        the plan changed - the filters live in the file.
        """
        filters = getattr(self.project, 'custom_filters', None)
        if filters is None:
            self.project.custom_filters = filters = []
        name = definition.get('name')
        taken = ({d.get('name').casefold() for d in filters
                  if isinstance(d.get('name'), str)
                  and d.get('name') != old_name}
                 | {label.casefold() for _k, label, _s in
                    self.HIGHLIGHT_FILTERS})
        if isinstance(name, str) and name.casefold() in taken:
            # Two filters of a name would show up as one row in the menu -
            # the first found would answer for both - so the write is
            # refused back to whoever asked for it (issue #79).
            return f"A filter named '{name}' already exists."
        if old_name is not None:
            for index, existing in enumerate(filters):
                if existing.get('name') == old_name:
                    filters[index] = definition
                    break
            else:
                filters.append(definition)
        else:
            filters.append(definition)
        if self.on_project_changed:
            self.on_project_changed()
        logger.info("Saved filter %r (%d rule(s))",
                    definition.get('name'),
                    len(definition.get('rules') or ()))
        self._reload_more_filters()
        return None

    def _unique_filter_name(self, base: str) -> str:
        """
        A copy's name: 'X - Copy', then 'X - Copy 1', 'X - Copy 2', ...

        Free means unused by a saved filter and unused by a built-in - a
        copy named 'Incomplete Tasks' would sit in the menu beside the
        real one, two rows one name, answering differently.
        """
        taken = ({d.get('name').casefold() for d in
                  getattr(self.project, 'custom_filters', [])
                  if isinstance(d.get('name'), str)}
                 | {label.casefold() for _k, label, _s in
                    self.HIGHLIGHT_FILTERS})
        candidate = f"{base} - Copy"
        counter = 1
        while candidate.casefold() in taken:
            candidate = f"{base} - Copy {counter}"
            counter += 1
        return candidate

    def _reload_more_filters(self):
        """Refresh the filter manager's list if it is open."""
        dialog = getattr(self, '_more_filters_dialog', None)
        if dialog is None:
            return
        try:
            if dialog.winfo_exists():
                dialog.reload_entries()
        except tk.TclError:
            pass

    def _open_filter_definition(self, definition: dict = None,
                                old_name: str = None):
        """The builder window, empty for New or filled for Edit."""
        from gantt_app.views.gridfilter import (
            FilterDefinitionDialog, choice_values)

        task_list = getattr(self, 'task_list', None)
        context = {'variances': getattr(task_list, '_task_variances', None)
                   or {}}
        FilterDefinitionDialog(
            self.winfo_toplevel(),
            values_for=lambda c: choice_values(self.project, c, context),
            definition=definition,
            on_save=lambda d: self._save_custom_filter(d, old_name))
        logger.info("Opening the filter definition for %s",
                    old_name or "a new filter")

    def _more_filters_entries(self):
        """The manager's listing: the built-ins, then the saved set."""
        entries = [(key, label, 'standard')
                   for key, label, _s in self.HIGHLIGHT_FILTERS]
        entries += [(d['name'], d['name'], 'custom')
                    for d in getattr(self.project, 'custom_filters', [])]
        return entries

    def _open_query_editor(self, definition: dict, old_name: str):
        """
        The Filter window's Advanced tab as a saved query filter's editor.

        The query fills the box; Save writes it back under its own name -
        a query filter's definition is its text, so there is no name to
        re-ask for.
        """
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'apply_grid_filters'):
            return
        from gantt_app.views.gridfilter import (
            COLUMN_KIND, GridFilterDialog, choice_values)
        variances = getattr(task_list, '_task_variances', None)
        context = {'variances': variances or {}}
        columns = ['Task Name'] + [
            c for c in task_list._shown_columns()
            if c in COLUMN_KIND]
        self._grid_filter_dialog = GridFilterDialog(
            self.winfo_toplevel(), columns,
            current=getattr(self, '_grid_filters', None) or {},
            values=lambda c: choice_values(self.project, c, context),
            on_apply=self._apply_grid_filters,
            on_clear=self.clear_grid_filter,
            on_save_as=lambda payload: self._save_query_edit(
                payload, old_name),
            project=self.project, variances=variances,
            query=definition.get('query') or '',
            history=getattr(self, '_query_history', None))
        logger.info("Editing the query filter %r", old_name)

    def _save_query_edit(self, payload: dict, old_name: str):
        """
        Write an edited saved filter back under its own name.

        Which tab was live decides the shape: an Advanced save keeps the
        filter a query; a Basic save stores the form's rules instead, so
        a filter can change its kind in the course of an edit.
        """
        from gantt_app.views.gridfilter import specs_to_rules

        existing = self._find_custom_filter(old_name)
        if existing is None:
            return
        updated = dict(existing)
        if (payload or {}).get('mode') == 'advanced':
            query = (payload.get('query') or '').strip()
            if not query:
                return
            updated.pop('rules', None)
            updated['query'] = query
        else:
            rules = specs_to_rules(payload.get('specs'), self.project)
            if not rules:
                return
            updated.pop('query', None)
            updated['rules'] = rules
        self._save_custom_filter(updated, old_name)
        self._report(f"Filter '{old_name}' saved.")

    def new_highlight_filter(self):
        """Build a filter from scratch - MS Project's New button."""
        self._open_filter_definition()

    def more_highlight_filters(self):
        """
        Open the filter manager: standard and saved filters in one list.

        MS Project's More Filters dialog: Apply filters the grid to the
        matches, Highlight paints them instead, and New/Edit/Copy/Delete
        manage the saved set. The dialog stays open so a filter can be
        tried and swapped without reopening.
        """
        from gantt_app.views.gridfilter import MoreFiltersDialog

        entries = self._more_filters_entries()
        # The filter painting rows is marked selected the way MS Project
        # marks the current one - the row the reader came to manage is the
        # one already on (issue #79).
        active = self._active_highlight
        if active and active.startswith(CUSTOM_FILTER_PREFIX):
            active = active[len(CUSTOM_FILTER_PREFIX):]

        self._more_filters_dialog = MoreFiltersDialog(
            self.winfo_toplevel(), entries,
            callbacks={
                'apply': self._more_filters_apply,
                'highlight': self._more_filters_highlight,
                'new': self.new_highlight_filter,
                'edit': self._more_filters_edit,
                'copy': self._more_filters_copy,
                'delete': self._more_filters_delete,
            },
            selected=active,
            entries_for=self._more_filters_entries)
        logger.info("Opening the filter manager (%d entries)",
                    len(entries))

    def _more_filters_apply(self, key: str):
        """The manager's Apply: filter the grid to the selected rows."""
        if any(e[0] == key for e in self.HIGHLIGHT_FILTERS):
            entry = next(e for e in self.HIGHLIGHT_FILTERS if e[0] == key)
            _k, label, selector = entry
            task_list = getattr(self, 'task_list', None)
            if task_list is None:
                return
            matches = set(selector(self.project))
            task_list.apply_matching_ids(matches)
            self._grid_filters = {}
            self._active_named_filter = None
            self._active_query = None
            self._refresh_toggle_states()
            logger.info("Filter %s applied: %d row(s)", label, len(matches))
            self._report(f"Filter: {label} - {len(matches)} row(s) shown.")
            return
        self.apply_named_filter(key)

    def _more_filters_highlight(self, key: str):
        """The manager's Highlight: paint the selected filter's rows."""
        if any(e[0] == key for e in self.HIGHLIGHT_FILTERS):
            self.apply_highlight(key)
        else:
            self.apply_highlight(f"{CUSTOM_FILTER_PREFIX}{key}")

    def _more_filters_edit(self, name: str):
        """
        The manager's Edit: open the selected saved filter.

        A rules filter opens in the row-grid builder; a query filter opens
        on the Filter window's Advanced tab, where its text is the thing
        being edited - the builder has no rows to show it as.
        """
        definition = self._find_custom_filter(name)
        if definition is None:
            return
        if definition.get('query'):
            self._open_query_editor(definition, old_name=name)
            return
        self._open_filter_definition(definition, old_name=name)

    def _more_filters_copy(self, key: str):
        """
        The manager's Copy: a saved twin of the selected filter.

        A custom entry clones its definition; a built-in copies as the
        rules it is written in under the hood - HIGHLIGHT_FILTER_RULES -
        so 'Late Tasks - Copy' opens in the builder saying what Late Tasks
        says. Either way the clone lands under a free 'X - Copy' name and
        its key is answered back, so the manager can select it (issue
        #79).
        """
        import copy as _copy
        entry = next((e for e in self.HIGHLIGHT_FILTERS
                      if e[0] == key), None)
        if entry is not None:
            rules = self.HIGHLIGHT_FILTER_RULES.get(key)
            if not rules:
                return None
            clone = {'name': '', 'show_in_menu': False,
                     'rules': _copy.deepcopy(rules)}
            base = entry[1]
        else:
            definition = self._find_custom_filter(key)
            if definition is None:
                return None
            clone = _copy.deepcopy(definition)
            base = key
        clone['name'] = self._unique_filter_name(base)
        self._save_custom_filter(clone)
        logger.info("Copied filter %r to %r", key, clone['name'])
        return clone['name']

    def _more_filters_delete(self, name: str):
        """The manager's Delete: take the selected saved filter out."""
        filters = getattr(self.project, 'custom_filters', [])
        remaining = [d for d in filters if d.get('name') != name]
        if len(remaining) == len(filters):
            return
        self.project.custom_filters = remaining
        if self._active_named_filter == name:
            self._active_named_filter = None
            task_list = getattr(self, 'task_list', None)
            if task_list is not None:
                task_list.clear_grid_filters()
        if self._active_highlight == f"{CUSTOM_FILTER_PREFIX}{name}":
            self.clear_highlight()
        if self.on_project_changed:
            self.on_project_changed()
        self._refresh_toggle_states()
        self._reload_more_filters()
        logger.info("Deleted filter %r", name)
        self._report(f"Filter '{name}' deleted.")

    def apply_named_filter(self, name: str):
        """
        Filter the grid to a saved filter's rows.

        The gallery's pick for a custom filter - the same rule as the
        highlight picks: re-picking the one in force turns it off.
        """
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'apply_grid_filters'):
            return
        if self._active_named_filter == name:
            self.clear_grid_filter()
            return
        definition = self._find_custom_filter(name)
        if definition is None:
            return
        if self.project.apply_schedule() and self.on_project_changed:
            self.on_project_changed()
        shown, total = task_list.apply_grid_filters(
            definition=definition,
            variances=getattr(task_list, '_task_variances', None))
        self._active_named_filter = name
        self._grid_filters = {}
        self._active_query = None
        self._refresh_toggle_states()
        logger.info("Named filter %r applied: %d of %d row(s) shown",
                    name, shown, total)
        self._report(f"Filter: {name} - {shown} of {total} rows shown.")

    def open_grid_filter(self):
        """
        Open the window that sets a rule per visible column.

        A second press raises the open window rather than making another.
        The columns offered are the ones on show at the moment it opens -
        a hidden column cannot filter what it does not draw - and the specs
        already in force refill the controls, so the window is the state,
        not a fresh form.
        """
        if self._off_task_view("The column filter"):
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'apply_grid_filters'):
            return
        existing = getattr(self, '_grid_filter_dialog', None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return
            except tk.TclError:
                pass

        from gantt_app.views.gridfilter import (
            COLUMN_KIND, GridFilterDialog, choice_values)

        variances = getattr(task_list, '_task_variances', None)
        context = {'variances': variances or {}}
        columns = ['Task Name'] + [
            c for c in task_list._shown_columns()
            if c in COLUMN_KIND]

        logger.info("Opening the grid filter window")
        self._grid_filter_dialog = GridFilterDialog(
            self.winfo_toplevel(), columns,
            current=getattr(self, '_grid_filters', None) or {},
            values=lambda c: choice_values(self.project, c, context),
            on_apply=self._apply_grid_filters,
            on_clear=self.clear_grid_filter,
            on_save_as=self._save_specs_as_filter,
            project=self.project, variances=variances,
            query=getattr(self, '_active_query', None) or '',
            history=getattr(self, '_query_history', None))

    def _save_specs_as_filter(self, payload: dict):
        """
        Name what the filter window asks and keep it as a saved filter.

        MS Project's AutoFilter Save: the Basic tab's specs become
        definition rules; the Advanced tab's query is saved as the query
        itself - a definition carrying 'query' instead of 'rules'. Either
        way the named filter lists in the menus and the manager from then
        on. A name is only asked for when there is something to save.
        """
        from tkinter import simpledialog

        definition = self._filter_definition_from_payload(payload or {})
        if definition is None:
            return

        name = simpledialog.askstring(
            SAVE_FILTER_LABEL, "Name for this filter:",
            parent=self._grid_filter_dialog or self.winfo_toplevel())
        if not name or not name.strip():
            return
        name = name.strip()
        if self._find_custom_filter(name) is not None:
            messagebox.showinfo(
                SAVE_FILTER_LABEL,
                f"A filter named '{name}' already exists - "
                "edit it from More Filters instead.")
            return
        definition['name'] = name
        error = self._save_custom_filter(definition)
        if error:
            messagebox.showinfo(SAVE_FILTER_LABEL, error,
                                parent=self._grid_filter_dialog
                                or self.winfo_toplevel())
            return
        self._report(f"Filter '{name}' saved.")

    def _filter_definition_from_payload(self, payload: dict):
        """The definition a filter window payload can save, or None."""
        if payload.get('mode') == 'advanced':
            return self._query_filter_definition(payload)
        return self._rules_filter_definition(payload)

    @staticmethod
    def _query_filter_definition(payload: dict):
        """The saved-query definition an Advanced payload describes."""
        from gantt_app.views import filterlang
        query = (payload.get('query') or '').strip()
        if not query:
            messagebox.showinfo(
                SAVE_FILTER_LABEL, "The query box is empty - "
                "write a filter first.")
            return None
        try:
            filterlang.parse_query(query)
        except filterlang.QueryError as error:
            messagebox.showinfo(
                SAVE_FILTER_LABEL,
                f"The query does not parse: {error} "
                f"(position {error.position})")
            return None
        return {'name': '', 'show_in_menu': True, 'query': query}

    def _rules_filter_definition(self, payload: dict):
        """The saved-rules definition a Basic payload describes."""
        from gantt_app.views.gridfilter import specs_to_rules
        rules = specs_to_rules(payload.get('specs'), self.project)
        if not rules:
            messagebox.showinfo(
                SAVE_FILTER_LABEL,
                "There is nothing set to save - give a column a rule "
                "first.")
            return None
        return {'name': '', 'show_in_menu': True, 'rules': rules}

    def _apply_grid_filters(self, payload: dict):
        """What the filter window's Apply asks of the grid."""
        task_list = getattr(self, 'task_list', None)
        if task_list is None:
            return
        payload = payload or {}
        if payload.get('mode') == 'advanced':
            self._apply_query_filter(payload.get('query') or '')
            return
        self._grid_filters = dict(payload.get('specs') or {})
        self._active_named_filter = None
        self._active_query = None
        shown, total = task_list.apply_grid_filters(
            self._grid_filters,
            getattr(task_list, '_task_variances', None))
        self._refresh_toggle_states()
        logger.info("Grid filter applied: %d of %d row(s) shown",
                    shown, total)
        self._report(f"Grid filter: {shown} of {total} rows shown.")

    def _apply_query_filter(self, text: str):
        """Apply the Advanced tab's query to the grid."""
        from gantt_app.views import filterlang

        task_list = getattr(self, 'task_list', None)
        if task_list is None:
            return
        try:
            matches = filterlang.query_matching_ids(
                self.project, text,
                getattr(task_list, '_task_variances', None))
        except filterlang.QueryError as error:
            # The window validates live, so this is a belt over braces:
            # an unparseable query applies nothing and says why.
            logger.info("Grid filter query did not parse: %s", error)
            self._report(f"Filter query error: {error}")
            return
        shown, total = task_list.apply_matching_ids(matches)
        self._grid_filters = {}
        self._active_named_filter = None
        self._active_query = text.strip() or None
        if self._active_query:
            # The history the window offers, most recent first, ten deep.
            self._query_history = [self._active_query] + [
                q for q in self._query_history
                if q != self._active_query]
            del self._query_history[10:]
        self._refresh_toggle_states()
        logger.info("Grid filter query applied: %d of %d row(s) shown",
                    shown, total)
        self._report(f"Grid filter: {shown} of {total} rows shown.")

    def clear_grid_filter(self):
        """Take every column filter off the grid."""
        self._grid_filters = {}
        self._active_named_filter = None
        self._active_query = None
        task_list = getattr(self, 'task_list', None)
        if task_list is not None and hasattr(task_list, 'clear_grid_filters'):
            task_list.clear_grid_filters()
        self._refresh_toggle_states()
        logger.info("Grid filter cleared")
        self._report("Grid filter off.")

    def _refresh_toggle_states(self):
        """
        Repaint the checked ribbon buttons, where they exist to repaint.

        Gallery picks run as callables rather than through _perform, which
        is where the ribbon otherwise refreshes its toggles - a filter
        chosen from the Highlight list would paint rows and leave the
        button unlit without this.
        """
        refresh = getattr(getattr(self, 'icon_toolbar', None),
                          'refresh_checks', None)
        if callable(refresh):
            self.after_idle(refresh)

    def _redraw_critical_chart(self):
        """
        Redraw the chart so its bars take the highlight the list just took.

        The rows the chart is drawn against have not changed - only what
        they mean - so _rows_changed would see nothing to redraw for.
        """
        if self.gantt_chart is not None:
            self.gantt_chart.draw_chart()

    def _report(self, message: str):
        """Say something in the status bar, where there is one."""
        task_list = getattr(self, 'task_list', None)
        say = getattr(task_list, '_say', None)
        if callable(say):
            say(message)
        else:
            logger.info(message)

    def save_project(self):
        """
        Save the plan back to the file it came from.

        DEVELOPMENT NOTES:
        ------------------
        This used to open a file chooser every time, which made it a second
        Save As under a different name: saving twice meant picking the same
        file twice and confirming the overwrite. It writes back to
        current_file_path now and only asks when there is nowhere to write -
        a plan that has never been saved, which is the one case where the
        question is the right one.

        A path chosen by the user - in Save As, or the file the plan
        was opened from - is locked (_file_name_locked). Save always
        writes back to that file and does not rename it. To give the
        plan a different file name, use Save As.
        """
        if not self.current_file_path:
            self.save_project_as()
            return

        self._write_project(self.current_file_path)

    def save_project_as(self):
        """
        Save the plan to a file chosen now, and keep writing there.

        DEVELOPMENT NOTES:
        ------------------
        The chosen path becomes current_file_path, so this is also how a
        plan that has never been saved acquires one - see save_project,
        which hands over to this rather than asking the question twice.

        The box suggests the project name, made file-safe. The chosen
        path is locked: from then on Save writes back to that file and
        does not rename it. If the project title has not been deliberately
        set, the chosen file stem becomes the project name; a custom
        title is left alone so the file name and the display name can
        differ.
        """
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), (ALL_FILES_LABEL, "*.*")],
            title="Save Project As",
            initialfile=f"{_file_name_for(self.project.name)}.json",
        )

        if not file_path:
            logger.info("Save As cancelled")
            return

        file_stem = Path(file_path).stem
        self._file_name_locked = True
        if not self.project.name_was_set:
            self.project.name = file_stem
            logger.info("Adopting the chosen file name %r as the "
                        "project name", self.project.name)
        self.project.file_path = file_path

        self._write_project(file_path)

    def _write_project(self, file_path: str):
        """Write the plan to one path, and remember it if that worked."""
        logger.info("Saving project %r to %s", self.project.name, file_path)
        extra = None
        if self.baseline_manager is not None:
            extra = {"baselines": self.baseline_manager.to_dict()}
        if save_project(self.project, file_path, extra_data=extra):
            self.current_file_path = file_path
            # No success popup (issue #87): the star leaving the title bar
            # is the confirmation a save needs.
            startup_settings = getattr(self.master, 'startup_settings', None)
            if startup_settings is not None:
                logger.info("Recording %s in the recent-projects list", file_path)
                startup_settings.add(file_path, self.project.name)
            if hasattr(self.master, 'mark_clean'):
                self.master.mark_clean()
        else:
            logger.error("Failed to save project to %s", file_path)
            messagebox.showerror("Error", "Failed to save project")

    
    def load_project(self):
        """Open a project from a JSON file chosen by the user."""
        file_path = filedialog.askopenfilename(
            filetypes=[("JSON Files", "*.json"), (ALL_FILES_LABEL, "*.*")],
            title="Open Project"
        )

        if not file_path:
            logger.info("Open project cancelled")
            return

        self.load_project_path(file_path)

    def load_project_path(self, file_path: str):
        """Load a project from a specific JSON file path."""
        logger.info("Loading project from %s", file_path)
        project = load_project(file_path)
        if not project:
            logger.error("Failed to load project from %s", file_path)
            messagebox.showerror("Error", "Failed to load project")
            return
        self._adopt_loaded_project(project, file_path)

    def _adopt_loaded_project(self, project: Project, file_path: str) -> None:
        """Replace the open plan with a project read from disk."""
        # Save writes back here from now on, rather than asking
        self.current_file_path = file_path
        # The file's name is the user's own choice, not one the app derived
        # from the project name - renaming the plan does not move it (#91).
        self._file_name_locked = True
        project.file_path = file_path
        logger.info(IMPORTED_TASKS_MESSAGE, len(project.tasks), file_path)
        # Named calendars are a shared library, not a plan's own: the file's
        # customs are adopted into it so a calendar built in any project is
        # offered to every other (issue #92).
        self._merge_loaded_calendars(project)
        self._take_on_project_fields(project)
        self.project.file_path = file_path

        if self.baseline_manager is not None:
            self._restore_saved_baselines(file_path)

        self._forget_the_previous_plan()

        if self.on_project_changed:
            self.on_project_changed()

        startup_settings = getattr(self.master, 'startup_settings', None)
        if startup_settings is not None:
            logger.info("Recording %s in the recent-projects list", file_path)
            startup_settings.add(file_path, self.project.name)

        if hasattr(self.master, 'mark_clean'):
            self.master.mark_clean()

    def _restore_saved_baselines(self, file_path: str) -> None:
        """Restore baseline slots from a project file when it carries them."""
        try:
            with open(file_path, 'r', encoding='utf-8') as handle:
                data = json.load(handle)
            if isinstance(data, dict) and 'baselines' in data:
                self.baseline_manager.from_dict(data['baselines'])
                logger.info("Restored baseline slots from %s", file_path)
            # A slot's name and colour are preferences, kept centrally rather
            # than per file: they overlay whatever the file carried (#92).
            from gantt_app.views.preferences import (
                apply_baseline_slot_preferences)
            apply_baseline_slot_preferences(self.baseline_manager)
        except Exception:
            logger.exception("Could not restore baselines from %s", file_path)
        self.refresh_menus()
        if self.task_list is not None:
            self.task_list.set_active_baseline(
                self.baseline_manager,
                self.baseline_manager.active_slot_number)
        if self.gantt_chart is not None:
            self.gantt_chart.set_active_baseline(
                self.baseline_manager,
                self.baseline_manager.active_slot_number)

    def _merge_loaded_calendars(self, project: Project):
        """
        Fold a loaded file's named calendars into the shared library.

        The library is the source of truth for an id it already holds - a
        calendar the user renamed or retuned centrally keeps its own rules
        rather than being pulled back by an older file. An id the library
        has never seen is adopted into it and saved, so the file's own
        customs travel with it and outlive it (issue #92). The loaded
        project's registry is then replaced by the library itself.
        """
        library = getattr(self.master, 'calendar_library', None)
        if library is None:
            return
        adopted = [named for named in project.calendars
                   if named.id not in library]
        for named in adopted:
            library.add(named)
        project.calendars = library
        if adopted:
            from gantt_app.views.preferences import save_calendar_library
            save_calendar_library(library)
            logger.info("Adopted %d calendar(s) from the file into the "
                        "shared library", len(adopted))

    def _take_on_project_fields(self, project: Project):
        """
        Make the live project hold everything the loaded one does.

        The project object itself is not swapped - the task list, the chart,
        the undo tracker and the boards all hold the one built at startup -
        so the fields are what move. That is every field to_dict saves, not
        the subset this once was: status date, deadline, direction,
        priority, hours per day, the calendars, the grid layout and the
        custom filters used to be left behind, which is how an opened plan
        read as though half of its settings had never been saved (issue
        #93).
        """
        self.project.name = project.name
        self.project.name_was_set = project.name_was_set
        self.project.tasks = project.tasks
        self.project.deliverables = project.deliverables
        self.project.start_date = project.start_date
        self.project.end_date = project.end_date
        self.project.resource_repository = project.resource_repository
        self.project.calendar = project.calendar
        self.project.calendars = project.calendars
        self.project.calendar_id = project.calendar_id
        self.project.schedule_from = project.schedule_from
        self.project.deadline = project.deadline
        self.project.status_date = project.status_date
        self.project.priority = project.priority
        self.project.hours_per_day = project.hours_per_day
        self.project.hidden_grid_columns = project.hidden_grid_columns
        self.project.grid_column_order = project.grid_column_order
        self.project.custom_filters = _unique_filter_names(
            project.custom_filters,
            getattr(self, 'HIGHLIGHT_FILTERS', Toolbar.HIGHLIGHT_FILTERS))

    def _blank_project(self, name: str):
        """
        Reset the live project to a blank plan, keeping nothing but the name.

        A new or closed-out project used to inherit the previous plan's
        status date, deadline, direction, priority, grid layout and
        calendars - the same partial reset the loader had, mirrored
        (issue #93). The named calendars are the one deliberate exception:
        they are a shared library rather than a plan's own, so a calendar
        built for one project is offered to the next (issue #92).
        """
        fresh = Project(name=name)
        self._take_on_project_fields(fresh)
        library = getattr(self.master, 'calendar_library', None)
        if library is not None:
            self.project.calendars = library

    def new_project(self):
        """Create a new empty project, prompting if there are unsaved changes."""
        logger.info("Creating new project via toolbar")
        if hasattr(self.master, 'check_unsaved_changes'):
            action = self.master.check_unsaved_changes()
            if action == "cancel":
                logger.info("New-project cancelled by user")
                return
            if action == "save" and not self.master.save_project():
                logger.info("New-project cancelled because save failed")
                return

        new_name = tk.simpledialog.askstring(
            NEW_PROJECT_LABEL, "Enter project name:",
            parent=self.master, initialvalue=NEW_PROJECT_LABEL
        )

        if new_name:
            logger.info("New project name set to %r", new_name)
            # A new plan has never been saved, so Save has to ask where -
            # writing it over whatever file the last plan came from is the
            # one thing it must not do
            self.current_file_path = None
            self._file_name_locked = False
            self._blank_project(new_name)
            # A name typed here counts as the user naming the plan (issue
            # #91); only the untouched placeholder still lets a Save As
            # file name become the project name.
            if new_name.strip() != NEW_PROJECT_LABEL:
                self.project.name_was_set = True
            self.project.file_path = None

            self._forget_the_previous_plan()

            if self.on_project_changed:
                self.on_project_changed()

            if hasattr(self.master, 'mark_clean'):
                self.master.mark_clean()
        else:
            logger.info("New-project name dialog cancelled")

    def close_project(self):
        """
        Close the current file, leaving a fresh blank project open.

        DEVELOPMENT NOTES:
        ------------------
        Issue #21: the only way to close a file was to close the window,
        which quit the whole application. File > Close Project now empties the
        current plan back to a blank one - the same reset New Project does,
        without asking for a name - so a planner can put a file down without
        leaving the program. Unsaved work is offered a save first, and Cancel
        there abandons the close.
        """
        logger.info("Closing the current project via toolbar")
        if hasattr(self.master, 'check_unsaved_changes'):
            action = self.master.check_unsaved_changes(
                title="Close Project",
                message=("Do you want to save the current project before "
                         "closing it?"))
            if action == "cancel":
                logger.info("Close-project cancelled by user")
                return
            if action == "save" and not self.master.save_project():
                logger.info("Close-project cancelled because save failed")
                return

        # Save now writes to a fresh file, not the one just closed.
        self.current_file_path = None
        self._file_name_locked = False
        self._blank_project(NEW_PROJECT_LABEL)
        self.project.file_path = None

        self._forget_the_previous_plan()

        if self.on_project_changed:
            self.on_project_changed()

        if hasattr(self.master, 'mark_clean'):
            self.master.mark_clean()

    def _selected_task_ids(self):
        """
        What is selected in the task list, or an empty list.

        DEVELOPMENT NOTES:
        ------------------
        The list is set after this toolbar is built - see set_task_list - so
        every action asking what is selected has to cope with there being no
        list yet rather than assuming one.

        Commands work on the view on top (issue #116), so a selection in
        the hidden task grid answers nothing while another view is up -
        where a command is truly task-only its caller is gated instead of
        reaching here at all.
        """
        if self._off_task_view(None):
            return []
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'get_selected_task_ids'):
            return []
        return list(task_list.get_selected_task_ids() or [])

    def edit_selected_task(self):
        """
        Open the editor for the selected row.

        DEVELOPMENT NOTES:
        ------------------
        The pencil used to open the project title box, which is a different
        thing entirely: a plan has one title and a great many tasks, and the
        icon sitting among the actions that work on a row read as the one
        that edits a row. Renaming the plan is on the Actions menu, where
        the other project-wide settings are.

        One row only. The editor edits a single task, and picking the first
        of several silently would edit something the user did not point at.
        """
        # On the Deliverables tab the pencil edits the deliverable that is
        # selected there, the way the row's own Edit entry does (#116).
        if self._deliverables_on_top() and self.deliverables_board:
            self.deliverables_board.edit_selected()
            return
        if self._off_task_view("Edit"):
            return

        selected = self._selected_task_ids()
        if not selected:
            messagebox.showinfo("Edit Task",
                                "Select the task you want to edit first.")
            return
        if len(selected) > 1:
            messagebox.showinfo(
                "Edit Task",
                "Several tasks are selected. Choose the one to edit.")
            return

        self.task_list.edit_task(selected[0])

    def indent_selected(self):
        """Make the selected rows sub-rows of the row above them."""
        if self._deliverables_on_top() and self.deliverables_board:
            ids = self.deliverables_board.selected_deliverable_ids()
            if ids:
                self.deliverables_board.indent_deliverables(ids)
            return
        if self._off_task_view("Indent"):
            return
        selected = self._selected_task_ids()
        if not selected:
            messagebox.showinfo("Indent",
                                "Select the task or tasks to indent first.")
            return
        self.task_list.indent_task(selected)

    def outdent_selected(self):
        """Move the selected rows out to sit beside their parent."""
        if self._deliverables_on_top() and self.deliverables_board:
            ids = self.deliverables_board.selected_deliverable_ids()
            if ids:
                self.deliverables_board.outdent_deliverables(ids)
            return
        if self._off_task_view("Outdent"):
            return
        selected = self._selected_task_ids()
        if not selected:
            messagebox.showinfo("Outdent",
                                "Select the task or tasks to outdent first.")
            return
        self.task_list.outdent_task(selected)

    def link_selected(self):
        """
        Chain the selected rows Finish-to-Start, top to bottom.

        DEVELOPMENT NOTES:
        ------------------
        The selection is handed over as the task list reports it and put
        into reading order by the plan, not here: which row comes first is a
        fact about where the rows sit, and the plan is what knows that. See
        Project._in_display_order.

        Whether there is enough of a selection to link is the task list's
        answer too. This asked first, and answered in a dialog box, while
        the task list asked again and answered in the status bar - two
        messages for one condition, of which only the dialog was ever
        reachable. The clipboard actions beside these already report in the
        status bar, so that is the one kept.
        """
        if self._off_task_view("Linking"):
            return
        if hasattr(self.task_list, 'link_tasks'):
            self.task_list.link_tasks(self._selected_task_ids())

    def unlink_selected(self):
        """Break the links between the selected rows."""
        if self._off_task_view("Unlinking"):
            return
        if hasattr(self.task_list, 'unlink_tasks'):
            self.task_list.unlink_tasks(self._selected_task_ids())

    def _forget_the_previous_plan(self):
        """
        Let go of everything that belonged to the plan being replaced.

        DEVELOPMENT NOTES:
        ------------------
        Six handlers replace the plan on screen - opening a file, starting a
        new one, and the four importers - and every one of them cleared the
        undo history, for the obvious reason that a history of edits to a
        plan that is no longer open cannot be applied to the one that is.

        The clipboard is the same argument and was not making it. A row cut
        from the previous plan stayed on the clipboard, still marked as cut,
        and the paste that followed looked its ID up in the plan now open -
        where that number belongs to a different task. Cutting a row,
        opening another plan and pasting therefore moved a row the user had
        never touched:

            cut 'A-second' from Plan A, not pasted yet
            loaded Plan B into the same window
            paste at row 001 -> moved 'B-second'

        The clipboard is also pointed at the plan again. Nothing replaces
        the Project object today - these handlers rewrite the one already
        there - but ClipboardManager is a singleton whose __init__ returns
        early the second time round, so the day something does replace it,
        this is the line that stops the clipboard editing a plan nobody can
        see.
        """
        self._clear_plan_history()
        self._clear_plan_view_state()
        self._reset_task_list_plan_state()
        self._close_grid_filter_dialog()

    def _clear_plan_history(self) -> None:
        """Drop undo and clipboard state belonging to the replaced plan."""
        if self.undo_redo_manager:
            self.undo_redo_manager.clear()
            self.update_undo_redo_buttons()

        if self.clipboard_manager:
            self.clipboard_manager.clear()
            self.clipboard_manager.set_project(self.project)

    def _clear_plan_view_state(self) -> None:
        """Drop filters, highlights, sorting and autofilter state."""
        self._active_highlight = None
        self._grid_filters = {}
        self._active_named_filter = None
        self._active_query = None
        autofilter_var = getattr(self, 'autofilter_var', None)
        if autofilter_var is not None:
            autofilter_var.set(False)

    def _reset_task_list_plan_state(self) -> None:
        """Lift every per-plan answer painted onto the task grid."""
        task_list = getattr(self, 'task_list', None)
        if task_list is None:
            return
        for method_name in ('clear_highlight', 'clear_critical_path_rows',
                            'clear_grid_filters', 'clear_sort'):
            method = getattr(task_list, method_name, None)
            if callable(method):
                method()
        set_autofilter = getattr(task_list, 'set_autofilter', None)
        if callable(set_autofilter):
            set_autofilter(False)

    def _close_grid_filter_dialog(self) -> None:
        """Close the filter window belonging to the replaced plan."""
        dialog = getattr(self, '_grid_filter_dialog', None)
        if dialog is None:
            return
        try:
            if dialog.winfo_exists():
                dialog.destroy()
        except tk.TclError:
            pass
        self._grid_filter_dialog = None

    def import_gan(self):
        """Import a GanttProject (.gan) file."""
        # Ask for file path
        file_path = filedialog.askopenfilename(
            filetypes=[("GanttProject Files", "*.gan"), (ALL_FILES_LABEL, "*.*")],
            title="Import GAN File"
        )
        
        if not file_path:
            logger.info("GAN import cancelled")
            return
        
        # Import GAN file
        project = import_gan_file(file_path)
        if project:
            # Replace current project
            project.renumber_task_ids()
            logger.info(IMPORTED_TASKS_MESSAGE, len(project.tasks), file_path)
            self._merge_loaded_calendars(project)
            self._take_on_project_fields(project)

            self._forget_the_previous_plan()

            if self.on_project_changed:
                self.on_project_changed()

            messagebox.showinfo("Success", f"Imported {len(project.tasks)} tasks from GAN file")
        else:
            messagebox.showerror("Error", "Failed to import GAN file")
    
    def import_mpp(self):
        """
        Import a Microsoft Project file.

        DEVELOPMENT NOTES:
        ------------------
        Both Microsoft formats are offered, because somebody choosing this
        does not necessarily know which one they have. MSPDI XML and the
        binary .mpp of Project 2010 on are both read in full - see
        mpp_importer and mpp14_reader.

        An .mpp the binary reader cannot take - older, protected, or
        damaged - is answered with the step that still turns it into a
        file this application can read. That case gets showinfo rather
        than showerror: the file is intact, the user did nothing wrong,
        and there is a short way forward.
        """
        file_path = filedialog.askopenfilename(
            filetypes=[("Microsoft Project Files", "*.xml *.mpp"),
                       ("MS Project XML", "*.xml"),
                       ("MS Project Binary", "*.mpp"),
                       (ALL_FILES_LABEL, "*.*")],
            title="Import MS Project File"
        )

        if not file_path:
            logger.info("MS Project import cancelled")
            return

        project = import_mpp_file(file_path)
        if project is None and is_binary_mpp(file_path):
            # An .mpp that could not be read - older than Project 2010,
            # protected, or damaged. Saving it as XML still opens it, so
            # that answer gets a showinfo rather than an error dialog.
            logger.info("Could not read the binary .mpp: %s", file_path)
            messagebox.showinfo("Save it as XML instead",
                                BINARY_MPP_MESSAGE)
            return
        if project:
            # Replace current project
            project.renumber_task_ids()
            logger.info(IMPORTED_TASKS_MESSAGE, len(project.tasks), file_path)
            self._merge_loaded_calendars(project)
            self._take_on_project_fields(project)

            self._forget_the_previous_plan()

            if self.on_project_changed:
                self.on_project_changed()

            messagebox.showinfo(
                "Success",
                f"Imported {len(project.tasks)} tasks from the MS Project file"
            )
        else:
            messagebox.showerror(
                "Error",
                "Failed to import the MS Project file.\n\n"
                "See the Log window for details."
            )
    
    def import_mermaid(self):
        """Import a Mermaid (.mmd or .mermaid) file."""
        # Ask for file path
        file_path = filedialog.askopenfilename(
            filetypes=[("Mermaid Files", "*.mmd;*.mermaid"), (ALL_FILES_LABEL, "*.*")],
            title="Import Mermaid File"
        )
        
        if not file_path:
            logger.info("Mermaid import cancelled")
            return
        
        # Import Mermaid file
        project = import_mermaid_file(file_path)
        if project:
            # Replace current project
            project.renumber_task_ids()
            logger.info(IMPORTED_TASKS_MESSAGE, len(project.tasks), file_path)
            self._merge_loaded_calendars(project)
            self._take_on_project_fields(project)

            self._forget_the_previous_plan()

            if self.on_project_changed:
                self.on_project_changed()

            messagebox.showinfo("Success", f"Imported {len(project.tasks)} tasks from Mermaid file")
        else:
            messagebox.showerror("Error", "Failed to import Mermaid file")
    
    def import_xlsx(self):
        """Import an Excel (.xlsx) project plan."""
        # Ask for file path
        file_path = filedialog.askopenfilename(
            filetypes=[("Excel Files", "*.xlsx;*.xlsm"), (ALL_FILES_LABEL, "*.*")],
            title="Import XLSX File"
        )

        if not file_path:
            logger.info("XLSX import cancelled")
            return

        # Import XLSX file
        project = import_xlsx_file(file_path)
        if project:
            # Replace current project
            project.renumber_task_ids()
            logger.info(IMPORTED_TASKS_MESSAGE, len(project.tasks), file_path)
            self._merge_loaded_calendars(project)
            self._take_on_project_fields(project)

            self._forget_the_previous_plan()

            if self.on_project_changed:
                self.on_project_changed()

            messagebox.showinfo("Success", f"Imported {len(project.tasks)} tasks from XLSX file")
        else:
            messagebox.showerror(
                "Error",
                "Failed to import XLSX file.\n\n"
                "Check that openpyxl is installed and that the sheet has a "
                "header row naming a task column plus a start date or duration."
            )

    def export_gan(self):
        """Export the current project to a GanttProject (.gan) file."""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".gan",
            filetypes=[("GanttProject Files", "*.gan"), (ALL_FILES_LABEL, "*.*")],
            title="Export Project to GAN"
        )

        if not file_path:
            logger.info("GAN export cancelled")
            return

        logger.info("Exporting the project to GAN: %s", file_path)
        if export_project_to_gan(self.project, file_path):
            messagebox.showinfo("Success", "Project exported to GAN successfully!")
        else:
            messagebox.showerror(
                "Error",
                "Failed to export project to GAN.\n\n"
                "See the Log window for details."
            )

    def export_msproject(self):
        """
        Export the current project to a Microsoft Project (MSPDI) file.

        DEVELOPMENT NOTES:
        ------------------
        The extension is .xml rather than .mpp, and the dialog says so: .mpp
        is an undocumented binary format that only Project itself writes, and
        offering it here would produce a file Project refuses to open. MSPDI
        is Microsoft's own published interchange XML and Project opens it
        directly - so the success message names it, rather than leaving
        somebody looking for the .mpp they thought they asked for.
        """
        file_path = filedialog.asksaveasfilename(
            defaultextension=".xml",
            filetypes=[("MS Project XML Files", "*.xml"), (ALL_FILES_LABEL, "*.*")],
            title="Export Project to MS Project XML"
        )

        if not file_path:
            logger.info("MS Project export cancelled")
            return

        logger.info("Exporting the project to MS Project XML: %s", file_path)
        if export_project_to_msproject(self.project, file_path):
            messagebox.showinfo(
                "Success",
                "Project exported to Microsoft Project XML.\n\n"
                "Open it in MS Project with File > Open; the dates are held "
                "by Start No Earlier Than constraints, so nothing moves "
                "unless you move it."
            )
        else:
            messagebox.showerror(
                "Error",
                "Failed to export project to MS Project XML.\n\n"
                "See the Log window for details."
            )

    def export_mermaid(self):
        """Export the current project to a Mermaid (.mmd) file."""
        # Text size, theme and where to save are asked on the export sheet
        # first; the file is written from there.
        from gantt_app.views.mermaidexport import export_mermaid_dialog
        export_mermaid_dialog(self.winfo_toplevel(), self.project,
                              gantt_chart=self.gantt_chart)
    
    def export_svg(self):
        """Export the Gantt chart to a scalable SVG file."""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".svg",
            filetypes=[("SVG Files", "*.svg"), (ALL_FILES_LABEL, "*.*")],
            title="Export Gantt Chart to SVG"
        )

        if not file_path:
            logger.info("SVG export cancelled")
            return

        from gantt_app.utils.image_export import export_gantt_to_svg

        logger.info("Exporting the Gantt chart to SVG: %s", file_path)
        settings = self.gantt_chart._figure_settings() if self.gantt_chart else None
        if export_gantt_to_svg(self.project, file_path, settings=settings):
            messagebox.showinfo("Success", "Gantt chart exported to SVG successfully!")
        else:
            messagebox.showerror(
                "Error",
                "Failed to export the Gantt chart to SVG.\n\n"
                "See the Log window for details."
            )

    def export_png(self):
        """Export the Gantt chart to a PNG file."""
        if self.gantt_chart is None:
            messagebox.showerror("Error", GANTT_EXPORT_UNAVAILABLE_MESSAGE)
            return
        
        # Ask for file path
        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[(PNG_FILES_LABEL, PNG_FILE_PATTERN), (ALL_FILES_LABEL, "*.*")],
            title="Export Gantt Chart to PNG"
        )
        
        if not file_path:
            logger.info("PNG export cancelled")
            return
        
        logger.info("Exporting the Gantt chart to PNG: %s", file_path)
        if self.gantt_chart.export_to_png(file_path):
            messagebox.showinfo("Success", "Gantt chart exported to PNG successfully!")
        else:
            self._report_static_export_failure("PNG")
    
    def export_pdf(self):
        """Export the Gantt chart to a PDF file."""
        if self.gantt_chart is None:
            messagebox.showerror("Error", GANTT_EXPORT_UNAVAILABLE_MESSAGE)
            return
        
        # Ask for file path
        file_path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[(PDF_FILES_LABEL, PDF_FILE_PATTERN), (ALL_FILES_LABEL, "*.*")],
            title="Export Gantt Chart to PDF"
        )
        
        if not file_path:
            logger.info("PDF export cancelled")
            return
        
        logger.info("Exporting the Gantt chart to PDF: %s", file_path)
        if self.gantt_chart.export_to_pdf(file_path):
            messagebox.showinfo("Success", "Gantt chart exported to PDF successfully!")
        else:
            self._report_static_export_failure("PDF")

    def _report_static_export_failure(self, image_format: str):
        """
        Explain why a PNG or PDF export did not produce a file.

        DEVELOPMENT NOTES:
        ------------------
        This used to import NO_BROWSER_MESSAGE, a constant describing how to
        install a browser for Kaleido. Kaleido went away when exports moved to
        Pillow and the constant went with it, so this function - the one that
        runs when an export fails - raised ImportError and replaced the error
        dialog with a crash.

        Rendering is now Pillow only, so the sole way it can be unavailable is
        Pillow itself missing, which cannot happen in a packaged build.
        """
        from gantt_app.utils.image_export import static_export_available

        if not static_export_available():
            logger.warning("%s export unavailable: Pillow is missing",
                           image_format)
            messagebox.showwarning(
                f"{image_format} Export Unavailable",
                "Image export needs the Pillow library, which is not "
                "available.\n\nExport the chart as HTML instead."
            )
            return

        messagebox.showerror(
            "Error",
            f"Failed to export the Gantt chart to {image_format}.\n\n"
            "See the Log window for details."
        )

    def export_html(self):
        """Export the Gantt chart to a standalone interactive HTML file."""
        if self.gantt_chart is None:
            messagebox.showerror("Error", GANTT_EXPORT_UNAVAILABLE_MESSAGE)
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML Files", "*.html"), (ALL_FILES_LABEL, "*.*")],
            title="Export Gantt Chart to HTML"
        )

        if not file_path:
            logger.info("HTML export cancelled")
            return

        from gantt_app.utils.image_export import export_gantt_to_html

        logger.info("Exporting the Gantt chart to HTML: %s", file_path)
        if export_gantt_to_html(self.project, file_path,
                                settings=self.gantt_chart._figure_settings()):
            messagebox.showinfo(
                "Success",
                "Gantt chart exported to HTML.\n\n"
                "The file is self-contained and stays interactive offline."
            )
        else:
            messagebox.showerror(
                "Error",
                "Failed to export the Gantt chart to HTML.\n\n"
                "See the Log window for details."
            )
    
    def export_xlsx(self):
        """Export the project to an Excel XLSX file."""
        # Ask for file path
        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx"), (ALL_FILES_LABEL, "*.*")],
            title="Export Project to XLSX"
        )
        
        if not file_path:
            logger.info("XLSX export cancelled")
            return
        
        # Export project to XLSX
        if export_project_to_xlsx(self.project, file_path):
            messagebox.showinfo("Success", "Project exported to XLSX successfully!")
        else:
            messagebox.showerror(
                "Error",
                "Failed to export project to XLSX.\n\n"
                "Check that openpyxl is installed."
            )

    # -- the boards' own exports (issues #66, #83) ------------------------------

    def _board_choices(self):
        """
        What the dashboard and timeline are showing, for their exports.

        The live frames answer when they are built; before the first ask
        the saved settings answer instead, so an export before the view
        has ever been opened still matches what it would have shown.
        """
        from gantt_app.views import preferences

        saved = {}
        try:
            saved = preferences._read_settings() or {}
        except Exception:
            pass

        if self.dashboard_frame is not None:
            enabled = list(self.dashboard_frame.enabled)
            maximized = self.dashboard_frame.maximized
        else:
            enabled = saved.get('dashboard_panels')
            maximized = None
        timeline = getattr(self, 'timeline_frame', None)
        if timeline is not None:
            style = timeline.style_id
        else:
            style = saved.get('timeline_style', 'lanes')
        return enabled, maximized, style

    def _export_board(self, board_name, extension, filetypes, exporter,
                      *extra):
        """
        The shared save-and-write for the four board exports: ask where,
        hand the drawing the same palette the screen is using, say how
        it went.
        """
        file_path = filedialog.asksaveasfilename(
            defaultextension=extension, filetypes=filetypes,
            title=f"Export {board_name} to {extension[1:].upper()}")
        if not file_path:
            logger.info("%s export cancelled", board_name)
            return

        palette = theme.view_palette()
        logger.info("Exporting the %s to %s", board_name, file_path)
        if exporter(self.project, file_path, *extra, palette=palette):
            messagebox.showinfo(
                "Success",
                f"{board_name} exported to "
                f"{extension[1:].upper()} successfully!")
        else:
            messagebox.showerror(
                "Error",
                f"Failed to export the {board_name} to "
                f"{extension[1:].upper()}.\n\n"
                "See the Log window for details.")

    def export_dashboard_png(self):
        """The dashboard as a PNG - the panels it is showing (#66)."""
        from gantt_app.utils.image_export import export_dashboard_to_png
        enabled, maximized, _style = self._board_choices()
        self._export_board(
            "dashboard", ".png",
            [(PNG_FILES_LABEL, PNG_FILE_PATTERN), (ALL_FILES_LABEL, "*.*")],
            export_dashboard_to_png, enabled, maximized)

    def export_dashboard_pdf(self):
        """The dashboard as a PDF - the panels it is showing (#66)."""
        from gantt_app.utils.image_export import export_dashboard_to_pdf
        enabled, maximized, _style = self._board_choices()
        self._export_board(
            "dashboard", ".pdf",
            [(PDF_FILES_LABEL, PDF_FILE_PATTERN), (ALL_FILES_LABEL, "*.*")],
            export_dashboard_to_pdf, enabled, maximized)

    def export_timeline_png(self):
        """The timeline as a PNG, in the style its picker shows (#83)."""
        from gantt_app.utils.image_export import export_timeline_to_png
        _enabled, _maximized, style = self._board_choices()
        self._export_board(
            "timeline", ".png",
            [(PNG_FILES_LABEL, PNG_FILE_PATTERN), (ALL_FILES_LABEL, "*.*")],
            export_timeline_to_png, style)

    def export_timeline_pdf(self):
        """The timeline as a PDF, in the style its picker shows (#83)."""
        from gantt_app.utils.image_export import export_timeline_to_pdf
        _enabled, _maximized, style = self._board_choices()
        self._export_board(
            "timeline", ".pdf",
            [(PDF_FILES_LABEL, PDF_FILE_PATTERN), (ALL_FILES_LABEL, "*.*")],
            export_timeline_to_pdf, style)

    def set_gantt_chart(self, gantt_chart):
        """Set the Gantt chart reference for export functionality."""
        self.gantt_chart = gantt_chart
    
    def set_dashboard(self, dashboard_frame):
        """Set the dashboard frame reference for chart switching."""
        self.dashboard_frame = dashboard_frame

    def set_timeline(self, timeline_frame):
        """Set the timeline frame reference for chart switching."""
        self.timeline_frame = timeline_frame

    def set_timeline_factory(self, factory):
        """
        How to build the timeline the first time it is asked for.

        PARAMETERS:
        -----------
        factory : callable
            Called with no arguments, returns the timeline frame. The
            same lazy pattern the dashboard uses: the view is a panel
            most readers never open, so it is made on first ask (issue
            #83).
        """
        self._timeline_factory = factory

    def set_content_panes(self, content_panes):
        """Set the content panes reference for chart switching."""
        self.content_panes = content_panes

    def set_dashboard_factory(self, factory):
        """
        How to build the dashboard the first time it is asked for.

        PARAMETERS:
        -----------
        factory : callable
            Called with no arguments, returns the dashboard frame.

        DEVELOPMENT NOTES:
        ------------------
        The dashboard is not built at startup. It is a panel most readers
        never open, and building it costs a canvas and a pass over the plan
        - so it is made the first time somebody chooses it and kept after
        that. A setter rather than an attribute assigned from outside: the
        application used to reach in and write the callable onto the
        toolbar directly, past the two setters sitting right beside it.
        """
        self._dashboard_factory = factory

    def _showing(self, widget) -> bool:
        """
        Whether a widget is one of the panes on show.

        DEVELOPMENT NOTES:
        ------------------
        panes() answers with Tk pathnames - strings - not widgets, so
        comparing one against a widget is False however many panes are up.
        Switching to the dashboard therefore never removed the chart and
        never found the dashboard already there: it left the chart where it
        was and added a third pane beside it, and switching back did
        nothing at all.
        """
        if self.content_panes is None or widget is None:
            return False
        try:
            return str(widget) in self.content_panes.panes()
        except tk.TclError:
            return False

    def _hide_pane(self, widget):
        """Take a pane off the paned window, if it is on it."""
        if not self._showing(widget):
            return
        try:
            self.content_panes.forget(widget)
        except tk.TclError:
            logger.debug("Could not take %s off the panes", widget)

    def show_gantt_chart(self):
        """
        Put the Gantt chart back in the right-hand pane.

        The chart is what the window opens on; this is the way back from
        the dashboard rather than a thing the reader has to choose first.
        """
        if self._off_task_view("The chart views"):
            return
        if self.content_panes is None or self.gantt_chart is None:
            return

        self._hide_pane(self.dashboard_frame)
        self._hide_pane(getattr(self, 'timeline_frame', None))
        if not self._showing(self.gantt_chart):
            self.content_panes.add(self.gantt_chart, weight=3)
            logger.info("Showing the Gantt chart")
        self.grid_view_only_var.set(False)

    def show_dashboard(self):
        """
        Bring the Dashboard footer view to the top (issue #122).

        DEVELOPMENT NOTES:
        ------------------
        The dashboard is a view of its own now - a fourth footer tab
        beside Task Planning, Resource Planning and Deliverables - not a
        picture standing in for the chart in the right-hand pane. The
        window owns the lift, so the ribbon entry, the View > Charts menu
        item and the footer tab all land in the same place.

        It is reachable from any view: unlike the chart commands it is
        not a task-list command aimed at a hidden grid, so the
        _off_task_view gate does not apply.
        """
        show = getattr(getattr(self, 'master', None), '_show_view', None)
        if callable(show):
            show("Dashboard")
            return
        # A toolbar built on its own has no window to switch - nothing
        # to answer with but the quiet log.
        logger.debug("No view host to show the dashboard in")

    def show_timeline(self):
        """
        Put the timeline in the right-hand pane instead of the chart.

        The third of the chart views (issue #83): the rows whose Show in
        timeline switch is on, drawn in whichever style the view's own
        picker last chose. Built the first time it is asked for, like
        the dashboard.
        """
        if self._off_task_view("The timeline"):
            return
        if self.content_panes is None:
            return

        if self.timeline_frame is None:
            factory = getattr(self, '_timeline_factory', None)
            if factory is None:
                logger.debug("No timeline to show")
                return
            self.timeline_frame = factory()
            if self.timeline_frame is None:
                return

        self._hide_pane(self.gantt_chart)
        self._hide_pane(self.dashboard_frame)
        if not self._showing(self.timeline_frame):
            self.content_panes.add(self.timeline_frame, weight=3)
            logger.info("Showing the timeline")

        self.timeline_frame.refresh()
        self.grid_view_only_var.set(False)

    def toggle_grid_view_only(self, _state=None):
        """
        Show only the task list, or restore the Gantt chart.

        A press with no state - the ribbon button's kind - toggles against
        what is on screen: grid-only is on when neither the chart nor the
        dashboard is showing. The old menu path passed the checkbutton's
        new value as _state, which is why the var is synced rather than
        read: nothing else sets it, and the ribbon's pressed look reads it.
        """
        if self._off_task_view("Grid view only"):
            return
        if self.content_panes is None or self.gantt_chart is None:
            return
        if _state is not None:
            enabled = bool(_state)
        else:
            enabled = self._showing(self.gantt_chart) or \
                self._showing(self.dashboard_frame) or \
                self._showing(getattr(self, 'timeline_frame', None))
        if enabled:
            self._hide_pane(self.gantt_chart)
            self._hide_pane(self.dashboard_frame)
            self._hide_pane(getattr(self, 'timeline_frame', None))
            self.grid_view_only_var.set(True)
            logger.info("Grid view only enabled")
        else:
            self.show_gantt_chart()
            logger.info("Grid view only disabled")

    def open_sort_dialog(self):
        """
        The View menu's Sort By: up to three levels over the columns.

        MS Project's Sort By dialog (issue #45) - each level a field and
        a direction, applied inside every level of the outline so the
        hierarchy itself never moves. A heading click answers the
        one-level question without the dialog (issue #46).
        """
        if self._off_task_view("Sorting"):
            return

        from gantt_app.views.gridsort import SortDialog

        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'set_sort_keys'):
            return
        SortDialog(
            self.winfo_toplevel(),
            columns=task_list._sortable_columns(),
            current=list(getattr(task_list, '_sort_keys', None) or []),
            on_apply=self._apply_sort_keys)
        logger.info("Opening the sort dialog")

    def _apply_sort_keys(self, keys):
        """The dialog's answer, handed to the list and reported."""
        task_list = getattr(self, 'task_list', None)
        if task_list is None:
            return
        task_list.set_sort_keys(keys)
        if keys:
            words = ", ".join(
                f"{column} {'ascending' if direction == 'asc' else 'descending'}"
                for column, direction in keys)
            self._report(f"Sorted by {words}.")
        else:
            self._report("Sort cleared; rows are in plan order.")

    def toggle_autofilter(self, _state=None):
        """
        View > AutoFilter: show or hide the column heading dropdowns
        (issue #81). The var is synced rather than read, the same way
        toggle_grid_view_only answers both menu and button presses.
        """
        if self._off_task_view("AutoFilter"):
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'set_autofilter'):
            return
        on = bool(_state) if _state is not None \
            else not getattr(task_list, '_autofilter_on', False)
        self.autofilter_var.set(on)
        task_list.set_autofilter(on)
        self._report(
            "AutoFilter on - column headings now open a sort and "
            "filter dropdown." if on else
            "AutoFilter off - heading clicks sort the column.")

    def show_indent_tasks(self):
        """
        View > Show Indent Tasks: open the selected rows' folded
        branches, every level of them (issue #113).
        """
        if self._off_task_view("Show Indent Tasks"):
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'show_indent_tasks'):
            return
        if not task_list.get_selected_task_ids():
            self._report("Select the task whose indented rows to show.")
            return
        opened = task_list.show_indent_tasks()
        self._report(
            "Indented rows are all on show."
            if opened else "Nothing folded away under the selection.")

    def hide_indent_tasks(self):
        """
        View > Hide Indent Tasks: fold the selected rows' indented
        children away (issue #113).
        """
        if self._off_task_view("Hide Indent Tasks"):
            return
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'hide_indent_tasks'):
            return
        if not task_list.get_selected_task_ids():
            self._report("Select the task whose indented rows to hide.")
            return
        folded = task_list.hide_indent_tasks()
        self._report(
            "Indented rows folded away."
            if folded else "No indented rows to hide under the selection.")

    def set_resource_board(self, board) -> None:
        """The Resource Planning view the Usage Grid toggle switches."""
        self.resource_board = board

    def set_deliverables_board(self, board) -> None:
        """The Deliverables view the clipboard and Reports act on."""
        self.deliverables_board = board

    def _deliverables_on_top(self) -> bool:
        """Whether the footer's Deliverables tab is the front view."""
        return getattr(getattr(self, 'master', None), '_active_view',
                       '') == 'Deliverables'

    def _front_view(self) -> str:
        """
        Which footer-tab view is on top.

        Task Planning when the toolbar's master does not carry the
        answer - a toolbar built on its own, as the tests do, behaves
        exactly as it did before the views had contexts (issue #116).
        """
        return getattr(getattr(self, 'master', None), '_active_view',
                       'Task Planning')

    def _task_planning_on_top(self) -> bool:
        """Whether a task-grid command would land where it is aimed."""
        return self._front_view() == 'Task Planning'

    def _say(self, message: str):
        """
        A line for the status bar, whichever view owns it now.

        _report goes through the task list, whose status lines are held
        back while another view is on top - a "not here" note for a
        command aimed at the view showing has to go to the window's own
        bar instead.
        """
        show = getattr(getattr(self, 'master', None), '_show_status', None)
        if callable(show):
            show(message)
        else:
            self._report(message)

    def _off_task_view(self, what: Optional[str]) -> bool:
        """
        Whether a task-grid command was aimed at a view it cannot reach.

        The command answers in the status bar rather than silently doing
        nothing, so a menu pick or a shortcut that is not greyed out still
        says why nothing happened (issue #116).
        """
        if self._task_planning_on_top():
            return False
        if what:
            self._say(f"{what} belongs to the Task Planning view.")
        return True

    def open_deliverable_reports(self):
        """Open the deliverable reports panel - the ribbon's entry point."""
        if self.deliverables_board is not None:
            self.deliverables_board.open_reports()

    def set_view_context(self, view_name: str) -> None:
        """
        Tell the ribbon which footer-tab view is on top.

        The Resources group on the View page is only offered while
        Resource Planning is showing; the other tabs leave it hidden.
        The formatting and progress controls follow the same rule -
        off the task view they have no selection to act on (issue #116).
        """
        context = getattr(self.icon_toolbar, 'set_view_context', None)
        if callable(context):
            context(view_name)
        self.refresh_style_bar()

    def toggle_resource_grid(self, _state=None):
        """
        Swap the Resource Planning tab between the matrix and the grid.

        A press with no state - the ribbon button's kind - toggles
        against what the board is showing; the var is what the button's
        pressed look reads, so it is synced rather than read.
        """
        board = getattr(self, 'resource_board', None)
        if board is None:
            return
        if _state is not None:
            grid = bool(_state)
        else:
            grid = getattr(board, '_mode', 'matrix') != 'grid'
        board.set_mode('grid' if grid else 'matrix')
        self.resource_grid_var.set(grid)
        logger.info("Resource usage grid %s",
                    "enabled" if grid else "disabled")

    def preview_leveling(self):
        """
        Open the levelling preview: what a run would move, before it does.

        The window runs the engine on a scratch copy of the plan; its
        Apply hands back here so the same run lands on the real plan
        inside one undoable command.
        """
        from gantt_app.views.leveling import show_leveling_preview
        window = show_leveling_preview(
            self.winfo_toplevel(), self.project,
            apply_callback=lambda _plan: self._apply_leveling())
        if window is None:
            self._report("Could not open the levelling preview")
        else:
            logger.info("Levelling preview opened")

    def level_all(self):
        """Level the whole plan now - the preview's Apply, no window."""
        self._apply_leveling()

    def _apply_leveling(self):
        """
        Run the levelling engine on the live plan, as one undoable step.

        The whole run - every delay it makes and every successor the
        reschedule drags - sits inside a single snapshot command, so Undo
        takes the run back at once rather than a task at a time. Without
        a tracker (a toolbar built on its own, as the tests do) the same
        engine still runs; it just is not recorded.
        """
        from gantt_app.core.leveling import level_resources

        done = {}
        def run():
            plan = level_resources(self.project)
            done['plan'] = plan
            return bool(plan.moves)

        tracker = getattr(getattr(self, 'task_list', None),
                          'project_tracker', None)
        if tracker is not None:
            tracker.run_as_command(run, "Level Resources")
        else:
            run()

        plan = done.get('plan')
        if plan is None:
            return
        if plan.moves and self.on_project_changed:
            self.on_project_changed()
        self.update_undo_redo_buttons()
        if not plan.overallocations_found:
            self._report("No resource is overallocated - nothing to level")
        else:
            self._report(
                f"Levelling moved {len(plan.moves)} task(s)"
                + (f"; {len(plan.unresolved)} day(s) still over"
                   if plan.unresolved else "")
                + ("; the finish slipped" if plan.finish_slipped else ""))
        logger.info("Levelling applied: %s move(s), %s unresolved",
                    len(plan.moves), len(plan.unresolved))

    def update_project(self):
        """
        Open the Update Project window (issue #89).

        The window asks which date uncompleted work resumes on - the
        status date is the default - and OK comes back through
        _apply_update_project, where the move runs as one undoable step.
        """
        from gantt_app.views.updateproject import UpdateProjectDialog
        logger.info("Opening the Update Project window")
        UpdateProjectDialog(
            self.winfo_toplevel(), self.project,
            on_update=self._apply_update_project)

    def _apply_update_project(self, after):
        """
        Reschedule uncompleted work to start after the given date.

        The whole run - every row the move shifts and every successor the
        reschedule drags - sits inside a single snapshot command, so Undo
        takes it back at once rather than a task at a time. Without a
        tracker (a toolbar built on its own, as the tests do) the same
        move still runs; it just is not recorded.
        """
        moved = {}
        def run():
            moved['n'] = self.project.reschedule_uncompleted_work(after)
            return moved['n'] > 0

        tracker = getattr(getattr(self, 'task_list', None),
                          'project_tracker', None)
        if tracker is not None:
            tracker.run_as_command(run, "Update Project")
        else:
            run()

        count = moved.get('n', 0)
        if not count:
            self._report(
                "No uncompleted work sits before "
                f"{after:%d %b %Y} - nothing to reschedule")
            return
        if self.on_project_changed:
            self.on_project_changed()
        self.update_undo_redo_buttons()
        self._report(
            f"Rescheduled {count} row(s) of uncompleted work to start on "
            f"or after {after:%d %b %Y}")
        logger.info("Update Project moved %d row(s) behind %s",
                    count, after.date())

    def set_undo_redo_manager(self, manager: UndoRedoManager):
        """Set the undo/redo manager."""
        self.undo_redo_manager = manager
        self.update_undo_redo_buttons()
    
    def update_undo_redo_buttons(self):
        """Update the state of undo and redo buttons."""
        if self.undo_redo_manager:
            # Update button states if they exist (they may be in dropdown menus now)
            if hasattr(self, 'undo_btn') and self.undo_btn:
                self.undo_btn.configure(state=tk.NORMAL if self.undo_redo_manager.can_undo() else tk.DISABLED)
            if hasattr(self, 'redo_btn') and self.redo_btn:
                self.redo_btn.configure(state=tk.NORMAL if self.undo_redo_manager.can_redo() else tk.DISABLED)
    
    def undo(self, _event=None):
        """Undo the last action."""
        if self.undo_redo_manager and self.undo_redo_manager.can_undo():
            if self.undo_redo_manager.undo():
                logger.info("Undo")
                self.update_undo_redo_buttons()
                if self.on_project_changed:
                    self.on_project_changed()

    def redo(self, _event=None):
        """Redo the last undone action."""
        if self.undo_redo_manager and self.undo_redo_manager.can_redo():
            if self.undo_redo_manager.redo():
                logger.info("Redo")
                self.update_undo_redo_buttons()
                if self.on_project_changed:
                    self.on_project_changed()
    
    def _set_theme_mode(self, mode: str):
        """
        Put the application into one of the three theme modes.

        The appearance controls moved to Settings > System UI (see
        SettingsWindow), but these named methods stay as the toolbar's theme
        API - the day/night button and the tests reach the ThemeController
        through them.
        """
        if self.theme_controller is None:
            return
        self.theme_controller.set_mode(mode)

    def use_system_theme(self):
        """Follow the system's light/dark setting."""
        self._set_theme_mode(theme.MODE_SYSTEM)

    def use_light_theme(self):
        """Always day (light)."""
        self._set_theme_mode(theme.MODE_LIGHT)

    def use_dark_theme(self):
        """Always night (dark)."""
        self._set_theme_mode(theme.MODE_DARK)

    def show_help(self):
        """
        Open the user guide, the same window the ? on the icon bar opens.

        One window, kept as one instance, so reaching it from the menu while
        it is already open raises the copy that is there rather than stacking
        a second one - see ReferenceWindow.show.
        """
        from gantt_app.help.userguide import show_user_guide

        logger.info("Opening the user guide")
        show_user_guide(self.winfo_toplevel())

    def show_about(self):
        """
        Open the About PySimplePMT window: logo, version, author and licence.

        One window, kept as one instance, so reaching it again while it is
        open raises the copy that is there rather than stacking a second -
        see AboutWindow.show.
        """
        from gantt_app.views.aboutwindow import show_about

        logger.info("Opening the About PySimplePMT window")
        show_about(self.winfo_toplevel())

    def show_changelog(self):
        """
        Open the Changelog, read the same way as the Help guide.

        One window, kept as one instance, so reaching it again raises the
        copy that is open rather than stacking a second - see
        ChangelogWindow.
        """
        from gantt_app.help.changelog import show_changelog

        logger.info("Opening the Changelog window")
        show_changelog(self.winfo_toplevel())

    def toggle_theme(self):
        """
        Flip between day and night, taking manual control.

        Kept as a method because the Log row's theme button and any caller
        that predates the View submenu still reach for it by name.
        """
        if self.theme_controller is None:
            return
        self.theme_controller.toggle()
    
    def open_resource_settings(self):
        """Open the Resource Information window (resources, teams, materials, costs)."""
        from gantt_app.views.resourcesettings import ResourceSettingsWindow

        logger.info("Opening Resource Information")
        ResourceSettingsWindow(
            self.winfo_toplevel(), self.project.resource_repository,
            active_project_ids=[self.project.name],
            on_save=self.save_project,
            # The pool moves while the window is still open - the views
            # behind it, the Resource Planner above all, redraw on each
            # change rather than waiting for a view switch (issue #125)
            on_changed=self.on_project_changed,
            theme_controller=self.theme_controller,
        )

    def set_project(self, project: Project):
        """Set a new project for the toolbar."""
        self.project = project
        
    def copy_tasks(self):
        """
        Copy the front view's selected rows to its clipboard.

        While the Deliverables tab is on top, Copy means deliverables -
        the button used to reach the task list underneath no matter which
        view was showing.
        """
        if self._deliverables_on_top() and self.deliverables_board:
            self.deliverables_board.copy_deliverables()
            return
        if self._off_task_view("Copy"):
            return
        if self.clipboard_manager and hasattr(self.task_list, 'get_selected_task_ids'):
            selected_ids = self.task_list.get_selected_task_ids()
            if selected_ids:
                self.clipboard_manager.copy(selected_ids)
                logger.info("Copied %d tasks to clipboard", len(selected_ids))

    def cut_tasks(self):
        """Cut the front view's selected rows, like Copy does."""
        if self._deliverables_on_top() and self.deliverables_board:
            self.deliverables_board.cut_deliverables()
            return
        if self._off_task_view("Cut"):
            return
        if self.clipboard_manager and hasattr(self.task_list, 'get_selected_task_ids'):
            selected_ids = self.task_list.get_selected_task_ids()
            if selected_ids:
                self.clipboard_manager.cut(selected_ids)
                logger.info("Cut %d tasks to clipboard", len(selected_ids))

    def paste_tasks(self):
        """
        Paste the front view's clipboard at the row the cursor is on.

        DEVELOPMENT NOTES:
        ------------------
        The task list is asked to do it rather than the clipboard directly,
        because the paste has to be one entry in the undo history and has to
        land in the same place it would from any other route. This used to
        pass the selected row as the container, so a paste from the toolbar
        nested the copy inside the selected task as a sub-task. While the
        Deliverables tab is on top the same press goes to its own
        clipboard instead.
        """
        if self._deliverables_on_top() and self.deliverables_board:
            self.deliverables_board.paste_deliverables()
            return
        if self._off_task_view("Paste"):
            return
        if hasattr(self.task_list, 'paste_tasks'):
            self.task_list.paste_tasks()
            logger.info("Pasted from the toolbar")
        
    def set_task_list(self, task_list):
        """
        Set the task list reference for copy/paste operations.

        DEVELOPMENT NOTES:
        ------------------
        Also where the formatting bar starts following the selection. The
        binding is added here rather than at construction because the list
        does not exist yet then, and it is added to the tree's own selection
        event with add='+' so the list's existing handlers are untouched.
        """
        self.task_list = task_list
        if hasattr(self, 'icon_toolbar'):
            self.icon_toolbar.set_task_list(task_list)

        tree = getattr(task_list, 'tree', None)
        if tree is not None:
            try:
                tree.bind('<<TreeviewSelect>>',
                          lambda _event: self.refresh_style_bar(), add='+')
            except tk.TclError:
                logger.debug("Could not follow the task list selection")
        self._bind_style_hotkeys()
        self.refresh_style_bar()

    #: The letter each formatting hotkey is on.
    STYLE_HOTKEY_KEYS = {'b': 'bold', 'i': 'italic', 'u': 'underline'}

    def _bind_style_hotkeys(self):
        """
        The formatting shortcuts, on the window rather than on a widget.

        DEVELOPMENT NOTES:
        ------------------
        Bound to the toplevel so they work wherever the focus is in the
        window, which is the point of a hotkey - a reader who has just
        clicked a row should not have to click something else first.

        The modifier is the platform's; see gantt_app.utils.shortcuts. These were
        written out as Control, which is not the key a Mac user reaches for
        and not one macOS reports for Cmd+B - so on a Mac the shortcuts did
        nothing at all while their captions promised otherwise.
        """
        try:
            window = self.winfo_toplevel()
        except tk.TclError:
            return

        for key, name in self.STYLE_HOTKEY_KEYS.items():
            bind_shortcut(window, key,
                          lambda _event, kind=name: self._hotkey_style(kind))

        # Linking, on the same window and for the same reason. F2 with the
        # platform's modifier, and Shift with it to break the links again -
        # the pair the reference tool uses
        bind_shortcut(window, 'F2', self._hotkey_link)
        bind_shortcut(window, 'F2', self._hotkey_unlink, shift=True)

        # A new task where the cursor is, editor and all. Option+Command+.
        # on a Mac, Ctrl+Alt+. elsewhere: plain Cmd+. is not bound elsewhere.
        #
        # Bound three times, each one narrower than the last, because Option
        # is a compose key on macOS and what arrives there depends on the Tk
        # build and the keyboard layout. They cannot fire twice between
        # them: all three sit on the same window, and Tk runs only the most
        # specific binding a tag has for an event.
        #
        #   the plain sequence   - wherever Option leaves the keystroke
        #                          alone, which is everywhere but a Mac
        #   the modifier catch   - Tk matches Command and Option itself and
        #                          is_key works out whether the key was period,
        #                          so an ellipsis still lands
        #   the last-resort net  - for a keystroke that reaches neither of
        #                          those, which is what was still being
        #                          reported. The modifiers are read out of
        #                          the state by hand and the key is taken
        #                          from where it sits on the keyboard. Mac
        #                          only, since it is a Mac fault: see
        #                          _any_key_pressed.
        bind_shortcut(window, '.', self._hotkey_new_task, alt=True)
        window.bind(any_key_with(alt=True), self._alt_key_pressed, add='+')
        if IS_MACOS:
            window.bind('<KeyPress>', self._any_key_pressed, add='+')

        bind_shortcut(window, 'z', self.undo)
        bind_shortcut(window, 'z', self.redo, shift=True)

    def _hotkey_link(self, _event=None):
        """Link the selected rows from the keyboard."""
        self.link_selected()
        return 'break'

    def _hotkey_unlink(self, _event=None):
        """Unlink the selected rows from the keyboard."""
        self.unlink_selected()
        return 'break'

    def _alt_key_pressed(self, event):
        """
        Sort the one Option shortcut out of every key held with Option.

        DEVELOPMENT NOTES:
        ------------------
        Every miss is logged with what actually arrived. If this shortcut
        ever fails on a machine, the log names the keysym, the character and
        the keycode that machine sent - which is the thing that cannot be
        worked out from here, and the thing shortcuts.is_key needs to know.
        """
        if is_key(event, '.'):
            return self._hotkey_new_task(event)

        logger.debug("Option held with keysym=%r char=%r keycode=%r; "
                     "not the new-task shortcut",
                     getattr(event, 'keysym', None),
                     getattr(event, 'char', None),
                     getattr(event, 'keycode', None))
        return None

    def _any_key_pressed(self, event):
        """
        The last net under the new-task shortcut, on macOS.

        DEVELOPMENT NOTES:
        ------------------
        Every key in the window comes through here, so it answers None and
        gets out of the way for all but one of them. Only a keystroke Tk
        did not match to any narrower binding reaches it at all - Tk runs
        one binding per tag, the most specific it has - so ordinary typing
        and every other shortcut are already gone by this point.

        It exists because the two bindings above both ask Tk to recognise
        the keystroke, and on macOS that is exactly what cannot be relied
        on: Option replaces the character, and which Tk build spells the
        modifiers how has moved between versions. Here the state is read
        directly and the key is identified by where it sits on the
        keyboard, which is the one thing Option cannot change.

        Option is not insisted on, and that is deliberate rather than
        sloppy. Anything that still carried both an Option Tk recognised
        and a legible I would have been taken by one of the sequences
        above; what gets this far has lost one or the other, so demanding
        both back would be demanding exactly what has gone missing. Plain
        Cmd+. is not bound to anything here, so it is also ignored.

        Every keystroke that reaches this point with the modifier held is
        logged with what it was carrying. If the shortcut ever fails again,
        the Log window either names the keysym, the character, the keycode
        and the state that arrived, or says nothing at all - and those are
        two different faults with two different answers. Silence means Tk
        never delivered the keystroke, which no binding can be written
        around; the shortcut would have to move off the Option key.
        """
        if not modifiers_held(event):
            return None

        described = (getattr(event, 'keysym', None),
                     getattr(event, 'char', None),
                     getattr(event, 'keycode', None),
                     getattr(event, 'state', None))

        if not is_key(event, '.'):
            logger.debug("The modifier held with keysym=%r char=%r "
                         "keycode=%r state=%r; not the new-task shortcut",
                         *described)
            return None

        logger.debug("The new-task shortcut reached the last-resort net as "
                     "keysym=%r char=%r keycode=%r state=%r", *described)
        return self._hotkey_new_task(event)

    def _hotkey_new_task(self, _event=None):  # NOSONAR - Tk bindings consume the key by returning "break"
        """Create a task at the cursor from the keyboard."""
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'create_task_at_cursor'):
            return 'break'
        if self._off_task_view("New task"):
            return 'break'
        task_list.create_task_at_cursor()
        return 'break'

    def _hotkey_style(self, kind: str):  # NOSONAR - Tk bindings consume the key by returning "break"
        """Toggle one emphasis from the keyboard, if anything is selected."""
        bar = getattr(getattr(self, 'icon_toolbar', None), 'style_bar', None)
        if bar is None or not bar.enabled:
            return 'break'
        self.apply_task_style(kind, not getattr(bar, f"_{kind}_on", False))
        return 'break'

    def _selected_style(self):
        """
        What the selected rows look like now, as one answer.

        RETURNS:
        --------
        Optional[ResolvedStyle]
            None when nothing is selected. Where the selection disagrees,
            the common ground: an emphasis is shown as on only when every
            selected row has it, and a colour only when they all carry the
            same one.

        DEVELOPMENT NOTES:
        ------------------
        Showing the first row's formatting for a mixed selection would be a
        lie about the other rows, and pressing B would then appear to turn
        bold off for rows that never had it. Common ground makes the press
        mean "make them all bold", which is what a reader intends.
        """
        from gantt_app.core.taskstyle import ResolvedStyle, resolve

        selected = self._selected_task_ids()
        if not selected:
            return None

        resolved = []
        for task_id in selected:
            task = self.project.get_task_by_id(task_id)
            if task is None:
                continue
            summary = (self.task_list.is_summary_row(task)
                       if hasattr(self.task_list, 'is_summary_row') else False)
            resolved.append(resolve(task.style, summary))

        if not resolved:
            return None

        def shared(name):
            """One value where every row agrees, otherwise nothing."""
            values = {getattr(item, name) for item in resolved}
            return values.pop() if len(values) == 1 else None

        return ResolvedStyle(
            text_color=shared('text_color'),
            fill_color=shared('fill_color'),
            bold=all(item.bold for item in resolved),
            italic=all(item.italic for item in resolved),
            underline=all(item.underline for item in resolved),
        )

    def _apply_updates(self, updates: dict, label: str) -> bool:
        """
        Change several tasks as one undoable step, and redraw.

        PARAMETERS:
        -----------
        updates : dict
            The properties to change, by task ID.
        label : str
            What the change is called in the undo history.

        RETURNS:
        --------
        bool
            True when anything changed.

        DEVELOPMENT NOTES:
        ------------------
        The tracker belongs to the task list, which owns the undo history
        for changes to tasks. Without one - a toolbar built on its own, as
        the tests do - the change is still made, just not recorded.
        """
        if not updates:
            return False

        tracker = getattr(self.task_list, 'project_tracker', None)
        if tracker is not None:
            changed = tracker.update_tasks(updates, label)
        else:
            changed = False
            for task_id, changes in updates.items():
                task = self.project.get_task_by_id(task_id)
                if task is None:
                    continue
                for name, value in changes.items():
                    setattr(task, name, value)
                changed = True

        if changed and self.on_project_changed:
            self.on_project_changed()
        self.update_undo_redo_buttons()
        return changed

    def refresh_style_bar(self):
        """Show the selection's formatting on the bar, or grey it out."""
        bar = getattr(getattr(self, 'icon_toolbar', None), 'style_bar', None)
        if bar is not None:
            try:
                resolved = self._selected_style()
                bar.set_state(resolved is not None, resolved)
            except Exception:
                logger.exception("Could not refresh the formatting bar")

        group = getattr(getattr(self, 'icon_toolbar', None),
                        'progress_group', None)
        if group is not None:
            try:
                group.set_state(bool(self._selected_task_ids()))
            except Exception:
                logger.exception("Could not refresh the progress group")

    def _progress_targets(self, task_ids):
        """
        Which tasks a progress change should actually reach.

        PARAMETERS:
        -----------
        task_ids : Sequence[str]
            What is selected.

        RETURNS:
        --------
        List[str]
            The work items among them, with the work under any selected
            summary included.

        DEVELOPMENT NOTES:
        ------------------
        A summary's completion is rolled up from its children and would be
        overwritten by the next reschedule, so writing a percentage onto one
        does nothing that lasts - see Project.roll_up_summaries. Selecting a
        phase and pressing 100% has an obvious meaning, though, so the work
        beneath it is what gets marked instead of the press being ignored.
        """
        targets = []
        seen = set()

        def add(task_id):
            """One task, or everything under it when it is a summary."""
            task = self.project.get_task_by_id(task_id)
            if task is None or task_id in seen:
                return
            seen.add(task_id)

            children = self.project.get_subtasks(task_id)
            if children:
                for child in children:
                    add(child.id)
            elif not task.is_container:
                targets.append(task_id)

        for task_id in task_ids:
            add(task_id)
        return targets

    def set_task_progress(self, percent: int):
        """
        Set the selected tasks to one of the preset thresholds.

        PARAMETERS:
        -----------
        percent : int
            0, 25, 50, 75 or 100.

        DEVELOPMENT NOTES:
        ------------------
        One entry in the undo history however many rows were marked, and
        rows already at that percentage are left out of it so pressing the
        same button twice does not cost a second undo step.
        """
        if self._off_task_view("Progress"):
            return
        selected = self._selected_task_ids()
        targets = self._progress_targets(selected)
        if not targets:
            if selected:
                messagebox.showinfo(
                    "Progress",
                    "The selected rows have no work under them to mark.")
            return

        percent = max(0, min(100, int(percent)))
        updates = {task_id: {'progress': percent}
                   for task_id in targets
                   if self.project.get_task_by_id(task_id).progress != percent}

        if not updates:
            return

        self._apply_updates(updates, f"Set {len(updates)} Task(s) to {percent}%")
        logger.info("Set %d task(s) to %d%%", len(updates), percent)
        self.refresh_style_bar()

    def mark_on_track(self, scope: str = 'selected'):
        """
        Set tasks to where today's date says they should have got to.

        PARAMETERS:
        -----------
        scope : str
            'selected' for the selected rows, 'project' for the whole plan.

        DEVELOPMENT NOTES:
        ------------------
        The plan's status date when it has one, and today when it has not.
        A status date is what a plan is frozen against for a reporting
        meeting - see Project Info - and "on track" measured against a
        different day than the rest of the report is worse than useless.

        Which date was used is said in the log and in the message either
        way, rather than leaving somebody to guess.

        It only ever brings a row forward. A figure on a row is something
        somebody reported; the on-track figure is what the calendar expects
        of it. Where the two disagree and the report is the higher, the
        report is the one that knows something - and this used to overwrite
        it anyway, so a run over the whole project took work reported at 75%
        and set it to 0 because its dates were still in the future:

            before   004 25%   005 75%
            after    004  0%   005  0%

        Which is a morning's reporting destroyed by one press of a button,
        and no way back but Undo. Nothing is lowered now.
        """
        from gantt_app.views.progressgroup import SCOPE_PROJECT

        if self._off_task_view(MARK_ON_TRACK_LABEL):
            return
        status_date = self.project.status_date or datetime.now()

        if scope == SCOPE_PROJECT:
            targets = self._progress_targets(
                [task.id for task in self.project.tasks])
        else:
            targets = self._progress_targets(self._selected_task_ids())

        if not targets:
            messagebox.showinfo(
                MARK_ON_TRACK_LABEL,
                "There is no work to mark. Select some tasks, or press "
                "the Project button beside the Selected one.")
            return

        updates = {}
        ahead = 0
        for task_id in targets:
            task = self.project.get_task_by_id(task_id)
            expected = self.project.progress_on_track(task, status_date)
            if expected > task.progress:
                updates[task_id] = {'progress': expected}
            elif expected < task.progress:
                ahead += 1

        if not updates:
            messagebox.showinfo(
                MARK_ON_TRACK_LABEL,
                f"Nothing is behind where {status_date:%d %b %Y} says it "
                f"should be."
                + (f"\n\n{ahead} row(s) are further along than that, and "
                   f"were left as they are." if ahead else ""))
            return

        self._apply_updates(updates, f"Mark {len(updates)} Task(s) on Track")
        logger.info("Marked %d task(s) on track against %s; left %d further "
                    "along than that alone", len(updates),
                    status_date.date(), ahead)
        self.refresh_style_bar()

    def apply_task_style(self, kind: str, value):
        """
        Apply one formatting change to every selected row.

        PARAMETERS:
        -----------
        kind : str
            'bold', 'italic', 'underline', 'text_color', 'fill_color',
            'preset' or 'reset'.
        value : object
            What to set it to. A TaskStyle for 'preset', ignored for
            'reset'.

        DEVELOPMENT NOTES:
        ------------------
        Through the tracker's batch update, so the whole change is one entry
        in the undo history: marking forty rows and pressing undo once puts
        all forty back.

        This used to call update_task in a loop, which executes a command
        per call - so it made forty entries and Undo put back one row per
        press, while a comment here said otherwise. See
        ProjectStateTracker.update_tasks.
        """
        from gantt_app.core.taskstyle import TaskStyle

        if self._off_task_view("Formatting"):
            return
        selected = self._selected_task_ids()
        if not selected:
            return

        updates = {}
        for task_id in selected:
            task = self.project.get_task_by_id(task_id)
            if task is None:
                continue

            if kind == 'reset':
                style = TaskStyle()
            elif kind == 'preset':
                style = TaskStyle.from_any(value)
            else:
                style = task.style.with_changes(**{kind: value})

            # A row already carrying it adds nothing to undo
            if style != task.style:
                updates[task_id] = {'style': style}

        if not updates:
            return

        self._apply_updates(updates, f"Format {len(updates)} Task(s)")
        logger.info("Applied %s formatting to %d row(s)", kind, len(updates))
        self.refresh_style_bar()


class IconToolbar(ctk.CTkFrame):
    """
    Graphical toolbar with icon buttons for the Gantt application.
    
    This toolbar displays icons for common actions and replaces the text-based menu bar
    with a more visual interface similar to standard toolbar designs.
    
    Icons are generated SVG icons that are open source and unique.
    """
    
    #: Icon size in pixels
    ICON_SIZE = 20
    BUTTON_SIZE = 32

    #: The divider between two groups of icons.
    SEPARATOR_HEIGHT = 22
    SEPARATOR_PAD = 6
    
    # Every icon is drawn from strokes with Pillow; see
    # gantt_app.resources.icons. A name with no drawing shows its initial
    # letter instead, which is what _create_icon_button falls back to.
    
    def __init__(self, master, project: Project,
                 on_project_changed: Callable[[], None] = None,
                 undo_redo_manager: UndoRedoManager = None,
                 clipboard_manager=None,
                 theme_controller=None,
                 **kwargs):
        super().__init__(master, height=40, fg_color=WIN_MENU_BG, **kwargs)
        
        self.master = master
        self.project = project
        self.on_project_changed = on_project_changed
        self.undo_redo_manager = undo_redo_manager
        self.clipboard_manager = clipboard_manager
        #: Set before _create_ui runs, which builds the day/night control
        #: from it. A row built without one still draws the control; it just
        #: has nothing behind it - see _theme_controller.
        self.theme_controller = (
            theme_controller
            or theme.ThemeController(apply=lambda _a: None, persist=False))
        self.task_list = None
        
        # Store button references for state management
        self.icon_buttons = {}
        #: One CTkImage per icon name, built once; see _icon_image.
        self._icon_images = {}
        #: The dividers between groups, kept so they can be found again
        self.separators = []
        #: The caption each action is logged under when it runs; see
        #: _collect_action_labels.
        self._action_labels = self._collect_action_labels()
        
        # Which icons are live with no project open, and which need one
        from gantt_app.resources.icons import (
            ALWAYS_ACTIVE, ACTIVE_WHEN_PROJECT_OPEN
        )
        self.ALWAYS_ACTIVE = ALWAYS_ACTIVE
        self.ACTIVE_WHEN_PROJECT_OPEN = ACTIVE_WHEN_PROJECT_OPEN
        
        # Create UI
        self._create_ui()
        
        # Update button states
        self._update_button_states()
    
    #: The icons along the row, in order: the icon's name, its tooltip, and
    #: the action it stands for.
    #:
    #: The action is a name, looked up when the button is pressed. The
    #: handlers themselves belong to Toolbar, which puts them here through
    #: _connect_icon_toolbar once this row is built - so binding a method of
    #: this class to a button would bind the wrong thing, and did.
    #: The name standing in for a divider rather than a button.
    SEPARATOR = 'separator'

    #: How wide the day/night toggle is: a drawn sun or moon, then Day or
    #: Night beside it. Enough for the longer of the two words and no more -
    #: the slack in it was empty space between the search box and the right
    #: edge, since everything here is packed against that edge.
    THEME_BUTTON_WIDTH = 72

    #: What the ? keeps clear of the right edge, so it lands under the Log
    #: button on the row above.
    #:
    #: Where the centre of the Log button sits, measured in from the right
    #: edge of the toolbar: it is 70 wide and keeps 10px clear.
    LOG_CENTRE_FROM_RIGHT = 10 + 70 // 2

    #: What the ? keeps clear of the right edge so its own centre lands on
    #: that same line. Both rows fill the toolbar's width, which is what
    #: makes the two measurements comparable at all.
    HELP_RIGHT_PAD = LOG_CENTRE_FROM_RIGHT - BUTTON_SIZE // 2

    ICON_ACTIONS = (
        ('save', 'Save Project', 'save_project'),
        ('save_as', 'Save Project As...', 'save_project_as'),
        (SEPARATOR, '', ''),
        # Editing the selected row, then moving it between levels. The three
        # act on what is selected in the task list, which is why they sit
        # together and apart from the file actions.
        ('edit', 'Edit Task...', 'edit_selected_task'),
        ('indent', 'Indent Task', 'indent_selected'),
        ('outdent', 'Outdent Task', 'outdent_selected'),
        # After the formatting group, which is placed here by
        # STYLE_GROUP_AFTER and closes with a divider of its own - so these
        # two sit in the gap between that divider and the next one. They act
        # on the selected rows like indent and outdent do, and belong with
        # them rather than with the clipboard
        ('link', f"Link Tasks  ({accelerator('F2')})", 'link_selected'),
        ('unlink', f"Unlink Tasks  ({accelerator('F2', shift=True)})",
         'unlink_selected'),
        (SEPARATOR, '', ''),
        # Set apart on both sides: it neither creates anything nor moves
        # anything about, so it belongs to neither group it sits between
        ('critical_path', 'Highlight the Critical Path',
         'toggle_critical_path_rows'),
        (SEPARATOR, '', ''),
        ('cut', 'Cut', 'cut_tasks'),
        ('copy', 'Copy', 'copy_tasks'),
        ('paste', 'Paste', 'paste_tasks'),
        ('delete', 'Delete', 'delete_selected'),
        ('undo', 'Undo', 'undo'),
        ('redo', 'Redo', 'redo'),
    )

    #: The icon the formatting group is placed after.
    #:
    #: Held as a name rather than an index so the row can be reordered
    #: without silently putting the group somewhere else.
    STYLE_GROUP_AFTER = 'outdent'

    def _create_ui(self):
        """Build the row of icon buttons, divided into its groups."""
        for icon_name, tooltip, action in self.ICON_ACTIONS:
            if icon_name == self.SEPARATOR:
                self._create_separator()
                continue
            self._create_icon_button(
                icon_name, tooltip,
                lambda name=action: self._perform(name),
            )
            if icon_name == self.STYLE_GROUP_AFTER:
                self._create_style_bar()

        self._create_right_hand_controls()

    def _mount(self):
        """
        Where the helpers place what they build.

        The row itself by default. The ribbon points it at the group a
        helper's controls belong in while that helper runs, so
        _create_style_bar and the rest can be inherited unchanged - see
        RibbonBar._build_group.
        """
        mount = getattr(self, '_mount_point', None)
        return mount if mount is not None else self

    def _create_right_hand_controls(self):
        """
        Help, the day/night control and the search box, against the right.

        DEVELOPMENT NOTES:
        ------------------
        Packed in the order they appear from the right, because side="right"
        stacks widgets right to left: the first one packed is the rightmost.
        So help goes first and the search box last, and the row reads
        search, day/night, help from the left.

        They are held apart from the actions by a divider, and against the
        right edge because none of them acts on the plan. The actions grow
        from the left as icons are added; these three do not move.

        A divider between the ? and the day/night control as well: help is
        not part of the appearance controls, and without a line between them
        the sun, the caption and the question mark read as one group of
        three.
        """
        self._create_help_button()
        self._create_separator(side="right")
        self._create_theme_control()
        self._create_separator(side="right")
        self._create_search_box()
        self._create_separator(side="right")

    def _create_style_bar(self):
        """
        The formatting group, held apart from the row on both sides.

        DEVELOPMENT NOTES:
        ------------------
        A divider either side because this is a different kind of control
        from everything around it: the rest of the row does something to the
        plan, and these change how the plan is drawn. Wedged against the
        buttons that indent and outdent, the B would read as another action
        on the task rather than as the start of a group.

        The drawings come from this row's own cache, so the highlighter and
        the tag are painted once per appearance like every other icon rather
        than twice.
        """
        from gantt_app.views.stylebar import StyleBar

        self._create_separator()
        self.style_bar = StyleBar(
            self._mount(), on_apply=self._style_applied,
            button_size=self.BUTTON_SIZE, icon_image=self._icon_image)
        self.style_bar.pack(side="left", padx=(1, 1), pady=0)
        self._create_separator()
        self._create_progress_group()

    def _create_progress_group(self):
        """
        The progress controls, held apart from the row on both sides.

        DEVELOPMENT NOTES:
        ------------------
        Beside the formatting group and after it, because the two are what a
        reader does to a row they have already picked out: mark it up, then
        say where it has got to. Both are separated from the actions that
        change the plan's shape.
        """
        from gantt_app.views.progressgroup import ProgressGroup

        self.progress_group = ProgressGroup(
            self._mount(), on_preset=self._progress_applied,
            on_mark_on_track=self._mark_on_track_applied,
            button_size=self.BUTTON_SIZE, icon_image=self._icon_image)
        self.progress_group.pack(side="left", padx=(1, 1), pady=0)
        self._create_separator()

    def _progress_applied(self, percent: int):
        """Hand a threshold to whoever knows what is selected."""
        handler = getattr(self, 'set_task_progress', None)
        if not callable(handler):
            logger.warning("The progress group has no handler connected")
            return
        handler(percent)

    def _mark_on_track_applied(self, scope: str):
        """Hand a Mark on Track to whoever knows what is selected."""
        handler = getattr(self, 'mark_on_track', None)
        if not callable(handler):
            logger.warning("The progress group has no handler connected")
            return
        handler(scope)

    def _style_applied(self, kind: str, value):
        """
        Hand a formatting change to whoever knows what is selected.

        DEVELOPMENT NOTES:
        ------------------
        Connected by Toolbar the same way every other action here is, and
        for the same reason - this row has no task list and no undo history
        of its own. A row built without a Toolbar says so rather than
        half-applying anything; see _perform.
        """
        handler = getattr(self, 'apply_task_style', None)
        if not callable(handler):
            logger.warning("The formatting bar has no handler connected")
            return
        handler(kind, value)

    def _create_search_box(self):
        """
        The box that finds a row by anything written on it.

        DEVELOPMENT NOTES:
        ------------------
        Set apart from the action icons by a divider on each side: it neither
        creates anything nor moves anything about, and a text box wedged
        against a row of buttons reads as one of them.

        What it hides is the task list's business - see
        DragDropTaskList.apply_search. This only says what was typed and
        reports back how much of the plan is left, which is the count the
        reader needs to know a short list is a filtered one.
        """
        from gantt_app.views.searchbox import TaskSearchBox

        self.search_box = TaskSearchBox(self._mount(), on_search=self._search_tasks)
        self.search_box.pack(side="right", padx=(2, 2), pady=2)

    def _search_tasks(self, needle: str):
        """Hide every row that does not carry the text, and say how many."""
        task_list = getattr(self, 'task_list', None)
        if task_list is None or not hasattr(task_list, 'apply_search'):
            return

        try:
            shown, total = task_list.apply_search(needle)
        except Exception:
            logger.exception("Could not apply the task search")
            return

        logger.info("Task search %r: %d of %d row(s) shown",
                    needle, shown, total)
        self.search_box.report(shown, total)

    def _create_help_button(self):
        """
        The ? that opens the full guide.

        Built here rather than listed in ICON_ACTIONS because it needs no
        project and no handler connected from Toolbar - it opens a window
        that reads nothing. Everything in ICON_ACTIONS is greyed out with no
        plan open, and help that is unavailable until you have a project is
        help withheld from exactly the person who needs it.
        """
        self.help_button = ctk.CTkButton(
            self._mount(), text="" , width=self.BUTTON_SIZE, height=self.BUTTON_SIZE,
            fg_color="transparent", hover_color=WIN_MENU_HOVER,
            text_color=WIN_MENU_TEXT, corner_radius=4,
            command=self.show_help,
        )
        image = self._icon_image('help')
        if image is not None:
            self.help_button.configure(image=image)
            self.help_button.icon_image = image
        else:
            self.help_button.configure(text="?")
        self.help_button.tooltip = "Help"
        self.help_button.tooltip_widget = attach_tooltip(
            self.help_button, "Help - open the user guide")
        # Packed to the right rather than after the day/night control, so it
        # sits under the Log button on the menu row above. Both rows fill the
        # toolbar's width, so lining the two up is a matter of matching what
        # each keeps clear of the right edge - see HELP_RIGHT_PAD.
        self.help_button.pack(side="right", padx=(2, self.HELP_RIGHT_PAD),
                              pady=2)

    def show_help(self):
        """Open the user guide, or raise the copy already open."""
        from gantt_app.help.userguide import show_user_guide

        logger.info("Opening the user guide")
        show_user_guide(self.winfo_toplevel())

    # ---- the day / night control ----------------------------------------

    def _create_theme_control(self):
        """
        The sun/moon toggle, and the way back to following the desktop.

        DEVELOPMENT NOTES:
        ------------------
        Two widgets, and the second one is usually not there. The toggle is
        always shown and says which appearance the window is *in* - a sun and
        Day while light, a moon and Night while dark. "Sync with system" is
        packed only while a manual choice is in force, because that is the
        only time it does anything: offered permanently it is a button that
        is a no-op on the default setting, and it is exactly the sort of
        chrome that makes a toolbar unreadable.

        Its presence is also the status indicator. A window following the
        desktop looks like it always did; one that has been overridden grows
        a control saying so, which is a quieter way of saying "manual" than a
        permanent badge nobody reads after the first day.
        """
        self.theme_button = ctk.CTkButton(
            self._mount(), text="", width=self.THEME_BUTTON_WIDTH,
            height=self.BUTTON_SIZE,
            fg_color="transparent", hover_color=WIN_MENU_HOVER,
            text_color=WIN_MENU_TEXT, corner_radius=4, anchor="w",
            command=self._toggle_theme,
        )
        self.theme_button.pack(side="right", padx=2, pady=2)

        self.theme_sync_button = ctk.CTkButton(
            self._mount(), text="", width=self.BUTTON_SIZE, height=self.BUTTON_SIZE,
            fg_color="transparent", hover_color=WIN_MENU_HOVER,
            text_color=theme.MUTED_TEXT, corner_radius=4,
            command=self._sync_theme,
        )
        # A drawing rather than "Sync with system" written out. The caption
        # was 124 pixels of text in a row of 36-pixel icons, and it was the
        # widest thing on the right-hand side - so the search box beside it
        # sat that much further from the edge, with the gap showing.
        sync_icon = self._icon_image('sync')
        if sync_icon is not None:
            self.theme_sync_button.configure(image=sync_icon)
            self.theme_sync_button.icon_image = sync_icon
        else:
            self.theme_sync_button.configure(text="S")
        # Packed by _refresh_theme_control when a manual choice is in force.
        self.theme_sync_button.tooltip = "Sync with the System"
        self.theme_sync_button.tooltip_widget = attach_tooltip(
            self.theme_sync_button, "Sync with the System")

        controller = self._theme_controller()
        if controller is not None:
            # Owned by this row, so the subscription goes when the row
            # does - the controller belongs to the application and outlives
            # any number of toolbars. See ThemeController.subscribe.
            controller.subscribe(
                lambda _mode, _appearance: self._refresh_theme_control(),
                owner=self)
        self._refresh_theme_control()

    def _theme_controller(self):
        """
        The application's theme controller, or None before there is one.

        Looked up rather than held, because this row is built before the
        window has finished assembling itself and a test may build it with no
        application at all.
        """
        return getattr(self, 'theme_controller', None)

    def _toggle_theme(self):
        """Flip between day and night, and take manual control."""
        controller = self._theme_controller()
        if controller is None:
            return
        controller.toggle()

    def _sync_theme(self):
        """Hand the decision back to the desktop."""
        controller = self._theme_controller()
        if controller is None:
            return
        controller.sync_with_system()

    def _refresh_theme_control(self):
        """
        Put the toggle's icon, caption and the sync button in step.

        Guarded, because this is a subscriber: it goes on being called after
        the toolbar it belongs to has been destroyed, and writing to a dead
        widget raises.
        """
        controller = self._theme_controller()
        button = getattr(self, 'theme_button', None)
        if controller is None or button is None:
            return

        try:
            if not button.winfo_exists():
                return
        except tk.TclError:
            return

        image = self._icon_image(controller.icon_name())
        button.configure(text=f" {controller.button_text()}", image=image)
        # Kept from the garbage collector: a collected CTkImage takes the
        # picture off the button with it.
        button.icon_image = image
        button.tooltip = (
            f"{controller.button_text()} mode"
            + ("" if controller.following_system else " (manual)")
        )
        # Rebuilt rather than reworded, because the caption changes every
        # time the mode does and a Tooltip holds the text it was given
        button.tooltip_widget = attach_tooltip(button, button.tooltip)

        sync = getattr(self, 'theme_sync_button', None)
        if sync is None:
            return
        if controller.following_system:
            sync.pack_forget()
        elif not sync.winfo_manager():
            # Beside the toggle it belongs to, by naming it. side="right"
            # alone appends to the end of the right-hand group, and this is
            # packed when the user picks an appearance rather than when the
            # row is built - so by then the end of that group is past the
            # search box, and the button appeared at the far left of the
            # row, against the undo and redo icons.
            sync.pack(side="right", after=self.theme_button, padx=2, pady=2)

    def _create_separator(self, side: str = "left"):
        """
        A divider between two groups of icons.

        A hairline rather than a gap: the row runs from making things to
        moving them about, and the two read as one long row of buttons
        without a line to say where one ends.

        PARAMETERS:
        -----------
        side : str
            Which end it is packed against. The controls at the right of the
            row are packed right to left, so their dividers have to be too -
            a left-packed divider among them lands at the far end of the
            actions instead, which is where the last one went.
        """
        divider = ctk.CTkFrame(self._mount(), width=1, height=self.SEPARATOR_HEIGHT,
                               fg_color=SEPARATOR_COLOR, corner_radius=0)
        divider.pack(side=side, fill=None, padx=self.SEPARATOR_PAD, pady=6)
        divider.pack_propagate(False)
        self.separators.append(divider)

    @staticmethod
    def _collect_action_labels() -> Dict[str, str]:
        """
        What a press is logged under: the button's caption, not its name.

        "save_project" is a handler name; "Save Project" is what the button
        the user pressed says. RibbonBar extends this with the captions its
        own buttons carry, which live in RIBBON and BACKSTAGE rather than
        ICON_ACTIONS.
        """
        return {action: tooltip
                for _icon, tooltip, action in IconToolbar.ICON_ACTIONS
                if action}

    def _perform(self, action: str):
        """
        Run the handler Toolbar connected for an icon.

        DEVELOPMENT NOTES:
        ------------------
        This class used to carry a handler of its own for every icon - its
        own file choosers, its own task creation - none of which ever ran.
        Toolbar replaces every one of them in _connect_icon_toolbar, so they
        were a second implementation of the toolbar's actions that no button
        could reach: the copy that skipped the create dialog and the undo
        history sat here unused, and the copy that works sat in Toolbar.

        A row built without a Toolbar to connect it has nothing behind its
        buttons, which is said rather than half-done.
        """
        logger.info("Action: %s", self._action_labels.get(action, action))
        handler = getattr(self, action, None)
        if not callable(handler):
            logger.warning("The %s icon has no handler connected", action)
            return
        handler()
    
    def _icon_image(self, icon_name: str):
        """
        One icon, drawn once for each appearance.

        RETURNS:
        --------
        Optional[ctk.CTkImage]
            The icon, or None when nothing is defined for the name - the
            caller falls back to a letter.

        DEVELOPMENT NOTES:
        ------------------
        Two drawings, not one. CustomTkinter picks between light_image and
        dark_image by appearance, and this used to hand it the same near-black
        drawing for both - so every icon on the row disappeared into the bar
        the moment the window went dark. Pillow knows nothing about appearance
        modes, so the ink is chosen here and the strokes are drawn twice.

        Drawn rather than set as an emoji in "Segoe UI Emoji": that font ships
        with Windows and with nothing else, so on a stock Linux desktop every
        button on this row came out blank.
        """
        from gantt_app.resources.icons import draw_icon

        cached = self._icon_images.get(icon_name)
        if cached is not None:
            return cached

        light = draw_icon(icon_name, self.ICON_SIZE, theme.ICON_INK_LIGHT)
        dark = draw_icon(icon_name, self.ICON_SIZE, theme.ICON_INK_DARK)
        if light is None or dark is None:
            return None

        # Kept, because CTkImage builds Tk images of its own and the theme
        # button asks for one on every appearance change - twenty flips made
        # twenty images where two will do. Per instance rather than per
        # class: a CTkImage belongs to the interpreter that made it, and the
        # tests build several.
        image = ctk.CTkImage(light_image=light, dark_image=dark,
                             size=(self.ICON_SIZE, self.ICON_SIZE))
        self._icon_images[icon_name] = image
        return image

    def _create_icon_button(self, icon_name: str, tooltip: str, command: Callable):
        """
        Create a single icon button.
        
        PARAMETERS:
        -----------
        icon_name : str
            Name of the icon
        tooltip : str
            Tooltip text for the button
        command : Callable
            Function to call when button is clicked
        """
        btn_frame = ctk.CTkFrame(self._mount(), fg_color="transparent")
        btn_frame.pack(side="left", padx=1, pady=2)

        image = self._icon_image(icon_name)
        if image is None:
            logger.debug("No drawing for the %s icon; showing its initial",
                         icon_name)

        btn = ctk.CTkButton(
            btn_frame,
            text="" if image is not None else icon_name[:1].upper(),
            image=image,
            width=self.BUTTON_SIZE,
            height=self.BUTTON_SIZE,
            fg_color="transparent",
            hover_color=WIN_MENU_HOVER,
            text_color=WIN_MENU_TEXT,
            corner_radius=4,
            command=command,
        )

        btn.pack(side="left", padx=2, pady=2)
        # Kept from the garbage collector: a CTkImage that is collected
        # takes the picture off the button with it
        btn.icon_image = image
        btn.tooltip = tooltip
        # And the caption said out loud. It was stored on the button and
        # never shown, which made the row readable only to whoever drew it
        btn.tooltip_widget = attach_tooltip(btn, tooltip)

        # Store button reference
        self.icon_buttons[icon_name] = btn
    
    def _update_button_states(self):
        """
        Update the enabled/disabled state of all icon buttons.
        
        Buttons are active when there's an open or new project plan,
        except the Open button which is always active.
        """
        has_project = self.project is not None
        
        for icon_name, btn in self.icon_buttons.items():
            if icon_name in self.ALWAYS_ACTIVE:
                # Always active
                btn.configure(state="normal")
            elif icon_name in self.ACTIVE_WHEN_PROJECT_OPEN:
                # Active only when project is open
                btn.configure(state="normal" if has_project else "disabled")
            else:
                # Default: active when project is open
                btn.configure(state="normal" if has_project else "disabled")
    
    def set_task_list(self, task_list):
        """Set the task list reference for copy/paste operations."""
        self.task_list = task_list
        self._update_button_states()
    
