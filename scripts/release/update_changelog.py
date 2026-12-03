#!/usr/bin/env python3
"""Update CHANGELOG.md with new release section from git commits."""

import subprocess
import sys
from datetime import datetime
from pathlib import Path

from commit_parser import CHANGELOG, CHANGELOG_ORDER, categorize


def run_git(cmd):
    """Run git command and return output."""
    result = subprocess.run(["git"] + cmd, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def version_key(version):
    """Reduce a version string to its numeric release segments.

    Pre-release and build suffixes are dropped (1.45.0-rc1 and 1.45.0+build.3 both
    become (1, 45, 0)) and the result is padded to three segments, so tags written
    as v1.44 still compare as 1.44.0. Returns None when no segment is numeric.
    """
    core = version.strip().lstrip("v").split("+", 1)[0].split("-", 1)[0]
    parts = []
    for chunk in core.split("."):
        if not chunk.isdigit():
            break
        parts.append(int(chunk))

    if not parts:
        return None
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def get_previous_version_tag(backend_version):
    """Find the most recent tag before the current version."""
    current_key = version_key(backend_version)
    if current_key is None:
        return None

    try:
        tags = run_git(["tag", "--list", "v*", "--sort=-v:refname"]).splitlines()
    except Exception:
        return None

    for tag in tags:
        tag_key = version_key(tag)
        if tag_key is not None and tag_key < current_key:
            return tag
    return None


def categorize_commits(commit_range):
    """Categorize commits by analyzing commit messages."""
    # Use --no-decorate to avoid branch/tag info in output
    log_cmd = ["log", "--oneline", "--no-decorate", commit_range]
    log_output = run_git(log_cmd)

    # Categorization relies on conventional commit subjects, scopes included
    return categorize(log_output, CHANGELOG)


def generate_changelog_entry(backend_version, frontend_version, categories):
    """Generate formatted changelog entry from categorized changes."""
    today = datetime.now().strftime("%Y-%m-%d")

    lines = [
        f"## [{backend_version}] - {today}",
        "",
        f"**Backend Version**: {backend_version}",
        f"**Frontend Version**: {frontend_version}",
        "",
    ]

    has_content = False

    for cat in CHANGELOG_ORDER:
        if cat in categories and categories[cat]:
            has_content = True
            lines.append(f"### {cat}")
            for item in categories[cat]:
                # Clean up commit message formatting
                item = item.strip()
                # Remove issue references like (#123) for cleaner changelog
                if " (#" in item:
                    item = item.split(" (#")[0].strip()
                lines.append(f"- {item}")
            lines.append("")

    if not has_content:
        lines.append("### Other\n- No significant changes documented\n")
        lines.append("")

    lines.append("---")
    lines.append("")

    return "\n".join(lines)


def update_changelog(backend_version, frontend_version):
    """Prepend new release section to CHANGELOG.md."""
    changelog_path = Path("CHANGELOG.md")
    if not changelog_path.exists():
        print("Error: CHANGELOG.md not found", file=sys.stderr)
        sys.exit(1)

    content = changelog_path.read_text()
    lines = content.split("\n")

    # Check if version already exists, if so remove it first
    version_heading = f"## [{backend_version}]"
    existing_idx = None
    for i, line in enumerate(lines):
        if line.startswith(version_heading):
            existing_idx = i
            break

    # Determine commit range for this release
    prev_tag = get_previous_version_tag(backend_version)
    commit_range = f"{prev_tag}..HEAD" if prev_tag else "HEAD~20..HEAD"

    # Categorize commits
    categories = categorize_commits(commit_range)

    # Generate new section
    today = datetime.now().strftime("%Y-%m-%d")
    new_section_lines = [
        f"## [{backend_version}] - {today}",
        "",
        f"**Backend Version**: {backend_version}",
        f"**Frontend Version**: {frontend_version}",
        "",
    ]

    has_content = False
    for cat in CHANGELOG_ORDER:
        if cat in categories and categories[cat]:
            has_content = True
            new_section_lines.append(f"### {cat}")
            for item in categories[cat]:
                # Clean up commit message formatting
                item = item.strip()
                # Remove issue references like (#123) for cleaner changelog
                if " (#" in item:
                    item = item.split(" (#")[0].strip()
                new_section_lines.append(f"- {item}")
            new_section_lines.append("")

    if not has_content:
        new_section_lines.append("### Other")
        new_section_lines.append("- No significant changes documented")
        new_section_lines.append("")

    new_section_lines.append("---")
    new_section_lines.append("")

    new_section = "\n".join(new_section_lines)

    if existing_idx is not None:
        # Remove existing entry (including its content until next "## [" or "---")
        end_idx = existing_idx + 1
        while end_idx < len(lines):
            if lines[end_idx].startswith("## [") or (
                lines[end_idx].strip() == "---" and end_idx > existing_idx
            ):
                # Check if next non-empty line is a new version heading
                next_idx = end_idx + 1
                while next_idx < len(lines) and not lines[next_idx].strip():
                    next_idx += 1
                if next_idx < len(lines) and lines[next_idx].startswith("## ["):
                    break
                # If we hit a "---" that's followed by another version, that's the boundary
                if lines[end_idx].strip() == "---":
                    # Look ahead to see if next non-empty line is a version heading
                    next_content_idx = end_idx + 1
                    while next_content_idx < len(lines) and not lines[next_content_idx].strip():
                        next_content_idx += 1
                    if next_content_idx < len(lines) and lines[next_content_idx].startswith("## ["):
                        break
            end_idx += 1

        # Replace the section
        lines[existing_idx:end_idx] = [new_section]
    else:
        # Insert below the header and below the `## [Unreleased]` section, which
        # belongs at the top of the file, and above the newest release. Taking the
        # first heading outright inserted the new section above `[Unreleased]`, so
        # that section sank one release lower on every run.
        insert_idx = len(lines)
        for i, line in enumerate(lines):
            if line.startswith("## [") and not line.startswith("## [Unreleased]"):
                insert_idx = i
                break
        lines.insert(insert_idx, new_section)

    changelog_path.write_text("\n".join(lines))
    print(f"✓ Updated CHANGELOG.md with v{backend_version}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: update_changelog.py <backend_version> <frontend_version>")
        sys.exit(1)

    backend_ver = sys.argv[1]
    frontend_ver = sys.argv[2]

    update_changelog(backend_ver, frontend_ver)
