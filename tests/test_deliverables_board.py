"""
Tests for the Deliverables board - the #100-#109 package.

WHY THIS MODULE EXISTS:
======================
The deliverable issues covered a lot of small ground on the one widget: the
way a row is numbered and coloured, the words on its columns and menus, the
clipboard the task list already had, the editor a double-click opens and the
health flags the whole list is judged by. These tests pin the parts that
were asked for, so the next change to the board cannot quietly take one
back.

The board is built over a real CTk root the same way test_statusbar_bdd's
application fixture builds it; conftest's one_tk_root_at_a_time fixture
takes each root down again.
"""

import unittest
from datetime import datetime, timedelta

import customtkinter as ctk

from gantt_app.core.deliverable import Deliverable
from gantt_app.core.models import Project, Task
from gantt_app.utils.undoredo import ProjectStateTracker, UndoRedoManager
from gantt_app.views.deliverables_board import DeliverablesBoard


YESTERDAY = datetime.now() - timedelta(days=1)
TOMORROW = datetime.now() + timedelta(days=1)
NEXT_WEEK = datetime.now() + timedelta(days=7)


def _deliverable(deliverable_id, name='D', **kwargs):
    return Deliverable.create(name=name, deliverable_id=deliverable_id,
                              **kwargs)


class BoardTestCase(unittest.TestCase):
    """A board over a small plan; every test gets a fresh one."""

    def setUp(self):
        self.root = ctk.CTk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.project = Project(name='P')
        self.tracker = ProjectStateTracker(
            self.project, UndoRedoManager())
        self.board = DeliverablesBoard(
            self.root, self.project, project_tracker=self.tracker)

    def _add(self, deliverable_id, name='D', **kwargs):
        row = _deliverable(deliverable_id, name, **kwargs)
        self.project.deliverables.append(row)
        self.board.refresh()
        return row


class TestTheColumns(BoardTestCase):
    """What the rows are called and how they read - #105, #106, #107."""

    def test_the_owner_column_is_called_responsible(self):
        self.assertIn('Responsible', self.board.COLUMNS)
        self.assertNotIn('Assignee', self.board.COLUMNS)

    def test_the_gutter_numbers_deliverables_with_a_d(self):
        self._add('001', 'First')
        self._add('002', 'Second')
        labels = [self.board.id_tree.item(i, 'text')
                  for i in self.board.id_tree.get_children('')]
        self.assertTrue(labels[0].startswith('D-001'),
                        labels)
        self.assertTrue(labels[1].startswith('D-002'),
                        labels)

    def test_a_task_row_keeps_the_plan_number(self):
        self.project.tasks = [
            Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6))]
        self._add('001', 'D', task_ids=['001'])
        task_iid = DeliverablesBoard._task_row_id('001', '001')
        self.assertEqual(
            self.board.id_tree.item(task_iid, 'text'), '001')

    def test_a_task_row_wears_the_muted_tag(self):
        self.project.tasks = [
            Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6))]
        self._add('001', 'D', task_ids=['001'])
        task_iid = DeliverablesBoard._task_row_id('001', '001')
        self.assertIn('task_row', self.board.tree.item(task_iid, 'tags'))

    def test_a_row_wears_its_health_colour(self):
        self._add('001', 'Late', due_date=YESTERDAY, progress=40)
        self.assertIn('health_overdue',
                      self.board.tree.item('001', 'tags'))

    def test_no_two_tags_on_a_row_claim_the_same_option(self):
        """
        #121: a health colour that shares an option with the band tag is
        a colour Tk's tag priority gets to choose - and it chose the
        banding. Each tag on a row may set an option only once: the band
        owns the background, the health tag the foreground.
        """
        self._add('001', 'Late', due_date=YESTERDAY, progress=40)
        claimed = {}
        for tag in self.board.tree.item('001', 'tags'):
            for option, value in self.board.tree.tag_configure(
                    tag).items():
                if not value:
                    continue
                self.assertNotIn(
                    option, claimed,
                    f"tags {claimed.get(option)} and {tag} both set "
                    f"{option}")
                claimed[option] = tag


