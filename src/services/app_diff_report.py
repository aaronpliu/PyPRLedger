"""Standalone HTML report for the App Diff comparison, rendered server-side.

The page renders its own view of the comparison; this renderer draws the same
information as one self-contained document a CI pipeline can download, archive
or mail after a build: one version matrix, then one section per adjacent
release pair with the application's own commits and each moved package's
commits. Everything from the providers is escaped, every known commit URL is
emitted as a link, and "not contained" commits are highlighted as the page
highlights them - a defect in red, never a neutral note.

The copy is English on purpose: the report leaves the process for CI systems,
whose tooling reads it unattended.
"""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

from src.core.config import settings
from src.schemas.app_version_diff import (
    AppVersionDiffCode,
    AppVersionDiffInterval,
    AppVersionDiffResponse,
)
from src.utils.timezone import format_datetime, get_local_timezone


def resolve_report_timezone(tz_name: str | None = None) -> str:
    """Validate an IANA timezone name, defaulting to the configured one."""
    name = tz_name or settings.TIMEZONE
    try:
        ZoneInfo(name)
    except Exception as e:
        raise ValueError(f"Unknown timezone: {name}") from e
    return name


def report_timestamp(
    dt: datetime | None = None,
    fmt: str = "%Y-%m-%d %H:%M:%S",
    tz_name: str | None = None,
) -> str:
    """Format a report timestamp in the timezone the report is rendered for."""
    return format_datetime(
        dt or datetime.now(get_local_timezone()),
        fmt,
        resolve_report_timezone(tz_name),
    )


def _e(value: Any) -> str:
    return escape(str(value if value is not None else ""))


def _field(obj: Any, name: str) -> Any:
    """Read a commit field from either a pydantic model or a plain dict."""
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _first_line(message: str | None) -> str:
    if not message:
        return "-"
    return message.split("\n")[0]


_VERDICT_CLASS: dict[str, str] = {
    "contained": "ok",
    "missing": "missing",
    "inconclusive": "warn",
}

