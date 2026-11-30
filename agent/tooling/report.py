"""Generate a structured Markdown weekly OJT report from extracted commits."""

from __future__ import annotations

import datetime as dt
import os
from collections import defaultdict
from typing import Any, Dict, List, Sequence, Tuple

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


def _summary_table_lines(commits: Sequence[Commit], total_days: int = 7) -> List[str]:
    active_days = len({c.timestamp.date() for c in commits})
    repos = sorted({c.repo for c in commits})
    total_ins = sum(c.insertions for c in commits)
    total_del = sum(c.deletions for c in commits)
    return [
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Total Commits** | {len(commits)} |",
        f"| **Active Days** | {active_days} / {total_days} |",
        f"| **Repositories** | {', '.join(repos) if repos else 'None'} |",
        f"| **Code Churn** | +{total_ins} / -{total_del} lines |",
        "",
    ]


def _week_detail_lines(
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    image_rel_path: str,
    sub_heading_prefix: str = "##",
) -> List[str]:
    lines: List[str] = [
        f"![Weekly Commit Heatmap]({image_rel_path})",
        "",
        f"{sub_heading_prefix} Summary",
        "",
        *_summary_table_lines(commits, total_days=7),
    ]

    if not commits:
        lines.extend(
            [
                f"{sub_heading_prefix} Commits",
                "",
                "_No commits recorded in this Monday–Sunday window._",
                "",
            ]
        )
        return lines

    by_cat: Dict[str, List[Commit]] = defaultdict(list)
    for commit in commits:
        by_cat[_categorize(commit.message)].append(commit)

    lines.extend([f"{sub_heading_prefix} Accomplishments by Category", ""])
    for category, items in by_cat.items():
        lines.append(f"{sub_heading_prefix}# {category} ({len(items)})")
        for item in items:
            lines.append(
                f"- `[{item.repo}]` {item.message} (`{item.sha}`, {item.timestamp.strftime('%a %H:%M')})"
            )
        lines.append("")

    by_day: Dict[dt.date, List[Commit]] = defaultdict(list)
    for commit in commits:
        by_day[commit.timestamp.date()].append(commit)

    lines.extend([f"{sub_heading_prefix} Daily Commit Log (Mon–Sun)", ""])
    for offset in range(7):
        day = start_dt.date() + dt.timedelta(days=offset)
        day_commits = by_day.get(day, [])
        lines.append(f"{sub_heading_prefix}# {day.strftime('%A, %b %d, %Y')} ({len(day_commits)})")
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

    return lines


def generate_markdown_report(
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    image_rel_path: str,
    output_path: str,
) -> str:
    """Write a weekly OJT Markdown report referencing image_rel_path."""
    lines: List[str] = [
        f"# Weekly OJT Git Report ({start_dt.strftime('%b %d')} – {end_dt.strftime('%b %d, %Y')})",
        "",
        *_week_detail_lines(commits, start_dt, end_dt, image_rel_path, sub_heading_prefix="##"),
    ]
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return output_path

def generate_compiled_markdown_report(
    weekly_entries: Sequence[Tuple[int, dt.datetime, dt.datetime, Sequence[Commit], str]],
    output_path: str,
) -> str:
    """Write a single compiled Markdown report covering all weeks in weekly_entries."""
    if not weekly_entries:
        raise ValueError("weekly_entries must not be empty")

    first_start = weekly_entries[0][1]
    last_end = weekly_entries[-1][2]
    all_commits: List[Commit] = [c for _, _, _, commits, _ in weekly_entries for c in commits]
    total_days = len(weekly_entries) * 7

    lines: List[str] = [
        f"# Compiled Weekly OJT Git Report ({first_start.strftime('%b %d, %Y')} – {last_end.strftime('%b %d, %Y')})",
        "",
        "## Overall Summary",
        "",
        f"- **Weeks Covered:** {len(weekly_entries)} (Week {weekly_entries[0][0]} – Week {weekly_entries[-1][0]})",
        "",
        *_summary_table_lines(all_commits, total_days=total_days),
        "---",
        "",
    ]

    for week_no, w_start, w_end, w_commits, image_rel_path in weekly_entries:
        lines.extend(
            [
                f"## Week {week_no} ({w_start.strftime('%b %d')} – {w_end.strftime('%b %d, %Y')})",
                "",
                *_week_detail_lines(
                    w_commits,
                    w_start,
                    w_end,
                    image_rel_path,
                    sub_heading_prefix="###",
                ),
                "---",
                "",
            ]
        )

    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return output_path


