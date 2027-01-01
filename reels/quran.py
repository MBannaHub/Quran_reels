"""Verse text and recitation audio from the Quran Foundation API."""
import re
import subprocess
from pathlib import Path

import httpx

from .compose import AyahClip
from .verify import check

AUDIO_HOST = "https://verses.quran.com/"  # base the official SDK uses for relative audio paths
AUDIO_DOMAINS = ("quran.com", "quran.foundation", "quranicaudio.com")
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class MismatchError(RuntimeError):
    pass


def make_client(client_id: str, client_secret: str):
    from quran_foundation import QuranClient
    return QuranClient(client_id=client_id, client_secret=client_secret, timeout=30.0)


def find_reciter(client, name: str, style: str) -> tuple[int, str]:
    """Look the id up by name, so a wrong number can never pick another reciter."""
    items = client.list_recitations(params={"language": "ar"})["recitations"]
    hits = [r for r in items if name.lower() in r["reciter_name"].lower()
            and (r.get("style") or "").lower() == style.lower()]
    if len(hits) != 1:
        raise MismatchError(f"{len(hits)} recitations match {name}/{style}: "
                            + ", ".join(f"{r['reciter_name']} ({r.get('style')})" for r in items))
    return hits[0]["id"], (hits[0].get("translated_name") or {}).get("name") or hits[0]["reciter_name"]


def _pages(fetch, key: str) -> list[dict]:
    items, page = [], 1
    while page:
        data = fetch({"page": page, "per_page": 50})
        items += data[key]
        page = (data.get("pagination") or {}).get("next_page")
    return items


def _without_marker(text: str, number: int) -> str:
    """The API may end a verse with its number; the renderer draws that itself."""
    m = re.search(r"[\s\u00a0]*([٠-٩]+)$", text)
    if not m:
        return text
    if int(m.group(1).translate(DIGITS)) != number:
        raise MismatchError(f"Verse {number} ends with number {m.group(1)}")
    return text[: m.start()]


def _duration(path: Path) -> float:
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def download(url: str, path: Path) -> Path:
    with httpx.stream("GET", url, follow_redirects=True, timeout=120) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
    return path


def fetch_clips(client, surah: int, first: int, last: int, recitation_id: int, workdir: Path,
                get=download) -> tuple[str, list[AyahClip]]:
    chapter = client.content_request(f"/chapters/{surah}", params={"language": "ar"})["chapter"]
    if not 1 <= first <= last <= chapter["verses_count"]:
        raise ValueError(f"Surah {surah} has {chapter['verses_count']} ayahs; asked for {first}-{last}")
    verses = {v["verse_key"]: v for v in _pages(
        lambda p: client.get_verses_by_chapter(surah, params={**p, "fields": "text_qpc_hafs"}), "verses")}
    audio = {a["verse_key"]: a["url"] for a in _pages(
        lambda p: client.get_recitations_by_chapter(recitation_id, surah, params=p), "audio_files")}
    clips = []
    for n in range(first, last + 1):
        key = f"{surah}:{n}"
        text, url = (verses.get(key) or {}).get("text_qpc_hafs"), audio.get(key)
        if not text or not url:
            raise MismatchError(f"Missing {'text' if not text else 'audio'} for {key}")
        if f"{surah:03}{n:03}" not in url:
            raise MismatchError(f"Audio file for {key} looks wrong: {url}")
        if url.startswith("//"):
            url = "https:" + url
        elif not url.startswith("http"):
            url = AUDIO_HOST + url.lstrip("/")
        host = httpx.URL(url).host
        if not any(host == d or host.endswith("." + d) for d in AUDIO_DOMAINS):
            raise MismatchError(f"Unexpected audio host for {key}: {host}")
        path = get(url, workdir / f"{surah:03}{n:03}.mp3")
        clips.append(AyahClip(check(key, _without_marker(text, n)), n, _duration(path), path))
    return chapter["name_arabic"], clips
