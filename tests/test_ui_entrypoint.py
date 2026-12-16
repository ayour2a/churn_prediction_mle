"""Launch the nested Cloud entrypoint without the repository on Python's path."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


def test_nested_streamlit_entrypoint_from_an_unrelated_directory(tmp_path):
    root = Path(__file__).resolve().parents[1]
    interpreter = root / ".venv-ui" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not interpreter.is_file():
        pytest.importorskip("streamlit", reason="Run make ui once to install the UI environment.")
        interpreter = Path(sys.executable)
    script = """
from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest

entrypoint = Path(sys.argv[1])
assert str(entrypoint.parents[2]) not in sys.path
assert 'src' not in sys.modules
app = AppTest.from_file(str(entrypoint), default_timeout=20).run()
assert not app.exception, [error.message for error in app.exception]
next(button for button in app.button if button.label == 'Explore sample data').click().run()
assert not app.exception, [error.message for error in app.exception]
assert len(app.session_state['workspace']['ready']) == 12
assert len(app.session_state['workspace']['ready'].columns) == 20
assert 'src.api.main' not in sys.modules
assert 'src.inference_pipeline.predict' not in sys.modules
"""
    result = subprocess.run([str(interpreter), "-I", "-c", script, str(root / "src/ui/app.py")],
        cwd=tmp_path, capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