_STYLE = """
  :root {
    color-scheme: light dark;
    --report-page-bg: #f5f7fa;
    --report-surface: #ffffff;
    --report-border: #e5e7eb;
    --report-border-soft: #f1f5f9;
    --report-text: #1f2937;
    --report-heading: #374151;
    --report-muted: #6b7280;
    --report-faint: #9ca3af;
    --report-table-head-bg: #f3f4f6;
    --report-table-alt: #fafafa;
    --report-accent: #2563eb;
    --report-self-bg: #f0f7ff;
    --report-shadow: 0 1px 3px rgba(15, 23, 42, 0.12);
    --report-status-ok-bg: #dcfce7;
    --report-status-ok-ink: #166534;
    --report-status-info-bg: #e0e7ff;
    --report-status-info-ink: #3730a3;
    --report-status-missing-bg: #fee2e2;
    --report-status-missing-ink: #991b1b;
    --report-status-missing-border: #fca5a5;
    --report-status-warn-bg: #fef3c7;
    --report-status-warn-ink: #92400e;
    --report-status-warn-border: #fcd34d;
    --report-warning-ink: #92400e;
    --report-stat-ok-border: #bbf7d0;
    --report-stat-ok-bg: #f0fdf4;
    --report-stat-missing-border: #fca5a5;
    --report-stat-missing-bg: #fef2f2;
    --report-stat-missing-ink: #dc2626;
    --report-stat-warn-border: #fcd34d;
    --report-stat-warn-bg: #fffbeb;
    --report-cell-ok: #15803d;
    --report-cell-missing: #b91c1c;
    --report-section-missing: #b91c1c;
    --report-commit-missing-bg: #fef2f2;
    --report-commit-missing-accent: #dc2626;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --report-page-bg: #0f172a;
      --report-surface: #1e293b;
      --report-border: #334155;
      --report-border-soft: #293548;
      --report-text: #e2e8f0;
      --report-heading: #f1f5f9;
      --report-muted: #94a3b8;
      --report-faint: #64748b;
      --report-table-head-bg: #273449;
      --report-table-alt: #223044;
      --report-accent: #60a5fa;
      --report-self-bg: rgba(64, 158, 255, 0.16);
      --report-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
      --report-status-ok-bg: #14532d;
      --report-status-ok-ink: #bbf7d0;
      --report-status-info-bg: #312e81;
      --report-status-info-ink: #c7d2fe;
      --report-status-missing-bg: #7f1d1d;
      --report-status-missing-ink: #fecaca;
      --report-status-missing-border: #b91c1c;
      --report-status-warn-bg: #78350f;
      --report-status-warn-ink: #fde68a;
      --report-status-warn-border: #b45309;
      --report-warning-ink: #fcd34d;
      --report-stat-ok-border: #166534;
      --report-stat-ok-bg: #052e16;
      --report-stat-missing-border: #991b1b;
      --report-stat-missing-bg: #450a0a;
      --report-stat-missing-ink: #f87171;
      --report-stat-warn-border: #b45309;
      --report-stat-warn-bg: #451a03;
      --report-cell-ok: #4ade80;
      --report-cell-missing: #f87171;
      --report-section-missing: #f87171;
      --report-commit-missing-bg: #450a0a;
      --report-commit-missing-accent: #ef4444;
    }
  }
  * { box-sizing: border-box; }
  body { margin: 0; padding: 32px; background: var(--report-page-bg); color: var(--report-text);
         font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; }
  .report { max-width: 1100px; margin: 0 auto; background: var(--report-surface); border-radius: 12px; padding: 32px;
            box-shadow: var(--report-shadow); }
  h1 { margin: 0 0 4px; font-size: 24px; }
  h2 { margin: 32px 0 12px; font-size: 18px; border-bottom: 2px solid var(--report-border); padding-bottom: 8px; }
  h3 { margin: 24px 0 8px; font-size: 14px; color: var(--report-heading); }
  h3.section-missing { color: var(--report-section-missing); }
  .pkg-heading { margin: 20px 0 6px; font-size: 13px; }
  .subtitle { margin: 0 0 20px; color: var(--report-muted); font-size: 13px; }
  table { border-collapse: collapse; width: 100%; }
  table.meta { margin: 0 0 16px; font-size: 13px; border: 1px solid var(--report-border); border-radius: 6px; overflow: hidden; }
  table.meta th { width: 200px; text-align: left; vertical-align: top; background: var(--report-table-head-bg);
                  color: var(--report-heading); font-weight: 600; padding: 8px 12px; border: 1px solid var(--report-border); white-space: nowrap; }
  table.meta td { padding: 8px 12px; border: 1px solid var(--report-border); word-break: break-word; }
  table.data { font-size: 13px; margin-bottom: 8px; border: 1px solid var(--report-border); }
  table.data th { background: var(--report-table-head-bg); text-align: left; font-weight: 600; padding: 8px 10px;
                  border-bottom: 1px solid var(--report-border); white-space: nowrap; }
  table.data td { padding: 8px 10px; border-bottom: 1px solid var(--report-border-soft); vertical-align: top; }
  table.data tr:nth-child(even) td { background: var(--report-table-alt); }
  table.data.matrix td { white-space: nowrap; }
  table.data td.pkg { font-weight: 600; }
  table.data td.pkg.self { background: var(--report-self-bg); }
  a { color: var(--report-accent); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
  .muted { color: var(--report-faint); font-size: 13px; }
  .status { display: inline-block; margin: 0 0 12px; padding: 6px 14px; border-radius: 999px;
            font-size: 13px; font-weight: 600; }
  .status-ok { background: var(--report-status-ok-bg); color: var(--report-status-ok-ink); }
  .status-info { background: var(--report-status-info-bg); color: var(--report-status-info-ink); }
  .status-missing { background: var(--report-status-missing-bg); color: var(--report-status-missing-ink);
                    box-shadow: inset 0 0 0 1px var(--report-status-missing-border); }
  .status-warn { background: var(--report-status-warn-bg); color: var(--report-status-warn-ink);
                 box-shadow: inset 0 0 0 1px var(--report-status-warn-border); }
  .warning { margin: 0 0 12px; color: var(--report-warning-ink); font-size: 13px; }
  .code-status { display: flex; align-items: center; gap: 8px; margin: 0 0 10px; }
  .code-status .status { margin: 0; }
  .stats { display: flex; flex-wrap: wrap; gap: 10px; margin: 12px 0 4px; }
  .stat { flex: 1 1 120px; border: 1px solid var(--report-border); border-radius: 8px; padding: 10px;
          text-align: center; background: var(--report-table-alt); }
  .stat-value { display: block; font-size: 20px; font-weight: 700; }
  .stat-label { display: block; font-size: 11px; color: var(--report-muted); }
  .stat-ok { border-color: var(--report-stat-ok-border); background: var(--report-stat-ok-bg); }
  .stat-missing { border-color: var(--report-stat-missing-border); border-left: 4px solid var(--report-stat-missing-ink);
                  background: var(--report-stat-missing-bg); }
  .stat-missing .stat-value { color: var(--report-stat-missing-ink); }
  .stat-warn { border-color: var(--report-stat-warn-border); background: var(--report-stat-warn-bg); }
  .cell-ok { color: var(--report-cell-ok); font-weight: 600; }
  .cell-missing { color: var(--report-cell-missing); font-weight: 700; }
  .commit-tr.missing td { background: var(--report-commit-missing-bg);
                          box-shadow: inset 3px 0 0 var(--report-commit-missing-accent); }
  footer { margin-top: 32px; color: var(--report-faint); font-size: 12px; text-align: center; }
  @media print { body { background: #fff; padding: 0; } .report { box-shadow: none; border-radius: 0; } }
"""


