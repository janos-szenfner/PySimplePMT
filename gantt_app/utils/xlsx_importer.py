"""
Excel XLSX importer for the Gantt Project Management Tool.

Reads spreadsheet-based project plans and converts them into Project objects.

DEVELOPMENT NOTES:
------------------
There is no single "XLSX project plan" format, so this importer is driven by
column headers rather than fixed positions. It locates the header row by
scoring candidate rows against a table of known column aliases, which lets it
read both hand-built plans (ID / Phase / Task / Pred. / Duration / Start / End
/ Status) and files produced by this application's own xlsx_exporter.

Two shapes of hierarchy are supported:
  * an explicit 'Parent Task' column (what xlsx_exporter writes), and
  * a 'Phase'/'Section' column, whose distinct values become parent tasks so
    the plan's grouping survives the import.

Excel stores dates either as real datetimes or as day serial numbers; both are
handled. Formula-driven date columns are read from their cached values, so the
workbook must have been saved by a spreadsheet application rather than
generated without a calculation pass.
"""

import re
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path

from gantt_app.core.models import Project, Task
from gantt_app.core.workdaycalendar import WorkingCalendar
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False


#: Excel's day-zero. Excel treats 1900 as a leap year, and using 1899-12-30 as
#: the epoch absorbs that off-by-one for every date after 1900-03-01.
EXCEL_EPOCH = datetime(1899, 12, 30)


