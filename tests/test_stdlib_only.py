"""The package imports nothing but the standard library and itself.

This is the library's one hard rule (see AGENTS.md): it sits at the bottom of
the BigFix Python projects' layer stack, so every consumer can take it without
pulling anything else in. Two checks enforce it:

- every module under ``src/bigfix_content_common`` is parsed with ``ast`` and
  each import's top-level name must be in ``sys.stdlib_module_names`` or be the
  package itself;
- ``pyproject.toml`` declares ``dependencies = []`` and no optional extras.

The checker is tested on synthetic source too, so a regression in the checker
itself (say, missing ``from x import y``) fails here instead of silently
passing every module.
"""

from __future__ import annotations

import ast
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest

PACKAGE = "bigfix_content_common"
ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "src" / PACKAGE

# Calls that import a module named by a string, e.g. importlib.import_module("x").
_DYNAMIC_IMPORTERS = {"__import__", "import_module"}


def _imported_names(source: str, filename: str = "<string>") -> Iterator[tuple[int, str]]:
    """Yield ``(line, top-level module name)`` for every import in ``source``.

    Relative imports (``from . import x``) stay inside the package, so they are
    reported as the package itself. A dynamic import whose name is not a string
    literal can't be checked, so it is reported as ``"<dynamic>"``, which no
    allow-list contains.
    """
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name.partition(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                yield node.lineno, PACKAGE
            else:
                # level 0 always has a module name
                assert node.module is not None
                yield node.lineno, node.module.partition(".")[0]
        elif isinstance(node, ast.Call):
            func = node.func
            name = (
                func.id
                if isinstance(func, ast.Name)
                else func.attr
                if isinstance(func, ast.Attribute)
                else None
            )
            if name in _DYNAMIC_IMPORTERS:
                arg = node.args[0] if node.args else None
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    yield node.lineno, arg.value.partition(".")[0]
                else:
                    yield node.lineno, "<dynamic>"


def _violations(source: str, filename: str = "<string>") -> list[str]:
    allowed = sys.stdlib_module_names | {PACKAGE}
    return [
        f"{filename}:{line}: imports {name!r}"
        for line, name in _imported_names(source, filename)
        if name not in allowed
    ]


def _package_modules() -> list[Path]:
    return sorted(PACKAGE_DIR.rglob("*.py"))


def test_package_has_modules_to_check() -> None:
    # Guards the guard: an empty walk (a moved package, a wrong path) would
    # make the next test pass vacuously.
    assert (PACKAGE_DIR / "__init__.py") in _package_modules()


def test_package_imports_only_the_standard_library() -> None:
    problems: list[str] = []
    for path in _package_modules():
        rel = path.relative_to(ROOT).as_posix()
        problems.extend(_violations(path.read_text(encoding="utf-8"), rel))
    assert problems == [], "non-stdlib imports:\n" + "\n".join(problems)


def test_pyproject_declares_no_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["dependencies"] == []
    # Optional extras are third-party dependencies too.
    assert "optional-dependencies" not in project


@pytest.mark.parametrize(
    "source",
    [
        "import os",
        "import os.path",
        "import xml.etree.ElementTree as ET",
        "from collections.abc import Iterator",
        "from . import sibling",
        "from .sub import thing",
        "import bigfix_content_common.sub",
        "from bigfix_content_common import sub",
        "import importlib\nimportlib.import_module('json')",
        "__import__('re')",
        "def f():\n    import tomllib",
        "try:\n    import ssl\nexcept ImportError:\n    pass",
    ],
)
def test_checker_allows_stdlib_and_package_imports(source: str) -> None:
    assert _violations(source) == []


@pytest.mark.parametrize(
    ("source", "name"),
    [
        ("import requests", "requests"),
        ("import lxml.etree", "lxml"),
        ("from lxml import etree", "lxml"),
        ("import os, yaml", "yaml"),
        ("def f():\n    import requests", "requests"),
        ("try:\n    import lxml\nexcept ImportError:\n    lxml = None", "lxml"),
        ("import importlib\nimportlib.import_module('requests')", "requests"),
        ("from importlib import import_module\nimport_module('lxml.etree')", "lxml"),
        ("__import__('yaml')", "yaml"),
        ("import importlib\nname = 'x'\nimportlib.import_module(name)", "<dynamic>"),
        ("__import__()", "<dynamic>"),
        # a near miss of the package name is not the package
        ("import bigfix_content_common_extra", "bigfix_content_common_extra"),
    ],
)
def test_checker_flags_third_party_imports(source: str, name: str) -> None:
    violations = _violations(source, "m.py")
    assert len(violations) == 1
    assert violations[0].endswith(f": imports {name!r}")


def test_checker_reports_file_and_line() -> None:
    assert _violations("import os\n\nimport requests\n", "pkg/mod.py") == [
        "pkg/mod.py:3: imports 'requests'"
    ]
