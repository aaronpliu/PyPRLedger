---
name: release-manager
description: End-to-end release workflow: bump versions, update the changelog, sync dependencies, run both test suites, then commit, tag and push without asking for confirmation between steps. Uses helper scripts in scripts/release/ for automation.
version: 3.0.0
---

### 🎯 Objective

Publish a release in one pass: set the versions, document the change, synchronise
dependencies, prove the build with both suites, then commit, tag and push.

**Principles:**

1. ✅ Everything after the version decision runs unattended — no "execute commit?",
   "create tag?", "push?" prompts
2. 🧪 Both suites pass **before** anything is committed; a red suite stops the release
3. 🛑 Stop and report instead of pushing when something is wrong: failing tests,
   unexpected modified files, a rejected commit-msg hook, a rejected push, a tag
   that already exists
4. 🚫 Safety rails never move: no `--no-verify`, no `--force`, no history rewrite,
   no branch deletion, no remote or git-config changes
5. 🗣️ The only human input is the version — an explicit version in the user's
   request *is* that decision, so do not ask again

---

### 📊 Workflow

```
1. Verify Versions   → scripts/release/get_versions.py
2. Choose Versions   → explicit from the request, else ask once; auto-calc frontend
3. Set Versions      → scripts/bump_version.py + scripts/release/set_frontend_version.py
4. Analyze Changes   → scripts/release/analyze_changes.py
5. Update Docs       → scripts/release/update_changelog.py, then tighten the section
6. Sync Dependencies → scripts/release/sync_dependencies.sh
7. Run Both Suites   → uv run pytest -q  +  cd frontend && npx vitest run
8. Verify The Diff   → only the release files may be modified
9. Commit            → scripts/release/prepare_commit.py … --execute
10. Tag              → scripts/release/create_tag.py … --execute
11. Push             → git push origin <branch> && git push origin v{version}
```

Steps 3–11 are automatic. Nothing waits on the user once the version is known.

---

### 🛠️ Execution Steps

#### Step 1: Verify Current Versions

```bash
python scripts/release/get_versions.py
```

`get_versions.py` shells out to `python`; on a machine where only `python3` exists,
put the project venv first:

```bash
PATH="$PWD/.venv/bin:$PATH" python scripts/release/get_versions.py
```

**Record**: `backend_version`, `frontend_version`.

---

#### Step 2: Determine New Versions

If the request names the versions, take them as decided and move on.

Only when it does not, ask once:

```
Current:
  Backend:  {backend_version}
  Frontend: {frontend_version}

Frontend minor = Backend minor + 1

Options:
1. Auto-calc frontend (recommended)
2. Specify both versions
3. Backend only
```

- **Option 1 / a backend version** → `frontend_new = major.(minor+1).patch`
- **Option 2** → ask for the frontend version
- **Option 3** → keep the frontend version

Set both:

```bash
PATH="$PWD/.venv/bin:$PATH" python scripts/bump_version.py set {backend_new_version}
PATH="$PWD/.venv/bin:$PATH" python scripts/release/set_frontend_version.py {frontend_new_version}
```

**Validation**: `pyproject.toml` and `frontend/package.json` carry the new versions.

---

#### Step 3: Analyze Changes

```bash
PATH="$PWD/.venv/bin:$PATH" python scripts/release/analyze_changes.py {previous_release_ref}..HEAD
```

Use the previous **release commit or tag** as the lower bound. A version that was
bumped but never tagged still has a release commit (`chore: release v…`); starting
at the last tag instead would repeat commits that are already documented.

**Display** the categorized summary.

---

#### Step 4: Update Documentation

```bash
PATH="$PWD/.venv/bin:$PATH" python scripts/release/update_changelog.py {backend_new_version} {frontend_new_version}
```

The script prepends a section built from commit subjects. Then tighten it:

- Remove the previous release commit from the generated `Dependencies` list
  (a bullet such as `- Release v1.43.3` is not a change).
- Replace terse bullets with the prose the existing sections use: what changed,
  and why it matters to a reader.
- Keep `[Unreleased]` at the top; the new section goes directly below it.

**Validation**: the section lists both versions, today's date, and no duplicate
entries copied from the previous release.

---

#### Step 5: Synchronize Dependencies

```bash
bash scripts/release/sync_dependencies.sh
```

Runs `uv sync --all-extras` and `npm install`. Both lock files must end up in the
release diff.

---

#### Step 6: Run Both Suites (Gate)

```bash
uv run pytest -q
cd frontend && npx vitest run
```

Both must be green. A failure stops the release **before** the commit: report the
failing tests and leave the version bump and changelog in place for the follow-up
fix. Long runs may outlive a single command window — collect the exit status
before moving on.

---

#### Step 7: Verify The Diff

```bash
git status --short
```

Expected release files only:

```
CHANGELOG.md
pyproject.toml
uv.lock
frontend/package.json
frontend/package-lock.json
```

Anything else — an unrelated edit, a stray scratch file — means `git add .` would
publish work nobody reviewed. Stop and report instead of committing.

---

#### Step 8: Commit (Automatic)

```bash
PATH="$PWD/.venv/bin:$PATH" python scripts/release/prepare_commit.py {backend_new_version} {frontend_new_version} --execute
```

`--execute` stages (`git add .`) and commits with:

```
build: Release v{backend_new_version}

- Bump backend version to …
- Bump frontend version to …
- Update CHANGELOG.md
- Synchronize dependencies
```

