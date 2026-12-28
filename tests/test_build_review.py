"""Tests for tools/build_review.py: every accepted image must appear with its own preview."""

import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_review  # noqa: E402


class ReviewPageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dataset, self.review = Path(temp.name) / "dataset", Path(temp.name) / "review"
        for split in ("train", "val"):
            (self.dataset / "images" / split).mkdir(parents=True)
            (self.dataset / "labels" / split).mkdir(parents=True)

    def add(self, split, filename, color):
        path = self.dataset / "images" / split / filename
        Image.new("RGB", (60, 40), color).save(path)
        (self.dataset / "labels" / split / f"{path.stem}.txt").write_text("")

    def build(self):
        """Build the page and return its image links, checking that each one opens."""
        with mock.patch.multiple(build_review, DATASET=self.dataset, REVIEW=self.review), \
                contextlib.redirect_stdout(io.StringIO()):
            build_review.main()
        links = re.findall(r'<img src="([^"]+)"', (self.review / "index.html").read_text(encoding="utf-8"))
        for link in links:
            with Image.open(self.review / link) as preview:
                self.assertEqual(preview.format, "JPEG")
        return links

    def test_png_and_uppercase_jpg_are_included(self):
        self.add("train", "a.png", "red")
        self.add("train", "b.JPG", "red")
        self.assertEqual(self.build(), ["images/train/a.jpg", "images/train/b.jpg"])

    def test_same_name_in_both_splits_keeps_separate_previews(self):
        self.add("train", "a.jpg", "red")
        self.add("val", "a.jpg", "blue")
        self.assertEqual(self.build(), ["images/train/a.jpg", "images/val/a.jpg"])
        for split, channel in (("train", 0), ("val", 2)):
            with Image.open(self.review / "images" / split / "a.jpg") as preview:
                pixel = preview.getpixel((30, 20))
            self.assertEqual(pixel.index(max(pixel)), channel)


if __name__ == "__main__":
    unittest.main()
