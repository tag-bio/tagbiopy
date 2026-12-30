"""Unit tests for run-scoped temp files: a plugin run leaves nothing in the temp folder; no server or kernel needed."""
import os
import sys
import types

import nbformat
import pytest

from tagbiopy import cli
from tagbiopy.protocol import RunNotebook
from tagbiopy.utils import create_temp_file, remove_temp_files


def test_temp_files_removed_unless_kept():
    removed = create_temp_file(prefix='toy-', suffix='.ipynb')
    kept = create_temp_file(prefix='toy-', suffix='.html', keep=True)
    try:
        remove_temp_files()
        assert not os.path.exists(removed)
        assert os.path.exists(kept)
    finally:
        os.remove(kept)


def test_run_removes_temp_files_even_when_it_fails(monkeypatch):
    made = []

    def failing_run():
        made.append(create_temp_file(prefix='toy-', suffix='.ipynb'))
        raise RuntimeError('boom')

    # main() marks the process (bytecode, plugin context): undone after the test
    monkeypatch.setattr(sys, 'dont_write_bytecode', sys.dont_write_bytecode)
    monkeypatch.setattr(sys, 'argv', ['connect_tagbio_py'])
    monkeypatch.setenv('PYTHONDONTWRITEBYTECODE', os.environ.get('PYTHONDONTWRITEBYTECODE', ''))
    monkeypatch.setenv('TAGBIO_PLUGIN_CONTEXT', os.environ.get('TAGBIO_PLUGIN_CONTEXT', ''))
    monkeypatch.setattr(cli, 'run', failing_run)
    with pytest.raises(RuntimeError, match='boom'):
        cli.main()
    assert made and not os.path.exists(made[0])
    assert sys.dont_write_bytecode
    assert os.environ['PYTHONDONTWRITEBYTECODE'] == '1'


def test_notebook_copies_removed_when_the_notebook_fails(tmp_path, monkeypatch):
    notebook = tmp_path / 'toy.ipynb'
    nbformat.write(nbformat.v4.new_notebook(), str(notebook))
    copies = []

    def failing_execute(input_path, output_path, **kwargs):
        copies.extend([input_path, output_path])
        with open(output_path, 'w') as fh:
            fh.write('{}')
        raise RuntimeError('cell failed')

    monkeypatch.setitem(sys.modules, 'papermill', types.SimpleNamespace(execute_notebook=failing_execute))
    run = RunNotebook(types.SimpleNamespace(fc_data='packet.json', user_function=str(notebook),
                                            output_type='html', output_file=str(tmp_path / 'out.html')))
    with pytest.raises(RuntimeError, match='cell failed'):
        run()
    assert len(copies) == 2 and not any(os.path.exists(path) for path in copies)
