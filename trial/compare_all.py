"""Compare the reference text of all 6236 verses with Quran.com and quranenc.com."""
import re, time
from pathlib import Path
import httpx
from reels.verify import canonical, reference
UA = {"User-Agent": "quran-reels-verify/0.1 (https://github.com/MBannaHub/Quran_reels)"}
out = Path("out"); out.mkdir(exist_ok=True); log = open(out / "report.txt", "w", encoding="utf-8")
def say(*a): print(*a, flush=True); print(*a, file=log, flush=True)
def get(u, **p):
    for k in range(4):
        r = httpx.get(u, params=p, headers=UA, timeout=60, follow_redirects=True)
        if r.status_code in (429, 500, 502, 503): time.sleep(5 * (k + 1)); continue
        break
    r.raise_for_status(); return r.json()
def qurancom():
    d = {}
    for c in range(1, 115):
        page = 1
        while page:
            j = get(f"https://api.quran.com/api/v4/verses/by_chapter/{c}", fields="text_qpc_hafs", per_page=50, page=page)
            for v in j["verses"]: d[v["verse_key"]] = re.sub(r"[\s\u00a0]*[٠-٩]+$", "", v["text_qpc_hafs"])
            page = (j.get("pagination") or {}).get("next_page")
        time.sleep(.15)
    return d
def quranenc():
    d = {}
    for c in range(1, 115):
        for v in get(f"https://quranenc.com/api/v1/translation/sura/english_saheeh/{c}")["result"]:
            d[f"{v['sura']}:{v['aya']}"] = v["arabic_text"]
        time.sleep(.15)
    return d
ref = reference()
for name, f in (("Quran.com", qurancom), ("quranenc.com", quranenc)):
    try: d = f()
    except Exception as e: say(name, "FAILED", repr(e)[:300]); continue
    bad = [k for k in ref if canonical(d.get(k, "")) != canonical(ref[k])]
    say(f"{name}: got {len(d)}, equal {len(ref) - len(bad)}, different {len(bad)}")
    for k in bad[:40]:
        a, b = canonical(ref[k]), canonical(d.get(k, ""))
        say(" ", k, [(x, y, [f"{ord(c):04x}" for c in x], [f"{ord(c):04x}" for c in y]) for x, y in zip(a.split(), b.split()) if x != y][:2], len(a.split()), len(b.split()))
