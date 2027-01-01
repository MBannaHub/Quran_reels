"""Collect sources only; comparing and rendering happen afterwards."""
import hashlib
import io
import json
import zipfile
from pathlib import Path

import httpx

UA = {"User-Agent": "quran-reels-verify/0.3 (https://github.com/MBannaHub/Quran_reels)"}
API = "https://api.quran.com/api/v4"
out = Path("out")
out.mkdir(exist_ok=True)


def raw(u, **p):
    r = httpx.get(u, params=p or None, headers=UA, timeout=240, follow_redirects=True)
    r.raise_for_status()
    return r


def kfgqpc():
    z = raw("https://qurancomplex.gov.sa/files/quran-data-hafs-3.0.zip").content
    f = zipfile.ZipFile(io.BytesIO(z))
    for n in f.namelist():
        if n.lower().endswith((".json", ".ttf", ".me", ".txt")):
            (out / ("kf_" + n.split("/")[-1])).write_bytes(f.read(n))
    return hashlib.sha256(z).hexdigest(), f.namelist()


def qurancom():
    d = {}
    for c in range(1, 115):
        page = 1
        while page:
            j = raw(f"{API}/verses/by_chapter/{c}", fields="text_qpc_hafs", per_page=50, page=page).json()
            for v in j["verses"]:
                d[v["verse_key"]] = v["text_qpc_hafs"]
            page = (j.get("pagination") or {}).get("next_page")
    (out / "qurancom.json").write_text(json.dumps(d, ensure_ascii=False))
    return len(d)


def quranenc():
    rows = raw("https://quranenc.com/api/v1/translation/sura/english_saheeh/33").json()["result"]
    d = {f"33:{v['aya']}": v["arabic_text"] for v in rows}
    (out / "quranenc33.json").write_text(json.dumps(d, ensure_ascii=False))
    return len(d)


def audio():
    recs = raw(f"{API}/resources/recitations").json()["recitations"]
    print([(r["id"], r["reciter_name"], r.get("style")) for r in recs])
    r = [r for r in recs if "husary" in r["reciter_name"].lower()
         and (r.get("style") or "").lower() in ("", "murattal")]
    assert len(r) == 1, r
    u = raw(f"{API}/recitations/{r[0]['id']}/by_ayah/33:56").json()["audio_files"][0]["url"]
    assert "033056" in u, u
    u = "https:" + u if u.startswith("//") else u if u.startswith("http") else "https://verses.quran.com/" + u
    (out / "a.mp3").write_bytes(raw(u).content)
    return r, u


def background():
    b = raw("https://commons.wikimedia.org/wiki/Special:FilePath/"
            "Time_Lapse_Clouds_above_Steens_Mountain_(36203941112).webm").content
    (out / "bg.webm").write_bytes(b)
    return len(b)


for step in (kfgqpc, qurancom, quranenc, audio, background):
    try:
        print(step.__name__, step(), flush=True)
    except Exception as e:
        print(step.__name__, "FAILED", repr(e)[:300], flush=True)