def _add_docx_summary_table(doc: Any, commits: Sequence[Commit], total_days: int = 7) -> None:
    active_days = len({c.timestamp.date() for c in commits})
    repos = sorted({c.repo for c in commits})
    total_ins = sum(c.insertions for c in commits)
    total_del = sum(c.deletions for c in commits)

    rows_data = [
        ("Total Commits", str(len(commits))),
        ("Active Days", f"{active_days} / {total_days}"),
        ("Repositories", ", ".join(repos) if repos else "None"),
        ("Code Churn", f"+{total_ins} / -{total_del} lines"),
    ]
    table = doc.add_table(rows=1 + len(rows_data), cols=2)
    table.style = "Table Grid"
    table.rows[0].cells[0].text = "Metric"
    table.rows[0].cells[1].text = "Value"
    for row_idx, (label, value) in enumerate(rows_data, start=1):
        table.rows[row_idx].cells[0].text = label
        table.rows[row_idx].cells[1].text = value


def _append_docx_week(
    doc: Any,
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    image_path: str,
    base_heading_level: int = 1,
) -> None:
    from docx.shared import Inches

    if image_path and os.path.isfile(image_path):
        doc.add_picture(image_path, width=Inches(6.5))

    doc.add_heading("Summary", level=base_heading_level)
    _add_docx_summary_table(doc, commits, total_days=7)

    if not commits:
        doc.add_heading("Commits", level=base_heading_level)
        doc.add_paragraph("No commits recorded in this Monday–Sunday window.")
        return

    by_cat: Dict[str, List[Commit]] = defaultdict(list)
    for commit in commits:
        by_cat[_categorize(commit.message)].append(commit)

    doc.add_heading("Accomplishments by Category", level=base_heading_level)
    for category, items in by_cat.items():
        doc.add_heading(f"{category} ({len(items)})", level=base_heading_level + 1)
        for item in items:
            doc.add_paragraph(
                f"[{item.repo}] {item.message} ({item.sha}, {item.timestamp.strftime('%a %H:%M')})",
                style="List Bullet",
            )

    by_day: Dict[dt.date, List[Commit]] = defaultdict(list)
    for commit in commits:
        by_day[commit.timestamp.date()].append(commit)

    doc.add_heading("Daily Commit Log (Mon–Sun)", level=base_heading_level)
    for offset in range(7):
        day = start_dt.date() + dt.timedelta(days=offset)
        day_commits = by_day.get(day, [])
        doc.add_heading(
            f"{day.strftime('%A, %b %d, %Y')} ({len(day_commits)})",
            level=base_heading_level + 1,
        )
        if not day_commits:
            doc.add_paragraph("No commits", style="List Bullet")
        else:
            for item in day_commits:
                doc.add_paragraph(
                    f"{item.timestamp.strftime('%H:%M')} [{item.repo}] {item.sha} — "
                    f"{item.message} (+{item.insertions}/-{item.deletions}, {item.files_changed} files)",
                    style="List Bullet",
                )


def _new_docx_document() -> Any:
    try:
        from docx import Document
        from docx.shared import Inches
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "python-docx is required to generate DOCX reports. Install with: pip install -r requirements.txt"
        ) from exc

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)
    return doc


def generate_docx_report(
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    image_path: str,
    output_path: str,
) -> str:
    """Write a weekly OJT DOCX report embedding image_path."""
    doc = _new_docx_document()
    doc.add_heading(
        f"Weekly OJT Git Report ({start_dt.strftime('%b %d')} – {end_dt.strftime('%b %d, %Y')})",
        level=0,
    )
    _append_docx_week(doc, commits, start_dt, end_dt, image_path, base_heading_level=1)
    doc.save(output_path)
    return output_path


def generate_compiled_docx_report(
    weekly_entries: Sequence[Tuple[int, dt.datetime, dt.datetime, Sequence[Commit], str]],
    output_path: str,
) -> str:
    """Write a single compiled DOCX report covering all weeks in weekly_entries."""
    if not weekly_entries:
        raise ValueError("weekly_entries must not be empty")

    doc = _new_docx_document()
    first_start = weekly_entries[0][1]
    last_end = weekly_entries[-1][2]
    all_commits: List[Commit] = [c for _, _, _, commits, _ in weekly_entries for c in commits]

    doc.add_heading(
        f"Compiled Weekly OJT Git Report ({first_start.strftime('%b %d, %Y')} – {last_end.strftime('%b %d, %Y')})",
        level=0,
    )
    doc.add_heading("Overall Summary", level=1)
    doc.add_paragraph(
        f"Weeks Covered: {len(weekly_entries)} (Week {weekly_entries[0][0]} – Week {weekly_entries[-1][0]})"
    )
    _add_docx_summary_table(doc, all_commits, total_days=len(weekly_entries) * 7)

    for idx, (week_no, w_start, w_end, w_commits, image_path) in enumerate(weekly_entries):
        doc.add_page_break()
        doc.add_heading(
            f"Week {week_no} ({w_start.strftime('%b %d')} – {w_end.strftime('%b %d, %Y')})",
            level=1,
        )
        _append_docx_week(doc, w_commits, w_start, w_end, image_path, base_heading_level=2)

    doc.save(output_path)
    return output_path
