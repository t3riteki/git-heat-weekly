# Agent Instructions — git-heat-weekly

## Repository Layout

- `agent/tooling/`: Python CLI and report/heatmap generation modules (`cli.py`, `git_extract.py`, `heatmap.py`, `report.py`, `run.py`).
- `projects/`: Single top-level directory holding all tracked projects. Each project lives in `projects/<project_name>/` with:
  - `project.json` — Project config pointing to the GitHub repo URL (`github_url`, or local `repos`), plus optional `author` and `theme`. Remote URLs are cached automatically in `.repo_cache/` when generating heatmaps.
  - `draft_out/` — Compiled DOCX report across all weeks (`report_<first_start>_to_<last_end>.docx`, or single-week report; `--format md|both` also supported).
  - `git_logs/` — Weekly Git commit logs for the selected `--author` account (`git_log_<start>_to_<end>.txt`).
  - `heatmap_out/` — Weekly heatmap PNGs (`week_<week_no>_date_<start_date>_to_date_<end_date>_<theme>.png`).

## Rules for Generating & Organizing Outputs

1. **Always keep all projects under `projects/`**: Never write project reports or heatmaps to the repository root or to ad-hoc folders unless `--out-dir` is explicitly requested.
2. **Respect the per-project folder convention**:
   - Reports go in `projects/<project_name>/draft_out/`.
   - Heatmap images go in `projects/<project_name>/heatmap_out/` as `week_<week_no>_date_<start_date>_to_date_<end_date>_<theme>.png` (dates formatted as `YYYY-MM-DD`, `<week_no>` defaulting to the ISO week number or overridden via `--week-no`).
   - Markdown reports in `draft_out/` must reference their heatmap using a relative path: `../heatmap_out/<png_name>`.
3. **CLI Entrypoint**:
   Run via:
   ```bash
   python agent/tooling/run.py --repo <path> --project <project_name> --week last
   ```
   Use `--week-no <N>` when an OJT/project-specific week number (e.g. `1`, `2`, ...) is preferred over the ISO calendar week.
