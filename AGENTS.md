# Repository Guidelines

## Project Structure & Module Organization
- `main.py`: CLI entrypoint; keeps arguments thin and delegates to `abook_binder/`.
- `abook_binder/`: core package (scan/sort, cover detection, ffmpeg pipeline, CLI).
- `pyproject.toml`: package metadata and tooling config.
- `requirements.txt`: runtime dependencies for `uv pip install -r`.
- `pyproject`: bash scaffolding script; use only if you keep it up to date.
- `.venv/`: local virtualenv, not committed.
- Put tests in `tests/` as the suite grows.

## Build, Test, and Development Commands
- `uv venv` and `source .venv/bin/activate`: create/activate a local environment.
- `uv pip install -r requirements.txt`: install runtime deps.
- `uv pip install -e .`: editable install from `pyproject.toml`.
- `python main.py /path/to/book`: build an M4B from a folder of MP3s (requires `ffmpeg`).
- `pytest`: run the test suite once tests are added.

## Coding Style & Naming Conventions
- Python 3.14 (see `.python-version`); 4-space indentation.
- Use `snake_case` for functions/variables, `CapWords` for classes, and `UPPER_CASE` for constants.
- Keep modules small and focused; prefer pure functions; add type hints for public APIs.
- Order imports as standard library, third-party, then local.

## Testing Guidelines
- No test suite yet; use `pytest` for new work.
- Place tests in `tests/`, name files `test_*.py`, and name test functions `test_*`.
- Add tests for new features and bug fixes.

## Commit & Pull Request Guidelines
- No established commit convention yet; use concise, imperative summaries (e.g., "Add binder CLI stub").
- PRs should include a brief description, rationale, and steps to verify (commands or manual checks).
- Link related issues if applicable; include screenshots for user-facing changes.

## Configuration & Secrets
- Do not commit `.venv/` or local data; extend `.gitignore` as needed.
- Keep API keys or secrets out of the repo; use `.env` files or environment variables.
- `ffmpeg` is a required external dependency; ensure it is available in PATH.
