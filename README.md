# git-heat-weekly

Weekly OJT report harness that extracts Git commits across one or more repositories for a **Monday–Sunday** window, renders a **GitHub-style hourly heatmap** (`.png`), and generates a **structured Markdown commit report** (`.md`).

## Quick Start

```bash
pip install -r requirements.txt
```

### Generate a report for last week (Mon–Sun)
```bash
python run.py --repo /path/to/your/repo --week last
```

### Multiple repos, specific author, light mode for Word/PDF
```bash
python run.py --repo ../frontend --repo ../backend --author "Your Name" --week last --theme light
```

### Preview with sample data (`--demo`)
```bash
python run.py --week last --demo
```

## CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--repo` | `.` | Path to a Git repository (can be passed multiple times) |
| `--week` | `last` | `last` (previous Mon–Sun) or `current` (this Mon–Sun) |
| `--start` | `None` | Custom Monday start date (`YYYY-MM-DD`), overrides `--week` |
| `--author` | `None` | Optional `git log --author` filter (name or email) |
| `--theme` | `dark` | Heatmap palette: `dark` (GitHub Dark) or `light` (print/doc friendly) |
| `--out-dir` | `output` | Directory where `.png` and `.md` outputs are saved |
| `--demo` | `False` | Use sample Mon–Sun commit data instead of querying Git |

## Project Structure

```text
git-heat-weekly/
├── run.py                  # CLI entrypoint
├── requirements.txt        # Python dependencies (matplotlib)
├── ojt_report/
│   ├── git_extract.py      # Git log extraction + Mon–Sun date windowing
│   ├── heatmap.py          # GitHub-style Mon–Sun x 24h rounded-square renderer
│   ├── report.py           # Markdown report builder (daily log + categories)
│   └── cli.py              # Argument parsing and pipeline orchestration
└── output/                 # Generated reports & PNGs (gitignored)
```

## Continuing on Another Device

1. Push/pull this repository (`git push` / `git pull`).
2. Install `matplotlib` (`pip install -r requirements.txt`).
3. Run `python run.py --repo <path> --week last` to verify.
