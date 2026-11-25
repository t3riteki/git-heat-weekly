"""Generate a structured Markdown weekly OJT report from extracted commits."""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Dict, List, Sequence

from .git_extract import Commit

CATEGORY_RULES = [
    ("Features", ("feat", "feature", "add", "implement")),
    ("Bug Fixes", ("fix", "bug", "hotfix", "patch", "resolve")),
    ("Documentation & Tests", ("docs", "doc", "test", "tests", "chore")),
    ("Refactoring & Maintenance", ("refactor", "perf", "style", "build", "ci")),
]


def _categorize(message: str) -> str:
    lowered = message.strip().lower()
    prefix = lowered.split(":", 1)[0].split("(", 1)[0].strip()
    for category, keywords in CATEGORY_RULES:
        if prefix in keywords or any(lowered.startswith(f"{kw} ") for kw in keywords):
            return category
    return "Other Work"


def generate_markdown_report(
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    image_rel_path: str,
    output_path: str,
) -> str:
    """Write a weekly OJT Markdown report referencing image_rel_path."""
    active_days = len({c.timestamp.date() for c in commits})
    repos = sorted({c.repo for c in commits})
    total_ins = sum(c.insertions for c in commits)
    total_del = sum(c.deletions for c in commits)

    lines: List[str] = [
        f"# Weekly OJT Git Report ({start_dt.strftime('%b %d')} – {end_dt.strftime('%b %d, %Y')})",
        "",
        f"![Weekly Commit Heatmap]({image_rel_path})",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Total Commits** | {len(commits)} |",
        f"| **Active Days** | {active_days} / 7 |",
        f"| **Repositories** | {', '.join(repos) if repos else 'None'} |",
        f"| **Code Churn** | +{total_ins} / -{total_del} lines |",
        "",
    ]

    if not commits:
        lines.extend(
            [
                "## Commits",
                "",
                "_No commits recorded in this Monday–Sunday window._",
                "",
            ]
        )
        with open(output_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        return output_path

    # Section 1: Grouped by Category (ready for OJT accomplishment bullets)
    by_cat: Dict[str, List[Commit]] = defaultdict(list)
    for commit in commits:
        by_cat[_categorize(commit.message)].append(commit)

    lines.extend(["## Accomplishments by Category", ""])
    for category, items in by_cat.items():
        lines.append(f"### {category} ({len(items)})")
        for item in items:
            lines.append(
                f"- `[{item.repo}]` {item.message} (`{item.sha}`, {item.timestamp.strftime('%a %H:%M')})"
            )
        lines.append("")

    # Section 2: Chronological Daily Log (Mon-Sun)
    by_day: Dict[dt.date, List[Commit]] = defaultdict(list)
    for commit in commits:
        by_day[commit.timestamp.date()].append(commit)

    lines.extend(["## Daily Commit Log (Mon–Sun)", ""])
    for offset in range(7):
        day = start_dt.date() + dt.timedelta(days=offset)
        day_commits = by_day.get(day, [])
        lines.append(f"### {day.strftime('%A, %b %d, %Y')} ({len(day_commits)})")
        if not day_commits:
            lines.append("- _No commits_")
        else:
            for item in day_commits:
                lines.append(
                    f"- **{item.timestamp.strftime('%H:%M')}** `[{item.repo}]` "
                    f"`{item.sha}` — {item.message} "
                    f"*(+{item.insertions}/-{item.deletions}, {item.files_changed} files)*"
                )
        lines.append("")

    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return output_path
