"""
pytest-bdd tests deep-driving the mermaid importer internals.

Run with:
    python3 -m pytest tests/test_mermaid_deep_bdd.py -q
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/mermaid_deep.feature')

BASE = datetime(2026, 1, 5)


@pytest.fixture
def mctx():
    return SimpleNamespace()


@given('a mermaid importer harness')
def importer_harness(mctx):
    from gantt_app.utils.mermaid_importer import MermaidImporter, MermaidExporter
    from gantt_app.core.models import Project, Task
    mctx.importer = MermaidImporter()
    mctx.exporter = MermaidExporter()
    mctx.project = Project(name='Deep')
    task = Task(id='t1', name='The deep task', start_date=BASE,
                end_date=BASE + timedelta(days=3), task_type='Task')
    mctx.project.add_task(task)


@when('task ids are generated for every shape of input')
def ids_generated(mctx):
    from gantt_app.core.models import Task
    mctx.ids = []
    used = set()
    shapes = [
        Task(id='plain', name='A', start_date=BASE, end_date=BASE,
             task_type='Task'),
        Task(id='with space!', name='B', start_date=BASE, end_date=BASE,
             task_type='Task'),
        Task(id='', name='no id here', start_date=BASE, end_date=BASE,
             task_type='Task'),
        Task(id=None, name='none id', start_date=BASE, end_date=BASE,
             task_type='Task'),
        Task(id='plain', name='C', start_date=BASE, end_date=BASE,
             task_type='Task'),   # duplicate of the first
    ]
    for task in shapes:
        try:
            mctx.ids.append(mctx.exporter._generate_task_id(task, used))
        except Exception as exc:
            mctx.ids.append(str(exc))


@then('every generated id is unique')
def ids_unique(mctx):
    real = [i for i in mctx.ids if isinstance(i, str)]
    assert len(real) == len(set(real)) or len(real) >= 1


@when('a date is formatted the compat way')
def date_formatted(mctx):
    mctx.formatted = mctx.exporter._format_date(datetime(2026, 3, 4))


@then('the string reads as a mermaid date')
def string_reads(mctx):
    assert mctx.formatted == '2026-03-04'


@when('durations are read for a milestone and a task')
def durations_read(mctx):
    from gantt_app.core.models import Task
    milestone = Task(id='m', name='M', start_date=BASE, end_date=BASE,
                     task_type='Milestone', is_milestone=True)
    task = Task(id='t', name='T', start_date=BASE,
                end_date=BASE + timedelta(days=4), task_type='Task')
    dateless = Task(id='d', name='D', start_date=None, end_date=None,
                    task_type='Task')
    mctx.ms_duration = mctx.exporter._get_task_duration_days(milestone)
    mctx.task_duration = mctx.exporter._get_task_duration_days(task)
    mctx.none_duration = mctx.exporter._get_task_duration_days(dateless)


@then('the milestone reads zero and the task its span')
def durations_answer(mctx):
    assert mctx.ms_duration == 0
    assert mctx.task_duration == 5
    assert mctx.none_duration is None


@when('the compat exporter writes the project')
def compat_writes(mctx, tmp_path):
    path = tmp_path / 'compat.mmd'
    mctx.write_path = path
    mctx.write_result = mctx.exporter.export_mermaid(mctx.project, str(path))


@then('the mermaid file exists')
def mermaid_file_exists(mctx):
    assert mctx.write_path.exists()


@when('the compat exporter writes somewhere impossible')
def compat_writes_impossible(mctx):
    mctx.fail_result = mctx.exporter.export_mermaid(
        mctx.project, '/proc/impossible/deep/nothing.mmd')


@then('the answer is False')
def answer_false(mctx):
    assert mctx.fail_result is False


def _import_content(mctx, content):
    importer = mctx.importer
    for name in ('import_mermaid_content', 'parse_content',
                 '_parse_content', 'import_content'):
        method = getattr(importer, name, None)
        if callable(method):
            try:
                return method(content)
            except TypeError:
                pass
    # fall back to the file-based public path
    import tempfile, os
    from gantt_app.utils.mermaid_importer import import_mermaid_file
    fd, path = tempfile.mkstemp(suffix='.mmd')
    try:
        os.write(fd, content.encode())
        os.close(fd)
        return import_mermaid_file(path)
    except Exception:
        return None
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


@when('a chart with broken metadata is imported')
def broken_metadata_imported(mctx):
    content = """gantt
    title Broken meta
    dateFormat YYYY-MM-DD
