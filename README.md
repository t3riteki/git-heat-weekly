# git-heat-weekly

Weekly OJT report harness that extracts Git commits across one or more repositories for a **Monday–Sunday** window, renders a **GitHub-style hourly heatmap** (`.png`), and generates a **structured Markdown commit report** (`.md`).

## Quick Start

```bash
pip install -r requirements.txt
```

### Generate a report for last week (Mon–Sun)
```bash
python agent/tooling/run.py --repo /path/to/your/repo --project ojt_report --week last
```

### Multiple repos, specific author, light mode for Word/PDF
```bash
python agent/tooling/run.py --repo ../frontend --repo ../backend --project my_app --author "Your Name" --week last --theme light
```

### Preview with sample data (`--demo`)
```bash
python agent/tooling/run.py --week last --demo
```

## CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--repo` | `.` | Path to a Git repository (can be passed multiple times) |
| `--project` | first `--repo` name (or `demo`) | Project folder name under `--projects-dir` |
| `--projects-dir` | `projects` | Root directory holding all project folders |
| `--week` | `last` | `last` (previous Mon–Sun) or `current` (this Mon–Sun) |
| `--week-no` | ISO week | Week number used in `week_<no>_date_<start>_to_date_<end>` heatmap filenames |
| `--start` | `None` | Custom date (`YYYY-MM-DD`); uses the Mon–Sun week containing that date |
| `--author` | `None` | Optional `git log --author` filter (name or email) |
| `--branch` | `main` | Git branch to extract commits from (`main`, another branch, or `all`) |
| `--theme` | `dark` | Heatmap palette: `dark` (GitHub Dark) or `light` (print/doc friendly) |
| `--out-dir` | `None` | Optional flat directory override for both `.png` and `.md` outputs |
| `--demo` | `False` | Use sample Mon–Sun commit data instead of querying Git |
| `--all-weeks` | `False` | Generate weekly outputs from the first commit on the branch up to the target week |
| `--format` | `docx` | Report format in `draft_out/`: `docx`, `md`, or `both` |

## Project Structure

```text
git-heat-weekly/
├── AGENTS.md                         # Agent conventions for project & output layout
├── requirements.txt                  # Python dependencies (matplotlib)
├── agent/
│   └── tooling/
│       ├── __init__.py
│       ├── run.py                    # CLI entrypoint
│       ├── cli.py                    # Argument parsing and pipeline orchestration
│       ├── git_extract.py            # Git log extraction + Mon–Sun date windowing
│       ├── heatmap.py                # GitHub-style Mon–Sun x 24h rounded-square renderer
│       └── report.py                 # Markdown report builder (daily log + categories)
└── projects/                         # One directory holding all projects
    └── <project_name>/
        ├── project.json              # GitHub repo link (github_url) & optional defaults (author, theme, repos)
        ├── draft_out/                # Weekly Markdown reports (.md)
        ├── git_logs/                 # Weekly Git commit logs for selected account (.txt)
        └── heatmap_out/              # Weekly heatmap PNGs (week_<no>_date_<start>_to_date_<end>_<theme>.png)
```

## Continuing on Another Device

1. Push/pull this repository (`git push` / `git pull`).
2. Install `matplotlib` (`pip install -r requirements.txt`).
3. Run `python agent/tooling/run.py --repo <path> --project <name> --week last` to verify.
