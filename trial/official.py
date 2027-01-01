"""1) Compare Quran.com with the official King Fahd Complex file. 2) Make the 33:56 reel wholly from Quran.com."""
import hashlib, io, json, re, subprocess, tempfile, zipfile
from pathlib import Path
import httpx
from reels.compose import AyahClip, render_reel
from reels.people import has_person
from reels.verify import canonical
UA = {"User-Agent": "quran-reels-verify/0.2 (https://github.com/MBannaHub/Quran_reels)"}
API = "https://api.quran.com/api/v4"
KFC = "https://qurancomplex.gov.sa/files/quran-data-hafs-smart-devices-0.8.zip"
BG = "https://commons.wikimedia.org/wiki/Special:FilePath/Time_Lapse_Clouds_above_Steens_Mountain_(36203941112).webm"
KEY = "33:56"
out = Path("out"); out.mkdir(exist_ok=True); log = open(out / "log2.txt", "w", encoding="utf-8")
def say(*a): print(*a, flush=True); print(*a, file=log, flush=True)
def raw(u, **p):
    r = httpx.get(u, params=p or None, headers=UA, timeout=180, follow_redirects=True); r.raise_for_status(); return r
strip = lambda t: re.sub(r"[\s\u00a0]*[٠-٩]+\s*$", "", t)

def official():
    z = raw(KFC).content; say("KFGQPC zip sha256", hashlib.sha256(z).hexdigest(), len(z))
    f = zipfile.ZipFile(io.BytesIO(z)); names = [n for n in f.namelist() if n.lower().endswith(".json")]; say(names, f.namelist()[:40])
    d, easy = {}, {}
    for n in names:
        try: j = json.loads(f.read(n).decode("utf-8-sig"))
        except Exception as e: say(n, repr(e)[:100]); continue
        rows = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), [])
        if rows and isinstance(rows[0], dict):
            say(n, len(rows), json.dumps(rows[0], ensure_ascii=False)[:500])
            for r in rows:
                s, a = r.get("sura_no", r.get("sora")), r.get("aya_no")
                if s and a and "aya_text" in r: d[f"{int(s)}:{int(a)}"] = strip(r["aya_text"]); easy[f"{int(s)}:{int(a)}"] = r.get("aya_text_emlaey", "")
            if len(d) == 6236: break
    return d, easy

def qurancom():
    d = {}
    for c in range(1, 115):
        page = 1
        while page:
            j = raw(f"{API}/verses/by_chapter/{c}", fields="text_qpc_hafs", per_page=50, page=page).json()
            for v in j["verses"]: d[v["verse_key"]] = strip(v["text_qpc_hafs"])
            page = (j.get("pagination") or {}).get("next_page")
    return d

qc = qurancom(); say("Quran.com verses", len(qc))
kf, easy = {}, {}
try: kf, easy = official()
except Exception as e: say("KFGQPC FAILED", repr(e)[:300])
if kf:
    bad = [k for k in qc if canonical(kf.get(k, "")) != canonical(qc[k])]
    say(f"KFGQPC vs Quran.com: {len(kf)} verses, equal {len(qc) - len(bad)}, different {len(bad)}")
    for k in bad[:60]:
        a, b = canonical(kf.get(k, "")).split(), canonical(qc[k]).split()
        say(" ", k, len(a), len(b), [(x, y, [f"{ord(c):04x}" for c in x], [f"{ord(c):04x}" for c in y]) for x, y in zip(a, b) if x != y][:1])
    (out / "kfgqpc_hashes.json").write_text(json.dumps({k: hashlib.sha256(canonical(v).encode()).hexdigest() for k, v in kf.items()}))
    say("official", KEY, kf.get(KEY)); say("official plain", easy.get(KEY))
enc = next(v["arabic_text"] for v in raw("https://quranenc.com/api/v1/translation/sura/english_saheeh/33").json()["result"] if str(v["aya"]) == "56")
say("quran.com", KEY, qc[KEY]); say("equal to KFGQPC:", canonical(kf.get(KEY, "")) == canonical(qc[KEY]), "| equal to quranenc.com:", canonical(enc) == canonical(qc[KEY]))
if not (canonical(kf.get(KEY, "")) == canonical(enc) == canonical(qc[KEY])): raise SystemExit("verse not verified; no video made")
recs = raw(f"{API}/resources/recitations").json()["recitations"]
say([(r["id"], r["reciter_name"], r.get("style")) for r in recs])
rid = [r for r in recs if "husary" in r["reciter_name"].lower() and (r.get("style") or "").lower() in ("", "murattal")]
say("chosen", rid); assert len(rid) == 1
url = raw(f"{API}/recitations/{rid[0]['id']}/by_ayah/{KEY}").json()["audio_files"][0]["url"]; say("audio", url); assert "033056" in url
url = "https:" + url if url.startswith("//") else url if url.startswith("http") else "https://verses.quran.com/" + url
with tempfile.TemporaryDirectory() as t:
    t = Path(t); a = t / "a.mp3"; a.write_bytes(raw(url).content); (out / "recitation_qurancom.mp3").write_bytes(a.read_bytes())
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(a), "-af", "silencedetect=noise=-38dB:d=0.35", "-f", "null", "-"], capture_output=True, text=True).stderr
    full = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(a)]))
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", e)]; en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", e)]
    end = st[-1] if st and (len(en) < len(st) or en[-1] > full - .2) else full
    total = round(end + 1.0, 2); say("audio", full, "ends", end, "total", total)
    b = t / "bg.webm"; b.write_bytes(raw(BG).content); g = t / "bg.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(b), "-an", "-vf", f"trim=0:28.0,setpts=(PTS-STARTPTS)*{max(1, (total + .3) / 28.0)},framerate=fps=30", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(g)], check=True)
    say("people/vehicle found:", has_person(g))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-af", "apad", "-t", str(total), str(t / "p.wav")], check=True)
    render_reel(g, [AyahClip(qc[KEY], 56, total, t / "p.wav")], "الأحزاب", "محمود خليل الحصري", t / "r.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(t / "r.mp4"), "-vf", f"fade=out:st={total - .7}:d=0.7", "-af", f"afade=out:st={total - .6}:d=0.6", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / "reel.mp4")], check=True)
say("done")
