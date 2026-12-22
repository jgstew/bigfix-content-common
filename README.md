# bigfix-content-common

A Python library of shared rules for BigFix content formats (BES files, ActionScript and relevance text). It is not a content repository: for BigFix content itself, see [jgstew/bigfix-content](https://github.com/jgstew/bigfix-content).

Standard library only, Python 3.11.5+, MIT licensed.

> **Status:** pre-release. This version is the project skeleton; it has no functions yet. The first contents are tracked in [#3](https://github.com/jgstew/bigfix-content-common/issues/3).

## Why

Several BigFix Python projects implement the same format rules separately, and sometimes differently: escaping text into a relevance string literal, decoding `%xx`, telling whether a file is BES, reading text with a BOM and CRLF line endings. This library holds one tested copy of each, so every project gets the same answer. The plan and its decisions are in [#1](https://github.com/jgstew/bigfix-content-common/issues/1).

## Scope

**In:** rules about text and file formats that need nothing beyond the standard library.

**Out:**

- Anything that needs the relevance **parser** belongs in [bigfix-relevance-analyzer](https://github.com/jgstew/bigfix-relevance-analyzer).
- Running relevance (qna, clients, batches) belongs in [bigfix-remote-client-relevance](https://github.com/jgstew/bigfix-remote-client-relevance).
- Server and REST access belongs in [besapi](https://github.com/jgstew/besapi) and [bigfix-remote-session-relevance](https://github.com/jgstew/bigfix-remote-session-relevance).
- Prefetch download and verification stays in bigfix-prefetch.
- Schema validation stays in [validate_bes_xml](https://github.com/jgstew/validate_bes_xml), because it needs lxml.

No network access, no subprocesses and no third-party packages, optional ones included. A test enforces it.

## The layer rule

From the bottom up, each layer may depend only on the layers below it:

1. **This library** depends on nothing but the standard library.
2. **Core libraries** (the analyzer, bigfix-prefetch, validate_bes_xml) may depend on it.
3. **Machine-facing libraries** (rsr, rcr, besapi) may depend on core libraries and on this one.
4. **Tools** (pre-commit-bigfix, the ActionScript runner, the relevance debugger, root-mcp) may depend on any library, but never on another tool.

## Install

```bash
pip install bigfix-content-common
```

or, in a uv project:

```bash
uv add bigfix-content-common
```

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # create .venv with the dev group
uv run pytest                # tests, with 100% line and branch coverage required
uv run pytest --no-cov -n0 -k name   # a focused run
uv run ruff check .
uv run ruff format .
uv run mypy                  # strict
uv run pyright               # strict
uv build                     # wheel and sdist into dist/
uv run pre-commit install    # run the hooks on every commit
uv run pre-commit run --all-files --hook-stage manual   # everything CI runs
```

CI runs the tests on Python 3.11 to 3.14 on Linux, macOS (Intel) and Windows. Working rules for contributors, human or AI, are in [AGENTS.md](AGENTS.md).

## Releasing

Change `__version__` in `src/bigfix_content_common/__init__.py` in a PR and merge it to `main`. The `Tag and Release` workflow then runs the tests and pre-commit, tags `v<version>`, builds with `uv build`, publishes to PyPI through Trusted Publishing (with PEP 740 attestations) from the `pypi` environment, and creates the GitHub release with the artifacts and their SHA-256 checksums.

## License

[MIT](LICENSE)
