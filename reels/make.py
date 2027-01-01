"""Make one reel: python -m reels.make --surah 55 --first 1 --last 6"""
import argparse
import json
import os
import tempfile
from pathlib import Path

from .compose import render_reel
from .footage import pick_background
from .quran import fetch_clips, find_reciter, make_client


def main():
    p = argparse.ArgumentParser()
    for n in ("surah", "first", "last"):
        p.add_argument(f"--{n}", type=int, required=True)
    p.add_argument("--reciter", default="Minshawi")
    p.add_argument("--style", default="Murattal")
    p.add_argument("--out", type=Path, default=Path("out"))
    a = p.parse_args()
    missing = [k for k in ("QF_CLIENT_ID", "QF_CLIENT_SECRET", "PEXELS_API_KEY") if not os.environ.get(k)]
    if missing:
        raise SystemExit("Missing secrets: " + ", ".join(missing))
    client = make_client(os.environ["QF_CLIENT_ID"], os.environ["QF_CLIENT_SECRET"])
    rid, reciter = find_reciter(client, a.reciter, a.style)
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        surah, clips = fetch_clips(client, a.surah, a.first, a.last, rid, Path(t))
        seconds = sum(c.duration for c in clips)
        background, credit = pick_background(os.environ["PEXELS_API_KEY"], set(), seconds, Path(t))
        render_reel(background, clips, surah, reciter, a.out / "reel.mp4")
    verses = " ".join(c.text for c in clips)  # verified text only, never typed by hand
    caption = (f"﴿{verses}﴾\nسورة {surah} | الآيات {a.first}-{a.last}\nالقارئ: {reciter}\n\n"
               f"Quran text and audio: Quran Foundation (Quran.com)\nVideo: {credit['by']} / Pexels\n{credit['url']}")
    (a.out / "caption.txt").write_text(caption, encoding="utf-8")
    (a.out / "meta.json").write_text(json.dumps({"surah": a.surah, "first": a.first, "last": a.last,
                                                 "recitation_id": rid, "footage": credit}, ensure_ascii=False))
    print(f"Done: {seconds:.0f} seconds")


if __name__ == "__main__":
    main()
