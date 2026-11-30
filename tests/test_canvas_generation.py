"""The tools generator produces both filtered and ordinary disclosure tables."""

import os
import subprocess
import sys
from pathlib import Path


def test_generate_tools_register_and_record(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    subprocess.run(  # noqa: S603
        [sys.executable, str(root / "scripts/rb_tools.py")],
        env={**os.environ, "CANVAS_OUT": f"{tmp_path}/", "ONLY": ""},
        check=True,
    )
    for name in ("Tools.dc.html", "Tool.dc.html"):
        assert (tmp_path / name).read_bytes() == (root / "canvas" / name).read_bytes()
