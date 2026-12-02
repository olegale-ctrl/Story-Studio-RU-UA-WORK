"""End-to-end Topic-to-Video pipeline for Story Studio RU/UA.

From a single topic sentence to a fully produced narrated video:
1. Generates structured dramatic story plan & image prompts (LLM or offline engine).
2. Synthesizes voice narration via Silero TTS.
3. Generates dynamic rhythmic subtitles with syllable timing.
4. Adds background music (BGM) with automatic sidechain audio ducking.
5. Applies smooth Ken Burns camera motion.
6. Encodes horizontal (16:9) or vertical (9:16) MP4 video via FFmpeg.
7. Optional NLE timeline exports for free editors: DaVinci Resolve (FCPXML), CapCut Desktop, and EDL.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.image_gen import generate_images_for_plan
from core.story_generator import generate_story
from scripts.first_video import build

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".ppm")
IMAGE_BACKENDS = ("none", "auto", "comfyui", "a1111", "pillow")


def _natural_key(path: Path) -> list[object]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.name)]


def assign_images_from_dir(images_dir: Path, scene_count: int) -> list[str]:
    """Return image filenames in natural order for plan scenes.

    A custom images folder is matched to scenes by sorted filename, e.g.
    ``frame1.png, frame2.png, frame10.png``. Extra files are ignored.
    """
    if not images_dir.is_dir():
        raise FileNotFoundError(f"Images directory missing: {images_dir}")
    files = sorted(
        (p for p in images_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS),
        key=_natural_key,
    )
    if len(files) < scene_count:
        raise ValueError(
            f"Images directory needs at least {scene_count} images "
            f"({', '.join(IMAGE_EXTENSIONS)}), found {len(files)}: {images_dir}"
        )
    return [p.name for p in files[:scene_count]]


def generate_plan_images(
    story_plan,
    output_dir: Path,
    *,
    backend: str,
    width: int,
    height: int,
    comfyui_url: str,
    a1111_url: str,
    checkpoint: str,
    steps: int,
    cfg: float,
    seed: int,
    timeout: int,
) -> Path | None:
    """Generate one image per scene; return the folder used by first_video."""
    images_dir = output_dir / "images"
    try:
        paths = generate_images_for_plan(
            story_plan,
            images_dir,
            backend=None if backend == "auto" else backend,
            comfyui_url=comfyui_url,
            a1111_url=a1111_url,
            checkpoint=checkpoint,
            width=width,
            height=height,
            steps=steps,
            cfg=cfg,
            seed=seed,
            timeout=timeout,
        )
    except Exception as exc:
        shutil.rmtree(images_dir, ignore_errors=True)
        print(f"[!] Image generation skipped: {exc}")
        return None

    for scene, path in zip(story_plan.scenes, paths):
        scene.image = path.name
    return images_dir


def run_story_to_video(
    topic: str,
    output_dir: Path,
    *,
    locale: str = "uk",
    style: str = "cinematic",
    silero_model: Path | None = None,
    voice: str | None = None,
    audio_dir: Path | None = None,
    images_dir: Path | None = None,
    image_backend: str = "none",
    comfyui_url: str = "http://127.0.0.1:8188",
    a1111_url: str = "http://127.0.0.1:7860",
    checkpoint: str = "Realistic_Vision_V5.1.safetensors",
    image_width: int | None = None,
    image_height: int | None = None,
    image_steps: int = 20,
    image_cfg: float = 7.0,
    image_seed: int = -1,
    image_timeout: int = 300,
    vertical: bool = False,
    motion: bool = True,
    bgm_path: Path | None = None,
    bgm_volume: float = 0.22,
    ducking: bool = True,
    sub_words: int = 3,
    llm_url: str | None = None,
    llm_model: str = "llama3",
    llm_api_key: str | None = None,
    width: int | None = None,
    height: int | None = None,
    export_fcpxml_flag: bool = False,
    export_capcut_flag: bool = False,
    export_edl_flag: bool = False,
    export_nle: bool = False,
) -> tuple[Path, Path | None]:
    """Execute the end-to-end topic-to-video workflow with optional NLE exports."""
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    if image_backend not in IMAGE_BACKENDS:
        raise ValueError(
            f"Unknown image backend: {image_backend!r}; expected one of {', '.join(IMAGE_BACKENDS)}"
        )

    output_dir.mkdir(parents=True)

    try:
        print(f"[*] Generating screenplay for topic: '{topic}' ({locale.upper()})...")
        story_plan = generate_story(
            topic=topic,
            locale=locale,
            style=style,
            api_url=llm_url,
            model=llm_model,
            api_key=llm_api_key,
        )

        # Determine resolution before generating scene images at the same aspect.
        if vertical:
            w = width if width is not None else 720
            h = height if height is not None else 1280
        else:
            w = width if width is not None else 1280
            h = height if height is not None else 720

        effective_images_dir = images_dir
        if images_dir is not None:
            if all(not scene.image for scene in story_plan.scenes):
                names = assign_images_from_dir(images_dir, len(story_plan.scenes))
                for scene, name in zip(story_plan.scenes, names):
                    scene.image = name
            print(f"[*] Using custom scene images: {images_dir}")
        elif image_backend != "none":
            image_w = image_width if image_width is not None else w
            image_h = image_height if image_height is not None else h
            print(f"[*] Generating scene images ({image_backend}, {image_w}x{image_h})...")
            effective_images_dir = generate_plan_images(
                story_plan,
                output_dir,
                backend=image_backend,
                width=image_w,
                height=image_h,
                comfyui_url=comfyui_url,
                a1111_url=a1111_url,
                checkpoint=checkpoint,
                steps=image_steps,
                cfg=image_cfg,
                seed=image_seed,
                timeout=image_timeout,
            )

        # Save comprehensive story plan with visual prompts (and generated image names)
        story_plan_file = output_dir / "story_plan.json"
        story_plan_file.write_text(
            json.dumps(story_plan.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"[+] Screenplay created: {len(story_plan.scenes)} scenes")
        print(f"    Saved story plan with visual prompts: {story_plan_file}")

        # Generate standard first_video.py plan
        first_video_plan = output_dir / "plan.json"
        first_video_plan.write_text(
            json.dumps(story_plan.to_first_video_plan(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        print(f"[*] Rendering video ({w}x{h}, motion={motion}, ducking={ducking})...")
        render_dir = output_dir / "render"
        proj_file, video_file = build(
            first_video_plan,
            render_dir,
            audio_dir=audio_dir,
            images_dir=effective_images_dir,
            silero_model=silero_model,
            voice=voice,
            render=True,
            width=w,
            height=h,
            motion=motion,
            bgm_path=bgm_path,
            bgm_volume=bgm_volume,
            ducking=ducking,
            sub_chunk_words=sub_words,
            export_fcpxml_flag=export_fcpxml_flag,
            export_capcut_flag=export_capcut_flag,
            export_edl_flag=export_edl_flag,
            export_nle=export_nle,
        )

        # Move NLE project files to output root for easy opening
        if (render_dir / "project.fcpxml").is_file():
            (render_dir / "project.fcpxml").rename(output_dir / "project.fcpxml")
            print(f"[NLE] DaVinci Resolve / Kdenlive project: {output_dir / 'project.fcpxml'}")

        if (render_dir / "capcut_draft").is_dir():
            if (output_dir / "capcut_draft").exists():
                shutil.rmtree(output_dir / "capcut_draft")
            (render_dir / "capcut_draft").rename(output_dir / "capcut_draft")
            print(f"[NLE] CapCut Desktop Draft: {output_dir / 'capcut_draft'}")

        if (render_dir / "project.edl").is_file():
            (render_dir / "project.edl").rename(output_dir / "project.edl")
            print(f"[NLE] CMX 3600 EDL: {output_dir / 'project.edl'}")

        # Move final video to root of output_dir for clean access
        final_video = None
        if video_file and video_file.is_file():
            final_video = output_dir / "final_story_video.mp4"
            video_file.rename(final_video)
            print(f"[SUCCESS] Video ready: {final_video}")

        return story_plan_file, final_video
    except BaseException:
        print(f"[!] Run failed; removed partial output: {output_dir}", file=sys.stderr)
        shutil.rmtree(output_dir, ignore_errors=True)
        raise


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="End-to-end Topic to Video for Story Studio RU/UA")
    p.add_argument("--topic", type=str, required=True, help="Topic or title for the video story")
    p.add_argument("--output-dir", type=Path, required=True, help="Destination directory for outputs")
    p.add_argument("--locale", choices=["ru", "uk"], default="uk", help="Language: uk (default) or ru")
    p.add_argument("--style", choices=["cinematic", "historical", "dark_mystery", "anime_epic"], default="cinematic")

    # Audio & Voice
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--silero-model", type=Path, help="Path to local Silero .pt model")
    source.add_argument("--audio-dir", type=Path, help="Directory containing pre-recorded voice1.wav, voice2.wav...")
    p.add_argument("--voice", help="Silero speaker (e.g. ukr_igor, ru_dmitriy)")

    # Visuals & Format
    p.add_argument("--images-dir", type=Path, help="Folder with custom scene images (sorted by filename)")
    p.add_argument("--image-backend", choices=list(IMAGE_BACKENDS), default="none",
                   help="Scene image source: none=gradient backgrounds (default), auto=probe local ComfyUI/A1111 "
                        "then procedural fallback, or force comfyui/a1111/pillow")
    p.add_argument("--comfyui-url", default="http://127.0.0.1:8188", help="Local ComfyUI base URL")
    p.add_argument("--a1111-url", default="http://127.0.0.1:7860", help="Local Automatic1111/Forge base URL")
    p.add_argument("--checkpoint", default="Realistic_Vision_V5.1.safetensors",
                   help="Checkpoint filename already installed in the local image backend")
    p.add_argument("--image-width", type=int, default=None, help="Generated image width (defaults to render width)")
    p.add_argument("--image-height", type=int, default=None, help="Generated image height (defaults to render height)")
    p.add_argument("--image-steps", type=int, default=20, help="Diffusion sampling steps (default 20)")
    p.add_argument("--image-cfg", type=float, default=7.0, help="Diffusion CFG scale (default 7.0)")
    p.add_argument("--image-seed", type=int, default=-1, help="Fixed seed for reproducible art; -1 = random")
    p.add_argument("--image-timeout", type=int, default=300, help="Seconds to wait per image generation")
    p.add_argument("--vertical", action="store_true", help="Render in 9:16 vertical format for Shorts/Reels/TikTok")
    p.add_argument("--no-motion", action="store_true", help="Disable Ken Burns camera motion")
    p.add_argument("--width", type=int, default=None)
    p.add_argument("--height", type=int, default=None)

    # Music & Subtitles
    p.add_argument("--bgm", type=Path, default=None, help="Background music audio file")
    p.add_argument("--bgm-volume", type=float, default=0.20, help="BGM volume factor (default 0.20)")
    p.add_argument("--no-ducking", action="store_true", help="Disable automatic audio ducking")
    p.add_argument("--sub-words", type=int, default=3, help="Max words per subtitle chunk")

    # NLE Exchange exports
    p.add_argument("--export-nle", action="store_true", help="Export timeline for DaVinci Resolve (FCPXML), CapCut Desktop, and EDL")
    p.add_argument("--export-fcpxml", action="store_true", help="Export FCPXML for DaVinci Resolve (Free) and Kdenlive")
    p.add_argument("--export-capcut", action="store_true", help="Export CapCut Desktop draft folder (draft_content.json)")
    p.add_argument("--export-edl", action="store_true", help="Export CMX 3600 EDL")

    # Optional LLM endpoint
    p.add_argument("--llm-url", type=str, default=None, help="OpenAI-compatible LLM endpoint (e.g. http://localhost:11434/v1/chat/completions)")
    p.add_argument("--llm-model", type=str, default="llama3", help="LLM model name")
    p.add_argument("--llm-key", type=str, default=None, help="API key for cloud LLM")

    args = p.parse_args(argv)

    try:
        run_story_to_video(
            topic=args.topic,
            output_dir=args.output_dir,
            locale=args.locale,
            style=args.style,
            silero_model=args.silero_model,
            voice=args.voice,
            audio_dir=args.audio_dir,
            images_dir=args.images_dir,
            image_backend=args.image_backend,
            comfyui_url=args.comfyui_url,
            a1111_url=args.a1111_url,
            checkpoint=args.checkpoint,
            image_width=args.image_width,
            image_height=args.image_height,
            image_steps=args.image_steps,
            image_cfg=args.image_cfg,
            image_seed=args.image_seed,
            image_timeout=args.image_timeout,
            vertical=args.vertical,
            motion=not args.no_motion,
            bgm_path=args.bgm,
            bgm_volume=args.bgm_volume,
            ducking=not args.no_ducking,
            sub_words=args.sub_words,
            llm_url=args.llm_url,
            llm_model=args.llm_model,
            llm_api_key=args.llm_key,
            width=args.width,
            height=args.height,
            export_fcpxml_flag=args.export_fcpxml,
            export_capcut_flag=args.export_capcut,
            export_edl_flag=args.export_edl,
            export_nle=args.export_nle,
        )
    except (ValueError, OSError, RuntimeError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
