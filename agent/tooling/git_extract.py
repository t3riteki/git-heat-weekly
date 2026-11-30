"""Extract Git commits across one or more repositories for a Mon-Sun week."""

from __future__ import annotations

import datetime as dt
import os
import subprocess
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Commit:
    """Represents a single Git commit within the target week."""

    sha: str
    repo: str
    author: str
    timestamp: dt.datetime
    message: str
    files_changed: int = 0
    insertions: int = 0
    deletions: int = 0


def get_week_bounds(
    week: str = "last",
    start_date: Optional[str] = None,
    today: Optional[dt.date] = None,
) -> Tuple[dt.datetime, dt.datetime]:
    """Return (monday_00:00, sunday_23:59:59) for 'last', 'current', or a YYYY-MM-DD date."""
    ref = today or dt.date.today()
    if start_date:
        parsed = dt.date.fromisoformat(start_date)
        monday = parsed - dt.timedelta(days=parsed.weekday())
    elif week == "current":
        monday = ref - dt.timedelta(days=ref.weekday())
    elif week == "last":
        monday = ref - dt.timedelta(days=ref.weekday() + 7)
    else:
        raise ValueError(f"Unsupported week selector: {week!r}")

    sunday = monday + dt.timedelta(days=6)
    start_dt = dt.datetime.combine(monday, dt.time.min)
    end_dt = dt.datetime.combine(sunday, dt.time(23, 59, 59))
    return start_dt, end_dt


def _parse_numstat_line(line: str) -> Tuple[int, int]:
    parts = line.split("\t", 2)
    if len(parts) < 2:
        return 0, 0
    added = int(parts[0]) if parts[0].isdigit() else 0
    deleted = int(parts[1]) if parts[1].isdigit() else 0
    return added, deleted


def _is_remote_url(repo_spec: str) -> bool:
    lowered = repo_spec.strip().lower()
    return (
        lowered.startswith(("https://", "http://", "ssh://", "git://", "file://", "git@"))
    )


def _repo_slug_from_url(url: str) -> str:
    cleaned = url.rstrip("/")
    name = cleaned.rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    if name.endswith(".git"):
        name = name[:-4]
    return name or "repo"


def ensure_local_repo(repo_spec: str, cache_dir: Optional[str] = None) -> str:
    """Return a local git repo path, cloning/fetching remote URLs into cache_dir."""
    if not _is_remote_url(repo_spec):
        return os.path.abspath(repo_spec)

    if not cache_dir:
        raise ValueError(f"cache_dir is required to clone remote repo {repo_spec!r}")

    os.makedirs(cache_dir, exist_ok=True)
    target_path = os.path.join(cache_dir, _repo_slug_from_url(repo_spec))

    if os.path.isdir(os.path.join(target_path, ".git")):
        cmd = ["git", "-C", target_path, "fetch", "--all", "--prune"]
        action = "fetch"
    elif os.path.isfile(os.path.join(target_path, "HEAD")):
        # Bare clones lack a default fetch refspec; explicitly update refs/heads/*.
        cmd = ["git", "-C", target_path, "fetch", "origin", "+refs/heads/*:refs/heads/*", "--prune"]
        action = "fetch"
    else:
        cmd = ["git", "clone", "--mirror", repo_spec, target_path]
        action = "clone"

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"git {action} failed for {repo_spec}: {proc.stderr.strip() or 'unknown error'}"
        )
    return target_path