def _meta_row(label: str, value: Any, url: str | None = None) -> str:
    if value is None or value == "":
        return ""
    cell = (
        f'<a href="{_e(url)}" target="_blank" rel="noopener">{_e(value)}</a>' if url else _e(value)
    )
    return f"<tr><th>{_e(label)}</th><td>{cell}</td></tr>"


def _meta_table(rows: list[str]) -> str:
    body = "\n      ".join(row for row in rows if row)
    if not body:
        return ""
    return f'<table class="meta">\n      {body}\n    </table>'


def _stat(label: str, value: Any, tone: str | None = None) -> str:
    tone_class = f" stat-{tone}" if tone else ""
    return (
        f'<div class="stat{tone_class}"><span class="stat-value">{_e(value)}</span>'
        f'<span class="stat-label">{_e(label)}</span></div>'
    )


def _commit_table(
    commits: list[dict[str, Any]] | None,
    missing: bool = False,
    tz_name: str | None = None,
) -> str:
    rows = commits or []
    if not rows:
        return '<p class="muted">No commits.</p>'

    body_parts: list[str] = []
    for commit in rows:
        sha = _e(_field(commit, "display_id") or _field(commit, "id"))
        # commit URLs name the repository itself; a report shared outside the
        # development team keeps the hash readable without exposing that path
        sha_cell = sha
        author = _field(commit, "author_name") or _field(commit, "author_username") or "-"
        username = _field(commit, "author_username")
        author_cell = f'<span class="muted">@{_e(username)}</span>' if username else _e(author)
        timestamp = _field(commit, "author_timestamp")
        when = (
            report_timestamp(
                datetime.fromtimestamp(timestamp / 1000, tz=UTC),
                "%Y-%m-%d",
                tz_name,
            )
            if timestamp
            else "-"
        )
        message = _e(_first_line(_field(commit, "message")))
        full = _e(_field(commit, "message") or "")
        row_class = "commit-tr missing" if missing else ""
        body_parts.append(
            f'<tr class="{row_class}">'
            f'<td class="mono">{sha_cell}</td>'
            f"<td>{author_cell}</td>"
            f'<td class="mono">{_e(when)}</td>'
            f'<td title="{full}">{message}</td>'
            "</tr>"
        )

    return (
        '<table class="data">'
        "<thead><tr>"
        "<th>Commit</th><th>Author</th><th>Date</th><th>Message</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_parts)}</tbody>"
        "</table>"
    )


def _code_status(code: AppVersionDiffCode | None) -> str:
    if not code:
        return ""
    if code.deferred:
        return '<p class="warning">Deferred: the comparison of this package is queued.</p>'
    if code.unavailable:
        return f'<p class="warning">Unavailable: {_e(code.unavailable)}</p>'
    badge = (
        f'<span class="status status-{_VERDICT_CLASS[code.verdict]}">'
        f"{_e(code.verdict.replace('_', ' '))}</span>"
    )
    added = f'<span class="cell-ok">{code.added_count} added</span>'
    missing = (
        f'<span class="cell-missing">{code.missing_count} not contained</span>'
        if code.missing_count
        else ""
    )
    return f'<p class="code-status">{badge} {added}{" · " + missing if missing else ""}</p>'


def _code_commits(code: AppVersionDiffCode | None, tz_name: str | None = None) -> str:
    if not code or code.deferred or code.unavailable:
        return ""
    parts: list[str] = []
    if code.missing_commits:
        parts.append(
            f'<h3 class="section-missing">Not contained ({len(code.missing_commits)})</h3>'
        )
        parts.append(_commit_table(code.missing_commits, missing=True, tz_name=tz_name))
    if code.added_commits:
        parts.append(f"<h3>Added ({len(code.added_commits)})</h3>")
        parts.append(_commit_table(code.added_commits, tz_name=tz_name))
    return "\n  ".join(parts)


def _matrix_section(result: AppVersionDiffResponse) -> str:
    head = "".join(f"<th>{_e(release.ref)}</th>" for release in result.releases)
    rows: list[str] = []
    for row in result.rows:
        cells = "".join(
            f'<td class="matrix">{_e(version) if version else "-"}</td>' for version in row.versions
        )
        self_class = " self" if row.kind == "application" else ""
        label = result.app_name if row.kind == "application" and result.app_name else row.name
        rows.append(f'<tr><td class="pkg{self_class}">{_e(label)}</td>{cells}</tr>')

    return (
        '<section class="report-section">'
        f"<h2>1. Version Matrix</h2>"
        '<table class="data matrix">'
        f"<thead><tr><th>Package</th>{head}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        "</section>"
    )


