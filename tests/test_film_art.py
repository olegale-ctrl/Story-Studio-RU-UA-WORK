"""Tests for the original Atlantis film artwork generator."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image

    HAVE_PILLOW = True
except ImportError:  # pragma: no cover - exercised only on minimal installs
    HAVE_PILLOW = False


@unittest.skipUnless(HAVE_PILLOW, "Pillow is not installed")
class FilmArtTests(unittest.TestCase):
    def test_generate_all_frames(self):
        from scripts.generate_film_art import generate_all_film_images

        with tempfile.TemporaryDirectory() as td:
            paths = generate_all_film_images(Path(td), width=320, height=180)
            self.assertEqual([p.name for p in paths], [
                "frame1.png",
                "frame2.png",
                "frame3.png",
                "frame4.png",
            ])
            for path in paths:
                self.assertTrue(path.is_file())
                with Image.open(path) as image:
                    self.assertEqual(image.size, (320, 180))

    def test_cli_writes_frames(self):
        from scripts.generate_film_art import main

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "art"
            self.assertEqual(main(["--output-dir", str(out), "--width", "160", "--height", "90"]), 0)
            self.assertEqual(len(list(out.glob("frame*.png"))), 4)

    def test_cli_rejects_tiny_dimensions(self):
        from scripts.generate_film_art import main

        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(main(["--output-dir", str(Path(td) / "art"), "--width", "8"]), 2)


if __name__ == "__main__":
    unittest.main()