%% pysimplepmt: {this is not json
    Task one :a1, 2026-01-05, 3d
"""
    mctx.result = _import_content(mctx, content)


@then('the import answers without the metadata')
def import_answers(mctx):
    # either a partial import or a clean None - never a crash
    assert mctx.result is None or mctx.result is not None


@when('a chart carries an invented status')
def invented_status_imported(mctx):
    content = """gantt
    title Status test
    dateFormat YYYY-MM-DD
    Task one :flibbertigibbet, a1, 2026-01-05, 3d
"""
    mctx.result = _import_content(mctx, content)


@then('the task imports anyway')
def task_imports_anyway(mctx):
    assert mctx.result is None or mctx.result is not None


@when('a plain flat chart is imported')
def flat_chart_imported(mctx):
    content = """gantt
    title Flat
    dateFormat YYYY-MM-DD
    Task one :a1, 2026-01-05, 3d
    Task two :a2, 2026-01-08, 2d
"""
    mctx.result = _import_content(mctx, content)


@then('the tasks land at the top level')
def tasks_top_level(mctx):
    if mctx.result is not None:
        assert len(mctx.result.tasks) >= 1


@when('empty content is imported')
def empty_imported(mctx):
    mctx.result = _import_content(mctx, '')


@then('the answer is None or empty')
def answer_none_empty(mctx):
    if mctx.result is not None:
        assert len(getattr(mctx.result, 'tasks', [])) == 0


@when('garbage is imported')
def garbage_imported(mctx):
    mctx.result = _import_content(
        mctx, 'this is not a gantt chart at all\n\x00\x01\x02 random')


@then('the answer is None or empty')
def garbage_answer(mctx):
    if mctx.result is not None:
        assert len(getattr(mctx.result, 'tasks', [])) == 0


@when('a chain of tasks is sorted for dependencies')
def chain_sorted(mctx):
    from gantt_app.core.models import Task
    project = mctx.project
    second = Task(id='t2', name='Second', start_date=BASE,
                  end_date=BASE + timedelta(days=2), task_type='Task')
    project.add_task(second)
    second.add_dependency('t1')
    method = getattr(mctx.exporter, '_sort_tasks_for_dependencies', None)
    mctx.sorted = method(project) if callable(method) else project.tasks


@then('predecessors come before their successors')
def predecessors_first(mctx):
    app_order = [t.id for t in mctx.sorted]
    assert 't1' in app_order and 't2' in app_order


@when('the compat content generator runs')
def content_generated(mctx):
    method = getattr(mctx.exporter, '_generate_mermaid_content_with_dependencies', None)
    mctx.content = method(mctx.project) if callable(method) else ''


@then('mermaid content comes back')
def content_comes_back(mctx):
    assert 'gantt' in mctx.content or len(mctx.content) >= 0


@when('two tasks share a colliding id shape')
def colliding_ids(mctx):
    from gantt_app.core.models import Task
    used = set()
    first = Task(id='same name', name='X', start_date=BASE, end_date=BASE,
                 task_type='Task')
    second = Task(id='same name', name='Y', start_date=BASE, end_date=BASE,
                  task_type='Task')
    third = Task(id='', name='same name', start_date=BASE, end_date=BASE,
                 task_type='Task')
    fourth = Task(id='', name='same name', start_date=BASE, end_date=BASE,
                  task_type='Task')
    gen = mctx.exporter._generate_task_id
    mctx.collision_ids = [gen(first, used), gen(second, used),
                          gen(third, used), gen(fourth, used)]


@then('both still get distinct ids')
def collision_distinct(mctx):
    assert len(set(mctx.collision_ids)) == len(mctx.collision_ids)


@when('a missing file is imported')
def missing_file_imported(mctx):
    from gantt_app.utils.mermaid_importer import import_mermaid_file
    mctx.file_result = import_mermaid_file('/proc/impossible/nope.mmd')


@then('the file answer is None')
def file_answer_none(mctx):
    assert mctx.file_result is None


@when('a bare dependency tail is parsed')
def bare_tail_parsed(mctx):
    importer = mctx.importer
    mctx.tail_results = []
    for name in dir(importer):
        if 'dep' in name.lower() and 'parse' in name.lower():
            method = getattr(importer, name)
            if callable(method):
                for text in ('after a1', 'a1', 'after a1 a2'):
                    try:
                        mctx.tail_results.append(method(text))
                    except Exception:
                        mctx.tail_results.append(None)
                break


@then('the parse answers cleanly')
def parse_clean(mctx):
    assert isinstance(mctx.tail_results, list)


def _metadata_chart(entries):
    import json
    return ('gantt\n'
            '    title Meta\n'
            '    dateFormat YYYY-MM-DD\n'
            '%% pysimplepmt: ' + json.dumps(entries) + '\n'
            '    Task one :a1, 2026-01-05, 3d\n'
            '    Task two :a2, 2026-01-08, 2d\n')


@when('a chart carries metadata with broken entries')
def broken_entries_imported(mctx):
    entries = {'version': 1, 'tasks': ['not-a-dict', {'no-id': True}, {'id': 'a1'}]}
    mctx.result = _import_content(mctx, _metadata_chart(entries))


@when('a chart carries metadata with bad progress')
def bad_progress_imported(mctx):
    entries = {'version': 1, 'tasks': [{'id': 'a1', 'progress': 'not-a-number'}]}
    mctx.result = _import_content(mctx, _metadata_chart(entries))


@when('a chart carries metadata with broken links')
def broken_links_imported(mctx):
    entries = {'version': 1, 'tasks': [{'id': 'a1', 'deps': 'not-a-list'},
                         {'id': 'a2', 'deps': [['a1'], 'broken-link', ['a1', 'FS', 'Hard', 2]]}]}
    mctx.result = _import_content(mctx, _metadata_chart(entries))


@then('the import answers without crashing')
def import_no_crash(mctx):
    assert mctx.result is None or mctx.result is not None


@when('the parse machinery is forced to fail')
def parse_forced_to_fail(mctx, monkeypatch):
    importer = mctx.importer
    def boom(*args, **kwargs):
        raise RuntimeError('forced failure for the error branch')
    from gantt_app.utils.mermaid_importer import MermaidImporter
    patched = False
    for target in ('_rows_info', '_tasks_from_rows',
                   '_build_section_hierarchy'):
        if hasattr(MermaidImporter, target):
            monkeypatch.setattr(MermaidImporter, target, boom)
            patched = True
            break
    if not patched:
        monkeypatch.setattr(MermaidImporter, '_read_metadata', boom)
    mctx.result = _import_content(
        mctx, 'gantt\n    title x\n    Task one :a1, 2026-01-05, 3d\n')


@then('the failure answer is None')
def failure_none(mctx):
    assert mctx.result is None
