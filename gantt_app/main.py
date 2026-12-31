"""
Main application entry point for the Gantt Project Management Tool.

Creates the main window and manages the application components.
"""

import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from gantt_app import __version__
from gantt_app.views import theme
from gantt_app.core.baselines import BaselineManager
from gantt_app.core.models import Project, Task
from gantt_app.views.task_list import DragDropTaskList
from gantt_app.views.taskdialogs import EditTaskDialog
from gantt_app.views.gantt_chart import GanttChart
from gantt_app.views.resource_board import ResourceBoard
from gantt_app.views.deliverables_board import DeliverablesBoard
from gantt_app.views.toolbar import Toolbar
from gantt_app.views.startup_setting import StartupSettings, WelcomeModal
from gantt_app.views.project_dashboard import ProjectDashboardFrame
from gantt_app.views.statusline import task_status_line
from gantt_app.utils.undoredo import UndoRedoManager, ProjectStateTracker
from gantt_app.utils.copypastecut import ClipboardManager, setup_keyboard_bindings
from gantt_app.utils.log import (
    setup_logging, get_logger, install_exception_hook, get_log_file_path
)

logger = get_logger(__name__)


TASK_PLANNING_VIEW = 'Task Planning'
RESOURCE_PLANNING_VIEW = 'Resource Planning'


def set_appearance_from_system() -> str:
    """
    Match the desktop's light or dark setting, once.

    RETURNS:
    --------
    str
        The appearance chosen, 'light' or 'dark'.

    DEVELOPMENT NOTES:
    ------------------
    The *desktop's* setting, deliberately, and not the user's saved
    preference - the name says system and it means it. The application's own
    startup goes through ThemeController instead, which honours a saved
    override; this is for a caller that wants the desktop's answer and
    nothing else. The detection itself is gantt_app.views.theme's.

    The obvious call here is set_appearance_mode("system"), and that is what
    this used to be. It is a trap. Left in that mode CustomTkinter starts a
    tracker that re-reads the system setting every thirty milliseconds - over
    thirty times a second, for the lifetime of the application. On Linux
    darkdetect answers by running `gsettings` through subprocess, so it spawns
    tens of processes a second for a setting that changes about twice a day.
    ThemeController watches it once every few seconds instead; see
    ThemeController.POLL_SECONDS.
    """
    appearance = theme.detect_system_appearance()
    ctk.set_appearance_mode(appearance)
    logger.info("Appearance set to %s from the system setting", appearance)
    return appearance


