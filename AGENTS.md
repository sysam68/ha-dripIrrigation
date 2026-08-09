# Repository Guidelines

## Project Structure & Module Organization

The Home Assistant integration lives in `custom_components/drip_irrigation/`. `controller.py` coordinates scheduling, persistence, and source entities; `model.py` contains calculation helpers; platform modules such as `sensor.py`, `switch.py`, and `number.py` expose entities. Keep shared constants in `const.py`, setup logic in `__init__.py`, and user-facing strings synchronized between `translations/en.json` and `translations/fr.json`.

Tests are in `tests/`. The files under `migration/yaml/` preserve the former YAML implementation as a migration reference; do not treat them as the active integration. Repository metadata is defined by `manifest.json`, `hacs.json`, and `pyproject.toml`.

## Build, Test, and Development Commands

This Python project has no separate build step. Use uv from the repository root:

```bash
uv sync --python 3.14          # Install locked development dependencies
uv run ruff check .           # Run lint and import checks
uv run ruff format --check .  # Verify formatting without changing files
uv run ruff format .          # Apply Ruff formatting
uv run pytest -q              # Run the complete test suite
```

CI runs the same lint, format, and test checks in `.github/workflows/validate.yaml`.

## Coding Style & Naming Conventions

Target Python 3.14 and use four-space indentation, 88-character lines, double quotes, and modern type annotations. Ruff enforces `E`, `F`, `I`, `UP`, `B`, and `ASYNC` rules. Follow Home Assistant conventions: asynchronous entry points start with `async_`, callbacks use `@callback`, constants use `UPPER_SNAKE_CASE`, and modules, functions, and variables use `snake_case`. Add concise docstrings to public classes, methods, and tests.

## Testing Guidelines

Use pytest with `pytest-asyncio`; async mode is configured automatically. Name files `test_<area>.py` and tests `test_<behavior>()`. Put pure calculation cases in `test_model.py` and integration/config-flow behavior in focused modules. Add regression tests for fixes and cover boundary, unavailable-state, and safety behavior where relevant.

## Commit & Pull Request Guidelines

Follow the existing Conventional Commit style: `feat: add ...`, `fix: handle ...`, `ci: update ...`, or `chore: ...`. Keep each commit focused and imperative. Pull requests should explain the behavior change, link the relevant issue, list validation commands, and note migration or configuration impacts. Include screenshots only for visible Home Assistant UI or entity changes. Ensure all CI checks pass before requesting review.

## Security & Configuration Tips

Never commit Home Assistant secrets, entity dumps, storage files, or local `.env` content. Use synthetic entity IDs in tests and examples. Preserve pump safety checks and fail closed when source entities are missing, unknown, or unavailable.
