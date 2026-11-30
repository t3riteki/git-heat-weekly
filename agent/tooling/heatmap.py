"""Render a GitHub-style Mon-Sun x 24h rounded-square commit heatmap."""

from __future__ import annotations

import datetime as dt
import textwrap
from typing import Dict, List, Sequence

from .git_extract import Commit

THEMES: Dict[str, Dict[str, object]] = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "empty_edge": "#1b1f23",
        "text_main": "#e6edf3",
        "text_muted": "#8b949e",
        "levels": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "empty_edge": "#e5e7eb",
        "text_main": "#1f2328",
        "text_muted": "#656d76",
        "levels": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    },
}


def _intensity_level(count: int, max_hourly: int) -> int:
    if count <= 0:
        return 0
    if max_hourly <= 1:
        return 3
    ratio = count / max_hourly
    if ratio <= 0.25:
        return 1
    if ratio <= 0.50:
        return 2
    if ratio <= 0.75:
        return 3
    return 4


def _format_commit_array(
    commits: Sequence[Commit],
    max_lines: int = 5,
    line_width: int = 125,
) -> List[str]:
    """Format weekly commit titles as a wrapped `[title1, title2, ...]` array."""
    if not commits:
        return ["Commits: []"]

    titles = [" ".join(c.message.split()) for c in commits]
    full_text = f"Commits: [{', '.join(titles)}]"
    wrapped = textwrap.wrap(
        full_text,
        width=line_width,
        break_long_words=True,
        break_on_hyphens=False,
    )
    if len(wrapped) <= max_lines:
        return wrapped

    shown: List[str] = []
    best_lines: List[str] = []
    for idx, title in enumerate(titles):
        candidate = shown + [title]
        remaining = len(titles) - len(candidate)
        suffix = f", ... (+{remaining} more)]" if remaining > 0 else "]"
        text = "Commits: [" + ", ".join(candidate) + suffix
        lines = textwrap.wrap(
            text,
            width=line_width,
            break_long_words=True,
            break_on_hyphens=False,
        )
        if len(lines) <= max_lines or idx == 0:
            shown = candidate
            best_lines = lines
        else:
            break
    return best_lines


def render_weekly_heatmap(
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    output_path: str,
    theme: str = "dark",
) -> str:
    """Render a 7x24 GitHub-style weekly heatmap PNG and return output_path."""
    if theme not in THEMES:
        raise ValueError(f"Unsupported theme {theme!r}. Choose 'dark' or 'light'.")

    try:
        import matplotlib.patches as patches
        import matplotlib.pyplot as plt
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "matplotlib is required to render heatmaps. Install with: pip install -r requirements.txt"
        ) from exc

    pal = THEMES[theme]
    bg = str(pal["bg"])
    border = str(pal["border"])
    empty_edge = str(pal["empty_edge"])
    text_main = str(pal["text_main"])
    text_muted = str(pal["text_muted"])
    levels: List[str] = list(pal["levels"])  # type: ignore[arg-type]

    grid = [[0 for _ in range(24)] for _ in range(7)]
    for commit in commits:
        day_idx = (commit.timestamp.date() - start_dt.date()).days
        if 0 <= day_idx < 7:
            grid[day_idx][commit.timestamp.hour] += 1

    daily_totals = [sum(row) for row in grid]
    total = sum(daily_totals)
    max_hourly = max((max(row) for row in grid), default=0)

    commit_lines = _format_commit_array(commits)
    line_h = 0.62
    y_min = -2.55 - len(commit_lines) * line_h - 0.25
    fig_height = (8.35 - y_min) / 2.946

    fig, ax = plt.subplots(figsize=(11.0, fig_height), dpi=200)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    card = patches.FancyBboxPatch(
        (-2.5, -2.25),
        28.8,
        10.35,
        boxstyle="round,pad=0.2,rounding_size=0.35",
        linewidth=1.2,
        edgecolor=border,
        facecolor=bg,
        zorder=0,
    )
    ax.add_patch(card)

    date_span = f"{start_dt.strftime('%b %d')} – {end_dt.strftime('%b %d, %Y')}"
    noun = "commit" if total == 1 else "commits"
    ax.text(
        -1.9,
        7.35,
        f"{total} {noun} in the week of {date_span}",
        color=text_main,
        fontsize=12.5,
        fontweight="bold",
        va="center",
    )
    ax.text(
        25.7,
        7.35,
        "Hourly Activity (Mon–Sun)",
        color=text_muted,
        fontsize=9.5,
        va="center",
        ha="right",
    )

    for hour in range(0, 24, 3):
        ax.text(
            hour + 0.45,
            6.45,
            f"{hour:02d}:00",
            color=text_muted,
            fontsize=8.5,
            ha="center",
            va="center",
        )

    day_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for r, label in enumerate(day_labels):
        y = 5 - r
        label_color = text_main if r in (0, 2, 4, 6) else text_muted
        ax.text(-0.5, y + 0.42, label, color=label_color, fontsize=9.5, ha="right", va="center")

        for c in range(24):
            lvl = _intensity_level(grid[r][c], max_hourly)
            rect = patches.FancyBboxPatch(
                (c + 0.08, y + 0.08),
                0.84,
                0.84,
                boxstyle="round,pad=0.0,rounding_size=0.18",
                linewidth=0.6,
                edgecolor=empty_edge if lvl == 0 else levels[lvl],
                facecolor=levels[lvl],
                zorder=2,
            )
            ax.add_patch(rect)

        day_total = daily_totals[r]
        total_str = str(day_total) if day_total > 0 else "—"
        ax.text(
            24.55,
            y + 0.42,
            total_str,
            color=text_main if day_total > 0 else text_muted,
            fontsize=9.0,
            fontweight="bold" if day_total > 0 else "normal",
            ha="left",
            va="center",
        )

    ax.text(
        -1.9,
        -1.75,
        "git-heat-weekly  •  Each square = 1 hour  •  Right column = daily total",
        color=text_muted,
        fontsize=8.5,
        va="center",
    )

    ax.text(20.0, -1.75, "Less", color=text_muted, fontsize=8.5, va="center", ha="right")
    for i, col in enumerate(levels):
        lx = 20.4 + i * 0.72
        lrect = patches.FancyBboxPatch(
            (lx, -2.02),
            0.56,
            0.56,
            boxstyle="round,pad=0.0,rounding_size=0.12",
            linewidth=0.5,
            edgecolor=empty_edge if i == 0 else col,
            facecolor=col,
        )
        ax.add_patch(lrect)
    ax.text(24.2, -1.75, "More", color=text_muted, fontsize=8.5, va="center", ha="left")

    ax.text(
        -2.3,
        -2.68,
        "\n".join(commit_lines),
        color=text_muted,
        fontsize=8.0,
        va="top",
        ha="left",
        linespacing=1.35,
    )

    ax.set_xlim(-2.8, 26.6)
    ax.set_ylim(y_min, 8.35)
    ax.axis("off")

    plt.tight_layout(pad=0.3)
    plt.savefig(output_path, dpi=200, facecolor=bg)
    plt.close()
    return output_path
