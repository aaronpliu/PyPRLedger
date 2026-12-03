# Release Management Scripts

Helper scripts used by the `release-manager` skill. These automate non-git operations during release preparation.

## Scripts

### `get_versions.py`
Prints current backend and frontend versions.
```bash
python scripts/release/get_versions.py
# Output: Backend: 1.8.0 / Frontend: 1.9.0
```

### `calculate_frontend_version.py`
Calculates frontend version from backend version using convention: frontend minor = backend minor + 1.
```bash
python scripts/release/calculate_frontend_version.py 1.8.0
# Output: 1.9.0
```

### `set_frontend_version.py`
Updates version in `frontend/package.json`.
```bash
python scripts/release/set_frontend_version.py 1.9.0
```

### `analyze_changes.py`
Generates categorized changelog summary from git commits.
```bash
python scripts/release/analyze_changes.py v1.7.1..HEAD
```
Uses conventional commit prefixes: `feat:`, `fix:`, `improve:`, `docs:`, `refactor:`, `chore:`.

### `update_changelog.py`
Prepends new release section to `CHANGELOG.md`.
```bash
python scripts/release/update_changelog.py 1.8.0 1.9.0
# Optionally pass summary file: python ... 1.8.0 1.9.0 summary.txt
```

### `sync_dependencies.sh`
Synchronizes all dependencies (backend + frontend).
```bash
bash scripts/release/sync_dependencies.sh
```
Runs `uv sync --all-extras` and `npm install` in frontend/.

### `prepare_commit.py`
Shows commit preview (files, message). Does NOT commit by default.
```bash
python scripts/release/prepare_commit.py 1.8.0 1.9.0
```
To stage and commit in one go, without a prompt:
```bash
python scripts/release/prepare_commit.py 1.8.0 1.9.0 --execute
```
The commit subject stays Conventional Commits (`build: Release vX.Y.Z`); the
repository's `commit-msg` hook rejects a bare `Release vX.Y.Z`.

### `create_tag.py`
Creates the annotated tag `v1.8.0` with message "Release version 1.8.0".
Without `--execute` it asks before tagging; with it, it proceeds:
```bash
python scripts/release/create_tag.py 1.8.0 --execute
```

## Usage

These scripts are called automatically by the `release-manager` skill during the
release workflow. They can also be run manually for debugging or custom workflows.

The skill runs the whole release unattended: versions → changelog → dependency
sync → `pytest` and `vitest` → commit → tag → `git push` of the current branch and
the tag. It stops instead of pushing when a suite is red, the diff holds unrelated
files, the commit-msg hook rejects the message, the tag already exists, or the push
is rejected — and it never bypasses hooks or forces a push.

Python here means the project interpreter. Where `python` is not on `PATH`, run
through the venv: `PATH="$PWD/.venv/bin:$PATH" python scripts/release/….

All Python scripts exit with non-zero code on error. Bash scripts use `set -e`.
