"""Tests for validate_dataset.py: each test breaks one thing and expects the matching check to fire.

Run from the project folder:  python -m unittest discover tests
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate_dataset  # noqa: E402

GOOD_BOX = "0 0.5 0.5 0.4 0.4\n"


class ValidatorTest(unittest.TestCase):
    def setUp(self):
        """Build a small valid dataset: one positive and one negative image per split."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shade = 0
        for split in ("train", "val"):
            (self.root / "images" / split).mkdir(parents=True)
            (self.root / "labels" / split).mkdir(parents=True)
            for name, label in (("pos", GOOD_BOX), ("neg", "")):
                shade += 40
                Image.new("RGB", (200, 100), (shade, 0, 0)).save(self.image(name, split))
                self.label(name, split).write_text(label)

    def image(self, name="pos", split="train"):
        return self.root / "images" / split / f"{name}.png"

    def label(self, name="pos", split="train"):
        return self.root / "labels" / split / f"{name}.txt"

    def run_validator(self, *arguments):
        """Run the validator like a user would. Returns (exit code, JSON report, printed text)."""
        report_path = self.root / "report.json"
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = validate_dataset.main([str(self.root), "--json", str(report_path), *arguments])
        return code, json.loads(report_path.read_text(encoding="utf-8")), printed.getvalue()

    def assert_only_issue(self, level, check):
        code, report, _ = self.run_validator()
        self.assertEqual([(i["level"], i["check"]) for i in report["issues"]], [(level, check)])
        self.assertEqual(code, 1 if level == "ERROR" else 0)

    # --- valid data ---

    def test_valid_dataset_passes_with_correct_summary(self):
        code, report, printed = self.run_validator()
        self.assertEqual(code, 0)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["totals"],
                         {"images": 4, "boxes": 2, "positive": 2, "negative": 2, "invalid": 0, "unlabeled": 0})
        self.assertEqual(report["splits"]["train"]["images"], 2)
        self.assertIn("RESULT: PASSED", printed)

    def test_box_touching_the_image_edge_is_valid(self):
        self.label().write_text("0 0.166667 0.5 0.333333 1.0\n")
        self.assertEqual(self.run_validator()[0], 0)

    # --- image and label pairs ---

    def test_missing_label(self):
        self.label().unlink()
        self.assert_only_issue("ERROR", "missing-label")

    def test_label_without_image(self):
        self.label("extra").write_text(GOOD_BOX)
        self.assert_only_issue("ERROR", "missing-image")

    def test_two_images_sharing_one_label(self):
        Image.new("RGB", (200, 100), "blue").save(self.image().with_suffix(".bmp"))
        self.assert_only_issue("ERROR", "name-conflict")

    def test_two_labels_with_the_same_name(self):
        """a.txt and a.TXT cannot both exist on Windows, so the folder listing is simulated."""
        real = validate_dataset.list_files

        def listing(folder, extensions):
            files = real(folder, extensions)
            if folder == self.root / "labels" / "train":
                files.append(self.label().with_suffix(".TXT"))
            return files

        with mock.patch.object(validate_dataset, "list_files", listing):
            self.assert_only_issue("ERROR", "name-conflict")

    def test_missing_folder(self):
        for file in (self.root / "labels" / "val").iterdir():
            file.unlink()
        (self.root / "labels" / "val").rmdir()
        self.assert_only_issue("ERROR", "missing-folder")

    def test_empty_split(self):
        for name in ("pos", "neg"):
            self.image(name, "val").unlink()
            self.label(name, "val").unlink()
        self.assert_only_issue("ERROR", "empty-split")

    # --- images ---

    def test_file_that_is_not_an_image(self):
        self.image().write_text("not an image")
        self.assert_only_issue("ERROR", "corrupt-image")

    def test_truncated_jpeg(self):
        self.image().unlink()
        path = self.image().with_suffix(".jpg")
        Image.effect_noise((200, 100), 80).convert("RGB").save(path)
        path.write_bytes(path.read_bytes()[: path.stat().st_size // 2])
        self.assert_only_issue("ERROR", "corrupt-image")

    def test_same_image_in_train_and_val(self):
        self.image("pos", "val").write_bytes(self.image("pos", "train").read_bytes())
        self.assert_only_issue("ERROR", "train-val-leak")

    def test_same_image_twice_in_one_split(self):
        self.image("neg").write_bytes(self.image("pos").read_bytes())
        self.assert_only_issue("WARNING", "duplicate-image")

    # --- label contents ---

    def test_bad_label_lines(self):
        cases = {
            "0 0.5 0.5 0.4": "label-format",          # value missing
            "0 0.5 0.5 0.4 0.4 0.9": "label-format",  # value too many
            "0 0.5 abc 0.4 0.4": "label-format",      # not a number
            "1 0.5 0.5 0.4 0.4": "class-id",          # class does not exist
            "-1 0.5 0.5 0.4 0.4": "class-id",
            "0.5 0.5 0.5 0.4 0.4": "class-id",        # not a whole number
            "0 1.2 0.5 0.4 0.4": "coordinate-range",
            "0 0.5 -0.1 0.4 0.4": "coordinate-range",
            "0 0.5 0.5 1.5 0.4": "coordinate-range",
            "0 nan 0.5 0.4 0.4": "coordinate-range",
            "0 0.5 0.5 0 0.4": "box-size",
            "0 0.5 0.5 0.4 -0.4": "box-size",
            "0 0.9 0.5 0.4 0.4": "box-outside-image",  # center is valid, right edge is not
        }
        for line, check in cases.items():
            with self.subTest(line=line):
                self.label().write_text(line + "\n")
                self.assert_only_issue("ERROR", check)

    def test_tiny_box(self):
        self.label().write_text("0 0.5 0.5 0.4 0.05\n")  # 80 x 5 pixels
        self.assert_only_issue("WARNING", "tiny-box")

    def test_size_limit_is_10_px_on_the_shorter_side(self):
        for size, pixels, issues in ((200, 9, 1), (200, 10, 0), (1280, 9, 1), (1280, 10, 0)):
            with self.subTest(size=size, pixels=pixels):
                Image.new("RGB", (size, size), "blue").save(self.image())
                self.label().write_text(f"0 0.5 0.5 {pixels / size:.6f} 0.5\n")
                self.assertEqual(len(self.run_validator()[1]["issues"]), issues)

    def test_boxes_too_small_to_have_an_area(self):
        self.label().write_text("0 0 0 1e-200 1e-200\n" * 2)  # used to crash the overlap check
        code, report, _ = self.run_validator()
        self.assertEqual(code, 1)
        self.assertEqual([i["check"] for i in report["issues"]], ["box-size", "box-size"])

    def test_overlap_values(self):
        box = (0, 0.5, 0.5, 0.4, 0.4)
        self.assertAlmostEqual(validate_dataset.overlap(box, box), 1)
        self.assertAlmostEqual(validate_dataset.overlap(box, (0, 0.7, 0.5, 0.4, 0.4)), 1 / 3)
        self.assertEqual(validate_dataset.overlap(box, (0, 0.1, 0.1, 0.1, 0.1)), 0)

    def test_exact_and_near_duplicate_boxes(self):
        for second in (GOOD_BOX, "0 0.501 0.5 0.4 0.4\n"):
            with self.subTest(second=second):
                self.label().write_text(GOOD_BOX + second)
                self.assert_only_issue("WARNING", "duplicate-box")

    def test_overlapping_but_different_boxes_are_allowed(self):
        self.label().write_text(GOOD_BOX + "0 0.6 0.5 0.4 0.4\n")
        self.assertEqual(self.run_validator()[1]["issues"], [])

    # --- counting ---

    def test_label_file_with_only_broken_lines_is_not_a_positive(self):
        self.label().write_text("0 0.5 abc 0.4 0.4\n")
        _, report, printed = self.run_validator()
        self.assertEqual(report["splits"]["train"],
                         {"images": 2, "boxes": 0, "positive": 0, "negative": 1, "invalid": 1, "unlabeled": 0})
        row = next(line for line in printed.splitlines() if line.startswith("train"))
        self.assertEqual(row.split()[1:], ["2", "0", "0", "1", "1", "0"])  # text matches JSON

    def test_file_with_valid_and_broken_lines_counts_only_valid_boxes(self):
        self.label().write_text(GOOD_BOX + "0 9 9 9 9\n")
        code, report, _ = self.run_validator()
        self.assertEqual(code, 1)
        self.assertEqual(report["splits"]["train"],
                         {"images": 2, "boxes": 1, "positive": 1, "negative": 1, "invalid": 0, "unlabeled": 0})

    # --- options ---

    def test_min_box_px_rejects_impossible_values(self):
        for value in ("nan", "inf", "-5", "abc"):
            with self.subTest(value=value):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                    self.run_validator(f"--min-box-px={value}")
                self.assertEqual(caught.exception.code, 2)

    def test_min_box_px_zero_turns_the_check_off(self):
        self.label().write_text("0 0.5 0.5 0.4 0.05\n")
        self.assertEqual(self.run_validator("--min-box-px=0")[1]["issues"], [])

    def test_strict_mode_fails_on_warnings(self):
        self.label().write_text(GOOD_BOX * 2)
        self.assertEqual(self.run_validator()[0], 0)
        self.assertEqual(self.run_validator("--strict")[0], 1)

    def test_wrong_dataset_path_is_a_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            validate_dataset.main([str(self.root / "nowhere")])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