def _resolve_branch_arg(abs_path: str, branch: str) -> str:
    """Return the git revision/flag to pass to git log (defaults to 'main', falling back to HEAD)."""
    if branch == "--all" or branch.lower() == "all":
        return "--all"
    check = subprocess.run(
        ["git", "-C", abs_path, "rev-parse", "--verify", branch],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if check.returncode == 0:
        return branch
    if branch == "main":
        return "HEAD"
    raise RuntimeError(f"Branch {branch!r} not found in {abs_path}")


def get_first_commit_date(
    repo_paths: Sequence[str],
    cache_dir: Optional[str] = None,
    branch: str = "main",
) -> Optional[dt.datetime]:
    """Return the earliest commit timestamp on branch across repo_paths."""
    earliest: Optional[dt.datetime] = None
    for raw_path in repo_paths:
        abs_path = ensure_local_repo(raw_path, cache_dir=cache_dir)
        rev_arg = _resolve_branch_arg(abs_path, branch)
        proc = subprocess.run(
            ["git", "-C", abs_path, "log", rev_arg, "--reverse", "--format=%ad", "--date=iso-strict"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"git log failed for {abs_path}: {proc.stderr.strip() or 'unknown error'}"
            )
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line:
                ts = dt.datetime.fromisoformat(line).replace(tzinfo=None)
                if earliest is None or ts < earliest:
                    earliest = ts
                break
    return earliest


def extract_commits(
    repo_paths: Sequence[str],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    author: Optional[str] = None,
    cache_dir: Optional[str] = None,
    branch: str = "main",
) -> List[Commit]:
    """Run git log across each repo_path (or remote URL) and return commits sorted chronologically."""
    commits: List[Commit] = []
    since_str = start_dt.strftime("%Y-%m-%d %H:%M:%S")
    until_str = end_dt.strftime("%Y-%m-%d %H:%M:%S")

    for raw_path in repo_paths:
        abs_path = ensure_local_repo(raw_path, cache_dir=cache_dir)
        repo_name = os.path.basename(abs_path) or abs_path
        rev_arg = _resolve_branch_arg(abs_path, branch)

        cmd = [
            "git",
            "-C",
            abs_path,
            "log",
            rev_arg,
            f"--since={since_str}",
            f"--until={until_str}",
            "--date=iso-strict",
            "--numstat",
            "--pretty=format:__COMMIT__%n%h%x1f%an%x1f%ad%x1f%s",
        ]
        if author:
            cmd.append(f"--author={author}")

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"git log failed for {abs_path}: {proc.stderr.strip() or 'unknown error'}"
            )

        current_meta: Optional[Tuple[str, str, dt.datetime, str]] = None
        files_changed = 0
        insertions = 0
        deletions = 0

        def flush_current() -> None:
            if current_meta is None:
                return
            sha, c_author, ts, msg = current_meta
            commits.append(
                Commit(
                    sha=sha,
                    repo=repo_name,
                    author=c_author,
                    timestamp=ts,
                    message=msg,
                    files_changed=files_changed,
                    insertions=insertions,
                    deletions=deletions,
                )
            )

        for line in proc.stdout.splitlines():
            if line == "__COMMIT__":
                flush_current()
                current_meta = None
                files_changed = 0
                insertions = 0
                deletions = 0
                continue

            if current_meta is None and "\x1f" in line:
                sha, c_author, iso_ts, msg = line.split("\x1f", 3)
                ts = dt.datetime.fromisoformat(iso_ts).replace(tzinfo=None)
                current_meta = (sha, c_author, ts, msg)
                continue

            if current_meta is not None and "\t" in line:
                added, deleted = _parse_numstat_line(line)
                files_changed += 1
                insertions += added
                deletions += deleted

        flush_current()

    commits.sort(key=lambda c: c.timestamp)
    return commits


def save_git_log(
    commits: Sequence[Commit],
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    output_path: str,
    author: Optional[str] = None,
    repos: Sequence[str] = (),
) -> str:
    """Write extracted commits for the selected account and window to a log file."""
    lines: List[str] = [
        f"# Git Commit Log ({start_dt.strftime('%Y-%m-%d')} to {end_dt.strftime('%Y-%m-%d')})",
        f"# Account filter: {author or 'All authors'}",
        f"# Repositories: {', '.join(repos) if repos else 'N/A'}",
        f"# Total commits: {len(commits)}",
        "",
    ]
    if not commits:
        lines.append("(No commits recorded in this window.)")
    else:
        for c in commits:
            lines.append(
                f"{c.timestamp.strftime('%Y-%m-%d %H:%M:%S')} | {c.repo} | {c.sha} | "
                f"{c.author} | +{c.insertions}/-{c.deletions} ({c.files_changed} files) | {c.message}"
            )
    lines.append("")
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return output_path


def demo_commits(start_dt: dt.datetime) -> List[Commit]:
    """Generate deterministic sample commits across Mon-Sun for previewing."""
    samples = [
        (0, 9, 15, "feat: scaffold weekly report CLI", 4, 140, 12),
        (0, 11, 40, "docs: add OJT harness setup notes", 1, 35, 4),
        (0, 14, 10, "feat: parse git log numstat output", 2, 85, 18),
        (0, 16, 50, "fix: handle empty repository gracefully", 1, 18, 6),
        (1, 9, 30, "feat: add GitHub-style dark heatmap renderer", 2, 165, 20),
        (1, 10, 45, "feat: support light mode theme for Word export", 1, 48, 10),
        (1, 13, 20, "fix: align Sunday row above legend", 1, 12, 8),
        (1, 16, 10, "test: verify week boundary calculation", 2, 74, 5),
        (2, 10, 5, "feat: group commits by day in markdown report", 2, 92, 14),
        (2, 14, 35, "refactor: extract shared theme palette", 3, 64, 52),
        (2, 19, 15, "docs: document CLI flags in README", 1, 42, 6),
        (3, 9, 25, "feat: aggregate commits across multiple repos", 3, 130, 22),
        (3, 14, 5, "feat: categorize conventional commit prefixes", 2, 78, 9),
        (3, 16, 30, "fix: strip timezone offset for hourly bucketing", 1, 15, 7),
        (4, 10, 50, "test: add end-to-end demo mode check", 2, 55, 4),
        (4, 15, 20, "chore: clean up output directory naming", 1, 22, 11),
        (5, 11, 10, "docs: add sample screenshots and usage tips", 2, 46, 8),
        (6, 20, 5, "fix: handle commits with no file stats", 1, 9, 3),
    ]
    out: List[Commit] = []
    for idx, (day_off, hour, minute, msg, files, ins, dels) in enumerate(samples, 1):
        ts = start_dt + dt.timedelta(days=day_off, hours=hour, minutes=minute)
        out.append(
            Commit(
                sha=f"demo{idx:03x}",
                repo="ojt-project",
                author="Demo User",
                timestamp=ts,
                message=msg,
                files_changed=files,
                insertions=ins,
                deletions=dels,
            )
        )
    return out