class TestTheClipboard(BoardTestCase):
    """Copy, cut and paste for deliverable branches - issue #109."""

    def test_copy_then_paste_places_a_sibling_copy_after_the_anchor(self):
        parent = self._add('001', 'Parent')
        self._add('002', 'Child', parent_id='001')
        other = self._add('003', 'Other')

        self.board.copy_deliverables(['001'])
        self.assertEqual(len(self.board._clipboard_items), 1)
        self.assertEqual(len(self.board._clipboard_items[0]['children']), 1)

        self.board.tree.focus('003')
        self.board.tree.selection_set('003')
        self.board.paste_deliverables()

        order = self.project.deliverable_display_order()
        # The copy, with its child, sits right after the anchor row.
        self.assertEqual(order[3].name, 'Parent')
        self.assertIsNone(order[3].parent_id)
        self.assertEqual(order[4].name, 'Child')
        self.assertEqual(order[4].parent_id, order[3].id)
        self.assertNotEqual(order[3].id, '001')

    def test_paste_as_sub_deliverable_nests_under_the_anchor(self):
        self._add('001', 'Source')
        self._add('002', 'Target')
        self.board.copy_deliverables(['001'])
        self.board.tree.focus('002')
        self.board.tree.selection_set('002')
        self.board.paste_deliverables(inside=True)

        target = self.project.get_deliverable_by_id('002')
        children = self.project.get_sub_deliverables('002')
        self.assertEqual([c.name for c in children], ['Source'])

    def test_cut_removes_and_paste_brings_the_branch_back(self):
        self._add('001', 'Parent')
        self._add('002', 'Child', parent_id='001')
        self._add('003', 'Other')

        self.board.cut_deliverables(['001'])
        self.assertIsNone(self.project.get_deliverable_by_id('001'))
        self.assertIsNone(self.project.get_deliverable_by_id('002'))

        self.board.tree.focus('003')
        self.board.tree.selection_set('003')
        self.board.paste_deliverables()

        names = [d.name for d in self.project.deliverable_display_order()]
        self.assertIn('Parent', names)
        self.assertIn('Child', names)

    def test_a_cut_and_paste_is_one_undo_step_each(self):
        self._add('001', 'Parent')
        self._add('002', 'Child', parent_id='001')

        self.board.cut_deliverables(['001'])
        self.assertIsNone(self.project.get_deliverable_by_id('001'))
        self.assertTrue(self.tracker.manager.undo())
        self.assertIsNotNone(self.project.get_deliverable_by_id('002'))


class TestTheDoubleClick(BoardTestCase):
    """What a double-click reaches - issues #101 and #103."""

    def test_a_deliverable_row_opens_the_editor(self):
        self._add('001', 'First', details='accept me')
        self.board._open_editor('001')
        windows = [w for w in self.root.winfo_children()
                   if isinstance(w, ctk.CTkToplevel)]
        self.assertEqual(len(windows), 1)
        self.assertIn('Edit Deliverable', windows[0].title())
        windows[0].destroy()

    def test_a_task_row_opens_the_task_editor(self):
        self.project.tasks = [
            Task(id='001', name='Work', start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6))]
        self._add('001', 'D', task_ids=['001'])

        opened = []
        self.board.on_task_edit = opened.append
        task_iid = DeliverablesBoard._task_row_id('001', '001')
        self.board._open_task_editor(task_iid)
        self.assertEqual([t.id for t in opened], ['001'])


