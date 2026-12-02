"""Editor-independent SRT export and dynamic subtitle chunking for Story Studio RU/UA."""
from __future__ import annotations
import re
from typing import Any, Dict, List
from .project_schema import Project

VOWELS = set('аеєиіїоуюяёыэАЕЄИІЇОУЮЯЁЫЭaeiouyAEIOUY')


def _timestamp(ms: int) -> str:
    hours, rest = divmod(ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, milliseconds = divmod(rest, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}'


def export_srt(project: Project, *, track_id: str) -> str:
    project.validate()
    if not isinstance(track_id, str) or not any(t.id == track_id and t.kind == 'subtitle' for t in project.tracks):
        raise ValueError('unknown subtitle track')
    subs = sorted((s for s in project.subtitles if s.track_id == track_id), key=lambda s: (s.start_ms, s.id))
    blocks = []
    for i, sub in enumerate(subs, 1):
        text = sub.text.replace('\r\n', '\n').replace('\r', '\n').strip()
        blocks.append(f'{i}\n{_timestamp(sub.start_ms)} --> {_timestamp(sub.start_ms + sub.duration_ms)}\n{text}')
    return '\n\n'.join(blocks) + ('\n' if blocks else '')


def chunk_scene_subtitles(
    text: str,
    start_ms: int,
    duration_ms: int,
    max_words: int = 3,
    frame_ms: int = 40,
) -> List[Dict[str, Any]]:
    """Split a scene text into short, natural phrase chunks with proportional syllable timing."""
    raw_words = text.strip().split()
    if not raw_words:
        return []

    chunks: List[str] = []
    current: List[str] = []
    for w in raw_words:
        current.append(w)
        ends_clause = any(w.endswith(p) for p in (',', '.', '!', '?', ';', ':', '—', '…', '-'))
        if len(current) >= max_words or (len(current) >= 2 and ends_clause):
            chunks.append(' '.join(current))
            current = []

    if current:
        if chunks and len(current) == 1:
            chunks[-1] += ' ' + current[0]
        else:
            chunks.append(' '.join(current))

    # Weight each chunk by vowel/syllable count
    weights = [max(1, sum(1 for c in ch if c in VOWELS)) for ch in chunks]
    total_w = sum(weights)

    subtitles: List[Dict[str, Any]] = []
    curr_start = start_ms
    for i, (chunk_text, weight) in enumerate(zip(chunks, weights)):
        if i == len(chunks) - 1:
            dur = (start_ms + duration_ms) - curr_start
        else:
            dur = int(round(duration_ms * (weight / total_w)))
            if frame_ms > 0:
                dur = max(frame_ms, (dur // frame_ms) * frame_ms)
        subtitles.append({
            'text': chunk_text,
            'start_ms': curr_start,
            'duration_ms': max(frame_ms, dur),
        })
        curr_start += dur

    return subtitles


def get_subtitle_metrics(width: int, height: int) -> Dict[str, Any]:
    """Return pixel-based subtitle metrics for a horizontal or vertical frame.

    The values are written into an ASS file whose PlayRes matches the output
    resolution, so libass renders them 1:1 instead of scaling SRT's fixed
    384x288 coordinate system.
    """
    if height > width:
        # Vertical Shorts/Reels/TikTok: larger text, lifted above mobile UI.
        return {
            "font_size": max(36, round(height * 0.050)),
            "margin_v": max(120, round(height * 0.16)),
            "margin_side": max(24, round(width * 0.045)),
            "outline": 3.0,
        }
    # Horizontal 16:9: cinema bottom third.
    return {
        "font_size": max(24, round(height * 0.050)),
        "margin_v": max(28, round(height * 0.08)),
        "margin_side": max(24, round(width * 0.03)),
        "outline": 2.0,
    }


def _ass_timestamp(ms: int) -> str:
    hours, rest = divmod(max(0, ms), 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, milliseconds = divmod(rest, 1000)
    return f"{hours}:{minutes:02}:{seconds:02}.{milliseconds // 10:02}"


def _ass_escape(text: str) -> str:
    text = text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    return text.replace("\n", "\\N")


def export_ass(project: Project, *, track_id: str, width: int, height: int) -> str:
    """Export one subtitle track as ASS with PlayRes equal to the video size."""
    project.validate()
    if not isinstance(track_id, str) or not any(t.id == track_id and t.kind == 'subtitle' for t in project.tracks):
        raise ValueError('unknown subtitle track')
    metrics = get_subtitle_metrics(width, height)
    subs = sorted((s for s in project.subtitles if s.track_id == track_id), key=lambda s: (s.start_ms, s.id))
    header = (
        '[Script Info]\n'
        'ScriptType: v4.00+\n'
        f'PlayResX: {width}\n'
        f'PlayResY: {height}\n'
        'WrapStyle: 0\n'
        'ScaledBorderAndShadow: yes\n'
        '\n'
        '[V4+ Styles]\n'
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, '
        'Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, '
        'Alignment, MarginL, MarginR, MarginV, Encoding\n'
        f"Style: Default,Arial,{metrics['font_size']},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        f"-1,0,0,0,100,100,0,0,1,{metrics['outline']},1,2,"
        f"{metrics['margin_side']},{metrics['margin_side']},{metrics['margin_v']},1\n"
        '\n'
        '[Events]\n'
        'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    )
    lines = [
        f"Dialogue: 0,{_ass_timestamp(sub.start_ms)},{_ass_timestamp(sub.start_ms + sub.duration_ms)},"
        f"Default,,0,0,0,,{_ass_escape(sub.text)}"
        for sub in subs
    ]
    return header + '\n'.join(lines) + ('\n' if lines else '')
