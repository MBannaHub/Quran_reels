import json
import subprocess
from pathlib import Path
import pytest
from reels import footage, quran
from reels.quran import MismatchError, fetch_clips, find_reciter
VERSES = json.loads((Path(__file__).parent / 'verses.json').read_text(encoding='utf-8'))

class Fake:
    def __init__(s, text=None, audio=None):
        s.text = text or {n: f"{VERSES[f'55:{n}']}\u00a0{'٠١٢٣٤٥٦٧٨٩'[n]}" for n in range(1, 4)}
        s.audio = audio or {n: f"Minshawi/Murattal/mp3/055{n:03}.mp3" for n in range(1, 4)}
    def content_request(s, path, params=None): return {"chapter": {"verses_count": 3, "name_arabic": "الرحمن"}}
    def _page(s, key, items, p):  # one item per page, to exercise paging
        i = p["page"]; return {key: [items[i - 1]], "pagination": {"next_page": i + 1 if i < len(items) else None}}
    def get_verses_by_chapter(s, c, params):
        assert params["fields"] == "text_qpc_hafs"
        return s._page("verses", [{"verse_key": f"55:{n}", "text_qpc_hafs": t} for n, t in s.text.items()], params)
    def get_recitations_by_chapter(s, r, c, params):
        return s._page("audio_files", [{"verse_key": f"55:{n}", "url": u} for n, u in s.audio.items()], params)
    def list_recitations(s, params=None):
        m = "Mohamed Siddiq al-Minshawi"
        return {"recitations": [{"id": 8, "reciter_name": m, "style": "Mujawwad"},
                                {"id": 9, "reciter_name": m, "style": "Murattal", "translated_name": {"name": "المنشاوي"}}]}

def tone(url, path):
    tone.urls.append(url)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1.5", str(path)], check=True)
    return path
tone.urls = []

def test_text_and_audio_are_paired_by_verse(tmp_path):
    tone.urls.clear()
    name, clips = fetch_clips(Fake(), 55, 2, 3, 9, tmp_path, get=tone)
    assert name == "الرحمن" and [(c.number, c.text) for c in clips] == [(n, VERSES[f"55:{n}"]) for n in (2, 3)]
    assert [u[-10:] for u in tone.urls] == ["055002.mp3", "055003.mp3"] and tone.urls[0].startswith("https://verses.quran.com/")
    assert all(1.4 < c.duration < 1.7 for c in clips)

@pytest.mark.parametrize("fake", [
    Fake(audio={1: "x/055001.mp3", 2: "x/055003.mp3", 3: "x/055003.mp3"}),
    Fake(audio={1: "x/055001.mp3"}),
    Fake(text={1: VERSES["55:1"] + "\u00a0١", 2: "نص\u00a0٣", 3: "نص\u00a0٣"}),
    Fake(audio={n: f"https://evil.example/055{n:03}.mp3" for n in range(1, 4)})])
def test_any_mismatch_stops(tmp_path, fake):
    with pytest.raises(MismatchError): fetch_clips(fake, 55, 1, 3, 9, tmp_path, get=tone)

def test_range_outside_surah_stops(tmp_path):
    with pytest.raises(ValueError): fetch_clips(Fake(), 55, 2, 9, 9, tmp_path, get=tone)

def test_reciter_found_by_name_and_style():
    assert find_reciter(Fake(), "Minshawi", "Murattal") == (9, "المنشاوي")
    with pytest.raises(MismatchError): find_reciter(Fake(), "Nobody", "Murattal")

def vid(i, slug="lake", d=30):
    return {"id": i, "duration": d, "url": f"https://www.pexels.com/video/{slug}-{i}/", "user": {"name": "A"},
            "video_files": [{"file_type": "video/mp4", "width": 1080, "height": 1920, "link": f"u{i}"}]}
def save(url, path): path.write_bytes(b"x"); return path

def test_footage_skips_used_people_words_and_detected_people(tmp_path):
    vids = [vid(1), vid(2, "woman-by-lake"), vid(3), vid(4)]
    path, credit = footage.pick_background("k", {1}, 20, tmp_path, search=lambda k, q: vids, get=save,
                                           person=lambda p: p.stem == "3")
    assert credit["id"] == 4 and path.exists()

def test_footage_gives_up_after_limit(tmp_path):
    seen = []
    with pytest.raises(footage.NoFootage):
        footage.pick_background("k", set(), 20, tmp_path, search=lambda k, q: [vid(i) for i in range(9)], get=save,
                                person=lambda p: seen.append(p) or True)
    assert len(seen) == footage.MAX_CHECKS

def test_new_console_credentials_work_with_granular_scopes():
    import httpx
    from quran_foundation import QuranClient
    from urllib.parse import parse_qs
    asked = []
    def handler(r):
        if r.url.path.endswith("/oauth2/token"):
            asked.append(parse_qs(r.content.decode())["scope"][0])
            if asked[-1] == "content": return httpx.Response(400, json={"error": "invalid_scope"})
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600, "token_type": "bearer"})
        return httpx.Response(200, json=Fake().list_recitations())
    c = QuranClient(client_id="i", client_secret="s", transport=httpx.MockTransport(handler))
    assert find_reciter(c, "Minshawi", "Murattal")[0] == 9
    assert "content.audio.read" in asked[-1]
