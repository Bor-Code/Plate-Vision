import re
import shutil
import subprocess
from pathlib import Path

import pytest

from plate_vision.serving.ui import render_scanner_html


def _extract_script(html_text: str) -> str:
    match = re.search(r"<script>(.*?)</script>", html_text, re.S)
    assert match is not None
    return match.group(1)


def test_scanner_script_has_no_raw_newlines_inside_string_literals() -> None:
    script = _extract_script(render_scanner_html())
    assert 'rows.join("\\n")' in script
    for line in script.splitlines():
        stripped = line.rstrip()
        if stripped.endswith('join("') or stripped.endswith("join('"):
            pytest.fail(f"Unterminated string literal in scanner script: {stripped}")


def test_scanner_script_passes_node_syntax_check(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node executable is not available")
    script_path = tmp_path / "scanner.js"
    script_path.write_text(_extract_script(render_scanner_html()), encoding="utf-8")
    result = subprocess.run(
        [node_bin, "--check", str(script_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
