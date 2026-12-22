"""The package imports nothing but the standard library and itself.

This is the library's one hard rule (see AGENTS.md): it sits at the bottom of
the BigFix Python projects' layer stack, so every consumer can take it without
pulling anything else in. These checks enforce it:

- every module under ``src/bigfix_content_common`` is parsed with ``ast`` and
  each import's top-level name must be in ``sys.stdlib_module_names`` or be the
  package itself;
- the means of importing by name or running generated code (``importlib``,
  ``runpy``, ``pkgutil``, ``__import__``, ``exec``, ``eval``, ``compile``...)
  are banned outright, so no third-party import can hide in a string;
- importing every package module in a fresh interpreter loads no module
  outside the standard library;
- ``pyproject.toml`` declares ``dependencies = []`` and no optional extras.

The checker is tested on synthetic source too, so a regression in the checker
itself (say, missing ``from x import y``) fails here instead of silently
passing every module.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest

PACKAGE = "bigfix_content_common"
ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "src" / PACKAGE

# Standard-library modules that import by name at run time. The package never
# needs them, and allowing them would let a third-party import hide in a string.
_BANNED_MODULES = frozenset({"builtins", "importlib", "pkgutil", "runpy", "zipimport"})
# Built-ins that import by name or run generated code. Matched as bare names
# only: ``re.compile`` and other methods that share a name are fine.
_BANNED_CALLS = frozenset({"__import__", "compile", "eval", "exec"})


def _top_level_imports(tree: ast.AST) -> Iterator[tuple[int, str]]:
    """Yield ``(line, top-level module name)`` for every import statement.

    Relative imports (``from . import x``) stay inside the package, so they are
    reported as the package itself.
    """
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


def _violations(source: str, filename: str = "<string>") -> list[str]:
    """Every rule break in ``source``, as ``"file:line: problem"``, in line order.

    The allow-list is ``sys.stdlib_module_names`` of the running interpreter.
    It differs between Python versions (``distutils`` left in 3.12, ``cgi`` in
    3.13, ``annotationlib`` arrived in 3.14), and CI runs this on every
    supported version, so the effective allow-list is their intersection: a
    failure on one version only is real, so don't skip it. The list is the same
    on every platform (``winreg`` passes on Linux), which is acceptable here.
    """
    tree = ast.parse(source, filename=filename)
    allowed = sys.stdlib_module_names | {PACKAGE}
    found: list[tuple[int, str]] = []
    for line, name in _top_level_imports(tree):
        if name not in allowed or name in _BANNED_MODULES:
            found.append((line, f"imports {name!r}"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if node.id == "__builtins__":
                found.append((node.lineno, "uses '__builtins__'"))
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _BANNED_CALLS
        ):
            found.append((node.lineno, f"calls {node.func.id!r}"))
    return [f"{filename}:{line}: {problem}" for line, problem in sorted(found)]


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


# Run in a fresh interpreter, so modules other tests or plugins already loaded
# can't hide what the package itself pulls in.
_IMPORT_PROBE = """
import importlib, json, sys
before = set(sys.modules)
for name in sys.argv[1:]:
    importlib.import_module(name)
print(json.dumps(sorted({m.partition(".")[0] for m in set(sys.modules) - before})))
"""


def test_importing_the_package_loads_only_the_standard_library() -> None:
    modules = [
        ".".join((PACKAGE, *path.relative_to(PACKAGE_DIR).with_suffix("").parts)).removesuffix(
            ".__init__"
        )
        for path in _package_modules()
    ]
    # fixed argv and our own interpreter: nothing here comes from input
    result = subprocess.run(
        [sys.executable, "-I", "-c", _IMPORT_PROBE, *modules],
        capture_output=True,
        text=True,
        check=True,
    )
    loaded = set(json.loads(result.stdout))
    assert PACKAGE in loaded
    assert loaded - sys.stdlib_module_names - {PACKAGE} == set()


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
        "def f():\n    import tomllib",
        "try:\n    import ssl\nexcept ImportError:\n    pass",
        # attribute access named like a banned call is not a call to it
        "x = obj.compile",
        "pattern = re.compile('x')",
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
        # a near miss of the package name is not the package
        ("import bigfix_content_common_extra", "bigfix_content_common_extra"),
    ],
)
def test_checker_flags_third_party_imports(source: str, name: str) -> None:
    violations = _violations(source, "m.py")
    assert len(violations) == 1
    assert violations[0].endswith(f": imports {name!r}")


# A pure-rules library never needs to import by name or run generated code,
# so the guard bans the means rather than chasing every spelling of them.
@pytest.mark.parametrize(
    ("source", "problem"),
    [
        ("import importlib\nimportlib.import_module('json')", "imports 'importlib'"),
        ("from importlib import import_module as im\nim('requests')", "imports 'importlib'"),
        ("import importlib.util", "imports 'importlib'"),
        ("import runpy", "imports 'runpy'"),
        ("from pkgutil import resolve_name", "imports 'pkgutil'"),
        ("import zipimport", "imports 'zipimport'"),
        ("import builtins", "imports 'builtins'"),
        ("__import__('re')", "calls '__import__'"),
        ("exec('import requests')", "calls 'exec'"),
        ("eval('1')", "calls 'eval'"),
        ("code = compile('x', 'f', 'exec')", "calls 'compile'"),
        ("getattr(__builtins__, 'x')", "uses '__builtins__'"),
    ],
)
def test_checker_bans_dynamic_import_and_code_execution(source: str, problem: str) -> None:
    violations = _violations(source, "m.py")
    assert len(violations) >= 1
    assert violations[0].endswith(f": {problem}")


def test_checker_reports_file_and_line() -> None:
    assert _violations("import os\n\nimport requests\n", "pkg/mod.py") == [
        "pkg/mod.py:3: imports 'requests'"
    ]