class TestTheEditorTasksTab(BoardTestCase):
    """The deliverable editor's Tasks tab - issue #123."""

    @staticmethod
    def _walk(widget):
        yield widget
        for child in widget.winfo_children():
            yield from TestTheEditorTasksTab._walk(child)

    def _editor(self, deliverable_id):
        self.board._open_editor(deliverable_id)
        windows = [w for w in self.root.winfo_children()
                   if isinstance(w, ctk.CTkToplevel)]
        self.assertEqual(len(windows), 1)
        return windows[0]

    def _save(self, window):
        for widget in self._walk(window):
            if isinstance(widget, ctk.CTkButton) \
                    and widget.cget('text') == 'Save':
                widget.invoke()
                return
        self.fail("the editor has no Save button")

    def _tasks_tab(self, window):
        from gantt_app.views.deliverables_tab import DeliverableTasksTab
        tabs = [w for w in self._walk(window)
                if isinstance(w, DeliverableTasksTab)]
        self.assertEqual(len(tabs), 1)
        return tabs[0]

    def _tasks(self):
        self.project.tasks = [
            Task(id='001', name='Dig', start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6)),
            Task(id='002', name='Fill', start_date=datetime(2026, 1, 7),
                 end_date=datetime(2026, 1, 8))]

    def test_the_editor_is_tabbed_like_the_task_editor(self):
        """General holds the fields; Tasks holds the membership (#123)."""
        self._add('001', 'First')
        window = self._editor('001')
        tabviews = [w for w in self._walk(window)
                    if isinstance(w, ctk.CTkTabview)]
        self.assertEqual(len(tabviews), 1)
        self.assertIn('General', tabviews[0]._tab_dict)
        self.assertIn('Tasks', tabviews[0]._tab_dict)
        window.destroy()

    def test_assigned_tasks_arrive_ticked(self):
        """The deliverable's own membership is what opens ticked."""
        self._tasks()
        self._add('001', 'First', task_ids=['001'])
        window = self._editor('001')
        self.assertEqual(self._tasks_tab(window).selected_ids(), {'001'})
        window.destroy()

    def test_ticking_and_saving_writes_the_membership(self):
        """A tick lands on Save, in the one undoable write (#123)."""
        self._tasks()
        row = self._add('001', 'First', task_ids=['001'])
        window = self._editor('001')
        tab = self._tasks_tab(window)
        tab._vars['001'].set(False)
        tab._vars['002'].set(True)
        self._save(window)

        self.assertEqual(row.task_ids, ['002'])
        self.assertTrue(self.tracker.manager.undo())
        self.assertEqual(row.task_ids, ['001'])

    def test_no_tasks_says_so_instead_of_listing_nothing(self):
        """An empty plan gets a sentence, not a blank checklist."""
        self._add('001', 'First')
        window = self._editor('001')
        labels = [w.cget('text') for w in self._walk(window)
                  if isinstance(w, ctk.CTkLabel)]
        self.assertTrue(any('No tasks yet' in text for text in labels),
                        labels)
        window.destroy()


