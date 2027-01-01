"""One requested reel: Al-Ahzab 56, Al-Husary. Uses Quran.com and Pexels when their keys exist, open sources otherwise."""
import json, os, random, re, tempfile
from pathlib import Path
import cv2
import httpx
from reels.compose import AyahClip, render_reel
from reels.footage import PEOPLE_WORDS
from reels.people import THRESHOLD, worst_score
from reels.quran import _duration, fetch_clips, find_reciter, make_client

UA = {"User-Agent": "quran-reels-trial/0.2 (https://github.com/MBannaHub/Quran_reels)"}
SURAH, AYAH, RECITER, WANTED, MAX_CHECKS = 33, 56, "محمود خليل الحصري", 5, 30
SKIP = PEOPLE_WORDS | set("""deer herd dog cat horse cow cattle sheep bear bird birds fish fishing insect snake boat ship kayak car
train road traffic drone plane fire wildfire interview tour visitors ranger rangers volunteer volunteers war military city""".split())
QUERIES = ["waterfall", "falls creek", "mountain lake", "mountains clouds", "ocean waves", "beach waves", "sunset sea", "sunrise",
           "clouds timelapse", "river", "creek", "forest", "snow mountains", "aerial coast", "desert", "national park scenic"]

def get(url, path):
    with httpx.stream("GET", url, headers=UA, follow_redirects=True, timeout=180) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for c in r.iter_bytes(): f.write(c)
    return path

def commons(q):
    r = httpx.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=60, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:video {q}", "gsrnamespace": 6,
        "gsrlimit": 50, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata"})
    r.raise_for_status()
    for p in r.json().get("query", {}).get("pages", {}).values():
        i = p["imageinfo"][0]; m = i.get("extmetadata", {}); lic = m.get("LicenseShortName", {}).get("value", "")
        words = set(re.split(r"[^a-z]+", p["title"].lower()))
        if re.fullmatch(r"(CC0|Public domain|CC BY \d\.\d)", lic, re.I) and min(i["width"], i["height"]) >= 1080 \
                and 10 <= i.get("duration", 0) <= 120 and i["size"] < 200e6 and not words & SKIP:
            yield {"title": p["title"], "url": i["url"], "page": i["descriptionurl"], "license": lic,
                   "duration": i["duration"], "by": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()[:80]}

def pexels(q):
    r = httpx.get("https://api.pexels.com/v1/videos/search", headers={"Authorization": os.environ["PEXELS_API_KEY"]}, timeout=30,
                  params={"query": q, "orientation": "portrait", "size": "medium", "per_page": 15})
    r.raise_for_status()
    for v in r.json()["videos"]:
        fs = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 1280]
        if fs and v["duration"] >= 10 and not set(re.split(r"[^a-z]+", v["url"].lower())) & SKIP:
            yield {"title": v["url"], "url": min(fs, key=lambda f: abs(f["height"] - 1920))["link"], "page": v["url"],
                   "license": "Pexels", "duration": v["duration"], "by": v["user"]["name"]}

def recitation(t):
    if os.environ.get("QF_CLIENT_ID") and os.environ.get("QF_CLIENT_SECRET"):
        try:
            c = make_client(os.environ["QF_CLIENT_ID"], os.environ["QF_CLIENT_SECRET"])
            rid, _ = find_reciter(c, "Husary", "Murattal")
            name, clips = fetch_clips(c, SURAH, AYAH, AYAH, rid, t)
            print("recitation: Quran.com"); return name, clips
        except Exception as e:
            print("Quran.com failed:", type(e).__name__, str(e)[:200])
    d = json.loads(Path("trial/surah33.json").read_text(encoding="utf-8"))
    a = get(f"https://cdn.islamic.network/quran/audio/128/ar.husary/{d['offset'] + AYAH}.mp3", t / "a.mp3")
    print("recitation: Al Quran Cloud"); return d["surah"], [AyahClip(d["verses"][str(AYAH)], AYAH, _duration(a), a)]

def main():
    out = Path("out"); out.mkdir(exist_ok=True)
    source = pexels if os.environ.get("PEXELS_API_KEY") else commons
    print("footage:", source.__name__)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); surah, clips = recitation(t); print("seconds", round(clips[0].duration, 2), flush=True)
        (out / "recitation.mp3").write_bytes(Path(clips[0].audio).read_bytes())
        found = {}
        for q in QUERIES:
            try: c = list(source(q))
            except Exception as e: print("search failed", q, repr(e)[:150]); continue
            print(q, len(c), flush=True); found.update({x["page"]: x for x in c})
        pool = list(found.values()); random.Random(3356).shuffle(pool)
        pool.sort(key=lambda c: c["duration"] < clips[0].duration)
        done = 0
        for n, c in enumerate(pool[:MAX_CHECKS]):
            p = t / f"bg{n}"
            try:
                get(c["url"], p); cap = cv2.VideoCapture(str(p)); cap.set(cv2.CAP_PROP_POS_MSEC, 4000); ok, f = cap.read(); cap.release()
                if ok: cv2.imwrite(str(out / f"c{n:02}.jpg"), cv2.resize(f, (480, int(480 * f.shape[0] / f.shape[1]))))
                s = worst_score(p, stop_at=THRESHOLD); print(f"c{n:02} {s:.2f}", json.dumps(c, ensure_ascii=False), flush=True)
                if s < THRESHOLD and done < WANTED:
                    done += 1; render_reel(p, clips, surah, RECITER, out / f"reel_c{n:02}.mp4")
            except Exception as e: print(f"c{n:02} skipped", c["title"], repr(e)[:200], flush=True)
            p.unlink(missing_ok=True)
            if done == WANTED and n >= 14: break
        if not done: raise SystemExit("no footage passed")
main()