class XLSXImporter:
    """
    Imports Excel (.xlsx) project plans and converts them to Project objects.
    """

    #: Normalised header text -> logical column name.
    COLUMN_ALIASES: Dict[str, str] = {
        # Identifier
        'id': 'id', 'task id': 'id', '#': 'id', 'no': 'id', 'nr': 'id',
        'sorszam': 'id', 'azonosito': 'id',
        # Name
        'name': 'name', 'task': 'name', 'task name': 'name',
        'activity': 'name', 'description': 'name',
        'feladat': 'name', 'megnevezes': 'name', 'tevekenyseg': 'name',
        # Grouping
        'phase': 'phase', 'section': 'phase', 'group': 'phase',
        'stage': 'phase', 'workstream': 'phase',
        'fazis': 'phase', 'szakasz': 'phase', 'csoport': 'phase',
        # Explicit parent (written by xlsx_exporter)
        'parent task': 'parent', 'parent': 'parent', 'parent name': 'parent',
        'szulo': 'parent',
        # Dates
        'start': 'start', 'start date': 'start', 'begin': 'start',
        'begin date': 'start', 'kezdes': 'start', 'kezdet': 'start',
        'kezdo datum': 'start',
        'end': 'end', 'end date': 'end', 'finish': 'end',
        'finish date': 'end', 'due': 'end', 'due date': 'end',
        'befejezes': 'end', 'veg': 'end', 'zaro datum': 'end',
        # Duration
        'duration': 'duration', 'duration (wd)': 'duration',
        'duration (days)': 'duration', 'duration (d)': 'duration',
        'days': 'duration', 'working days': 'duration', 'effort': 'duration',
        'idotartam': 'duration', 'tartam': 'duration', 'munkanap': 'duration',
        # Dependencies
        'pred': 'dependencies', 'pred.': 'dependencies',
        'predecessor': 'dependencies', 'predecessors': 'dependencies',
        'dependency': 'dependencies', 'dependencies': 'dependencies',
        'depends on': 'dependencies', 'elozmeny': 'dependencies',
        'megelozo': 'dependencies',
        # Progress / status
        'progress': 'progress', 'progress (%)': 'progress',
        '% complete': 'progress', 'percent complete': 'progress',
        'completion': 'progress', 'complete': 'progress',
        'keszultseg': 'progress',
        'status': 'status', 'statusz': 'status', 'allapot': 'status',
        # Flags
        'milestone': 'milestone', 'merfoldko': 'milestone',
        'type': 'type', 'tipus': 'type',
        'color': 'color', 'colour': 'color', 'szin': 'color',
    }

    #: Status text -> progress percentage.
    STATUS_PROGRESS: Dict[str, int] = {
        'done': 100, 'complete': 100, 'completed': 100, 'finished': 100,
        'closed': 100, 'kesz': 100, 'befejezett': 100, 'lezart': 100,
        'ongoing': 50, 'in progress': 50, 'in-progress': 50, 'started': 50,
        'wip': 50, 'active': 50, 'folyamatban': 50, 'elkezdett': 50,
        'not started': 0, 'notstarted': 0, 'pending': 0, 'planned': 0,
        'new': 0, 'open': 0, 'todo': 0, 'nem kezdodott el': 0,
        'nem indult': 0, 'tervezett': 0,
    }

    #: Cell values that mean "no predecessor".
    EMPTY_TOKENS = {'', '-', '--', '–', '—', 'n/a', 'na', 'none', 'nincs'}

    #: A header row must match at least this many known columns.
    MIN_HEADER_MATCHES = 3

    #: How far down the sheet to look for a header row.
    HEADER_SEARCH_ROWS = 30

    #: Blank rows tolerated before the task table is considered finished.
    MAX_BLANK_RUN = 3

    def __init__(self, group_by_phase: bool = True):
        """
        PARAMETERS:
        -----------
        group_by_phase : bool, optional
            When True (default), each distinct value of the Phase column
            becomes a parent Task and its rows become child Tasks of it.
            Ignored when the sheet carries an explicit 'Parent Task' column.
        """
        self.default_color = "#1f6aa5"
        self.milestone_color = "#f39c12"
        self.phase_color = "#2ecc71"
        self.group_by_phase = group_by_phase

    # ------------------------------------------------------------------
    # Value coercion
    # ------------------------------------------------------------------

    def _normalise_header(self, value: Any) -> str:
        """
        Reduce a header cell to a comparable key.

        Lowercases, strips accents that Hungarian headers commonly carry,
        collapses whitespace and drops a trailing colon.
        """
        if value is None:
            return ''

        text = str(value).strip().lower().rstrip(':').strip()
        text = re.sub(r'\s+', ' ', text)

        accents = {
            'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ö': 'o', 'ő': 'o',
            'ú': 'u', 'ü': 'u', 'ű': 'u',
        }
        for accented, plain in accents.items():
            text = text.replace(accented, plain)

        return text

    def _parse_cell_date(self, value: Any) -> Optional[datetime]:
        """Coerce a cell value into a datetime, or None if it is not a date."""
        if value is None or value == '':
            return None

        if isinstance(value, datetime):
            return value
        if isinstance(value, date):
            return datetime(value.year, value.month, value.day)

        # Excel day serial
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            try:
                return EXCEL_EPOCH + timedelta(days=float(value))
            except (OverflowError, ValueError):
                return None

        text = str(value).strip()
        if not text:
            return None

        for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%d/%m/%Y', '%m/%d/%Y',
                    '%d.%m.%Y', '%Y.%m.%d', '%Y. %m. %d.', '%d-%m-%Y',
                    '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S'):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue

        return None

    def _parse_number(self, value: Any) -> Optional[float]:
        """Coerce a cell value into a number, or None."""
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return float(value)

        match = re.search(r'-?\d+(?:[.,]\d+)?', str(value))
        if not match:
            return None
        try:
            return float(match.group(0).replace(',', '.'))
        except ValueError:
            return None

    def _parse_bool(self, value: Any) -> bool:
        """Coerce a cell value into a boolean flag."""
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        if isinstance(value, (int, float)):
            return value != 0
        return str(value).strip().lower() in {
            'yes', 'y', 'true', 't', 'x', '1', 'igen', 'milestone'
        }

    #: A percentage written into a status cell - "Ongoing - 30%", "50 %",
    #: "In progress (75%)". The number is what the reader meant; the wording
    #: around it only says which of the three states it is in.
    STATUS_PERCENTAGE = re.compile(r'(\d{1,3}(?:[.,]\d+)?)\s*%')

    def _progress_from_row(self, values: Dict[str, Any]) -> int:
        """
        Derive a 0-100 progress figure from a Progress and/or Status column.

        An explicit Progress column wins. Failing that, a percentage written
        into the Status cell is read out of it, and failing that the wording
        is mapped through STATUS_PROGRESS. Fractions between 0 and 1 are read
        as percentages.

        DEVELOPMENT NOTES:
        ------------------
        The percentage is looked for before the wording because it is more
        specific: "Ongoing" alone can only be guessed at, and STATUS_PROGRESS
        guesses halfway. "Ongoing - 30%" says thirty, and taking fifty from
        the first word would throw away the number sitting next to it - which
        is what this application's own export writes there.
        """
        raw = values.get('progress')
        number = self._parse_number(raw)
        if number is not None:
            if 0 < number <= 1 and isinstance(raw, float):
                number *= 100
            return max(0, min(100, int(round(number))))

        return self._progress_from_status(values.get('status'))

    def _progress_from_status(self, status) -> int:
        """Progress implied by a status cell's percentage or wording."""
        if status is None:
            return 0
        found = self.STATUS_PERCENTAGE.search(str(status))
        if found:
            try:
                percentage = float(found.group(1).replace(',', '.'))
            except ValueError:
                percentage = None
            if percentage is not None:
                return max(0, min(100, int(round(percentage))))

        key = self._normalise_header(status)
        if key in self.STATUS_PROGRESS:
            return self.STATUS_PROGRESS[key]

        # "Ongoing - 30%" with the number unreadable, or any wording that
        # merely starts with one we know: the state is still worth having
        for known, progress in self.STATUS_PROGRESS.items():
            if key.startswith(known):
                return progress
        return 0

    #: The calendar a stated duration is counted against: Monday to Friday.
    #:
    #: Public holidays are not modelled. The spreadsheets this reads use
    #: Excel's WORKDAY without a holiday list, so weekends alone reproduce
    #: them, and it is the same calendar the application schedules on - see
    #: gantt_app.core.workdaycalendar.
    CALENDAR = WorkingCalendar()

    def _end_date_for(self, start: datetime, duration: int,
                      working_days: bool) -> datetime:
        """
        The inclusive end date of a task the sheet gave a duration for.

        PARAMETERS:
        -----------
        start : datetime
            The task's start date.
        duration : int
            Length in days, the start day included.
        working_days : bool
            Whether the sheet counts that duration in working days.
        """
        if working_days:
            return self.CALENDAR.add_working_days(start, duration)
        return start + timedelta(days=duration - 1)

    def _start_date_for(self, end: datetime, duration: int,
                        working_days: bool) -> datetime:
        """The inclusive start date, for a sheet that gives the end instead."""
        if working_days:
            return self.CALENDAR.subtract_working_days(end, duration)
        return end - timedelta(days=duration - 1)

    #: An MS Project style reference: a task number, an optional dependency
    #: type, and an optional lag - "12", "3FS", "3FS+2d", "7SS-1".
    DEPENDENCY_TYPES = {'FS', 'SS', 'FF', 'SF'}

    @staticmethod
    def _skip_whitespace(token: str, index: int) -> int:
        """The first position at or after index that is not whitespace."""
        while index < len(token) and token[index].isspace():
            index += 1
        return index

    @staticmethod
    def _digits_end(token: str, index: int) -> int:
        """The end of the decimal digit run starting at index."""
        while index < len(token) and token[index].isdigit():
            index += 1
        return index

    @staticmethod
    def _word_suffix_finished(token: str, index: int) -> bool:
        """Whether only word characters remain after the lag number."""
        while index < len(token):
            if not (token[index].isalnum() or token[index] == '_'):
                return False
            index += 1
        return True

    @classmethod
    def _lag_reference_number(cls, token: str) -> Optional[str]:
        """The task number in a numeric MS Project lag reference."""
        number_end = cls._digits_end(token, 0)
        if number_end == 0:
            return None
        number = token[:number_end]
        index = cls._skip_whitespace(token, number_end)
        if token[index:index + 2].upper() not in cls.DEPENDENCY_TYPES:
            return None
        index = cls._skip_whitespace(token, index + 2)
        if index == len(token):
            return number
        if token[index] not in '+-':
            return None
        index = cls._skip_whitespace(token, index + 1)
        digit_start = index
        index = cls._skip_whitespace(token, cls._digits_end(token, index))
        if digit_start == cls._digits_end(token, digit_start):
            return None
        return number if cls._word_suffix_finished(token, index) else None

    def _split_dependencies(self, value: Any) -> List[str]:
        """
        Split a predecessor cell into individual references.

        DEVELOPMENT NOTES:
        ------------------
        Only ';' , ',' and '|' separate references. '/' is deliberately not a
        separator because task names routinely contain one ("Education /
        training"), and a dependency written as a name has to survive intact.
        A lag suffix is stripped only from tokens that are entirely a numeric
        reference plus a dependency type - matching it loosely truncated any
        name containing the letters ss or ff, such as "process".
        """
        if value is None:
            return []

        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if float(value).is_integer():
                return [str(int(value))]
            return [str(value)]

        tokens = re.split(r'[;,|]+', str(value))
        result = []
        for token in tokens:
            token = token.strip()
            if not token or token.lower() in self.EMPTY_TOKENS:
                continue
            lag_number = self._lag_reference_number(token)
            if lag_number is not None:
                token = lag_number
            result.append(token)
        return result

    # ------------------------------------------------------------------
    # Sheet inspection
    # ------------------------------------------------------------------

    def _map_header_row(self, row: Tuple) -> Dict[str, int]:
        """
        Map a candidate header row to {logical column name: column index}.

        The first occurrence of each logical column wins, so a stray repeat
        further right cannot displace the real one.
        """
        mapping: Dict[str, int] = {}
        for index, cell in enumerate(row):
            key = self._normalise_header(cell)
            if not key:
                continue
            logical = self.COLUMN_ALIASES.get(key)
            if logical and logical not in mapping:
                mapping[logical] = index
        return mapping

    def _find_header_row(self, rows: List[Tuple]) -> Optional[Tuple[int, Dict[str, int]]]:
        """
        Locate the header row and its column mapping.

        RETURNS:
        --------
        Optional[Tuple[int, Dict[str, int]]]
            (row index, column mapping), or None when no row looks like a
            header. A usable header needs a name column plus enough other
            recognised columns to be more than a coincidence.
        """
        best: Optional[Tuple[int, Dict[str, int]]] = None

        for index, row in enumerate(rows[:self.HEADER_SEARCH_ROWS]):
            mapping = self._map_header_row(row)
            if 'name' not in mapping:
                continue
            if len(mapping) < self.MIN_HEADER_MATCHES:
                continue
            if not ({'start', 'duration', 'end'} & set(mapping)):
                continue
            if best is None or len(mapping) > len(best[1]):
                best = (index, mapping)

        return best

    def _select_sheet(self, workbook) -> Optional[Tuple[Any, int, Dict[str, int]]]:
        """
        Pick the worksheet holding the task table.

        RETURNS:
        --------
        Optional[Tuple[worksheet, int, Dict[str, int]]]
            The sheet with the richest recognised header row, along with that
            row's index and column mapping.
        """
        best = None

        for sheet in workbook.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                continue
            found = self._find_header_row(rows)
            if found is None:
                continue
            header_index, mapping = found
            if best is None or len(mapping) > len(best[2]):
                best = (sheet, header_index, mapping)

        return best

    # ------------------------------------------------------------------
    # Row -> Task
    # ------------------------------------------------------------------

    def _read_rows(self, rows: List[Tuple], header_index: int,
                   mapping: Dict[str, int]) -> List[Dict[str, Any]]:
        """
        Read the task rows below the header into plain dictionaries.

        Stops after a run of blank rows so trailing notes or legends beneath
        the table are not mistaken for tasks.
        """
        records: List[Dict[str, Any]] = []
        blank_run = 0

        for row in rows[header_index + 1:]:
            values = {
                logical: (row[index] if index < len(row) else None)
                for logical, index in mapping.items()
            }

            name = values.get('name')
            if name is None or str(name).strip() == '':
                blank_run += 1
                if blank_run >= self.MAX_BLANK_RUN:
                    break
                continue

            blank_run = 0
            values['name'] = str(name).strip()
            records.append(values)

        return records

    def _build_task(self, values: Dict[str, Any], row_number: int,
                    duration_in_working_days: bool,
                    used_ids: Optional[set] = None,
                    project_start: Optional[datetime] = None) -> Optional[Task]:
        """
        Convert one spreadsheet record into a Task.

        PARAMETERS:
        -----------
        values : Dict[str, Any]
            The record read from one spreadsheet row.
        row_number : int
            The 1-based sheet row, used to name rows with no ID.
        duration_in_working_days : bool
            Whether the duration column counts working days.
        used_ids : Optional[set]
            IDs already taken. Passing this makes the returned task's ID
            unique and records it.
        project_start : Optional[datetime]
            Where to put a row whose dates are formulas the sheet has never
            had calculated; see the note below.

        DEVELOPMENT NOTES:
        ------------------
        Task IDs must be unique: dependencies, parent references, the
        treeview and Project.remove_task all address tasks by ID. A
        hand-maintained sheet can easily repeat a value in the ID column, so
        a duplicate falls back to the row-based identifier rather than
        producing two tasks that answer to the same ID.
        """
        name = values['name']

        task_id = self._spreadsheet_task_id(
            values.get('id'), row_number, name, used_ids)
        start_date, end_date, duration = self._schedule_from_row(
            values, row_number, duration_in_working_days, project_start)
        if start_date is None:
            return None

        is_milestone = self._milestone_from_row(values, duration)
        colour = self._colour_from_row(values.get('color'), is_milestone)

        return Task(
            id=task_id,
            name=name,
            start_date=start_date,
            end_date=None if is_milestone else end_date,
            progress=self._progress_from_row(values),
            dependencies=[],
            color=colour,
            is_milestone=is_milestone,
            task_type="Task",
            parent_task_id=None,
            # Imported rows were drawn where they came from (issue #72:
            # off is the default)
            show_in_timeline=True,
        )

    def _spreadsheet_task_id(self, raw_id, row_number: int, name: str,
                             used_ids: Optional[set]) -> str:
        """A unique task id for one spreadsheet row."""
        if raw_id is None or str(raw_id).strip() == '':
            task_id = f"row_{row_number}"
        elif isinstance(raw_id, float) and raw_id.is_integer():
            task_id = str(int(raw_id))
        else:
            task_id = str(raw_id).strip()

        if used_ids is None:
            return task_id
        if task_id in used_ids:
            logger.warning(
                "Duplicate task ID %r on row %d (%r); using %r instead",
                task_id, row_number, name, f"row_{row_number}"
            )
            task_id = f"row_{row_number}"
            suffix = 2
            while task_id in used_ids:
                task_id = f"row_{row_number}_{suffix}"
                suffix += 1
        used_ids.add(task_id)
        return task_id

    def _schedule_from_row(self, values, row_number: int,
                           duration_in_working_days: bool,
                           project_start: Optional[datetime]):
        """The start, finish and duration one spreadsheet row describes."""
        start_date = self._parse_cell_date(values.get('start'))
        end_date = self._parse_cell_date(values.get('end'))
        duration = self._parse_number(values.get('duration'))

        # A plan may give start+end, start+duration, or end+duration
        if start_date is None and end_date is not None and duration:
            start_date = self._start_date_for(end_date, int(duration),
                                             duration_in_working_days)

        # A plan sheet works its dates out with WORKDAY from one editable
        # start date, and a workbook that has never been through a
        # spreadsheet application carries no cached results - so every date
        # cell reads as empty. The row is still fully described: its duration
        # is a plain number and its predecessors are plain row references. So
        # it is placed at the project start and left for the scheduler, whose
        # Finish-Start rule is the same rule the WORKDAY chain encodes.
        if start_date is None and project_start is not None and duration:
            logger.debug("Row %d has no calculated dates; placing it at the "
                         "project start for the scheduler", row_number)
            start_date = project_start

        if start_date is not None and end_date is None and duration is not None:
            span = int(duration)
            if span > 0:
                end_date = self._end_date_for(start_date, span,
                                              duration_in_working_days)
        return start_date, end_date, duration

    def _milestone_from_row(self, values, duration) -> bool:
        """Whether the row's explicit flags or duration make it a milestone."""
        is_milestone = self._parse_bool(values.get('milestone'))
        if not is_milestone and duration is not None and duration == 0:
            is_milestone = True
        if not is_milestone and values.get('type') is not None:
            is_milestone = 'milestone' in self._normalise_header(values['type'])
        return is_milestone

    def _colour_from_row(self, value, is_milestone: bool) -> str:
        """The valid row colour, or the importer's type default."""
        colour = str(value).strip() if value else None
        if not colour or not re.match(r'^#[0-9a-fA-F]{6}$', colour):
            return self.milestone_color if is_milestone else self.default_color
        return colour

    def _resolve_dependencies(self, records: List[Dict[str, Any]],
                              tasks: List[Task]) -> None:
        """
        Turn predecessor references into task IDs.

        References may be given as the sheet's own ID values or as task names;
        both are resolved, and anything unmatched is dropped rather than
        producing a dangling edge.
        """
        by_id = {task.id: task for task in tasks}
        by_name = {task.name.strip().lower(): task for task in tasks}

        def resolve(token: str) -> Optional[Task]:
            """Match a single reference against task IDs then task names."""
            return self._resolve_dependency_token(token, by_id, by_name)

        for record, task in zip(records, tasks):
            raw = record.get('dependencies')
            if raw is None or str(raw).strip() == '':
                continue

            # Try the whole cell as one name first, so a task name containing
            # a separator ("Analysis, phase 2") is not torn apart
            tokens = [str(raw).strip()]
            if resolve(tokens[0]) is None:
                tokens = self._split_dependencies(raw)

            for token in tokens:
                target = resolve(token)
                if target is not None and target.id != task.id:
                    task.add_dependency(target.id)

    @staticmethod
    def _resolve_dependency_token(token: str, by_id: Dict[str, Task],
                                  by_name: Dict[str, Task]) -> Optional[Task]:
        """Match one reference against task IDs, then task names."""
        target = by_id.get(token) or by_name.get(token.strip().lower())
        if target is None and re.match(r'^\d+(\.0)?$', token):
            target = by_id.get(str(int(float(token))))
        return target

    def _apply_explicit_parents(self, records: List[Dict[str, Any]],
                                tasks: List[Task]) -> None:
        """Wire up a 'Parent Task' column that names an existing task."""
        by_id = {task.id: task for task in tasks}
        by_name = {task.name.strip().lower(): task for task in tasks}

        for record, task in zip(records, tasks):
            raw = record.get('parent')
            if raw is None or str(raw).strip() == '':
                continue
            token = str(raw).strip()
            parent = by_id.get(token) or by_name.get(token.lower())
            if parent is not None and parent.id != task.id:
                # The parent link says what the old Subtask type did -
                # the row stays a Task (issue #63)
                task.parent_task_id = parent.id

    def _group_by_phase(self, records: List[Dict[str, Any]],
                        tasks: List[Task]) -> List[Task]:
        """
        Turn the Phase column into parent tasks holding their rows beneath them.

        RETURNS:
        --------
        List[Task]
            The full task list with each phase's parent inserted immediately
            before the rows belonging to it. Rows with no phase stay at root.
        """
        members, order = self._phase_members(records, tasks)

        if not members:
            return tasks

        phase_tasks = self._create_phase_tasks(members, order, tasks)

        return self._tasks_ordered_with_phases(records, tasks, phase_tasks)

    def _phase_members(self, records, tasks):
        """The phase membership and first-use order described by the rows."""
        members: Dict[str, List[Task]] = {}
        order: List[str] = []
        for record, task in zip(records, tasks):
            raw = record.get('phase')
            if raw is None or str(raw).strip() == '':
                continue
            phase = str(raw).strip()
            if phase not in members:
                members[phase] = []
                order.append(phase)
            members[phase].append(task)
        return members, order

    def _create_phase_tasks(self, members, order, tasks) -> Dict[str, Task]:
        """Create the phase parents and attach their member rows."""
        used_ids = {task.id for task in tasks}
        phase_tasks: Dict[str, Task] = {}
        for phase in order:
            group = members[phase]
            starts = [t.start_date for t in group if t.start_date]
            ends = [t.end_date for t in group if t.end_date]
            ends.extend(t.start_date for t in group
                        if t.end_date is None and t.start_date)
            if not starts:
                continue

            phase_id = self._unique_phase_id(phase, used_ids)
            parent = Task(
                id=phase_id,
                name=phase,
                start_date=min(starts),
                end_date=max(ends) if ends else None,
                progress=0,
                dependencies=[],
                color=self.phase_color,
                is_milestone=False,
                task_type="Task",
                parent_task_id=None,
                show_in_timeline=True,
            )
            phase_tasks[phase] = parent
            for member in group:
                member.parent_task_id = phase_id
        return phase_tasks

    @staticmethod
    def _unique_phase_id(phase: str, used_ids: set) -> str:
        """A stable, unique task id for one imported phase."""
        base = re.sub(r'\W', '_', phase.lower(), flags=re.ASCII).strip('_')
        phase_id = f"phase_{base}" if base else "phase"
        counter = 2
        while phase_id in used_ids:
            phase_id = f"phase_{base}_{counter}"
            counter += 1
        used_ids.add(phase_id)
        return phase_id

    @staticmethod
    def _tasks_ordered_with_phases(records, tasks, phase_tasks) -> List[Task]:
        """Rows in sheet order, with each phase parent before its members."""
        ordered: List[Task] = []
        emitted = set()
        for record, task in zip(records, tasks):
            raw = record.get('phase')
            phase = str(raw).strip() if raw is not None else ''
            if phase in phase_tasks and phase not in emitted:
                ordered.append(phase_tasks[phase])
                emitted.add(phase)
            ordered.append(task)
        return ordered

    #: Labels that introduce the project name on a summary sheet.
    PROJECT_NAME_LABELS = {'project name', 'project', 'projekt neve', 'projekt'}

    #: Labels naming the cell a formula-driven plan hangs its dates off.
    PROJECT_START_LABELS = {
        'project start date', 'project start', 'start date', 'plan start',
        'projekt kezdete', 'projekt kezdo datum', 'kezdo datum',
    }

    #: An Excel DATE() call, which is how a start-date cell is usually
    #: written so that it stays a date rather than becoming text.
    DATE_FORMULA = re.compile(
        r'^=\s*DATE\s*\(\s*(\d{4})\s*,\s*(\d{1,2})\s*,\s*(\d{1,2})\s*\)\s*$',
        re.IGNORECASE
    )

    def _is_label_cell(self, value: Any) -> bool:
        """
        Check whether a cell reads as a label rather than a column header.

        DEVELOPMENT NOTES:
        ------------------
        A trailing colon is what separates 'Project Name:' sitting beside its
        value from a 'Project' column heading a table of values below it.
        xlsx_exporter writes the colon, so requiring it costs nothing and
        stops a portfolio-style sheet with a Project column from having its
        neighbouring header read as the project name.
        """
        return value is not None and str(value).strip().endswith(':')

    def _project_name_from_labels(self, workbook) -> Optional[str]:
        """
        Look for a 'Project Name:' label and return the value beside it.

        RETURNS:
        --------
        Optional[str]
            The value in the first cell to the right of the label, or None
            when no such label exists.

        DEVELOPMENT NOTES:
        ------------------
        This is what xlsx_exporter writes onto its Summary sheet, so finding
        it lets an exported workbook round-trip with its name intact instead
        of falling back to the 'Tasks' worksheet title.

        Two guards keep a *column* called 'Project' from being mistaken for
        this label: the cell must end with a colon, and the value taken from
        beside it must not itself be a recognised column heading.
        """
        for candidate in self._values_beside_labels(
                workbook, self.PROJECT_NAME_LABELS):
            # A neighbouring column heading is not a project name
            if self._normalise_header(candidate) in self.COLUMN_ALIASES:
                continue
            return str(candidate).strip()
        return None

    def _parse_start_cell(self, value: Any) -> Optional[datetime]:
        """A start-date cell, whether it holds a date or a DATE() formula."""
        parsed = self._parse_cell_date(value)
        if parsed is not None:
            return parsed

        if isinstance(value, str):
            match = self.DATE_FORMULA.match(value.strip())
            if match:
                try:
                    return datetime(*(int(part) for part in match.groups()))
                except ValueError:
                    logger.warning("Ignoring unreadable start date %r", value)
        return None

    def _project_start_from_labels(self, workbook) -> Optional[datetime]:
        """
        The date beside a 'Project Start Date:' label, if the sheet has one.

        RETURNS:
        --------
        Optional[datetime]
            The plan's own start date, or None when nothing names one.

        DEVELOPMENT NOTES:
        ------------------
        A plan sheet in this layout hangs every date off one editable cell and
        works the rest out with WORKDAY. That cell is the only date in the
        sheet that is not itself a formula, so recovering it is what lets the
        rest be recovered - see _build_task's fallback placement.
        """
        for candidate in self._values_beside_labels(
                workbook, self.PROJECT_START_LABELS):
            found = self._parse_start_cell(candidate)
            if found is not None:
                return found
        return None

    def _values_beside_labels(self, workbook, labels):
        """The first non-blank value to the right of each matching label."""
        for sheet in workbook.worksheets:
            for row in sheet.iter_rows(max_row=30, values_only=True):
                yield from self._label_values_in_row(row, labels)

    def _label_values_in_row(self, row, labels):
        """Values beside the matching labels in one worksheet row."""
        for index, cell in enumerate(row):
            if not self._is_label_cell(cell):
                continue
            if self._normalise_header(cell) not in labels:
                continue
            value = self._first_value_after(row, index)
            if value is not None:
                yield value

    @staticmethod
    def _first_value_after(row, index: int):
        """The first non-blank cell after a label, or None."""
        for candidate in row[index + 1:]:
            if candidate is not None and str(candidate).strip():
                return candidate
        return None

    def _project_start_date(self, filepath: str,
                            workbook) -> Optional[datetime]:
        """
        The plan's start date, reading formulas if the values do not have it.

        DEVELOPMENT NOTES:
        ------------------
        The workbook is loaded with data_only=True, which hands back the value
        Excel last cached for a formula - and a file written by openpyxl has
        never been opened by Excel, so it has cached nothing. Every formula in
        our own export therefore reads as empty.

        The start date is the one cell worth going back for: with it, a row
        whose dates are all formulas can still be placed, because its duration
        is a plain number and its predecessors are plain row references. So
        the workbook is opened a second time with the formulas intact, and
        only when the cached values did not answer.
        """
        found = self._project_start_from_labels(workbook)
        if found is not None:
            return found

        try:
            formulas = openpyxl.load_workbook(filepath, data_only=False)
        except Exception:
            logger.exception("Could not re-read %s for its formulas", filepath)
            return None

        try:
            return self._project_start_from_labels(formulas)
        finally:
            formulas.close()

    def _extract_project_name(self, sheet, rows: List[Tuple],
                              header_index: int) -> str:
        """
        Work out a project name.

        Prefers a title-looking cell above the table, and falls back to the
        worksheet name.
        """
        for row in rows[:header_index]:
            for cell in row:
                candidate = self._project_name_candidate(cell)
                if candidate is not None:
                    return candidate

        return sheet.title or "Imported Excel Project"

    def _project_name_candidate(self, cell) -> Optional[str]:
        """A title-looking cell's text, or None for labels and blanks."""
        if cell is None:
            return None
        text = str(cell).strip()
        # Skip label cells such as "Project Start Date:"
        if len(text) < 3 or text.endswith(':'):
            return None
        if self._normalise_header(text) in self.COLUMN_ALIASES:
            return None
        return text

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def import_xlsx(self, filepath: str) -> Optional[Project]:
        """
        Import an .xlsx file and convert it to a Project object.

        PARAMETERS:
        -----------
        filepath : str
            Path to the .xlsx workbook.

        RETURNS:
        --------
        Optional[Project]
            The imported project, or None if the file is missing, unreadable,
            or contains no recognisable task table.
        """
        if not OPENPYXL_AVAILABLE:
            logger.error("Error: openpyxl library is required for Excel import")
            return None

        try:
            if not Path(filepath).exists():
                logger.warning(f"File not found: {filepath}")
                return None

            workbook = openpyxl.load_workbook(filepath, data_only=True)

            selected = self._select_sheet(workbook)
            if selected is None:
                logger.error("Error: no recognisable task table found in workbook")
                return None

            sheet, header_index, mapping = selected
            rows = list(sheet.iter_rows(values_only=True))

            duration_in_working_days = self._duration_in_working_days(
                rows, header_index, mapping)

            records = self._read_rows(rows, header_index, mapping)
            if not records:
                logger.error("Error: task table contains no rows")
                return None

            project_start = self._project_start_date(filepath, workbook)

            tasks, kept_records, placed_by_schedule = self._build_imported_tasks(
                records, header_index, duration_in_working_days, project_start)

            if not tasks:
                logger.error("Error: no rows carried a usable date")
                return None

            self._resolve_dependencies(kept_records, tasks)

            if 'parent' in mapping:
                self._apply_explicit_parents(kept_records, tasks)
            elif self.group_by_phase and 'phase' in mapping:
                tasks = self._group_by_phase(kept_records, tasks)

            project_name = (self._project_name_from_labels(workbook)
                            or self._extract_project_name(sheet, rows, header_index))
            # A name from the workbook counts as set, so a later Save As
            # is not adopted over it (issue #91).
            project = Project(name=project_name, name_was_set=True,
                              tasks=tasks)

            # Rows placed at the project start are stacked on top of one
            # another until the links are applied. Settling the plan is what
            # spreads them out, and it lands them exactly where the sheet's
            # WORKDAY chain would have. A plan whose dates were all readable
            # is left alone: those dates are the file's to state, and moving
            # them would be this importer editing the plan it is reading.
            if placed_by_schedule:
                project.reschedule()

            logger.info("Imported %d task(s) from XLSX file %s",
                        len(project.tasks), filepath)
            return project

        except Exception as e:
            logger.exception(f"Error importing XLSX file: {e}")
            return None

    def _duration_in_working_days(self, rows, header_index: int,
                                  mapping) -> bool:
        """Whether the sheet's duration column counts working days."""
        duration_header = ''
        if 'duration' in mapping:
            header_row = rows[header_index]
            if mapping['duration'] < len(header_row):
                duration_header = self._normalise_header(
                    header_row[mapping['duration']]
                )
        return ('wd' in duration_header or 'working' in duration_header
                or 'munkanap' in duration_header)

    def _build_imported_tasks(self, records, header_index: int,
                              duration_in_working_days: bool,
                              project_start):
        """Build tasks from sheet rows; also which rows placed by schedule."""
        tasks: List[Task] = []
        kept_records: List[Dict[str, Any]] = []
        used_ids: set = set()
        placed_by_schedule = False

        for offset, record in enumerate(records):
            had_dates = (self._parse_cell_date(record.get('start'))
                         is not None
                         or self._parse_cell_date(record.get('end'))
                         is not None)
            task = self._build_task(
                record,
                header_index + 2 + offset,
                duration_in_working_days,
                used_ids,
                project_start
            )
            if task is not None:
                tasks.append(task)
                kept_records.append(record)
                if not had_dates:
                    placed_by_schedule = True
        return tasks, kept_records, placed_by_schedule


def import_xlsx_file(filepath: str) -> Optional[Project]:
    """Import an .xlsx file and return a Project object."""
    importer = XLSXImporter()
    return importer.import_xlsx(filepath)
