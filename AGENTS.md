# AGENTS.md

Guidance for AI coding agents working in this repo. The human-facing doc is
[README.md](README.md); the plan and decisions are on
[#1](https://github.com/jgstew/bigfix-content-common/issues/1) and the
cross-project tracker
[jgstew/bigfix-relevance-analyzer#285](https://github.com/jgstew/bigfix-relevance-analyzer/issues/285).

## What this is

`bigfix-content-common` (imported as `bigfix_content_common`) is the shared
base library of the BigFix Python projects: the pure rules for BigFix content
formats (BES files, ActionScript, relevance *text*). Python 3.11.5+ (the
floor shared by the BigFix projects: fixed soupsieve releases need it), MIT,
hatchling, standard library only.

- `src/bigfix_content_common/` -- the package; `__version__` in `__init__.py`
  is the single version source (`[tool.hatch.version]`)
- `tests/test_stdlib_only.py` -- the stdlib-only guard
- `tests/test_wheel_contents.py` -- the wheel ships only the package,
  `py.typed`, the license and metadata
- `tests/fixtures/` -- test input kept byte for byte; pre-commit,
  `.gitattributes` and `.editorconfig` all leave it alone

## Commands

```bash
uv sync                                  # install, dev group included
uv run pytest                            # -n auto, coverage, fail_under = 100
uv run pytest --no-cov -n0 tests/test_x.py -k name   # focused, serial
uv run ruff check . && uv run ruff format --check .
uv run mypy                              # strict
uv run pyright                           # strict
uv build
uv run pre-commit run --all-files --hook-stage manual   # what CI runs
```

Keep pre-commit green rather than skipping hooks.

## How to work here

- **Test first.** Write the failing test, run it and confirm it fails for the
  right reason, then implement until green. A new test that passes before the
  change isn't testing the change.
- **Standard library only, forever.** No third-party imports, optional ones
  included; no network; no subprocess. `dependencies = []` in
  `pyproject.toml` stays empty, and there are no `optional-dependencies`.
  `tests/test_stdlib_only.py` enforces both. Test-only tools go in the `dev`
  dependency group, and only tests may import them.
- **The layer rule.** This library depends on nothing. Core libraries (the
  analyzer, bigfix-prefetch, validate_bes_xml) may depend on it.
  Machine-facing libraries (rsr, rcr, besapi) may depend on core and common.
  Tools (pre-commit-bigfix, the actionscript runner, the relevance debugger,
  root-mcp) may depend on any library but never on another tool. So nothing
  here may reach up a layer: if a rule needs the relevance parser, a client,
  a server or lxml, it belongs in another project (see the README's scope).
- **The donation convention.** Code comes here from downstream projects:
  1. **Existing tests come first.** Bring over the tests from every current
     copy and run them against the new module before writing it.
  2. **Disagreements become tests.** Where copies behave differently, the
     chosen behavior gets a test that decides it, citing a real client or QnA
     run where one applies.
  3. Ship a release; then each consumer switches in its own PR and deletes
     its copy there (each has a `donation`-labeled issue in its repo).
- **100% coverage.** Line and branch coverage must stay at 100%
  (`fail_under = 100`). Cover edge cases: empty input, quotes, `%`, control
  characters, CRLF, a BOM, non-ASCII text, malformed files. Don't paper over
  a gap with `# pragma: no cover`; test it or remove the code.
- **Edge-case input lives in `tests/fixtures/`.** CRLF, mixed endings, a
  BOM, non-ASCII, a missing final newline: the hooks would "fix" any of these
  anywhere else (`fix-files-to-ascii` turns a literal e-acute into `e`). In
  `.py` files, write non-ASCII and control characters as escapes (`"\u00e9"`,
  `"\r\n"`, `"\ufeff"`), and read fixtures as bytes or with an explicit
  `encoding` and `newline=""`.
- **Test helpers go in `tests/conftest.py`.** The `name-tests-test` hook
  fails on any other non-`test_*.py` module under `tests/`.
- **Typed.** The package ships `py.typed`; mypy and pyright both run strict.
- **Cross-platform.** CI runs Python 3.11-3.14 on Linux, macOS (Intel) and Windows.
  Be explicit about encodings and newlines (`encoding="utf-8"`, bytes where
  line endings matter).
- **Don't create or switch git branches, merge, tag or release** without the
  maintainer asking; the maintainer manages git state and prefers rebase
  merges and linear history.

## Releasing

The version lives only in `src/bigfix_content_common/__init__.py`
(`__version__`). A version change merged to `main` triggers
`.github/workflows/tag_and_release.yaml`: tests and pre-commit, then tag,
`uv build`, PyPI through Trusted Publishing with attestations (the `pypi`
environment, limited to `main`), and the GitHub release. A failed release
can be finished by re-running it; each step checks what is already done.
