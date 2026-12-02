"""Cinematic artwork frame generator for the Atlantis mini-documentary test film.

Generates four original 16:9 frames with Pillow only (no network, no external
images) for ``examples/film_atlantis_plan_uk.json``.

Usage:
    python scripts/generate_film_art.py --output-dir output/atlantis_film_assets
    python scripts/first_video.py --plan examples/film_atlantis_plan_uk.json \
        --images-dir output/atlantis_film_assets --audio-dir <wavs> \
        --output-dir output/atlantis_film
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def generate_scene1(w: int, h: int) -> Image.Image:
    """Scene 1: Majestic island at dawn with temple silhouette."""
    im = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(im)

    # Cosmic golden dawn sky
    sky_h = int(h * 0.62)
    for y in range(sky_h):
        t = y / sky_h
        r = int(18 * (1 - t) + 185 * t)
        g = int(12 * (1 - t) + 95 * t)
        b = int(55 * (1 - t) + 120 * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Sun disk and atmospheric aura
    sx, sy, srad = int(w * 0.5), int(h * 0.58), int(h * 0.22)
    for r in range(srad, 0, -2):
        alpha = r / srad
        draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, int(220 - 60 * alpha), int(120 - 70 * alpha)))

    # Ocean with sunrise reflection
    for y in range(sky_h, h):
        t = (y - sky_h) / (h - sky_h)
        r = int(60 * (1 - t) + 8 * t)
        g = int(45 * (1 - t) + 24 * t)
        b = int(75 * (1 - t) + 48 * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Island and temple silhouette
    poly = [
        (w * 0.25, h * 0.65), (w * 0.35, h * 0.52), (w * 0.38, h * 0.52),
        (w * 0.42, h * 0.38), (w * 0.45, h * 0.38), (w * 0.48, h * 0.28),
        (w * 0.52, h * 0.28), (w * 0.55, h * 0.38), (w * 0.58, h * 0.38),
        (w * 0.62, h * 0.52), (w * 0.65, h * 0.52), (w * 0.75, h * 0.65),
    ]
    draw.polygon(poly, fill=(8, 12, 24))
    return im


def generate_scene2(w: int, h: int) -> Image.Image:
    """Scene 2: Storm, volcanic cataclysm, and raging ocean waves."""
    im = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(im)

    # Dark stormy crimson/purple sky
    sky_h = int(h * 0.55)
    for y in range(sky_h):
        t = y / sky_h
        r = int(55 * (1 - t) + 140 * t)
        g = int(8 * (1 - t) + 28 * t)
        b = int(22 * (1 - t) + 35 * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Volcanic eruption plume in center
    vx, vy = int(w * 0.5), int(h * 0.55)
    for step in range(60):
        rad = int(h * 0.30 * (step / 60.0))
        y_pos = int(vy - step * (h * 0.007))
        draw.ellipse([vx - rad, y_pos - rad // 2, vx + rad, y_pos + rad // 2], fill=(int(200 - step * 2), int(70 - step), 20))

    # Lightning strike
    pts = [(vx, int(h * 0.15)), (vx - 15, int(h * 0.28)), (vx + 20, int(h * 0.35)), (vx - 10, int(h * 0.48)), (vx + 5, vy)]
    draw.line(pts, fill=(255, 255, 230), width=3)

    # Raging dark waves
    for y in range(sky_h, h):
        t = (y - sky_h) / (h - sky_h)
        r = int(35 * (1 - t) + 5 * t)
        g = int(20 * (1 - t) + 10 * t)
        b = int(40 * (1 - t) + 25 * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    return im


def generate_scene3(w: int, h: int) -> Image.Image:
    """Scene 3: Deep ocean underwater ruins with sunlight caustics."""
    im = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(im)

    # Deep oceanic turquoise to abyss gradient
    for y in range(h):
        t = y / h
        r = int(8 * (1 - t) + 2 * t)
        g = int(85 * (1 - t) + 18 * t)
        b = int(130 * (1 - t) + 38 * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Sun light rays penetrating from top
    for ray in range(5):
        rx = int(w * (0.2 + ray * 0.15))
        draw.polygon([(rx, 0), (rx + 40, 0), (rx + 160, h), (rx + 80, h)], fill=(18, 120, 160))

    # Submerged ancient architectural columns on seafloor
    col_w, col_h = int(w * 0.05), int(h * 0.45)
    for cx in (int(w * 0.22), int(w * 0.38), int(w * 0.60), int(w * 0.76)):
        draw.rectangle([cx, h - col_h, cx + col_w, h], fill=(6, 28, 48))
        draw.rectangle([cx - 10, h - col_h - 15, cx + col_w + 10, h - col_h], fill=(8, 36, 60))

    return im


def generate_scene4(w: int, h: int) -> Image.Image:
    """Scene 4: Submarine exploration spotlight illuminating the Golden Megalith."""
    im = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(im)

    # Abyssal darkness
    for y in range(h):
        t = y / h
        draw.line([(0, y), (w, y)], fill=(int(4 * t), int(8 * t), int(16 * t)))

    # Spotlight beam from left (submarine lamp)
    lamp_x, lamp_y = int(w * 0.08), int(h * 0.30)
    target_x, target_y = int(w * 0.65), int(h * 0.60)
    beam = [(lamp_x, lamp_y), (target_x - 120, target_y - 220), (target_x + 120, target_y + 180), (lamp_x + 15, lamp_y + 35)]
    draw.polygon(beam, fill=(28, 55, 75))

    # Golden megalith illuminated in spotlight
    gx1, gy1 = int(w * 0.58), int(h * 0.32)
    gx2, gy2 = int(w * 0.74), int(h * 0.85)
    draw.rectangle([gx1, gy1, gx2, gy2], fill=(160, 130, 45))
    draw.rectangle([gx1 + 8, gy1 + 8, gx2 - 8, gy2 - 8], fill=(195, 165, 65))

    # Ancient glowing glyphs on megalith
    for line_idx in range(5):
        ly = gy1 + 35 + line_idx * 50
        draw.line([(gx1 + 25, ly), (gx2 - 25, ly)], fill=(255, 235, 140), width=3)

    return im


def generate_all_film_images(output_dir: Path, width: int = 1280, height: int = 720) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        output_dir / "frame1.png",
        output_dir / "frame2.png",
        output_dir / "frame3.png",
        output_dir / "frame4.png",
    ]
    generate_scene1(width, height).save(paths[0])
    generate_scene2(width, height).save(paths[1])
    generate_scene3(width, height).save(paths[2])
    generate_scene4(width, height).save(paths[3])
    return paths


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate the original Atlantis test-film artwork")
    parser.add_argument("--output-dir", type=Path, required=True, help="Folder for frame1.png ... frame4.png")
    parser.add_argument("--width", type=int, default=1280, help="Frame width in pixels (default 1280)")
    parser.add_argument("--height", type=int, default=720, help="Frame height in pixels (default 720)")
    args = parser.parse_args(argv)

    if args.width < 16 or args.height < 16:
        print("ERROR: frame dimensions must be at least 16x16")
        return 2

    paths = generate_all_film_images(args.output_dir, args.width, args.height)
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
