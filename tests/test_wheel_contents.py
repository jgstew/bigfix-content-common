"""The built wheel holds the package, ``py.typed``, the license and metadata.

Nothing else: no tests, no CI files, no stray build output. The wheel is built
in-process with hatchling's PEP 517 hook, the same backend ``uv build`` calls,
so this needs no network and no subprocess.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from hatchling.build import build_wheel

from bigfix_content_common import __version__

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "src" / "bigfix_content_common"
DIST_INFO = f"bigfix_content_common-{__version__}.dist-info"


def _package_files() -> set[str]:
    """Every file under the package directory, as a wheel path."""
    return {
        "bigfix_content_common/" + path.relative_to(PACKAGE_DIR).as_posix()
        for path in PACKAGE_DIR.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


@pytest.fixture(scope="module")
def wheel_names(tmp_path_factory: pytest.TempPathFactory) -> set[str]:
    out = tmp_path_factory.mktemp("wheel")
    with pytest.MonkeyPatch.context() as mp:
        # hatchling builds the project in the current directory
        mp.chdir(ROOT)
        name = build_wheel(str(out))
    with zipfile.ZipFile(out / name) as wheel:
        return set(wheel.namelist())


def test_wheel_contains_only_package_license_and_metadata(wheel_names: set[str]) -> None:
    metadata = {
        f"{DIST_INFO}/METADATA",
        f"{DIST_INFO}/WHEEL",
        f"{DIST_INFO}/RECORD",
        f"{DIST_INFO}/licenses/LICENSE",
    }
    assert wheel_names == _package_files() | metadata


def test_wheel_ships_the_typing_marker(wheel_names: set[str]) -> None:
    assert "bigfix_content_common/py.typed" in wheel_names
