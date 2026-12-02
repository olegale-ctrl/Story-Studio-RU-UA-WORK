# Story-to-video pipeline (RU/UA)

`scripts/story_to_video.py` turns one topic into a narrated horizontal or
vertical MP4. It is the high-level pipeline above `scripts/first_video.py`.

## What it builds

1. A structured 3-scene story plan in Russian or Ukrainian. The offline
   generator is deterministic; an OpenAI-compatible LLM endpoint is optional
   (`--llm-url`, `--llm-model`, `--llm-key`).
2. One scene image per scene (optional — see image backends below).
3. Narration from a trusted local Silero model or pre-recorded WAV files.
4. Ken Burns camera motion, dynamic subtitle chunks sized for horizontal or
   vertical safe areas (burned from ASS at the output resolution), optional BGM
   with sidechain-style ducking.
5. A 16:9 or 9:16 H.264/AAC MP4 with burned subtitles.
6. Optional editor exchange files: FCPXML (DaVinci Resolve / Kdenlive),
   CapCut Desktop draft, and CMX 3600 EDL.

## Quick start (fully offline)

```powershell
python .\scripts\story_to_video.py `
  --topic "Козацький скарб" `
  --locale uk `
  --silero-model C:\StoryStudioModels\v5_cis_base_nostress.pt `
  --voice ukr_igor `
  --image-backend pillow `
  --vertical `
  --output-dir .\output\cossack-gold-shorts
```

`--image-backend pillow` draws original abstract cinematic art with Pillow.
It needs no network, model weights, or GPU. Omit `--image-backend` (or pass
`none`) to keep the older gradient backgrounds.

To use higher-quality local diffusion art, start ComfyUI or
Automatic1111/Forge and run:

```powershell
python .\scripts\story_to_video.py `
  --topic "Бермудський трикутник" `
  --locale uk `
  --silero-model C:\StoryStudioModels\v5_cis_base_nostress.pt `
  --voice ukr_igor `
  --image-backend auto `
  --checkpoint "Realistic_Vision_V5.1.safetensors" `
  --output-dir .\output\bermuda-shorts
```

`auto` probes `http://127.0.0.1:8188` (ComfyUI) and
`http://127.0.0.1:7860` (A1111/Forge). If neither answers, each scene falls
back to the offline procedural artwork, with a warning. Use `comfyui`, `a1111`
or `pillow` to force one route.

### Key image options

| Option | Meaning |
|---|---|
| `--image-backend none` | no generated images; gradient backgrounds (default) |
| `--image-backend auto` | probe local ComfyUI/A1111, fallback to Pillow |
| `--image-backend pillow` | deterministic offline procedural art |
| `--comfyui-url`, `--a1111-url` | local backend addresses |
| `--checkpoint` | checkpoint already installed in the backend |
| `--image-width`, `--image-height` | defaults to the render resolution |
| `--image-steps`, `--image-cfg`, `--image-seed` | diffusion sampling controls |
| `--image-timeout` | seconds allowed per scene image |

Generated images are written to `<output>/images/scene_01.png` … and their
filenames are recorded in `<output>/story_plan.json` and `<output>/plan.json`.

## Custom images

Pass a folder of PNG/JPG/PPM files. They are matched to scenes in natural
filename order (`frame1.png`, `frame2.png`, `frame10.png`):

```powershell
python .\scripts\story_to_video.py `
  --topic "Атлантида" --locale uk --audio-dir .\voice `
  --images-dir .\my-art --no-motion `
  --output-dir .\output\atlantis
```

Extra files are ignored; fewer files than scenes is an error. Image names in
`story_plan.json` are filled automatically.

## Atlantis example

`examples/film_atlantis_plan_uk.json` is a 4-scene Ukrainian test film. Its
original artwork can be generated locally:

```powershell
python .\scripts\generate_film_art.py --output-dir .\output\atlantis_film_assets
python .\scripts\first_video.py `
  --plan .\examples\film_atlantis_plan_uk.json `
  --images-dir .\output\atlantis_film_assets `
  --audio-dir .\voice `
  --output-dir .\output\atlantis_film `
  --motion --export-nle
```

The artwork generator uses Pillow only and creates no external or copyrighted
imagery; it is an original procedural demonstration.

## NLE exchange

`--export-nle` writes all three exchange formats; individual flags are also
available:

```powershell
python .\scripts\story_to_video.py ... --export-fcpxml --export-capcut --export-edl
```

Outputs are moved next to the final video:

- `project.fcpxml` — DaVinci Resolve (Free) and Kdenlive
- `capcut_draft/` — CapCut Desktop draft
- `project.edl` — CMX 3600 EDL

These are exchange files, not a guarantee that every editor version imports
every effect. Verify the import in the target editor.

## Output layout

```
<output>/
  story_plan.json          # title, scenes, narration text, visual prompts, image names
  plan.json                # first_video-compatible plan
  images/scene_01.png ...  # only when image generation was requested
  render/
    project.json           # validated v3 timeline
    media/                 # copied images and WAV narration
    first-video.mp4
  final_story_video.mp4    # moved to the output root on success
  project.fcpxml           # optional NLE exports
  capcut_draft/            # optional
  project.edl              # optional
```

The output directory must not exist before a run. A failed run removes its
partial output tree so the same path can be retried.

## Licensing and provenance

- Pillow procedural artwork is generated by this project and contains no
  third-party imagery. Pillow itself is MIT-licensed.
- ComfyUI and Automatic1111/Forge are user-installed external tools; they are
  not bundled. Their licences and the terms of every checkpoint/LoRA are the
  user's responsibility.
- Do not publish generated images or video until the checkpoint/model licence,
  voice rights and any music rights are cleared. No voice provider is currently
  approved for commercial use (see `docs/ADR-0009-LICENSE-AND-COMPLIANCE.md`).
- Silero weights, FFmpeg binaries, API keys and generated media are never
  committed.

## Verification

```powershell
python -m unittest tests.test_image_gen tests.test_film_art tests.test_sprint29_story_generator -v
python -m unittest discover -s tests -v
python scripts/generate_sbom.py --check
```

Automated tests cover deterministic procedural art, custom-image assignment,
the generated-image plan wiring, and the end-to-end pipeline with synthetic
WAV narration.

## Known limits

- Subtitle timing is scene-level with heuristic word chunking, not forced
  alignment.
- The offline procedural art is intentionally abstract; it is a fallback, not a
  replacement for a trained image model.
- The ComfyUI workflow is a minimal SD 1.5 / SDXL text-to-image graph. Custom
  node packs and non-standard checkpoints may need a tailored workflow.
- No image-provider licence contract exists yet; image generation is a local,
  user-managed route (Stage 5 of the roadmap).
