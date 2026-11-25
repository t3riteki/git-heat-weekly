"""CLI entrypoint for git-heat-weekly."""

from __future__ import annotations

import argparse
import os
from typing import List, Optional, Sequence

from .git_extract import demo_commits, extract_commits, get_week_bounds
from .heatmap import render_weekly_heatmap
from .report import generate_markdown_report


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
        "--week",
        choices=["last", "current"],
        default="last",
        help="Target Mon-Sun week (default: last).",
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
        "--theme",
        choices=["dark", "light"],
        default="dark",
        help="Heatmap color theme (default: dark).",
    )
    parser.add_argument(
        "--out-dir",
        default="output",
        help="Directory for generated PNG and Markdown files (default: output).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use deterministic sample commits instead of querying Git.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    start_dt, end_dt = get_week_bounds(week=args.week, start_date=args.start)

    if args.demo:
        commits = demo_commits(start_dt)
    else:
        repos: List[str] = args.repos or ["."]
        commits = extract_commits(repos, start_dt, end_dt, author=args.author)

    os.makedirs(args.out_dir, exist_ok=True)
    slug = f"{start_dt.strftime('%Y-%m-%d')}_to_{end_dt.strftime('%Y-%m-%d')}"
    png_name = f"heatmap_{slug}_{args.theme}.png"
    md_name = f"report_{slug}.md"

    png_path = os.path.join(args.out_dir, png_name)
    md_path = os.path.join(args.out_dir, md_name)

    render_weekly_heatmap(commits, start_dt, end_dt, png_path, theme=args.theme)
    generate_markdown_report(commits, start_dt, end_dt, png_name, md_path)

    print(f"Commits extracted: {len(commits)}")
    print(f"Heatmap saved:     {os.path.abspath(png_path)}")
    print(f"Report saved:      {os.path.abspath(md_path)}")
    return 0
