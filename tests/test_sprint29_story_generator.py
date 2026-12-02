"""Sprint 29 tests: Story generation, prompt enhancement, and end-to-end story-to-video."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
import wave
from pathlib import Path

from core.prompt_builder import enhance_prompt, STYLES
from core.story_generator import (
    _extract_json,
    generate_offline_story,
    generate_story,
    StoryPlan,
)
from scripts.story_to_video import assign_images_from_dir, main, run_story_to_video


def tone(path: Path, duration_s: float = 1.0) -> None:
    frames = int(48000 * duration_s)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(bytes([100]) * (frames * 2))


def ppm(path: Path, width: int = 64, height: int = 36) -> None:
    with path.open("wb") as f:
        f.write(f"P6\n{width} {height}\n255\n".encode("ascii"))
        f.write(bytes([40, 80, 120]) * (width * height))


def has_pillow() -> bool:
    try:
        import PIL  # noqa: F401
    except ImportError:
        return False
    return True


class Sprint29StoryTests(unittest.TestCase):
    def test_enhance_prompt(self):
        res = enhance_prompt("ancient stone fortress on a cliff", style="cinematic", aspect_ratio="16:9")
        self.assertIn("35mm photograph", res["prompt"])
        self.assertIn("fortress", res["prompt"])
        self.assertIn("--ar 16:9", res["prompt"])
        self.assertIn("deformed", res["negative_prompt"])

        res_hist = enhance_prompt("knights banquet hall", style="historical", aspect_ratio="9:16")
        self.assertIn("historical painting", res_hist["prompt"])
        self.assertIn("--ar 9:16", res_hist["prompt"])

    def test_extract_json(self):
        raw1 = '{"title": "Test", "scenes": []}'
        self.assertEqual(_extract_json(raw1)["title"], "Test")

        raw_block = 'Here is the plan:\n```json\n{"title": "Block", "scenes": []}\n```\nHope it helps!'
        self.assertEqual(_extract_json(raw_block)["title"], "Block")

    def test_generate_offline_story(self):
        plan_uk = generate_offline_story("Таємниці давнього Львова", locale="uk", style="historical")
        self.assertIsInstance(plan_uk, StoryPlan)
        self.assertEqual(plan_uk.locale, "uk")
        self.assertEqual(len(plan_uk.scenes), 3)
        self.assertTrue(all(len(s.text) > 10 for s in plan_uk.scenes))
        self.assertTrue(all(len(s.image_prompt) > 20 for s in plan_uk.scenes))

        plan_ru = generate_offline_story("Тайны Марианской впадины", locale="ru", style="dark_mystery")
        self.assertEqual(plan_ru.locale, "ru")
        self.assertEqual(len(plan_ru.scenes), 3)

    def test_story_to_video_pipeline(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg not installed")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = root / "audio"
            audio.mkdir()
            tone(audio / "voice1.wav", 1.0)
            tone(audio / "voice2.wav", 1.0)
            tone(audio / "voice3.wav", 1.0)
            tone(root / "bgm.wav", 4.0)

            out_dir = root / "story_output"
            story_file, video_file = run_story_to_video(
                topic="Козацькі таємниці",
                output_dir=out_dir,
                locale="uk",
                style="historical",
                audio_dir=audio,
                bgm_path=root / "bgm.wav",
                motion=True,
                vertical=True,
                width=180,
                height=320,
            )

            self.assertTrue(story_file.is_file())
            self.assertIsNotNone(video_file)
            self.assertTrue(video_file.is_file())
            self.assertGreater(video_file.stat().st_size, 2000)

            # Verify story_plan.json structure
            plan_data = json.loads(story_file.read_text(encoding="utf-8"))
            self.assertEqual(plan_data["locale"], "uk")
            self.assertEqual(len(plan_data["scenes"]), 3)
            self.assertIn("image_prompt", plan_data["scenes"][0])

    def test_assign_images_from_dir_natural_order(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name in ("frame10.ppm", "frame2.ppm", "frame1.ppm"):
                ppm(root / name)
            (root / "notes.txt").write_text("ignore me", encoding="utf-8")

            self.assertEqual(
                assign_images_from_dir(root, 3),
                ["frame1.ppm", "frame2.ppm", "frame10.ppm"],
            )
            with self.assertRaises(ValueError):
                assign_images_from_dir(root, 4)

    def test_story_to_video_uses_custom_images(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg not installed")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = root / "audio"
            audio.mkdir()
            for index in range(1, 4):
                tone(audio / f"voice{index}.wav", 0.5)

            images = root / "images"
            images.mkdir()
            for index in range(1, 4):
                ppm(images / f"frame{index}.ppm")

            out_dir = root / "story_output"
            story_file, video_file = run_story_to_video(
                topic="Таємниці старого Києва",
                output_dir=out_dir,
                locale="uk",
                audio_dir=audio,
                images_dir=images,
                width=180,
                height=320,
                motion=False,
            )

            plan_data = json.loads(story_file.read_text(encoding="utf-8"))
            self.assertEqual(
                [scene.get("image") for scene in plan_data["scenes"]],
                ["frame1.ppm", "frame2.ppm", "frame3.ppm"],
            )
            project = json.loads((out_dir / "render" / "project.json").read_text(encoding="utf-8"))
            image_paths = [item["path"] for item in project["media"] if item["kind"] == "image"]
            self.assertTrue(image_paths)
            self.assertTrue(all(path.endswith(".ppm") for path in image_paths))
            self.assertIsNotNone(video_file)
            self.assertTrue(video_file.is_file())

    @unittest.skipUnless(has_pillow(), "Pillow is not installed")
    def test_story_to_video_generates_procedural_images(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg not installed")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = root / "audio"
            audio.mkdir()
            for index in range(1, 4):
                tone(audio / f"voice{index}.wav", 0.5)

            out_dir = root / "story_output"
            story_file, video_file = run_story_to_video(
                topic="Козацький скарб",
                output_dir=out_dir,
                locale="uk",
                audio_dir=audio,
                image_backend="pillow",
                image_width=160,
                image_height=90,
                width=160,
                height=90,
                motion=False,
            )

            images_dir = out_dir / "images"
            self.assertEqual(
                sorted(path.name for path in images_dir.glob("scene_*.png")),
                ["scene_01.png", "scene_02.png", "scene_03.png"],
            )
            plan_data = json.loads(story_file.read_text(encoding="utf-8"))
            self.assertEqual(
                [scene.get("image") for scene in plan_data["scenes"]],
                ["scene_01.png", "scene_02.png", "scene_03.png"],
            )
            self.assertIsNotNone(video_file)
            self.assertTrue(video_file.is_file())

    def test_story_to_video_rejects_unknown_image_backend(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "story_output"
            with self.assertRaises(ValueError):
                run_story_to_video(
                    topic="Тест",
                    output_dir=out_dir,
                    audio_dir=Path(td),
                    image_backend="bogus",
                )
            self.assertFalse(out_dir.exists())

    def test_failed_run_removes_partial_output_tree(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            images = root / "images"
            images.mkdir()
            ppm(images / "only-one.ppm")
            out_dir = root / "story_output"

            with self.assertRaises(ValueError):
                run_story_to_video(
                    topic="Тест",
                    output_dir=out_dir,
                    audio_dir=root,
                    images_dir=images,
                    width=180,
                    height=320,
                )
            self.assertFalse(out_dir.exists())

    def test_existing_output_dir_is_never_deleted(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "story_output"
            out_dir.mkdir()
            marker = out_dir / "keep.txt"
            marker.write_text("keep", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                run_story_to_video(topic="Тест", output_dir=out_dir, audio_dir=Path(td))
            self.assertTrue(marker.is_file())


if __name__ == "__main__":
    unittest.main()
