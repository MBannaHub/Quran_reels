"""Pick portrait nature footage without people from Pexels."""
import random
import re
from pathlib import Path

import httpx

from .people import has_person
from .quran import download

QUERIES = ["mountain lake", "waterfall forest", "ocean waves aerial", "misty mountains", "river valley",
           "clouds sky timelapse", "green forest aerial", "desert dunes", "starry night sky", "autumn forest",
           "snow mountains", "rain on leaves"]
PEOPLE_WORDS = set("""man men woman women person people girl girls boy boys child children kid kids couple family
hiker hikers tourist tourists surfer surfers swimmer model bride lady guy friends crowd someone walking hiking
swimming surfing dancing yoga posing hand hands silhouette statue church cross temple buddha""".split())
MAX_CHECKS = 15


class NoFootage(RuntimeError):
    pass


def _search(key: str, query: str) -> list[dict]:
    r = httpx.get("https://api.pexels.com/v1/videos/search", timeout=30, headers={"Authorization": key},
                  params={"query": query, "orientation": "portrait", "size": "medium", "per_page": 40})
    r.raise_for_status()
    return r.json()["videos"]


def _best_file(video: dict) -> str | None:
    files = [f for f in video["video_files"] if f.get("file_type") == "video/mp4"
             and (f.get("height") or 0) >= 1280 and f["height"] > (f.get("width") or 0)]
    return min(files, key=lambda f: abs(f["height"] - 1920))["link"] if files else None


def pick_background(key: str, used_ids: set[int], min_seconds: float, workdir: Path, *,
                    search=_search, get=download, person=has_person, rng=random) -> tuple[Path, dict]:
    checks = 0
    for query in rng.sample(QUERIES, len(QUERIES)):
        found = [v for v in search(key, query) if v["id"] not in used_ids and v["duration"] >= 8
                 and not PEOPLE_WORDS & set(re.split(r"[^a-z]+", v["url"].lower())) and _best_file(v)]
        rng.shuffle(found)
        found.sort(key=lambda v: v["duration"] < min_seconds)  # long enough first, so it need not loop
        for v in found[:4]:
            if checks >= MAX_CHECKS:
                raise NoFootage(f"{MAX_CHECKS} clips checked, all had people")
            checks += 1
            path = get(_best_file(v), workdir / f"{v['id']}.mp4")
            if not person(path):
                return path, {"id": v["id"], "url": v["url"], "by": v["user"]["name"]}
            path.unlink(missing_ok=True)
    raise NoFootage("No suitable nature footage found")