def _package_overview(interval: AppVersionDiffInterval) -> str:
    packages = interval.packages
    if not packages:
        return '<p class="muted">No packages moved.</p>'

    body_parts: list[str] = []
    for pkg in packages:
        if pkg.state == "added":
            move = f"&mdash; &rarr; {_e(pkg.target_version)}"
        elif pkg.state == "removed":
            move = f"{_e(pkg.source_version)} &rarr; &mdash;"
        else:
            move = f"{_e(pkg.source_version)} &rarr; {_e(pkg.target_version)}"
        code = pkg.code
        if not code:
            commits_cell = ""
        elif code.deferred:
            commits_cell = _e("deferred")
        elif code.unavailable:
            commits_cell = _e(f"unavailable: {code.unavailable}")
        else:
            commits_cell = (
                f"{_e(code.verdict.replace('_', ' '))} &middot; {code.added_count}&uarr; / "
                f"{code.missing_count}&#10007;"
            )
        body_parts.append(
            "<tr>"
            f'<td class="pkg">{_e(pkg.name)}</td>'
            f"<td>{_e(pkg.state)}</td>"
            f'<td class="mono">{move}</td>'
            f"<td>{commits_cell}</td>"
            "</tr>"
        )

    return (
        '<table class="data">'
        "<thead><tr>"
        "<th>Package</th><th>State</th><th>Version Move</th><th>Commits</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_parts)}</tbody>"
        "</table>"
    )


def _interval_section(
    interval: AppVersionDiffInterval,
    index: int,
    tz_name: str | None = None,
    app_name: str | None = None,
) -> str:
    summary = interval.summary or {}
    heading = f"{index + 2}. {_e(interval.source_ref)} &rarr; {_e(interval.target_ref)}"
    verdict = "Changed" if interval.dependencies_moved else "Identical"
    completeness = "" if interval.complete else " · incomplete"
    downgrade = summary.get("downgrade") or 0

    package_sections: list[str] = []
    for pkg in interval.packages:
        if not pkg.code or pkg.code.deferred or pkg.code.unavailable:
            continue
        if pkg.code.added_count + pkg.code.missing_count == 0:
            continue
        move = f"{pkg.source_version or '—'} → {pkg.target_version or '—'}"
        package_sections.append(
            f'<h4 class="pkg-heading">{_e(pkg.name)} <span class="muted">{_e(move)}</span></h4>'
        )
        package_sections.append(_code_status(pkg.code))
        package_sections.append(_code_commits(pkg.code, tz_name=tz_name))

    return (
        '<section class="report-section">'
        f"<h2>{heading}</h2>"
        f'<p><span class="status status-info">{_e(verdict)}</span>'
        f"{_e(completeness)}</p>"
        '<div class="stats">'
        f"{_stat('Changed', summary.get('changed') or 0)}"
        f"{_stat('Added', summary.get('added') or 0, 'ok')}"
        f"{_stat('Removed', summary.get('removed') or 0, 'warn')}"
        f"{_stat('Downgrade (risk)', downgrade, 'missing' if downgrade else None)}"
        "</div>"
        + _package_overview(interval)
        + "<h3>Commit Details</h3>"
        + (
            f"<h3>{_e(app_name or 'Application')}</h3>{_code_status(interval.code)}"
            f"{_code_commits(interval.code, tz_name=tz_name)}"
            if interval.code
            else ""
        )
        + "\n  ".join(package_sections)
        + "</section>"
    )


def render_app_diff_report(
    result: AppVersionDiffResponse,
    generated_at: datetime | None = None,
    tz_name: str | None = None,
) -> str:
    """The full comparison as one self-contained HTML document."""
    resolved_tz = resolve_report_timezone(tz_name)
    generated = report_timestamp(generated_at, tz_name=resolved_tz)

    sections = [
        _matrix_section(result),
        *[
            _interval_section(
                interval,
                index,
                tz_name=resolved_tz,
                app_name=result.app_name,
            )
            for index, interval in enumerate(result.intervals)
        ],
    ]

    meta = _meta_table(
        [
            _meta_row("Application", result.app_name),
            _meta_row("Project", result.project_key),
            _meta_row("Repository", result.repository_slug),
            _meta_row("Git provider", result.git_provider),
            _meta_row("Verdict", result.verdict),
            _meta_row("Generated at", generated),
        ]
    )

    title = (
        f"App Diff - {' -> '.join(release.ref for release in result.releases)}"
        if result.releases
        else "App Diff"
    )
    body = "\n".join(sections)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<style>{_STYLE}</style>
</head>
<body>
<div class="report">
  <h1>{_e(title)}</h1>
  <p class="subtitle">{_e(result.project_key)} / {_e(result.repository_slug)} &middot; {_e(result.app_name)}</p>
  {meta}
  {body}
  <footer>PR Ledger</footer>
</div>
</body>
</html>"""
