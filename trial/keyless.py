"""One review-only trial without API keys. Not used for publishing."""
import json, random, re, tempfile
from pathlib import Path
import httpx
from reels.compose import AyahClip, render_reel
from reels.footage import PEOPLE_WORDS
from reels.people import has_person
from reels.quran import _duration

UA = {"User-Agent": "quran-reels-trial/0.1 (https://github.com/MBannaHub/Quran_reels)"}
FIRST, LAST = 1, 6
QUERIES = ["waterfall", "mountain lake", "ocean waves", "river forest", "clouds timelapse mountains", "aerial forest"]

def get(url, path):
    with httpx.stream("GET", url, headers=UA, follow_redirects=True, timeout=180) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for c in r.iter_bytes(): f.write(c)
    return path

def candidates(q):
    r = httpx.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=60, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:video {q}", "gsrnamespace": 6,
        "gsrlimit": 50, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata"})
    r.raise_for_status()
    for p in r.json().get("query", {}).get("pages", {}).values():
        i = p["imageinfo"][0]; m = i.get("extmetadata", {}); lic = m.get("LicenseShortName", {}).get("value", "")
        ok_lic = re.fullmatch(r"(CC0|Public domain|CC BY \d\.\d)", lic, re.I)
        words = set(re.split(r"[^a-z]+", p["title"].lower()))
        if ok_lic and i["width"] >= 1280 and i["height"] >= 1080 and 10 <= i.get("duration", 0) <= 180 \
                and i["size"] < 200e6 and not words & PEOPLE_WORDS:
            yield {"title": p["title"], "url": i["url"], "page": i["descriptionurl"], "license": lic, "duration": i["duration"],
                   "by": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()[:80]}

def main():
    out = Path("out"); out.mkdir(exist_ok=True)
    d = json.loads(Path("trial/surah55.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); clips = []
        for n in range(FIRST, LAST + 1):
            a = get(f"https://cdn.islamic.network/quran/audio/128/ar.minshawi/{d['offset'] + n}.mp3", t / f"{n}.mp3")
            clips.append(AyahClip(d["verses"][str(n)], n, _duration(a), a)); print(n, round(clips[-1].duration, 2), flush=True)
        found = []
        for q in QUERIES:
            c = list(candidates(q)); print(q, len(c), flush=True); found += c
        random.Random(55).shuffle(found); done = 0
        for c in found:
            try:
                p = get(c["url"], t / ("bg" + Path(c["url"]).suffix))
                if has_person(p): print("person:", c["title"]); continue
                render_reel(p, clips, d["surah"], "محمد صديق المنشاوي", out / f"reel{done + 1}.mp4")
            except Exception as e:
                print("skipped:", c["title"], repr(e)[:200]); continue
            print("used:", json.dumps(c, ensure_ascii=False), flush=True); done += 1
            if done == 3: break
        if not done: raise SystemExit("no footage")
main()
