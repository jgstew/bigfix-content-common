"""``__version__`` is the single source of the version.

hatchling reads it from ``__init__.py`` (``[tool.hatch.version]``), and the
release workflow reads it the same way, so it must stay a plain string literal.
"""

from __future__ import annotations

import ast
import re
from importlib.metadata import version
from pathlib import Path

import bigfix_content_common

INIT = Path(__file__).resolve().parent.parent / "src" / "bigfix_content_common" / "__init__.py"


def test_version_is_a_release_string() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", bigfix_content_common.__version__)


def test_version_matches_installed_metadata() -> None:
    assert version("bigfix-content-common") == bigfix_content_common.__version__


def test_version_is_a_plain_string_literal() -> None:
    tree = ast.parse(INIT.read_text(encoding="utf-8"))
    values = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and [t.id for t in node.targets if isinstance(t, ast.Name)] == ["__version__"]
    ]
    assert len(values) == 1
    assert isinstance(values[0], ast.Constant)
    assert values[0].value == bigfix_content_common.__version__
