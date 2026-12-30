import json, subprocess
import pytest
from reels.compose import AyahClip, TextTooLong, layout, missing_glyphs, render_reel

TEXT = "ٱلرَّحۡمَٰنُ عَلَّمَ ٱلۡقُرۡءَانَ خَلَقَ ٱلۡإِنسَٰنَ عَلَّمَهُ ٱلۡبَيَانَ"

def ff(*a): subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)
def probe(p):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)]))

def test_layout_keeps_every_word_in_order():
    lines, _ = layout(TEXT, 500, 1000)
    assert len(lines) > 1 and " ".join(lines) == TEXT

def test_text_that_cannot_fit_is_refused_not_cut():
    with pytest.raises(TextTooLong):
        layout(TEXT * 40, 860, 900)

def test_missing_glyphs_found():
    assert missing_glyphs(TEXT) == set()
    assert missing_glyphs("漢") == {"漢"}

def test_unsupported_character_stops_render(tmp_path):
    with pytest.raises(ValueError):
        render_reel(tmp_path / "x.mp4", [AyahClip("漢", 1, 1.0)], "س", "ق", tmp_path / "o.mp4")

def test_output_format_and_short_background_loops(tmp_path):
    bg = tmp_path / "bg.mp4"
    ff("-f", "lavfi", "-i", "testsrc=s=640x360:d=1:r=30", "-f", "lavfi", "-i", "sine=d=1", "-pix_fmt", "yuv420p", bg)
    a = [tmp_path / f"{i}.mp3" for i in (1, 2)]
    for p in a: ff("-f", "lavfi", "-i", "sine=d=2", p)
    out = render_reel(bg, [AyahClip(TEXT, i + 1, 2.0, p) for i, p in enumerate(a)], "الرحمن", "قارئ", tmp_path / "o.mp4")
    info = probe(out); v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"], v["codec_name"], v["pix_fmt"], v["r_frame_rate"]) == (1080, 1920, "h264", "yuv420p", "30/1")
    assert abs(float(info["format"]["duration"]) - 4.0) < 0.2
    assert any(s["codec_type"] == "audio" for s in info["streams"])

def test_silent_clips_never_carry_background_sound(tmp_path):
    bg = tmp_path / "bg.mp4"
    ff("-f", "lavfi", "-i", "testsrc=s=640x360:d=1:r=30", "-f", "lavfi", "-i", "sine=d=1", "-pix_fmt", "yuv420p", bg)
    info = probe(render_reel(bg, [AyahClip(TEXT, 1, 1.5)], "الرحمن", "قارئ", tmp_path / "o.mp4"))
    assert all(s["codec_type"] != "audio" for s in info["streams"])

def test_font_matches_the_text_encoding():
    # Open tanween is encoded as U+0656/0657/065E; only the KFGQPC Hafs font draws it correctly.
    from fontTools.ttLib import TTFont
    from reels.compose import QURAN_FONT
    assert "KFGQPC HAFS" in TTFont(QURAN_FONT)["name"].getDebugName(1)
    assert missing_glyphs("\u0656\u0657\u065e") == set()
