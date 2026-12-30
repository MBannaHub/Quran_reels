# Quran Reels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A daily vertical Quran video that is published to Instagram and a Facebook Page only after the owner approves it on Telegram.

**Architecture:** Small Python modules, one per outside service, around a pure renderer. GitHub Actions runs a daily "make" job and a short, frequent "check approval" job in the evening. State lives in JSON files committed to a private repo.

**Tech Stack:** Python 3.12+, Pillow with raqm (Arabic shaping), ffmpeg, onnxruntime (person detector), requests, pytest, GitHub Actions.

**Spec:** docs/superpowers/specs/2026-12-31-quran-reels-design.md

## Global Constraints
- Output 1080x1920, H.264, yuv420p, 30 fps, AAC audio.
- Quran text is rendered exactly as the source returns it.
- Request `text_qpc_hafs` and draw it with assets/UthmanicHafs1Ver18.ttf only.
- Caption always credits Quran Foundation and the reciter.
- Footage audio is dropped. No music.
- Secrets only from environment variables, never logged.
- Approval accepted only from `TELEGRAM_CHAT_ID`.

## Review Focus
- A long ayah that does not fit: shrink to a minimum size, then fail with a clear message, never cut text (Task 1).
- A character the font cannot draw: fail, never show an empty box (Task 1).
- Footage shorter than the recitation: loop it, never end early (Task 1).
- The same "publish" tap received twice: publish once (Task 4).
- Instagram succeeds and Facebook fails: retry Facebook only (Task 5).

## Tasks

### Task 1: Renderer (`reels/compose.py`)
- Produces: `AyahClip(text: str, number: int, duration: float, audio: Path | None)`, `missing_glyphs(text) -> set[str]`, `layout(text, max_w, max_h) -> (lines, size)` raising `TextTooLong`, `render_reel(background: Path, clips: list[AyahClip], surah: str, reciter: str, out: Path) -> Path`.
- Tests: joined lines equal the input text; missing glyph detected; too-long text raises; output is 1080x1920; duration equals the sum of clips with a shorter background; output has audio when clips do.
- Status: built, 7 tests pass. Al-Baqarah 282 is the only ayah too long for one screen.
- Checkpoint: owner sees a trial video and accepts the look before Task 4.

### Task 2: Quran source (`reels/quran.py`)
- Produces: `fetch_clips(surah: int, first: int, last: int, reciter_id: int, workdir: Path) -> list[AyahClip]`, `list_reciters() -> list[dict]`.
- Durations are measured from the audio files. Tests use recorded responses: verse keys of text and audio must match one to one, otherwise raise.

### Task 3: Footage (`reels/footage.py`, `reels/people.py`)
- Produces: `pick_background(used_ids: set[int], min_seconds: float, workdir: Path) -> (Path, int)`, `has_person(video: Path) -> bool`.
- Tests: used ids skipped; clips with a person rejected; raises after 15 rejected candidates.

- Status (Tasks 2 and 3): built and tested against simulated replies only. Real sources are first exercised by the Trial reel workflow. Default reciter: Minshawi, Murattal, found by name.
- Caption also credits the Pexels videographer, as the Pexels API guidelines ask.

### Task 4: Queue and approval (`reels/state.py`, `reels/telegram.py`)
- Produces: `queue.json` entries `{surah, first, last, reciter_id}`, `send_for_review`, `read_decisions`. When the queue is empty, continue from the last ayah with the same reciter.
- Tests: wrong chat id ignored; second tap ignored; "change background" makes a new render.

### Task 5: Publishing (`reels/publish.py`)
- Produces: `publish_instagram(video, caption) -> str`, `publish_facebook(video, caption) -> str`. Each result is saved before the next call.
- Tests: partial failure retries only the missing platform; no Page id means Facebook is skipped.

### Task 6: Schedule and setup (`.github/workflows/`, `README.md`)
- Daily make job; approval check every 15 minutes in the evening, to stay within the free minutes of a private repo. README lists each key and where to get it.
