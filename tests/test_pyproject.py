"""Packaging decisions pinned in ``pyproject.toml``.

(``dependencies = []`` is pinned with the stdlib-only guard in
``test_stdlib_only.py``.)
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def _project() -> dict[str, Any]:
    data: dict[str, Any] = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project: dict[str, Any] = data["project"]
    return project


def test_requires_python_floor_is_3_11_5() -> None:
    # The floor shared by every BigFix project on 3.11: each fixed soupsieve
    # release needs >=3.11.5, and rcr, the runner and root-mcp already use it.
    assert _project()["requires-python"] == ">=3.11.5"
