"""Unit and integration tests for git-heat-weekly."""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

from agent.tooling.cli import main, resolve_output_paths
from agent.tooling.git_extract import Commit, demo_commits, get_week_bounds
from agent.tooling.heatmap import _format_commit_array
from agent.tooling.report import generate_markdown_report


class TestHarness(unittest.TestCase):
    def test_get_week_bounds_midweek_start(self) -> None:
        start_dt, end_dt = get_week_bounds(start_date="2026-11-18")
        self.assertEqual(start_dt, dt.datetime(2026, 11, 16, 0, 0, 0))
        self.assertEqual(end_dt, dt.datetime(2026, 11, 22, 23, 59, 59))

    def test_get_week_bounds_last_and_current(self) -> None:
        ref = dt.date(2026, 11, 25)  # Wednesday
        cur_s, cur_e = get_week_bounds(week="current", today=ref)
        self.assertEqual(cur_s.date(), dt.date(2026, 11, 23))
        self.assertEqual(cur_e.date(), dt.date(2026, 11, 29))

        last_s, last_e = get_week_bounds(week="last", today=ref)
        self.assertEqual(last_s.date(), dt.date(2026, 11, 16))
        self.assertEqual(last_e.date(), dt.date(2026, 11, 22))

    def test_resolve_output_paths_projects_layout(self) -> None:
        start_dt = dt.datetime(2026, 11, 16, 0, 0, 0)
        end_dt = dt.datetime(2026, 11, 22, 23, 59, 59)
        with tempfile.TemporaryDirectory() as tmp:
            png_path, md_path, log_path, rel_path = resolve_output_paths(
                start_dt=start_dt,
                end_dt=end_dt,
                theme="dark",
                project="ojt_report",
                projects_dir=tmp,
                week_no=1,
            )
            self.assertEqual(
                png_path,
                os.path.join(
                    tmp,
                    "ojt_report",
                    "heatmap_out",
                    "week_1_date_2026-11-16_to_date_2026-11-22_dark.png",
                ),
            )
            self.assertEqual(
                md_path,
                os.path.join(tmp, "ojt_report", "draft_out", "report_2026-11-16_to_2026-11-22.md"),
            )
            self.assertEqual(
                log_path,
                os.path.join(tmp, "ojt_report", "git_logs", "git_log_2026-11-16_to_2026-11-22.txt"),
            )
            self.assertEqual(
                rel_path,
                "../heatmap_out/week_1_date_2026-11-16_to_date_2026-11-22_dark.png",
            )
            self.assertTrue(os.path.isdir(os.path.dirname(png_path)))
            self.assertTrue(os.path.isdir(os.path.dirname(md_path)))
            self.assertTrue(os.path.isdir(os.path.dirname(log_path)))

    def test_generate_markdown_report_embeds_relative_image(self) -> None:
        start_dt = dt.datetime(2026, 11, 16, 0, 0, 0)
        end_dt = dt.datetime(2026, 11, 22, 23, 59, 59)
        commits = demo_commits(start_dt)
        rel = "../heatmap_out/week_1_date_2026-11-16_to_date_2026-11-22_dark.png"
        with tempfile.TemporaryDirectory() as tmp:
            md_path = os.path.join(tmp, "report.md")
            generate_markdown_report(commits, start_dt, end_dt, rel, md_path)
            with open(md_path, "r", encoding="utf-8") as fh:
                content = fh.read()
            self.assertIn(f"![Weekly Commit Heatmap]({rel})", content)
            self.assertIn("## Accomplishments by Category", content)
            self.assertIn("## Daily Commit Log (Mon–Sun)", content)

    def test_cli_end_to_end_demo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = main(
                [
                    "--demo",
                    "--project",
                    "ojt_report",
                    "--projects-dir",
                    tmp,
                    "--week-no",
                    "2",
                    "--start",
                    "2026-11-18",
                    "--theme",
                    "light",
                ]
            )
            self.assertEqual(rc, 0)
            expected_png = os.path.join(
                tmp,
                "ojt_report",
                "heatmap_out",
                "week_2_date_2026-11-16_to_date_2026-11-22_light.png",
            )
            expected_docx = os.path.join(
                tmp,
                "ojt_report",
                "draft_out",
                "report_2026-11-16_to_2026-11-22.docx",
            )
            expected_log = os.path.join(
                tmp,
                "ojt_report",
                "git_logs",
                "git_log_2026-11-16_to_2026-11-22.txt",
            )
            self.assertTrue(os.path.isfile(expected_png))
            self.assertGreater(os.path.getsize(expected_png), 0)
            self.assertTrue(os.path.isfile(expected_docx))
            self.assertGreater(os.path.getsize(expected_docx), 0)
            self.assertTrue(os.path.isfile(expected_log))
            with open(expected_log, "r", encoding="utf-8") as fh:
                log_text = fh.read()
            self.assertIn("Total commits: 18", log_text)
            self.assertIn("Demo User", log_text)

    def test_project_json_defaults_used_by_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj_dir = os.path.join(tmp, "my_proj")
            os.makedirs(proj_dir, exist_ok=True)
            with open(os.path.join(proj_dir, "project.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "github_url": "https://github.com/example/my-proj",
                        "repos": ["."],
                        "author": "Jane Doe",
                        "theme": "light",
                    },
                    fh,
                )

            rc = main(
                [
                    "--demo",
                    "--project",
                    "my_proj",
                    "--projects-dir",
                    tmp,
                    "--week-no",
                    "3",
                    "--start",
                    "2026-11-18",
                ]
            )
            self.assertEqual(rc, 0)
            expected_png = os.path.join(
                proj_dir,
                "heatmap_out",
                "week_3_date_2026-11-16_to_date_2026-11-22_light.png",
            )
            expected_log = os.path.join(
                proj_dir,
                "git_logs",
                "git_log_2026-11-16_to_2026-11-22.txt",
            )
            self.assertTrue(os.path.isfile(expected_png))
            with open(expected_log, "r", encoding="utf-8") as fh:
                self.assertIn("Account filter: Jane Doe", fh.read())

    def test_github_url_clones_and_generates_heatmap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src_repo = os.path.join(tmp, "sample-repo")
            os.makedirs(src_repo, exist_ok=True)
            subprocess.run(["git", "init", "-b", "main", src_repo], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", src_repo, "config", "user.name", "Test Dev"],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", src_repo, "config", "user.email", "test@example.com"],
                check=True,
                capture_output=True,
            )
            with open(os.path.join(src_repo, "hello.txt"), "w", encoding="utf-8") as fh:
                fh.write("hello\n")
            subprocess.run(["git", "-C", src_repo, "add", "hello.txt"], check=True, capture_output=True)
            env = dict(
                os.environ,
                GIT_AUTHOR_DATE="2026-11-18T10:15:00+00:00",
                GIT_COMMITTER_DATE="2026-11-18T10:15:00+00:00",
            )
            subprocess.run(
                ["git", "-C", src_repo, "commit", "-m", "feat: initial commit"],
                check=True,
                capture_output=True,
                env=env,
            )

            projects_dir = os.path.join(tmp, "projects")
            proj_dir = os.path.join(projects_dir, "remote_proj")
            os.makedirs(proj_dir, exist_ok=True)
            with open(os.path.join(proj_dir, "project.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "github_url": pathlib.Path(src_repo).as_uri(),
                        "author": "Test Dev",
                    },
                    fh,
                )

            rc = main(
                [
                    "--project",
                    "remote_proj",
                    "--projects-dir",
                    projects_dir,
                    "--week-no",
                    "1",
                    "--start",
                    "2026-11-18",
                ]
            )
            self.assertEqual(rc, 0)
            expected_png = os.path.join(
                proj_dir,
                "heatmap_out",
                "week_1_date_2026-11-16_to_date_2026-11-22_dark.png",
            )
            expected_log = os.path.join(
                proj_dir,
                "git_logs",
                "git_log_2026-11-16_to_2026-11-22.txt",
            )
            self.assertTrue(os.path.isfile(expected_png))
            with open(expected_log, "r", encoding="utf-8") as fh:
                log_text = fh.read()
            self.assertIn("Total commits: 1", log_text)
            self.assertIn("feat: initial commit", log_text)

            with open(os.path.join(src_repo, "hello.txt"), "w", encoding="utf-8") as fh:
                fh.write("hello again\n")
            subprocess.run(["git", "-C", src_repo, "add", "hello.txt"], check=True, capture_output=True)
            env2 = dict(
                os.environ,
                GIT_AUTHOR_DATE="2026-11-19T14:00:00+00:00",
                GIT_COMMITTER_DATE="2026-11-19T14:00:00+00:00",
            )
            subprocess.run(
                ["git", "-C", src_repo, "commit", "-m", "feat: second commit"],
                check=True,
                capture_output=True,
                env=env2,
            )
            rc2 = main(
                [
                    "--project",
                    "remote_proj",
                    "--projects-dir",
                    projects_dir,
                    "--week-no",
                    "1",
                    "--start",
                    "2026-11-18",
                ]
            )
            self.assertEqual(rc2, 0)
            with open(expected_log, "r", encoding="utf-8") as fh:
                log_text2 = fh.read()
            self.assertIn("Total commits: 2", log_text2)
            self.assertIn("feat: second commit", log_text2)

    def test_all_weeks_spans_from_first_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src_repo = os.path.join(tmp, "span-repo")
            os.makedirs(src_repo, exist_ok=True)
            subprocess.run(["git", "init", "-b", "main", src_repo], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", src_repo, "config", "user.name", "Test Dev"],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", src_repo, "config", "user.email", "test@example.com"],
                check=True,
                capture_output=True,
            )

            for idx, ts in enumerate(["2026-11-04T10:00:00+00:00", "2026-11-18T10:00:00+00:00"], 1):
                with open(os.path.join(src_repo, f"f{idx}.txt"), "w", encoding="utf-8") as fh:
                    fh.write(f"v{idx}\n")
                subprocess.run(["git", "-C", src_repo, "add", f"f{idx}.txt"], check=True, capture_output=True)
                env = dict(os.environ, GIT_AUTHOR_DATE=ts, GIT_COMMITTER_DATE=ts)
                subprocess.run(
                    ["git", "-C", src_repo, "commit", "-m", f"feat: commit {idx}"],
                    check=True,
                    capture_output=True,
                    env=env,
                )

            projects_dir = os.path.join(tmp, "projects")
            rc = main(
                [
                    "--repo",
                    src_repo,
                    "--project",
                    "span_proj",
                    "--projects-dir",
                    projects_dir,
                    "--start",
                    "2026-11-18",
                    "--all-weeks",
                ]
            )
            self.assertEqual(rc, 0)
            proj_dir = os.path.join(projects_dir, "span_proj")
            heatmap_out = os.path.join(proj_dir, "heatmap_out")
            self.assertTrue(
                os.path.isfile(os.path.join(heatmap_out, "week_1_date_2026-11-02_to_date_2026-11-08_dark.png"))
            )
            self.assertTrue(
                os.path.isfile(os.path.join(heatmap_out, "week_2_date_2026-11-09_to_date_2026-11-15_dark.png"))
            )
            self.assertTrue(
                os.path.isfile(os.path.join(heatmap_out, "week_3_date_2026-11-16_to_date_2026-11-22_dark.png"))
            )
            draft_files = os.listdir(os.path.join(proj_dir, "draft_out"))
            self.assertEqual(draft_files, ["report_2026-11-02_to_2026-11-22.docx"])
            from docx import Document

            doc = Document(os.path.join(proj_dir, "draft_out", draft_files[0]))
            full_text = "\n".join(p.text for p in doc.paragraphs)
            self.assertIn("Week 1 (Nov 02", full_text)
            self.assertIn("Week 2 (Nov 09", full_text)
            self.assertIn("Week 3 (Nov 16", full_text)

    def test_format_commit_array_empty_and_truncation(self) -> None:
        self.assertEqual(_format_commit_array([]), ["Commits: []"])

        ts = dt.datetime(2026, 11, 24, 10, 0, 0)
        small = [
            Commit(sha="abc1", repo="r", author="a", timestamp=ts, message="feat: first"),
            Commit(sha="abc2", repo="r", author="a", timestamp=ts, message="fix: second"),
        ]
        self.assertEqual(_format_commit_array(small), ["Commits: [feat: first, fix: second]"])

        many = [
            Commit(sha=f"s{i}", repo="r", author="a", timestamp=ts, message=f"feat: commit title {i} with details")
            for i in range(40)
        ]
        lines = _format_commit_array(many, max_lines=3, line_width=80)
        self.assertLessEqual(len(lines), 3)
        joined = " ".join(lines)
        self.assertTrue(joined.startswith("Commits: ["))
        self.assertIn("more)]", joined)


if __name__ == "__main__":
    unittest.main()