The subject must stay Conventional Commits — the repository's `commit-msg` hook
rejects a bare `Release vX.Y.Z`. If the hook refuses the message, fix the message;
**never** re-run with `--no-verify`.

**Show result**: `git log -1 --oneline`.

---

#### Step 9: Create Git Tag (Automatic)

```bash
PATH="$PWD/.venv/bin:$PATH" python scripts/release/create_tag.py {backend_new_version} --execute
```

Creates the annotated tag `v{backend_new_version}` with message
`Release version {backend_new_version}` on the release commit.

If the tag already exists, stop: a release is never retagged in place.

---

#### Step 10: Push (Automatic)

```bash
git push origin "$(git branch --show-current)"
git push origin v{backend_new_version}
```

- Push the branch that is checked out; never push a different one on the user's behalf.
- No `--force`, no `--force-with-lease` fallback: a rejected push is reported, not forced.
- If the push fails, the commit and tag stay local — report the rejection and the
  exact refs that still need pushing.

---

#### Step 11: Report

Summarise:

```
Release  backend {backend_new_version} / frontend {frontend_new_version}
Commit   {hash} {subject}
Tag      v{backend_new_version}
Pushed   origin/{branch}, v{backend_new_version}
Suites   pytest ✓   vitest ✓
```

---

### ⚠️ Safety Constraints

**Run without asking** (this is the normal flow):

- ✅ `git add` + `git commit` for the release files
- ✅ `git tag -a v{version}`
- ✅ `git push origin <current-branch>` and `git push origin v{version}`

**Never do**:

- ❌ `git commit --no-verify` / any hook bypass
- ❌ `git push --force`, `--force-with-lease`, or pushing over a rejection
- ❌ `git reset --hard`, `git rebase`, `git commit --amend` of unpushed work
- ❌ Deleting branches or tags, or rewriting published history
- ❌ Changing remote URLs, git config, or the checked-out branch
- ❌ Committing while a suite is red, while unrelated files are modified, or
  while the changelog section still holds another release's bullets

**Stop and report** rather than proceed on: red tests, unexpected diff, hook
rejection, existing tag, rejected push.

---

### 📋 Checklist (what the flow guarantees)

**Before commit**:

- [ ] Backend and frontend versions bumped in `pyproject.toml` / `frontend/package.json`
- [ ] `CHANGELOG.md` section accurate and free of the previous release's bullets
- [ ] Dependencies synchronised; lock files updated
- [ ] `pytest` and `vitest` both green
- [ ] Diff limited to the five release files

**After push**:

- [ ] Release commit created
- [ ] Annotated tag created
- [ ] Branch and tag pushed to origin

---

### 🔧 Helper Scripts Reference

All scripts in `scripts/release/`:

| Script | Purpose |
|--------|---------|
| `get_versions.py` | Show current backend & frontend versions |
| `calculate_frontend_version.py` | Compute frontend version from backend |
| `set_frontend_version.py` | Update `frontend/package.json` version |
| `analyze_changes.py` | Generate changelog summary from git log |
| `update_changelog.py` | Prepend new release section to CHANGELOG.md |
| `sync_dependencies.sh` | Run `uv sync` + `npm install` |
| `prepare_commit.py` | Preview (default) or stage+commit (`--execute`) |
| `create_tag.py` | Create annotated git tag (`--execute` skips the prompt) |

`scripts/bump_version.py` lives one level up and backs `set`.

---

### 🎯 Version Convention

```
Backend:  X.Y.Z    (e.g., 1.44.0)
Frontend: X.(Y+1).Z (e.g., 1.40.0)
```

Frontend releases more frequently; its minor version is always one ahead.

---

### 🔍 Troubleshooting

**`python: command not found`** → prefix with `PATH="$PWD/.venv/bin:$PATH"`; only
`get_versions.py` shells out, but use it consistently.

**Suite fails** → stop before commit; report the failing tests. The bump and
changelog stay in the tree for the follow-up fix.

**Unexpected files in `git status`** → stop; `git add .` would publish them.

**Hook rejects the message** → keep the Conventional Commits prefix; do not bypass.

**Tag exists** → stop; never retag. Confirm with the user whether the version was
already released.

**Push rejected (non-fast-forward)** → report the rejection and the local refs.
Do not force; the user decides how to reconcile.

**Frontend bump fails** → edit `frontend/package.json` manually, then `npm install`.

---

### 📚 Example Session

```bash
# 1. Versions
$ PATH="$PWD/.venv/bin:$PATH" python scripts/release/get_versions.py
Backend: 1.43.3
Frontend: 1.39.3

# 2. Request said "backend 1.44.0, frontend 1.40.0" → no prompt
$ python scripts/bump_version.py set 1.44.0
$ python scripts/release/set_frontend_version.py 1.40.0

# 3–4. Changes and changelog
$ python scripts/release/analyze_changes.py c100d69..HEAD
$ python scripts/release/update_changelog.py 1.44.0 1.40.0
# tighten the generated section: prose, no previous-release bullet

# 5. Dependencies
$ bash scripts/release/sync_dependencies.sh

# 6. Gate
$ uv run pytest -q
$ cd frontend && npx vitest run

# 7. Diff check
$ git status --short
 M CHANGELOG.md
 M frontend/package-lock.json
 M frontend/package.json
 M pyproject.toml
 M uv.lock

# 8–10. Commit, tag, push — no confirmation
$ python scripts/release/prepare_commit.py 1.44.0 1.40.0 --execute
$ python scripts/release/create_tag.py 1.44.0 --execute
$ git push origin "$(git branch --show-current)"
$ git push origin v1.44.0
```
