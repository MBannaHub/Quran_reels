"""Render Quran verses over footage as a vertical reel. The text is never altered."""
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
ASSETS = Path(__file__).parent.parent / "assets"
# The text must be in the QPC Hafs encoding (text_qpc_hafs): other fonts draw its tanween marks wrongly.
QURAN_FONT, LABEL_FONT = ASSETS / "UthmanicHafs1Ver18.ttf", ASSETS / "Amiri-Regular.ttf"
TEXT_W, TEXT_H = 880, 900
SIZES = range(92, 47, -4)
LINE_HEIGHT = 2.0  # room for stacked Quranic marks
FADE = 0.45


@dataclass
class AyahClip:
    text: str
    number: int
    duration: float
    audio: Path | None = None


class TextTooLong(ValueError):
    pass


def _font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def missing_glyphs(text: str) -> set[str]:
    cmap = TTFont(QURAN_FONT).getBestCmap()
    return {c for c in text if not c.isspace() and ord(c) not in cmap}


def layout(text: str, max_w: int, max_h: int) -> tuple[list[str], int]:
    for size in SIZES:
        font, lines = _font(QURAN_FONT, size), [""]
        for word in text.split(" "):
            trial = f"{lines[-1]} {word}" if lines[-1] else word
            if lines[-1] and font.getlength(trial, direction="rtl", language="ar") > max_w:
                lines.append(word)
            else:
                lines[-1] = trial
        widest = max(font.getlength(l, direction="rtl", language="ar") for l in lines)
        if widest <= max_w and len(lines) * size * LINE_HEIGHT <= max_h:
            return lines, size
    raise TextTooLong("Ayah does not fit on one screen; choose shorter ayahs")


def _with_shadow(draw_fn):
    layer = Image.new("RGBA", (W, H))
    draw_fn(ImageDraw.Draw(layer))
    alpha = layer.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda a: min(255, int(a * 1.3)))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(alpha)
    return Image.alpha_composite(shadow, layer)


def _ayah_image(clip: AyahClip) -> Image.Image:
    marker = "".join(chr(0x0660 + int(d)) for d in str(clip.number))
    lines, size = layout(f"{clip.text}\u00a0{marker}", TEXT_W, TEXT_H)
    font, step = _font(QURAN_FONT, size), size * LINE_HEIGHT
    top = H / 2 - step * (len(lines) - 1) / 2

    def draw(d):
        for i, line in enumerate(lines):
            d.text((W / 2, top + i * step), line, font=font, fill="white", anchor="mm", direction="rtl", language="ar")
    return _with_shadow(draw)


def _frame_image(surah: str, reciter: str) -> Image.Image:
    shade = Image.new("L", (1, H))
    for y in range(H):
        d = abs(y - H / 2) / (H / 2)
        shade.putpixel((0, y), int(95 + 45 * d))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    base.putalpha(shade.resize((W, H)))

    def draw(d):
        kw = dict(anchor="mm", direction="rtl", language="ar")
        d.text((W / 2, 330), f"سورة {surah}", font=_font(LABEL_FONT, 62), fill=(244, 226, 184), **kw)
        d.line((W / 2 - 70, 395, W / 2 + 70, 395), fill=(244, 226, 184, 200), width=2)
        d.text((W / 2, 1530), reciter, font=_font(LABEL_FONT, 46), fill=(255, 255, 255, 225), **kw)
    return Image.alpha_composite(base, _with_shadow(draw))


def render_reel(background: Path, clips: list[AyahClip], surah: str, reciter: str, out: Path) -> Path:
    bad = set().union(*(missing_glyphs(c.text) for c in clips))
    if bad:
        raise ValueError(f"Font cannot draw: {sorted(hex(ord(c)) for c in bad)}")
    if any(c.audio for c in clips) and not all(c.audio for c in clips):
        raise ValueError("Some ayahs have no audio")
    total = sum(c.duration for c in clips)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        _frame_image(surah, reciter).save(tmp / "frame.png")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", background, "-i", tmp / "frame.png"]
        fc = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1[bg]",
              "[bg][1:v]overlay[v0]"]
        start = 0.0
        for i, c in enumerate(clips):
            _ayah_image(c).save(tmp / f"{i}.png")
            cmd += ["-loop", "1", "-framerate", FPS, "-t", c.duration, "-i", tmp / f"{i}.png"]
            fc.append(f"[{i + 2}:v]format=rgba,fade=in:st=0:d={FADE}:alpha=1,"
                      f"fade=out:st={max(0, c.duration - FADE)}:d={FADE}:alpha=1,setpts=PTS+{start}/TB[t{i}]")
            fc.append(f"[v{i}][t{i}]overlay=eof_action=pass[v{i + 1}]")
            start += c.duration
        maps = ["-map", f"[v{len(clips)}]"]
        if clips[0].audio:
            n = len(clips) + 2
            for c in clips:
                cmd += ["-i", c.audio]
            for i, c in enumerate(clips):  # pad or trim so sound and text stay in step
                fc.append(f"[{n + i}:a]aresample=44100,apad,atrim=0:{c.duration},asetpts=PTS-STARTPTS[a{i}]")
            fc.append("".join(f"[a{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=0:a=1[a]")
            maps += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
        cmd += ["-filter_complex", ";".join(fc), *maps, "-t", total, "-c:v", "libx264", "-preset", "medium",
                "-crf", "19", "-pix_fmt", "yuv420p", "-r", FPS, "-movflags", "+faststart", out]
        subprocess.run([str(x) for x in cmd], check=True)
    return out