class TestTheTaskPicker(BoardTestCase):
    """The right-click checklist window - issue #100."""

    @staticmethod
    def _walk(widget):
        yield widget
        for child in widget.winfo_children():
            yield from TestTheTaskPicker._walk(child)

    def _tasks(self):
        self.project.tasks = [
            Task(id='001', name='Dig', start_date=datetime(2026, 1, 5),
                 end_date=datetime(2026, 1, 6)),
            Task(id='002', name='Fill', start_date=datetime(2026, 1, 7),
                 end_date=datetime(2026, 1, 8))]

    def _picker(self, deliverable_id='001'):
        self.board._open_task_picker(deliverable_id)
        windows = [w for w in self.root.winfo_children()
                   if isinstance(w, ctk.CTkToplevel)]
        self.assertEqual(len(windows), 1)
        return windows[0]

    def _tree(self, window):
        from tkinter import ttk
        trees = [w for w in self._walk(window)
                 if isinstance(w, ttk.Treeview)]
        self.assertEqual(len(trees), 1)
        return trees[0]

    def _button(self, window, text):
        for widget in self._walk(window):
            if isinstance(widget, ctk.CTkButton) \
                    and widget.cget('text') == text:
                return widget
        self.fail(f"the picker has no {text} button")

    def test_the_picker_draws_every_task(self):
        """Rows on screen - the crash left the window empty (issue #100)."""
        self._tasks()
        self._add('001', 'First', task_ids=['001'])
        window = self._picker()
        tree = self._tree(window)
        self.assertEqual(set(tree.get_children('')), {'001', '002'})
        window.destroy()

    def test_assigned_tasks_arrive_ticked(self):
        """The membership every edited row holds is what opens ticked."""
        self._tasks()
        self._add('001', 'First', task_ids=['001'])
        window = self._picker()
        tree = self._tree(window)
        self.assertEqual(tree.item('001', 'values')[0], '[x]')
        self.assertEqual(tree.item('002', 'values')[0], '[ ]')
        window.destroy()

    def test_the_filter_narrows_the_rows(self):
        """Typing in the search redraws the checklist narrowed."""
        self._tasks()
        self._add('001', 'First', task_ids=['001'])
        window = self._picker()
        tree = self._tree(window)
        entries = [w for w in self._walk(window)
                   if isinstance(w, ctk.CTkEntry)]
        self.assertEqual(len(entries), 1)
        # Key events only reach a focused widget in a mapped window, and
        # only focus_force takes it without a window manager handing the
        # X focus over - xvfb never does, so focus_set leaves the entry
        # unfocused there and the synthesized keypress dies on the floor.
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        inner = entries[0]._entry
        inner.focus_force()
        self.root.update()
        inner.insert(0, 'dig')
        inner.event_generate('<KeyRelease>', keysym='g')
        self.root.update()
        self.assertEqual(set(tree.get_children('')), {'001'})
        window.destroy()

    def test_assign_writes_the_membership(self):
        """All-then-Assign lands as the row's membership, undoably."""
        self._tasks()
        row = self._add('001', 'First', task_ids=['001'])
        window = self._picker()
        self._button(window, 'All').invoke()
        self._button(window, 'Assign').invoke()
        self.assertEqual(row.task_ids, ['001', '002'])
        self.assertTrue(self.tracker.manager.undo())
        self.assertEqual(row.task_ids, ['001'])


class TestTheMenu(BoardTestCase):
    """The right-click menu's order, the task list's own - issue #109."""

    def test_the_moves_come_first_and_flat(self):
        self._add('001', 'First')
        # Build the menu the click would post and read its entries off.
        captured = {}

        class MenuSpy:
            def __init__(self, *a, **k):
                self.entries = []
            def add_command(self, label='', **kw):
                self.entries.append(label)
            def add_cascade(self, label='', **kw):
                self.entries.append(label)
            def add_separator(self):
                self.entries.append('---')
            def tk_popup(self, *a):
                captured['menu'] = self
            def grab_release(self):
                pass

        import gantt_app.views.deliverables_board as board_module
        real_menu = board_module.tk.Menu
        board_module.tk.Menu = MenuSpy
        try:
            self.board._open_context_menu('001', 0, 0)
        finally:
            board_module.tk.Menu = real_menu

        labels = captured['menu'].entries
        self.assertEqual(labels[:4],
                         ['Move to Top', 'Move Up', 'Move Down',
                          'Move to Bottom'])
        self.assertIn('Indent', labels)
        self.assertIn('Outdent', labels)
        self.assertIn('Copy', labels)
        self.assertIn('Cut', labels)
        self.assertIn('Paste', labels)
        self.assertIn('Paste as Sub-deliverable', labels)
        self.assertIn('Undo', labels)
        self.assertIn('Redo', labels)
        # The clipboard block sits between the pick lists and Undo/Redo.
        self.assertLess(labels.index('Copy'), labels.index('Undo'))


if __name__ == '__main__':
    unittest.main()
