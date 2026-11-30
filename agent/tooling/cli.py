"""CLI entrypoint for git-heat-weekly."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .git_extract import (
    demo_commits,
    extract_commits,
    get_first_commit_date,
    get_week_bounds,
    save_git_log,
)
from .heatmap import render_weekly_heatmap
from .report import (
    generate_compiled_docx_report,
    generate_compiled_markdown_report,
    generate_docx_report,
    generate_markdown_report,
)


def load_project_config(project_dir: str) -> Dict[str, Any]:
    """Load optional per-project settings from project.json."""
    config_path = os.path.join(project_dir, "project.json")
    if not os.path.isfile(config_path):
        return {}
    with open(config_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {config_path}")
    return data


def _resolve_project_name(
    project: Optional[str],
    repos: Sequence[str],
    is_demo: bool,
) -> str:
    """Determine the target project directory name under projects/."""
    if project:
        return project.strip().strip("/\\")
    if is_demo:
        return "demo"
    first = repos[0].rstrip("/\\")
    name = os.path.basename(first) or first.rsplit("/", 1)[-1]
    if name.endswith(".git"):
        name = name[:-4]
    return name or "default"


def resolve_output_paths(
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    theme: str,
    project: str,
    projects_dir: str = "projects",
    week_no: Optional[int] = None,
    out_dir: Optional[str] = None,
) -> Tuple[str, str, str, str]:
    """Return (png_path, md_path, log_path, image_rel_path) for the configured output layout."""
    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")
    slug = f"{start_str}_to_{end_str}"
    resolved_week = week_no if week_no is not None else start_dt.isocalendar()[1]
    png_name = f"week_{resolved_week}_date_{start_str}_to_date_{end_str}_{theme}.png"
    md_name = f"report_{slug}.md"
    log_name = f"git_log_{slug}.txt"

    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        return (
            os.path.join(out_dir, png_name),
            os.path.join(out_dir, md_name),
            os.path.join(out_dir, log_name),
            png_name,
        )

    project_root = os.path.join(projects_dir, project)
    draft_dir = os.path.join(project_root, "draft_out")
    heatmap_dir = os.path.join(project_root, "heatmap_out")
    log_dir = os.path.join(project_root, "git_logs")

    os.makedirs(draft_dir, exist_ok=True)
    os.makedirs(heatmap_dir, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)

    png_path = os.path.join(heatmap_dir, png_name)
    md_path = os.path.join(draft_dir, md_name)
    log_path = os.path.join(log_dir, log_name)
    image_rel_path = f"../heatmap_out/{png_name}"
    return png_path, md_path, log_path, image_rel_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a weekly Mon-Sun GitHub-style commit heatmap and OJT report."
    )
    parser.add_argument(
        "--repo",
        action="append",
        dest="repos",
        help="Path to a Git repository (repeatable; defaults to current directory).",
    )
    parser.add_argument(
        "--project",
        default=None,
        help="Project folder name under --projects-dir (defaults to first --repo name or 'demo').",
    )
    parser.add_argument(
        "--projects-dir",
        default="projects",
        help="Root directory holding all projects (default: projects).",
    )
    parser.add_argument(
        "--week",
        choices=["last", "current"],
        default="last",
        help="Target Mon-Sun week (default: last).",
    )
    parser.add_argument(
        "--week-no",
        type=int,
        default=None,
        help="Optional week number for week_<no>_date_<start>_to_date_<end> heatmap filenames (defaults to ISO week).",
    )
    parser.add_argument(
        "--start",
        default=None,
        help="Custom date (YYYY-MM-DD); uses the Mon-Sun week containing that date.",
    )
    parser.add_argument(
        "--author",
        default=None,
        help="Optional git log --author filter (name or email).",
    )
    parser.add_argument(
        "--branch",
        default=None,
        help="Git branch to extract commits from (default: main, or 'all' for all branches).",
    )
    parser.add_argument(
        "--theme",
        choices=["dark", "light"],
        default=None,
        help="Heatmap color theme (defaults to project.json 'theme' or 'dark').",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Optional flat directory override for both PNG and Markdown outputs.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use deterministic sample commits instead of querying Git.",
    )
    parser.add_argument(
        "--all-weeks",
        action="store_true",
        help="Generate weekly outputs from the first commit on the branch up to the target week.",
    )
    parser.add_argument(
        "--format",
        choices=["docx", "md", "both"],
        default="docx",
        help="Report format written to draft_out/ (default: docx).",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    start_dt, end_dt = get_week_bounds(week=args.week, start_date=args.start)

    config: Dict[str, Any] = {}
    if args.project:
        config = load_project_config(os.path.join(args.projects_dir, args.project.strip().strip("/\\")))

    cfg_repos = (
        config.get("repos")
        or ([config["repo"]] if config.get("repo") else None)
        or ([config["github_url"]] if config.get("github_url") else None)
    )
    repos: List[str] = args.repos or cfg_repos or ["."]
    author: Optional[str] = args.author if args.author is not None else config.get("author")
    branch: str = args.branch or config.get("branch") or "main"
    theme: str = args.theme or config.get("theme") or "dark"
    project_name = _resolve_project_name(args.project, repos, args.demo)
    cache_dir = os.path.join(args.projects_dir, project_name, ".repo_cache")

    if args.demo:
        week_windows: List[Tuple[dt.datetime, dt.datetime, Optional[int]]] = [
            (start_dt, end_dt, args.week_no)
        ]
        all_commits = demo_commits(start_dt)
    elif args.all_weeks:
        first_dt = get_first_commit_date(repos, cache_dir=cache_dir, branch=branch)
        first_monday = (
            first_dt.date() - dt.timedelta(days=first_dt.date().weekday())
            if first_dt is not None
            else start_dt.date()
        )
        if first_monday > start_dt.date():
            first_monday = start_dt.date()

        span_start = dt.datetime.combine(first_monday, dt.time.min)
        all_commits = extract_commits(
            repos,
            span_start,
            end_dt,
            author=author,
            cache_dir=cache_dir,
            branch=branch,
        )
        week_windows = []
        base_week_no = args.week_no if args.week_no is not None else 1
        cur_monday = first_monday
        idx = 0
        while cur_monday <= start_dt.date():
            w_start = dt.datetime.combine(cur_monday, dt.time.min)
            w_end = dt.datetime.combine(cur_monday + dt.timedelta(days=6), dt.time(23, 59, 59))
            week_windows.append((w_start, w_end, base_week_no + idx))
            cur_monday += dt.timedelta(days=7)
            idx += 1
    else:
        week_windows = [(start_dt, end_dt, args.week_no)]
        all_commits = extract_commits(
            repos,
            start_dt,
            end_dt,
            author=author,
            cache_dir=cache_dir,
            branch=branch,
        )

    print(f"Project:           {project_name}")
    if config.get("github_url"):
        print(f"GitHub repo:       {config['github_url']}")

    compiled_md_entries = []
    compiled_docx_entries = []
    for w_start, w_end, w_no in week_windows:
        week_commits = [c for c in all_commits if w_start <= c.timestamp <= w_end]
        png_path, md_path, log_path, image_rel_path = resolve_output_paths(
            start_dt=w_start,
            end_dt=w_end,
            theme=theme,
            project=project_name,
            projects_dir=args.projects_dir,
            week_no=w_no,
            out_dir=args.out_dir,
        )
        docx_path = os.path.splitext(md_path)[0] + ".docx"

        render_weekly_heatmap(week_commits, w_start, w_end, png_path, theme=theme)
        save_git_log(
            week_commits,
            w_start,
            w_end,
            log_path,
            author=author,
            repos=["demo"] if args.demo else repos,
        )

        resolved_week_no = w_no if w_no is not None else w_start.isocalendar()[1]
        if args.all_weeks:
            compiled_md_entries.append((resolved_week_no, w_start, w_end, week_commits, image_rel_path))
            compiled_docx_entries.append((resolved_week_no, w_start, w_end, week_commits, png_path))
        else:
            if args.format in ("md", "both"):
                generate_markdown_report(week_commits, w_start, w_end, image_rel_path, md_path)
            if args.format in ("docx", "both"):
                generate_docx_report(week_commits, w_start, w_end, png_path, docx_path)

        print(f"Week {resolved_week_no} ({w_start.strftime('%Y-%m-%d')}..{w_end.strftime('%Y-%m-%d')}): {len(week_commits)} commits")
        print(f"  Heatmap: {os.path.abspath(png_path)}")
        print(f"  Git log: {os.path.abspath(log_path)}")
        if not args.all_weeks:
            if args.format in ("docx", "both"):
                print(f"  Report:  {os.path.abspath(docx_path)}")
            if args.format in ("md", "both"):
                print(f"  Report:  {os.path.abspath(md_path)}")

    if args.all_weeks and compiled_md_entries:
        first_start = compiled_md_entries[0][1]
        last_end = compiled_md_entries[-1][2]
        slug = f"{first_start.strftime('%Y-%m-%d')}_to_{last_end.strftime('%Y-%m-%d')}"
        compiled_dir = (
            args.out_dir
            if args.out_dir
            else os.path.join(args.projects_dir, project_name, "draft_out")
        )
        os.makedirs(compiled_dir, exist_ok=True)
        if args.format in ("docx", "both"):
            compiled_docx_path = os.path.join(compiled_dir, f"report_{slug}.docx")
            generate_compiled_docx_report(compiled_docx_entries, compiled_docx_path)
            print(f"Compiled report:   {os.path.abspath(compiled_docx_path)}")
        if args.format in ("md", "both"):
            compiled_md_path = os.path.join(compiled_dir, f"report_{slug}.md")
            generate_compiled_markdown_report(compiled_md_entries, compiled_md_path)
            print(f"Compiled report:   {os.path.abspath(compiled_md_path)}")
    return 0
