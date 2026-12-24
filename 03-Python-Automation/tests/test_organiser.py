import csv
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import make_sample_files
import organise_files as app


def snapshot(folder):
    """Every file and its exact contents, to prove nothing changed."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


def quiet(*_):
    pass


class OrganiserTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.src, self.dst = self.tmp / "in", self.tmp / "out"
        make_sample_files.create(self.src)
        self.before = snapshot(self.src)

    def run_app(self, dry_run=False):
        return app.organise(self.src, self.dst, dry_run, out=quiet)

    def test_extensions_and_categories(self):
        for name, folder in {"a.TXT": "Documents", "a.png": "Images", "a.tar.gz": "Archives",
                             "README": "No extension", ".env": "No extension", "a.xyz": "Other"}.items():
            self.assertEqual(app.category_for(Path(name)), folder, name)

    def test_copies_every_file_and_originals_are_unchanged(self):
        rows, _ = self.run_app()
        self.assertEqual([r["status"] for r in rows], ["copied"] * len(self.before))
        for row in rows:
            self.assertEqual((self.dst / row["destination"]).read_bytes(), self.before[row["source"]])
        self.assertEqual(snapshot(self.src), self.before)

    def test_dry_run_writes_nothing_and_matches_real_run(self):
        preview, report = self.run_app(dry_run=True)
        self.assertIsNone(report)
        self.assertFalse(self.dst.exists())
        real, _ = self.run_app()
        self.assertEqual([(r["source"], r["destination"]) for r in preview],
                         [(r["source"], r["destination"]) for r in real])

    def test_duplicate_names_are_kept_separately(self):
        rows, _ = self.run_app()
        self.assertEqual({p.name for p in (self.dst / "Documents").glob("report*")},
                         {"report.txt", "report (2).txt"})
        self.assertEqual(sum(r["duplicate_name"] == "yes" for r in rows), 4)
        self.assertEqual(sum(bool(r["same_content_as"]) for r in rows), 2)  # the three identical images

    def test_names_differing_only_by_case_do_not_collide(self):
        claimed = set()
        first, _ = app.choose_target(self.dst, "Photo.png", "x", claimed)
        second, _ = app.choose_target(self.dst, "photo.PNG", "x", claimed)
        self.assertNotEqual(first.name.casefold(), second.name.casefold())

    def test_existing_file_is_never_overwritten(self):
        (self.dst / "Documents").mkdir(parents=True)
        (self.dst / "Documents/meeting notes.txt").write_text("keep me")
        self.run_app()
        self.assertEqual((self.dst / "Documents/meeting notes.txt").read_text(), "keep me")
        self.assertTrue((self.dst / "Documents/meeting notes (2).txt").exists())

    def test_second_run_makes_no_new_copies(self):
        self.run_app()
        first = {k for k in snapshot(self.dst) if not k.startswith("_reports")}
        rows, _ = self.run_app()
        self.assertEqual({r["status"] for r in rows}, {"skipped"})
        self.assertEqual({k for k in snapshot(self.dst) if not k.startswith("_reports")}, first)
        self.assertEqual(len(list((self.dst / "_reports").glob("*.csv"))), 2)

    def test_failed_copy_leaves_no_partial_file_and_others_continue(self):
        real_copy = app.shutil.copyfileobj

        def flaky(reader, writer, *args):
            if reader.name.endswith("budget.csv"):
                writer.write(b"half")
                raise OSError("Simulated: disk full")
            return real_copy(reader, writer, *args)

        with mock.patch.object(app.shutil, "copyfileobj", flaky):
            rows, _ = self.run_app()
        failed = [r for r in rows if r["status"] == "failed"]
        self.assertEqual([r["source"] for r in failed], ["budget.csv"])
        self.assertFalse((self.dst / "Spreadsheets/budget.csv").exists())
        self.assertEqual(sum(r["status"] == "copied" for r in rows), len(self.before) - 1)
        self.assertEqual(snapshot(self.src), self.before)

    def test_corrupted_copy_is_detected(self):
        with mock.patch.object(app.shutil, "copyfileobj", lambda r, w, *a: w.write(b"wrong")):
            rows, _ = self.run_app()
        self.assertEqual({r["status"] for r in rows}, {"failed"})
        self.assertEqual([k for k in snapshot(self.dst) if not k.startswith("_reports")], [])

    def test_interrupt_leaves_no_partial_file(self):
        with mock.patch.object(app.shutil, "copyfileobj", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_app()
        self.assertEqual([k for k in snapshot(self.dst) if not k.startswith("_reports")], [])
        self.assertEqual(snapshot(self.src), self.before)

    def test_blocked_category_folder_is_reported(self):
        self.dst.mkdir()
        (self.dst / "Images").write_text("a file where a folder should go")
        rows, _ = self.run_app()
        self.assertEqual(sum(r["status"] == "failed" for r in rows), 3)
        self.assertEqual((self.dst / "Images").read_text(), "a file where a folder should go")
        self.assertIn("Rename it", next(r["details"] for r in rows if r["status"] == "failed"))
        preview, _ = self.run_app(dry_run=True)
        self.assertEqual(sum(r["status"] == "failed" for r in preview), 3)

    def test_unsafe_folder_choices_are_refused(self):
        for src, dst in [(self.src, self.src), (self.src, self.src / "out"), (self.src, self.tmp),
                         (self.tmp / "missing", self.dst)]:
            with self.assertRaises(ValueError):
                app.organise(src, dst, out=quiet)
        self.assertEqual(snapshot(self.src), self.before)

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlink support")
    def test_symlinks_are_not_followed(self):
        outside = self.tmp / "private.txt"
        outside.write_text("outside the source folder")
        try:
            os.symlink(outside, self.src / "link.txt")
        except OSError:
            self.skipTest("symlinks need extra permission on this system")
        rows, _ = self.run_app()
        self.assertEqual([r["status"] for r in rows if r["source"] == "link.txt"], ["skipped"])
        self.assertFalse((self.dst / "Documents/link.txt").exists())

    def test_report_lists_every_file_and_blocks_formulas(self):
        (self.src / "=1+1.txt").write_text("odd name")
        rows, report = self.run_app()
        with open(report, encoding="utf-8-sig", newline="") as handle:
            saved = list(csv.DictReader(handle))
        self.assertEqual(len(saved), len(rows))
        self.assertIn("'=1+1.txt", [r["source"] for r in saved])

    def test_command_line_exit_codes(self):
        command = [sys.executable, str(ROOT / "organise_files.py")]
        good = subprocess.run(command + [str(self.src), str(self.dst), "--dry-run"], capture_output=True, text=True)
        bad = subprocess.run(command + [str(self.tmp / "nope"), str(self.dst)], capture_output=True, text=True)
        self.assertEqual((good.returncode, bad.returncode), (0, 2))
        self.assertIn("Source folder not found", bad.stderr)


if __name__ == "__main__":
    unittest.main()