class GanttApp(ctk.CTk):
    """
    Main application class for the Gantt Project Management Tool.

    Manages the project, task list, Gantt chart, and toolbar components.
    """

    #: The X11 window class the desktop matches this application by.
    #:
    #: It has to be the StartupWMClass in packaging/pysimplepmt.desktop, and
    #: Tk capitalises what it is given - so the desktop entry names the
    #: capitalised form. Without it the class is Tk, which is what every
    #: other Tk application on the machine is called: the desktop cannot tell
    #: which .desktop file the window belongs to, so it shows a generic icon
    #: in the dock and the switcher however good the one in the menu is.
    WM_CLASS_NAME = 'pysimplepmt'

    def __init__(self, show_welcome=False, startup_settings=None, initial_file=None):
        # className is what Tk builds WM_CLASS from, and it can only be given
        # at construction - there is no way to set it on a window that already
        # exists. CustomTkinter forwards it to Tk untouched.
        super().__init__(className=self.WM_CLASS_NAME)

        # Configure main window
        self.title("PySimplePMT")
        self._fit_to_screen()
        self._set_window_icon()
        self._install_about_handler()

        # Who decides light or dark, and the watch on the desktop setting.
        # Held on the application because the toolbar's day/night control and
        # the View menu both drive it - see gantt_app.views.theme.
        self.theme_controller = theme.ThemeController()
        ctk.set_appearance_mode(self.theme_controller.appearance)
        self.theme_controller.start_watching(self)
        self.theme_controller.subscribe(self._theme_changed, owner=self)
        logger.info("Appearance %s (%s mode)",
                    self.theme_controller.appearance,
                    self.theme_controller.mode)
        ctk.set_default_color_theme("blue")

        # One-time ttk style setup. This must run before any widgets are
        # created and before the chrome style is configured, because the
        # clam theme selection resets every ttk style.
        theme.initialise_ttk_styles()

        # Create project and baseline manager
        self.project = Project(name="New Project")
        self.baseline_manager = BaselineManager()

        # The preference stores: named calendars are a library shared by
        # every plan, and a baseline slot's name and colour read the same
        # whichever file is open - both kept in the application's own
        # settings rather than rebuilt per project (issue #92).
        from gantt_app.views.preferences import (
            apply_baseline_slot_preferences, load_calendar_library)
        self.calendar_library = load_calendar_library()
        self.project.calendars = self.calendar_library
        apply_baseline_slot_preferences(self.baseline_manager)

        # Dirty-state tracking for unsaved-change protection
        self.is_dirty = False
        self._dirty_tracking_suspended = False

        #: The editor window open on each task, by task id. One per task;
        #: see edit_task for what six of them on one row did.
        self._open_task_editors = {}

        # Optional startup settings and launcher configuration
        self.startup_settings = startup_settings
        self._show_welcome = show_welcome
        if self.startup_settings is None and (show_welcome or initial_file):
            self.startup_settings = StartupSettings()

        # Create undo/redo manager
        self.undo_redo_manager = UndoRedoManager(max_history=100)
        self.undo_redo_manager.set_project(self.project)

        # Create project state tracker for easier undo/redo integration
        self.project_tracker = ProjectStateTracker(self.project, self.undo_redo_manager)

        # Create clipboard manager
        self.clipboard_manager = ClipboardManager(self.project)

        # Create sample data only when not showing the welcome dialog and
        # not asked to load a file at startup
        if not show_welcome and not initial_file:
            self._create_sample_data()

        # Create UI components
        self._create_ui()

        # Bind events
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Tk sends callback exceptions to stderr, which a packaged build has
        # no console for, so a failing dialog just appeared empty with no
        # explanation anywhere. Route them into the log instead.
        self.report_callback_exception = self._on_callback_error

    #: The size the layout was designed around, and the smallest it stays
    #: usable at: a task list, the chart beside it, and a toolbar over both.
    PREFERRED_MINIMUM = (1200, 800)

    def _fit_to_screen(self):
        """
        Open filling whatever screen this is, rather than at a fixed size.

        DEVELOPMENT NOTES:
        ------------------
        The window used to open at a flat 1400x900 with a minimum of
        1200x800. That is bigger than a 1366x768 laptop screen in both
        directions, and the minimum made it unfixable: the window could not
        be shrunk to fit the display it had just opened too large for.

        The size comes from wm_maxsize rather than from winfo_screenwidth,
        and the difference is the point. winfo_screenwidth is the whole
        display; wm_maxsize is what the window manager will actually let a
        window occupy, which excludes the menu bar and the Dock on macOS and
        the taskbar on Windows. Asking for the full display height puts the
        bottom of the window behind the Dock.

        No position is given. A geometry of "WxH" with no +x+y leaves the
        placement to the window manager, which puts it somewhere visible on
        every platform - working out an origin here means knowing how tall
        the menu bar is, and there is no portable way to ask.

        The minimum is clamped to what was actually opened. A minimum larger
        than the screen is a window that cannot be resized to fit it, which
        is the fault this replaced.

        The scaling conversion is the part that is easy to miss. wm_maxsize
        answers in real screen pixels, and CustomTkinter's geometry and
        minsize both multiply what they are given by the window scaling - so
        handing them screen pixels asks for a window that much larger than
        the screen. It looks correct on a Mac, where the scaling is 1, and
        opens half off the edge on a Windows machine at 150%.
        """
        width, height = self._usable_screen_area()

        # Everything below is in the units CustomTkinter works in, which are
        # the screen's only where the desktop is not scaled at all
        scaling = self._window_scaling()
        width = int(width / scaling)
        height = int(height / scaling)

        self.geometry(f"{width}x{height}")
        self.minsize(min(self.PREFERRED_MINIMUM[0], width),
                     min(self.PREFERRED_MINIMUM[1], height))
        logger.info("Opening at %dx%d (scaling %.2f), the usable area of a "
                    "%dx%d screen", width, height, scaling,
                    self.winfo_screenwidth(), self.winfo_screenheight())

    def _usable_screen_area(self):
        """
        How much of the screen a window is actually allowed to occupy.

        RETURNS:
        --------
        Tuple[int, int]
            Width and height in real screen pixels, excluding the menu bar,
            the Dock or the taskbar - whichever this desktop has.

        DEVELOPMENT NOTES:
        ------------------
        wm_maxsize is what the window manager will permit, which is the
        question being asked. winfo_screenwidth is the whole display and
        would put the bottom of the window behind the Dock.

        A window manager that will not say - some minimal X11 ones report
        nothing useful - leaves the display size as the best guess, which is
        wrong by the height of a panel rather than unusable.
        """
        try:
            width, height = self.wm_maxsize()
        except tk.TclError:
            width = height = 0

        if width <= 0 or height <= 0:
            logger.debug("The window manager did not report a usable area; "
                         "falling back to the full screen")
            return self.winfo_screenwidth(), self.winfo_screenheight()
        return width, height

    def _window_scaling(self) -> float:
        """
        What CustomTkinter multiplies a requested geometry by.

        RETURNS:
        --------
        float
            The window scaling factor, or 1.0 where it cannot be read - a
            window of the right size on an unscaled desktop being a better
            failure than no window at all.
        """
        try:
            scaling = float(self._get_window_scaling())
        except Exception:
            logger.debug("Could not read the window scaling; assuming 1.0")
            return 1.0
        return scaling if scaling > 0 else 1.0

    def _set_window_icon(self):
        """
        Give the window the application's own icon.

        DEVELOPMENT NOTES:
        ------------------
        Loaded from the one logo image - see gantt_app.resources.appicon - so
        the window, the desktop entry and the packaged build all wear the same
        mark and cannot drift apart.

        The image is kept on the instance. A Tk image is only alive while
        something references it from Python, and one dropped here left the
        window wearing a blank square.

        `default=True` passes it to every window the application opens, so
        the dialogs get it too. Losing the icon is not worth losing the
        application over, so a failure is logged and stepped over: some
        window managers refuse iconphoto outright.
        """
        try:
            from gantt_app.resources.appicon import icon_photo

            self._icon = icon_photo(self, 64)
            if self._icon is not None:
                self.iconphoto(True, self._icon)
        except Exception:
            logger.exception("Could not set the window icon")

    def _install_about_handler(self):
        """
        Route the macOS application and Help menu items to our own windows.

        DEVELOPMENT NOTES:
        ------------------
        On macOS every application has a bold app-name menu and a Help menu
        that Tk draws itself, and it wires two of their items to Tcl
        commands: the app menu's "About PySimplePMT" to
        ``tk::mac::standardAboutPanel`` and the Help menu's "PySimplePMT
        Help" to ``tk::mac::ShowHelp``. Left alone, About shows Tk's plain
        panel and Help does nothing (the reader sees "no help"). Redefining
        both commands with createcommand points them at our About window and
        the user guide. The app's own menus live in the in-window toolbar,
        and this only re-points items macOS already draws.

        The window still needs a menubar of its own: left unset, TkAqua
        installs its default one, which carries a File menu with
        "Source..." - a file dialog that sources whatever Tcl script is
        picked (issue #55). An explicit bar holds only what we put on it;
        Aqua still prepends the Apple and application menus itself, and a
        Help cascade keeps the user guide where the handler expects it.
        Naming its menu "help" gives it the platform's help-search field.

        Only meaningful on Aqua; elsewhere the same windows are reached from
        the in-window About and View menus. Failure is logged and stepped
        over - a missing handler must not stop startup.
        """
        if sys.platform != 'darwin':
            return
        try:
            self.createcommand('tk::mac::standardAboutPanel',
                               self._show_about_window)
            self.createcommand('tk::mac::ShowHelp', self._show_help_window)

            menubar = tk.Menu(self)
            help_menu = tk.Menu(menubar, name='help')
            help_menu.add_command(label='PySimplePMT Help',
                                  command=self._show_help_window)
            menubar.add_cascade(label='Help', menu=help_menu)
            self.configure(menu=menubar)
            logger.info("macOS About and Help menu handlers installed")
        except Exception:
            logger.exception("Could not install the macOS menu handlers")

    def _show_about_window(self):
        """Open the About PySimplePMT window over the main window."""
        from gantt_app.views.aboutwindow import show_about

        logger.info("Opening the About window from the macOS app menu")
        show_about(self)

    def _show_help_window(self):
        """Open the user guide - the Help menu's PySimplePMT Help item."""
        from gantt_app.help.userguide import show_user_guide

        logger.info("Opening the user guide from the macOS Help menu")
        show_user_guide(self)

    def _create_sample_data(self):
        """Create sample tasks for demonstration."""
        today = datetime.now()

        # Add sample tasks
        task1 = Task.create_task(
            name="Project Planning",
            start_date=today,
            end_date=today + timedelta(days=3),
            color="#3498db"
        )

        # Add a subtask under Project Planning
        subtask1 = Task.create_subtask(
            name="Requirements Gathering",
            parent_task=task1,
            end_date=today + timedelta(days=1),
            color="#9b59b6"
        )

        task2 = Task.create_task(
            name="Design Phase",
            start_date=today + timedelta(days=4),
            end_date=today + timedelta(days=10),
            dependencies=[task1.id],
            color="#2ecc71"
        )

        # Add a subtask under Design Phase
        subtask2 = Task.create_subtask(
            name="UI Mockups",
            parent_task=task2,
            end_date=today + timedelta(days=6),
            color="#8e44ad"
        )

        task3 = Task.create_task(
            name="Implementation",
            start_date=today + timedelta(days=11),
            end_date=today + timedelta(days=20),
            dependencies=[task2.id],
            color="#f39c12",
            progress=30
        )

        # Add milestone
        milestone = Task.create_milestone(
            name="Design Review",
            date=today + timedelta(days=10),
            dependencies=[task2.id],
            color="#e74c3c"
        )

        # Add more tasks
        task4 = Task.create_task(
            name="Testing",
            start_date=today + timedelta(days=21),
            end_date=today + timedelta(days=25),
            dependencies=[task3.id, milestone.id],
            color="#9b59b6"
        )

        task5 = Task.create_task(
            name="Deployment",
            start_date=today + timedelta(days=26),
            end_date=today + timedelta(days=28),
            dependencies=[task4.id],
            color="#1abc9c"
        )

        # Add tasks to project (in order: root tasks first, then subtasks)
        self.project.add_task(task1)
        self.project.add_task(subtask1)
        self.project.add_task(task2)
        self.project.add_task(subtask2)
        self.project.add_task(task3)
        self.project.add_task(milestone)
        self.project.add_task(task4)
        self.project.add_task(task5)

        # The sample plan is the tour a new install opens, so its bars are
        # drawn: the off-by-default flag (issue #72) governs work the
        # planner adds, not the demonstration it was greeted with.
        for seeded in self.project.tasks:
            seeded.show_in_timeline = True

        # The factories generate UUIDs, which read as noise in the ID column.
        # Renumbering here gives the sample project the same 001, 002, ...
        # sequence that new tasks and imported plans use.
        self.project.renumber_task_ids()

    def _theme_changed(self, _mode, appearance):
        """
        Repaint the panes that do not follow the theme on their own.

        DEVELOPMENT NOTES:
        ------------------
        CustomTkinter widgets are given (light, dark) pairs and swap over by
        themselves. The two big panes are not CustomTkinter: the task list is
        a ttk Treeview, whose style resolves its colours once and keeps them,
        and the chart is a picture drawn with Pillow, which has the old
        colours baked into it. Neither notices a theme change without being
        told, so a flip left a white grid and a white chart inside a dark
        window.

        The scrollbars and the pane divider are neither. They are ttk
        widgets with no colour of their own, so they take whatever the ttk
        theme ships and stayed pale on a dark window - in every mode, and
        after a restart too, because nothing ever coloured them at all.
        theme.style_chrome does, here and at startup.

        The dashboard is a third of the same kind: a Tk canvas, whose items
        each carry the colour they were drawn with. It is in the list only
        when it has been built, which is why the loop skips a pane of None
        rather than assuming all three exist.

        Guarded per pane. This runs from the desktop poll as well as from the
        button, so it can fire while the window is being torn down, and one
        pane that has already gone must not stop the other being repainted.

        A failure is a warning rather than a debug line. A pane that quietly
        does not repaint is exactly the bug this method exists to prevent,
        and it looks identical to the theme not having been applied - so the
        one place that knows better has to say so. A window being torn down
        raises TclError and is expected; anything else is not.
        """
        theme.style_chrome()
        # The shared ttk grid styles resolve their colours once, so a grid
        # in a window this method does not hold - the Resource settings
        # DataGrid - is re-coloured through the global style here rather than
        # by reaching for the window. See theme.restyle_grids.
        theme.restyle_grids()

        for name in ('task_list', 'gantt_chart', 'dashboard_frame',
                     'timeline_frame',
                     'resource_board', 'deliverables_board'):
            pane = getattr(self, name, None)
            if pane is None:
                continue
            try:
                pane.apply_theme()
            except tk.TclError:
                logger.debug("%s has gone; not repainting it", name)
            except Exception:
                logger.warning("Could not repaint %s for the %s appearance; "
                               "it will still be showing the old one",
                               name, appearance, exc_info=True)

    def _create_ui(self):
        """Create the user interface."""
        # Main layout
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Create toolbar (gantt_chart will be set after it's created)
        self.toolbar = Toolbar(
            self, self.project,
            on_project_changed=self.update_all,
            undo_redo_manager=self.undo_redo_manager,
            clipboard_manager=self.clipboard_manager,
            theme_controller=self.theme_controller,
            baseline_manager=self.baseline_manager,
        )
        self.toolbar.grid(row=0, column=0, sticky=tk.EW, padx=10, pady=10)

        # Create main content frame
        content_frame = ctk.CTkFrame(self)
        content_frame.grid(row=1, column=0, sticky=tk.NSEW, padx=10, pady=10)

        content_frame.grid_columnconfigure(0, weight=1)
        content_frame.grid_rowconfigure(0, weight=1)

        # A paned window rather than two grid columns, so the divider between
        # the task list and the chart can be dragged to give either side more
        # room. ttk provides the sash; CTk has no equivalent widget.
        self._configure_sash_style()
        self.content_panes = ttk.PanedWindow(
            content_frame, orient=tk.HORIZONTAL, style='Gantt.TPanedwindow'
        )
        self.content_panes.grid(row=0, column=0, sticky=tk.NSEW, padx=5, pady=5)

        # Create task list
        self.task_list = DragDropTaskList(
            self.content_panes, self.project,
            on_task_select=self.on_task_select,
            on_task_edit=self.edit_task,
            on_project_changed=self.update_all,
            project_tracker=self.project_tracker,
            clipboard_manager=self.clipboard_manager,
            on_status=lambda m: self._show_status_for(TASK_PLANNING_VIEW, m),
        )
        self.content_panes.add(self.task_list, weight=2)

        # Set task list reference in toolbar for copy/paste functionality
        self.toolbar.set_task_list(self.task_list)

        # Create Gantt chart
        self.gantt_chart = GanttChart(
            self.content_panes, self.project,
            width=12, height=8
        )
        self.content_panes.add(self.gantt_chart, weight=3)

        # The other thing the right-hand pane can hold. It is not built
        # here: see _create_timeline_frame. The dashboard is a view of its
        # own now, below - it used to share this pane with the chart,
        # until a footer tab of its own asked it to move (issue #122).
        self.timeline_frame = None

        # Place the divider once the window has its real size
        self.after(120, self._set_initial_sash)

        # Set Gantt chart reference in toolbar for export functionality
        self.toolbar.set_gantt_chart(self.gantt_chart)

        # What View > Charts switches between, and how to build the half
        # that does not exist yet
        self.toolbar.set_content_panes(self.content_panes)
        self.toolbar.set_timeline_factory(self._create_timeline_frame)

        # The chart draws the rows the task list is showing, so the two line
        # up. Both have to exist first: this went in beside the toolbar's
        # set_task_list above, three lines before the chart was built, and
        # the application would not start at all.
        self.gantt_chart.set_task_list(self.task_list)

        # 4-Panel Resource Planning view, overlaid with the paned task view.
        # Lifting one or the other swaps the main viewport.
        self.resource_board = ResourceBoard(
            content_frame, self.project,
            on_status=lambda m: self._show_status_for(
                RESOURCE_PLANNING_VIEW, m),
            on_project_changed=self.update_all,
            project_tracker=self.project_tracker)
        self.toolbar.set_resource_board(self.resource_board)
        self.resource_board.grid(
            row=0, column=0, sticky=tk.NSEW, padx=5, pady=5)

        # The Deliverables view, third widget in the same cell - the footer
        # tab bar lifts whichever of the three is active. See _show_view.
        self.deliverables_board = DeliverablesBoard(
            content_frame, self.project,
            on_status=lambda m: self._show_status_for("Deliverables", m),
            on_project_changed=self.update_all,
            on_task_edit=self.edit_task,
            project_tracker=self.project_tracker)
        self.deliverables_board.grid(
            row=0, column=0, sticky=tk.NSEW, padx=5, pady=5)
        self.toolbar.set_deliverables_board(self.deliverables_board)

        # The Dashboard, fourth widget in the same cell - a full-window
        # view of its own beside the others rather than a picture that
        # stood in for the chart (issue #122). Built here, not lazily, so
        # the footer tab is never asked to wait for one.
        self.dashboard_frame = ProjectDashboardFrame(
            content_frame,
            get_project=lambda: self.project,
            enabled_ids=self._saved_dashboard_panels(),
            on_panels_changed=self._dashboard_panels_changed,
        )
        self.dashboard_frame.grid(
            row=0, column=0, sticky=tk.NSEW, padx=5, pady=5)
        self.toolbar.set_dashboard(self.dashboard_frame)

        # What each footer tab lifts. Task Planning is the paned task view;
        # the other three are the boards overlaid on it.
        self._view_widgets = {
            TASK_PLANNING_VIEW: self.content_panes,
            RESOURCE_PLANNING_VIEW: self.resource_board,
            "Deliverables": self.deliverables_board,
            "Dashboard": self.dashboard_frame,
        }
        #: What each view says to the status bar when it comes to the top -
        #: the line its current selection writes.
        self._view_status = {
            TASK_PLANNING_VIEW: self._task_selection_status,
            RESOURCE_PLANNING_VIEW: self.resource_board.selection_status,
            "Deliverables": self.deliverables_board.selection_status,
            "Dashboard": self.dashboard_frame.selection_status,
        }
        #: Which widget takes the keyboard when each view comes to the
        #: top, so the arrow keys and shortcuts land on the grid the user
        #: is looking at without a click first (issue #116).
        self._view_focus = {
            TASK_PLANNING_VIEW: self.task_list.focus_view,
            RESOURCE_PLANNING_VIEW: self.resource_board.focus_view,
            "Deliverables": self.deliverables_board.focus_view,
            "Dashboard": self.dashboard_frame.focus_view,
        }
        self._active_view = TASK_PLANNING_VIEW

        # Footer with status bar, view tab bar and close button
        self.footer_frame = ctk.CTkFrame(self)
        self.footer_frame.grid(row=2, column=0, sticky=tk.EW, padx=10, pady=(0, 10))
        # The side columns share a uniform group so they are always the same
        # width; without it the centred tabs wandered sideways whenever the
        # status line changed length or the zoom controls left the grid.
        self.footer_frame.grid_columnconfigure(0, weight=1, uniform='footer')
        self.footer_frame.grid_columnconfigure(1, weight=0)
        self.footer_frame.grid_columnconfigure(2, weight=1, uniform='footer')

        self.status_bar = ctk.CTkLabel(
            self.footer_frame, text="Ready", anchor=tk.W,
            height=25, padx=10
        )
        self.status_bar.grid(row=0, column=0, sticky=tk.W)

        # View-mode tab bar, centred in the footer.  The first tab is the
        # default.
        self._tab_names = [TASK_PLANNING_VIEW, RESOURCE_PLANNING_VIEW,
                           "Deliverables", "Dashboard"]
        self.resource_switch_frame = ctk.CTkFrame(
            self.footer_frame, fg_color="transparent")
        self.resource_switch_frame.grid(row=0, column=1, sticky="",
                                        padx=(5, 5))

        # A segmented control, the same style the Settings window's tabs use,
        # rather than a row of separate buttons.
        self._view_tabs = ctk.CTkSegmentedButton(
            self.resource_switch_frame,
            values=self._tab_names,
            font=ctk.CTkFont(size=13),
            command=self._on_tab_selected,
        )
        self._view_tabs.set(TASK_PLANNING_VIEW)
        self._view_tabs.pack()

        # The chart's zoom controls belong to the status bar, the way the
        # reference tool places them - a strip inside the chart's own pane
        # used to take height from the canvas and leave the bottom rows a
        # step out of line with the task list (issue #70)
        self._zoom_controls = self.gantt_chart.build_zoom_controls(
            self.footer_frame)
        self._zoom_controls.grid(row=0, column=2, sticky=tk.E)

        # The clipboard needs a widget to reach the desktop's own
        self.clipboard_manager.set_clipboard_widget(self)

        # Set up clipboard keyboard bindings
        # These will be properly initialized after task_list is created
        self._setup_clipboard_bindings()

        # Style the ttk scrollbars and pane divider. The 'clam' theme is
        # selected once at startup by theme.initialise_ttk_styles(), so this
        # no longer gets reset by a pane creating its own Treeview.
        theme.style_chrome()

        # Task Planning view is the default.  The resource board is created
        # later in the same cell, so lift the paned view now.
        self.content_panes.lift()

    def _create_dashboard_frame(self):
        """
        The dashboard - built with the other views at startup (issue #122).

        DEVELOPMENT NOTES:
        ------------------
        It used to be made lazily, the first time View > Charts asked for
        it, and lived in the chart's pane. It is a footer view of its own
        now and exists from the start; this stays as the answer to
        toolbar.set_dashboard_factory, which any caller that asks still
        gets - it is handed the frame the window already has.
        """
        return self.dashboard_frame

    def _create_timeline_frame(self):
        """
        Build the timeline the first time somebody asks for it (issue #83).

        Same lazy pattern as the dashboard: built into the paned window
        but not added to it - showing it is the toolbar's business.
        """
        if self.timeline_frame is None:
            from gantt_app.views.timeline_view import TimelineFrame
            self.timeline_frame = TimelineFrame(
                self.content_panes,
                get_project=lambda: self.project,
                style_id=self._saved_timeline_style(),
                on_style_changed=self._timeline_style_changed,
            )
            self.toolbar.set_timeline(self.timeline_frame)
            logger.info("Built the timeline")
        return self.timeline_frame

    # -- the boards' remembered choices ------------------------------------

    @staticmethod
    def _saved_dashboard_panels():
        """The panel selection the settings kept, or all of them (#66)."""
        from gantt_app.views import preferences
        saved = preferences._read_settings().get('dashboard_panels')
        return saved if isinstance(saved, list) else None

    @staticmethod
    def _dashboard_panels_changed(enabled):
        """Keep the panel selection in the application settings (#66)."""
        from gantt_app.views import preferences
        preferences._write_key('dashboard_panels', list(enabled))

    @staticmethod
    def _saved_timeline_style():
        """The timeline style the settings kept, or the default (#83)."""
        from gantt_app.views import preferences
        saved = preferences._read_settings().get('timeline_style')
        return saved if isinstance(saved, str) else None

    @staticmethod
    def _timeline_style_changed(style_id):
        """Keep the picked timeline style in the settings (#83)."""
        from gantt_app.views import preferences
        preferences._write_key('timeline_style', style_id)

    def _configure_sash_style(self):
        """
        Give the divider a visible grip, in the appearance now in force.

        DEVELOPMENT NOTES:
        ------------------
        The default sash is a couple of pixels wide and easy to miss. The
        'clam' theme, which the task list already selects for its grid lines,
        honours sash thickness and colour.

        The colours used to be written here as light greys, so the divider
        was pale on a dark window and stayed pale - a theme change never
        came back to this method. They are a palette pair now and this is
        one call into theme.style_chrome, which _theme_changed makes again
        on every change.
        """
        theme.style_chrome()

    def _setup_clipboard_bindings(self):
        """
        Bind the clipboard shortcuts to the task list's own actions.

        DEVELOPMENT NOTES:
        ------------------
        The shortcuts do exactly what the toolbar and the right-click menu
        do, by calling the same methods, so the three cannot drift apart.
        They used to reach the clipboard service directly and work out for
        themselves where a paste should land, which is how pressing the
        shortcut came to nest the copy inside the selected task while the
        menu put it beside that task.

        Which modifier this binds - Command on a Mac, Control elsewhere -
        is settled by gantt_app.utils.shortcuts; see setup_keyboard_bindings.
        """
        setup_keyboard_bindings(self, self._copy_selection,
                                self._cut_selection, self._paste_selection,
                                on_delete=self._delete_selection)

    def _clipboard_target(self):
        """The object and operation family the active view copies."""
        if self._active_view == "Deliverables":
            return getattr(self, 'deliverables_board', None), 'deliverables'
        if (self._active_view != TASK_PLANNING_VIEW
                or not self._task_list_ready()):
            return None, None
        return self.task_list, 'tasks'

    def _copy_selection(self):
        """Copy the selected rows of the view on top."""
        target, kind = self._clipboard_target()
        if kind == 'deliverables' and target is not None:
            target.copy_deliverables()
        elif kind == 'tasks':
            selected = target.get_selected_task_ids()
            if selected:
                target.copy_tasks(selected)

    def _cut_selection(self):
        """Cut the selected rows of the view on top."""
        target, kind = self._clipboard_target()
        if kind == 'deliverables' and target is not None:
            target.cut_deliverables()
        elif kind == 'tasks':
            selected = target.get_selected_task_ids()
            if selected:
                target.cut_tasks(selected)

    def _paste_selection(self):
        """Paste at the row the cursor is on, in the view on top."""
        target, kind = self._clipboard_target()
        if kind == 'deliverables' and target is not None:
            target.paste_deliverables()
        elif kind == 'tasks':
            target.paste_tasks()

    def _delete_selection(self):
        """
        Delete the selected rows of the view on top.

        DEVELOPMENT NOTES:
        ------------------
        The toolbar's own dispatch is used rather than a second routing
        written here, so the shortcut, the ribbon button and the menu entry
        cannot drift apart - the same press, whichever way it arrived
        (issue #114).
        """
        toolbar = getattr(self, 'toolbar', None)
        dispatch = getattr(toolbar, '_delete_selected_tasks', None)
        if callable(dispatch):
            dispatch()

    def _task_list_ready(self) -> bool:
        """Whether there is a task list for a shortcut to act on."""
        return bool(getattr(self, 'task_list', None))

    def _show_view(self, name: str):
        """
        Bring the widget a footer tab names to the top of the content cell.

        Every view shares one grid cell and lift() picks the front one.
        A board gets refreshed before it is shown - a plan edited on the
        task view while the board was underneath would otherwise show one
        change behind - and on_shown settles whatever needs a real width.
        """
        try:
            widget = self._view_widgets.get(name)
            if widget is None:
                return
            self._active_view = name
            self._set_active_tab(name)
            # The ribbon keeps a group for the view on top - Resource
            # Planning lends the View page its Usage Grid toggle.
            toolbar = getattr(self, 'toolbar', None)
            context = getattr(toolbar, 'set_view_context', None)
            if callable(context):
                context(name)
            refresh = getattr(widget, 'refresh', None)
            if callable(refresh):
                refresh()
            widget.lift()
            # The zoom controls are the chart's; they go away with the view
            # that shows it rather than sitting live under another board
            controls = getattr(self, '_zoom_controls', None)
            if controls is not None:
                if name == TASK_PLANNING_VIEW:
                    controls.grid()
                else:
                    controls.grid_remove()
            on_shown = getattr(widget, 'on_shown', None)
            if callable(on_shown):
                widget.after_idle(on_shown)
            # The keyboard belongs to the view on top: its grid gets the
            # focus so the arrow keys move its rows, not the pick a
            # hidden view was left holding (issue #116).
            focus = getattr(self, '_view_focus', {}).get(name)
            if focus is not None:
                widget.after_idle(focus)
            # The status bar belongs to the view on top: it shows that
            # view's selection, not the pick the previous view left behind.
            describe = self._view_status.get(name)
            text = describe() if describe else None
            self._show_status(text or "Ready")
            logger.info("Switched to %s view", name)
        except tk.TclError:
            logger.debug("View widgets are being destroyed; nothing to lift")
        except Exception:
            # A selection asked for mid-rebuild may fail for reasons other
            # than teardown; a view switch should never die on the line
            # under the window.
            logger.debug("Could not describe the %s selection", name)

    def _current_view_tab(self) -> str:
        """Which view is on top now, as the tab bar names it."""
        return self._active_view

    def _on_tab_selected(self, name: str):
        """Handle a selection in the footer view-tab bar."""
        tabs = getattr(self, '_view_tabs', None)
        if tabs is None:
            return
        if name == self._active_view:
            return
        self._show_view(name)

    def _set_active_tab(self, name: str):
        """Reflect the active view in the footer tab bar."""
        tabs = getattr(self, '_view_tabs', None)
        if tabs is None:
            return
        if tabs.get() != name:
            # Does not fire the command, so no re-entry into _on_tab_selected.
            tabs.set(name)

    def _show_status(self, message: str):
        """Put a line from the task list into the status bar."""
        try:
            self.status_bar.configure(text=message)
        except (AttributeError, tk.TclError):
            logger.debug("No status bar to show %r on", message)

    def _show_status_for(self, view_name: str, message: str):
        """
        Show a view's line only while that view is on top.

        Every view owns the same status bar; a board rebuilt or reselected
        while it sits under another view must not overwrite the line the
        reader is looking at.
        """
        if getattr(self, '_active_view', TASK_PLANNING_VIEW) == view_name:
            self._show_status(message)

    def _task_selection_status(self):
        """The status line for the task list's selection, or None."""
        task_list = getattr(self, 'task_list', None)
        ids = task_list.get_selected_task_ids() if task_list else []
        task = self.project.get_task_by_id(ids[0]) if ids else None
        return task_status_line(task) if task is not None else None

    def _set_initial_sash(self):
        """Put the divider at a sensible starting position."""
        try:
            if not self.content_panes.winfo_exists():
                return
            width = self.content_panes.winfo_width()
            if width > 200:
                # Roughly 40 percent for the task list, the rest for the chart
                self.content_panes.sashpos(0, int(width * 0.4))
        except tk.TclError:
            pass

    def on_task_select(self, task: Task):
        """Handle task selection in the task list."""
        # Update status bar - but only while the task view is on top: a
        # programmatic reselection during a rebuild must not overwrite the
        # line another view is showing.
        self._show_status_for(TASK_PLANNING_VIEW, task_status_line(task))

        # Highlight task in Gantt chart (could be implemented)
        self.gantt_chart.update_chart()

    def edit_task(self, task: Task):
        """
        Open the task edit dialog, or bring the open one forward.

        RETURNS:
        --------
        EditTaskDialog
            The window now editing this task, whether it was just built or
            was already up.

        DEVELOPMENT NOTES:
        ------------------
        One editor per task. Every open built another window: six opens of
        the same row left six identical dialogs stacked on top of one
        another, each transient over this one and each racing the others for
        the input grab. Whichever won it received the typing and the rest
        took nothing, so the Name field on the window the reader was looking
        at did nothing when typed into - reported as issue #6, and as
        "after about 6 opens it suddenly becomes uneditable", which is
        exactly what it was.

        They were not only inert. Two editors on one task both hold their own
        copy of it and both save, so whichever was closed last quietly undid
        the other's edits.

        The register is keyed by task id and cleared when the window goes.
        <Destroy> fires for every widget inside the dialog as well as for the
        dialog itself, so the handler checks which it was given; forgetting
        the entry on a child's teardown would let the next open build a
        second window while the first was still up.

        The dialog is not waited on. It is modal through its own grab, and
        nothing here needs its result - the work is done by the callbacks it
        was given. wait_window() only blocked this caller, and this caller is
        reached from the right-click menu, which on macOS is a native menu
        whose tracking loop tk_popup does not return from until the menu has
        finished. Opening the form from that loop and then entering a second
        one inside it left the application with a spinning cursor and no
        dialog anybody could reach - and no way out but Force Quit. See
        TaskContextMenu._after_menu, which defers these entries onto the idle
        queue for the same reason.
        """
        existing = self._open_task_editors.get(task.id)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    existing.focus_force()
                    logger.info("Task %s is already open for editing", task.id)
                    return existing
            except tk.TclError:
                pass
            self._open_task_editors.pop(task.id, None)

        dialog = EditTaskDialog(
            self, task, self.project,
            on_save=self.on_task_saved,
            on_delete=self.on_task_deleted,
            project_tracker=self.project_tracker,
            # Save & New continues from the task just edited, so the new one
            # lands beside it rather than at the end of the plan
            on_new=lambda anchor=task.id: self.task_list.create_task(
                "Task", anchor
            ),
        )
        self._open_task_editors[task.id] = dialog

        def forget(event, task_id=task.id, window=dialog):
            """Drop the register's entry when its window goes."""
            if event.widget is not window:
                return                  # a widget inside it, not the dialog
            if self._open_task_editors.get(task_id) is window:
                del self._open_task_editors[task_id]

        try:
            dialog.bind('<Destroy>', forget, add='+')
        except tk.TclError:
            logger.debug("Could not watch the editor for task %s", task.id)

        return dialog

    def on_task_saved(self, task: Task):
        """Handle task save from edit dialog."""
        self.update_all()
        self.status_bar.configure(text=f"Task '{task.name}' updated successfully")

    def on_task_deleted(self, task_id: str):
        """Handle task deletion."""
        # The deletion is already handled by EditTaskDialog with undo support
        # Just update the UI
        self.update_all()
        self.status_bar.configure(text="Task deleted successfully")

    def update_all(self):
        """
        Settle the schedule, then update every component.

        DEVELOPMENT NOTES:
        ------------------
        Rescheduling happens here because this is what every mutation path
        already calls - the toolbar, the dialogs, the task list and the
        importers all end up in update_all. Links used to be applied only at
        the moment one was created, so moving a predecessor afterwards left
        everything downstream of it where it was.

        reschedule returns whether anything moved and is a no-op on a settled
        plan, so calling it on every refresh costs a single pass.

        A refresh that sets another change off - a callback on a widget the
        rebuild touched - must not nest a second full rebuild inside the
        first: it marks the plan dirty again, and the refresh runs once
        more when this one finishes.
        """
        if getattr(self, '_updating_all', False):
            self._update_all_again = True
            return
        self._updating_all = True
        try:
            self._update_all_now()
        finally:
            self._updating_all = False
            again = getattr(self, '_update_all_again', False)
            self._update_all_again = False
        if again:
            self.update_all()

    def _update_all_now(self):
        """The refresh itself; update_all guards it against re-entry."""
        # Track unsaved changes unless the caller is resetting the project
        if not self._dirty_tracking_suspended:
            self.mark_dirty()

        # From whichever end the plan is scheduled from; a plan scheduled
        # forward gets exactly what it always got. See Project.apply_schedule.
        if self.project.apply_schedule():
            logger.debug("Rescheduled %r after a change", self.project.name)

        # Deliverable progress is derived from its sub-deliverables and its
        # assigned tasks, so a task edit recomputes it here rather than the
        # board keeping a number that can drift. Undo works the same way -
        # the recomputed value follows the restored inputs.
        if self.project.roll_up_deliverables():
            logger.debug("Deliverable progress re-rolled after a change")

        self.task_list.update_task_list()

        # A highlight paints membership, not a remembered set of ids - a
        # row edited out of the filter leaves the yellow on its own,
        # without waiting for the filter to be picked again (issue #67).
        toolbar = getattr(self, 'toolbar', None)
        if toolbar is not None:
            toolbar.refresh_highlight()

        self.gantt_chart.update_chart()

        self._refresh_dependent_views()
        self._update_title()
        self._refresh_status_bar()

    def _refresh_dependent_views(self) -> None:
        """Refresh the boards and panes that read the same project."""
        # The Deliverables tab reads the same plan; an edit on the task side
        # reaching it late would leave it showing a list that has changed.
        deliverables_board = getattr(self, 'deliverables_board', None)
        if deliverables_board is not None:
            try:
                deliverables_board.refresh()
            except tk.TclError:
                logger.debug("The deliverables board has gone; "
                             "not refreshing it")

        # The Resource Planner reads the same pool; a resource added in
        # Resource Information used to reach it only on the next view
        # switch (issue #125).
        resource_board = getattr(self, 'resource_board', None)
        if resource_board is not None:
            try:
                resource_board.refresh()
            except tk.TclError:
                logger.debug("The resource board has gone; "
                             "not refreshing it")

        # Only when they have been built. They read the same plan the
        # other two do, so a change that reaches the chart and not them
        # leaves a board describing a plan that no longer exists
        if self.dashboard_frame is not None:
            try:
                self.dashboard_frame.refresh()
            except tk.TclError:
                logger.debug("The dashboard has gone; not refreshing it")
        if self.timeline_frame is not None:
            try:
                self.timeline_frame.refresh()
            except tk.TclError:
                logger.debug("The timeline has gone; not refreshing it")

    def _refresh_status_bar(self) -> None:
        """Refresh the selection-led project summary in the status bar."""
        describe = getattr(self, '_view_status', {}).get(
            getattr(self, '_active_view', ''))
        try:
            selected = describe() if describe else None
        except (tk.TclError, AttributeError):
            # A tree mid-rebuild answers nothing; the summary stands in.
            selected = None
        if selected is not None:
            self.status_bar.configure(text=selected)
        elif self.project.tasks:
            milestone_count = sum(1 for t in self.project.tasks if t.is_milestone)
            task_count = len(self.project.tasks) - milestone_count
            self.status_bar.configure(
                text=f"Project: {self.project.name} | "
                     f"Tasks: {task_count} | Milestones: {milestone_count}"
            )
        else:
            self.status_bar.configure(text=f"Project: {self.project.name} | No tasks")

    def _on_callback_error(self, exc_type, exc_value, exc_traceback):
        """
        Log an exception raised inside a Tk callback and tell the user.

        PARAMETERS:
        -----------
        exc_type, exc_value, exc_traceback
            The exception, as Tkinter passes it to report_callback_exception.

        DEVELOPMENT NOTES:
        ------------------
        Without this, an error while building a dialog left an empty window
        on screen and nothing in the log; the traceback went to a stderr that
        nobody sees. Every UI failure is now recorded with its stack and
        named in the status bar.
        """
        logger.error("Unhandled error in a UI callback",
                     exc_info=(exc_type, exc_value, exc_traceback))
        try:
            self.status_bar.configure(
                text=f"Error: {exc_value} - see the Log window for details"
            )
        except Exception:
            pass

    def _update_title(self):
        """Refresh the window title to show the file name and dirty state."""
        file_path = getattr(self.project, 'file_path', None)
        if file_path:
            label = Path(file_path).stem
        elif (self.project.name_was_set and self.project.name
              and self.project.name != 'New Project'):
            label = self.project.name
        else:
            label = 'New Project'
        title = f"{label} - PySimplePMT"
        if self.is_dirty:
            title += " *"
        self.title(title)
        logger.debug("Window title updated to %r", title)

    def mark_dirty(self):
        """Mark the current project as having unsaved changes."""
        self.is_dirty = True
        logger.info("Project marked as dirty")
        self._update_title()

    def mark_clean(self):
        """Mark the current project as saved and resume dirty tracking."""
        self.is_dirty = False
        self._dirty_tracking_suspended = False
        logger.info("Project marked as clean")
        self._update_title()

    def check_unsaved_changes(
        self,
        title: str = "Unsaved Changes",
        message: Optional[str] = None,
    ) -> str:
        """Prompt the user when there are unsaved changes.

        Returns 'save', 'discard', or 'cancel'.
        """
        if not self.is_dirty:
            logger.debug("No unsaved changes; proceeding without prompt")
            return "discard"

        if message is None:
            message = (
                "You have unsaved changes in your current project.\n\n"
                "Do you want to save before proceeding?"
            )

        logger.info("Prompting user about unsaved changes")
        response = messagebox.askyesnocancel(
            title,
            message,
            icon="warning",
        )

        if response is True:
            logger.info("User chose to save before proceeding")
            return "save"
        elif response is False:
            logger.info("User chose to discard changes")
            return "discard"
        else:
            logger.info("User cancelled the unsaved-changes prompt")
            return "cancel"

    def save_project(self) -> bool:
        """Save the project and return whether it is now clean."""
        logger.info("Saving project via toolbar")
        self.toolbar.save_project()
        clean = not self.is_dirty
        logger.info("Save complete; project is clean=%s", clean)
        return clean

    def on_close(self):
        """
        Handle application close.

        DEVELOPMENT NOTES:
        ------------------
        Everything before the final teardown is best effort. This runs from
        the window manager's close button, and anything that raises here
        leaves the user with a window they cannot shut: an earlier version
        called ctk.messagebox, which does not exist, so the AttributeError
        escaped and destroy() was never reached.

        Teardown also closes any remaining Toplevel windows. A stray popup
        keeps the Tk main loop alive, so the process would linger after the
        main window disappeared.
        """
        try:
            if self.is_dirty:
                # Unsaved work: offer to save, and let Cancel call it off.
                action = self.check_unsaved_changes(
                    title="Close PySimplePMT",
                    message=("You have unsaved changes.\n\nSave your work "
                             "before closing PySimplePMT?"),
                )
                if action == "cancel":
                    logger.info("Application close cancelled at the save prompt")
                    return
                if action == "save" and not self.save_project():
                    return
            else:
                # Nothing unsaved, but closing the whole application is still
                # worth confirming (issue #21) rather than quitting on a
                # stray click of the window's close button.
                if not messagebox.askyesno(
                    "Close PySimplePMT",
                    "Are you sure you want to close PySimplePMT?",
                    icon="question",
                ):
                    logger.info("Application close cancelled by user")
                    return
        except Exception:
            logger.exception("Error while preparing to exit; closing anyway")

        self.mark_clean()
        self._shutdown()

    def _shutdown(self):
        """Destroy every window and stop the main loop."""
        try:
            from gantt_app.views.toolbar import DropdownButton
            DropdownButton.close_open_menu()
        except Exception:
            logger.exception("Could not close an open dropdown menu")

        # Any surviving Toplevel keeps the main loop running
        for child in self.winfo_children():
            if isinstance(child, tk.Toplevel):
                try:
                    child.destroy()
                except tk.TclError:
                    pass

        logger.info("Application closing")

        try:
            self.quit()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass



    def show_welcome_dialog(self):
        """Display the startup project-selection modal."""
        logger.info("Showing welcome dialog")
        if self.startup_settings is None:
            self.startup_settings = StartupSettings()
        WelcomeModal(self, self.startup_settings.recent, self._on_welcome_select)

    def _on_welcome_select(self, mode: str, payload: Optional[str] = None):
        """Handle a choice from the Welcome modal."""
        logger.info("Welcome selection: mode=%r payload=%r", mode, payload)
        if mode == "new":
            self._start_new_project()
        elif mode == "open":
            self._load_file_path(payload)
        elif mode == "sample":
            self._load_sample_project()
        elif mode == "recent":
            self._load_recent_project(payload)
        elif mode == "cancel":
            self.on_close()

    def _start_new_project(self, name: str = "New Project"):
        """Initialize a fresh, empty project."""
        logger.info("Starting new empty project named %r", name)
        self.toolbar.current_file_path = None
        self.toolbar._file_name_locked = False
        self.toolbar._blank_project(name)

        self.toolbar._forget_the_previous_plan()
        self.update_all()
        self.mark_clean()

    def _load_sample_project(self):
        """Load the built-in sample project."""
        logger.info("Loading built-in sample project")
        self.toolbar._blank_project(self.project.name)

        self._create_sample_data()
        self.toolbar._forget_the_previous_plan()
        self.update_all()
        self.mark_clean()

    def _load_recent_project(self, path: str):
        """Open a recent project, cleaning the list if it no longer exists."""
        logger.info("Loading recent project from %r", path)
        if not path or not os.path.exists(path):
            logger.warning("Recent project not found: %r", path)
            messagebox.showwarning(
                "Project Not Found",
                f"The project file could not be found:\n{path}\n\n"
                "It will be removed from the recent list.",
            )
            if path and self.startup_settings is not None:
                self.startup_settings.remove(path)
            self.show_welcome_dialog()
            return

        self.toolbar.load_project_path(path)

    def _load_file_path(self, path: str):
        """Open a project from a file path given at launch."""
        logger.info("Loading startup file %r", path)
        if not os.path.exists(path):
            logger.warning("Startup file not found: %r", path)
            messagebox.showerror(
                "File Not Found",
                f"The project file could not be found:\n{path}",
            )
            self.show_welcome_dialog()
            return

        self.toolbar.load_project_path(path)

# Message boxes and file choosers that stay native on every desktop:
# Tk's own are native on macOS and Windows but drawn by Tk on X11.
# Aliased so the call sites below read exactly as they always have.
from gantt_app.views import dialogs as messagebox
from datetime import timedelta


def _announce_startup() -> None:
    """
    The first line of every run's log.

    Every version writes to the same log file, so without the number in
    the opening line there is no telling afterwards which version an
    error further down came from (issue #132).
    """
    logger.info("Starting PySimplePMT %s", __version__)


def main():
    """Run the main application."""
    # Set logging up before anything else, so a failure during construction
    # is recorded rather than lost - a packaged build has no console
    setup_logging()
    install_exception_hook()

    _announce_startup()
    log_path = get_log_file_path()
    if log_path:
        logger.info("Logging to %s", log_path)

    startup_settings = StartupSettings()
    file_args = [a for a in sys.argv[1:] if not a.startswith("-")]

    logger.info("Startup arguments: %s", file_args)

    try:
        if file_args:
            initial_file = file_args[0]
            logger.info("Opening file from command line: %r", initial_file)
            app = GanttApp(
                startup_settings=startup_settings,
                initial_file=initial_file,
            )
            app._load_file_path(initial_file)
        else:
            logger.info("No startup file; opening welcome dialog")
            app = GanttApp(
                startup_settings=startup_settings,
                show_welcome=True,
            )
            app.show_welcome_dialog()

        app.mainloop()
        logger.info("Application closed")
    except Exception as e:
        logger.exception("Failed to start application")
        # Show error message
        root = ctk.CTk()
        root.withdraw()
        messagebox.showerror("Error", f"Failed to start application: {e}")
        root.destroy()
        sys.exit(1)


if __name__ == "__main__":
    main()
