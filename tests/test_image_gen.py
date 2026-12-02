"""Offline procedural image generation tests (no network backends)."""
from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path

from core.image_gen import generate_image, generate_images_for_plan

try:
    from PIL import Image

    HAVE_PILLOW = True
except ImportError:  # pragma: no cover - exercised only on minimal installs
    HAVE_PILLOW = False


class FakeScene:
    def __init__(self, text: str, image_prompt: str, visual_description: str = "") -> None:
        self.text = text
        self.image_prompt = image_prompt
        self.visual_description = visual_description


class FakePlan:
    def __init__(self, scenes: list[FakeScene]) -> None:
        self.scenes = scenes


@unittest.skipUnless(HAVE_PILLOW, "Pillow is not installed")
class ProceduralImageTests(unittest.TestCase):
    def test_procedural_is_deterministic_and_sized(self):
        first = generate_image(
            "ancient fortress in morning fog",
            scene_index=0,
            backend="pillow",
            width=160,
            height=90,
        )
        second = generate_image(
            "ancient fortress in morning fog",
            scene_index=0,
            backend="pillow",
            width=160,
            height=90,
        )
        self.assertEqual(first, second)
        with Image.open(io.BytesIO(first)) as image:
            self.assertEqual(image.size, (160, 90))
            self.assertEqual(image.mode, "RGB")

    def test_different_scenes_produce_different_art(self):
        first = generate_image("ocean at dawn", scene_index=0, backend="pillow", width=96, height=54)
        second = generate_image("ocean at dawn", scene_index=1, backend="pillow", width=96, height=54)
        self.assertNotEqual(first, second)

    def test_unknown_backend_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_image("test", backend="not-a-backend", width=64, height=64)

    def test_tiny_dimensions_are_rejected(self):
        with self.assertRaises(ValueError):
            generate_image("test", backend="pillow", width=8, height=8)

    def test_generate_images_for_plan_writes_one_file_per_scene(self):
        plan = FakePlan(
            [
                FakeScene("Текст 1", "misty mountains"),
                FakeScene("Текст 2", "stormy sea"),
                FakeScene("Текст 3", "underwater ruins"),
            ]
        )
        with tempfile.TemporaryDirectory() as td:
            paths = generate_images_for_plan(
                plan,
                Path(td) / "images",
                backend="pillow",
                width=128,
                height=72,
            )
            self.assertEqual([p.name for p in paths], ["scene_01.png", "scene_02.png", "scene_03.png"])
            for path in paths:
                self.assertTrue(path.is_file())
                with Image.open(path) as image:
                    self.assertEqual(image.size, (128, 72))

    def test_generate_images_for_plan_rejects_unknown_backend(self):
        plan = FakePlan([FakeScene("Текст", "prompt")])
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                generate_images_for_plan(plan, Path(td) / "images", backend="bogus")


if __name__ == "__main__":
    unittest.main()
