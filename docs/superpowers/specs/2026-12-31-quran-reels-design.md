# Quran Reels: short design

Status: approved in chat on 2026-12-31.

## Intent
A daily short vertical video of Quran verses over beautiful nature footage, published to the owner's own Instagram and Facebook Page. Non-profit. Nothing is published until the owner approves that video.

## Goals
- The owner picks the reciter, surah and ayah range, and can queue several days ahead.
- Text and recitation audio come from the Quran Foundation (Quran.com) API. Nature footage comes from Pexels.
- Vertical 1080x1920 video. Each ayah is shown while it is being recited.
- The finished video arrives on Telegram with three buttons: publish, change background, cancel.
- Publish sends it to Instagram (Reel) and the Facebook Page (Reel).
- Failures send a Telegram alert.

## Non-goals
- Downloading or reposting other people's videos.
- Posting to a personal Facebook profile (the API supports Pages only).

## Anti-goals (failure even if it runs)
- Any wrong, altered, truncated or badly shaped Quran text.
- Text that does not match the audio.
- People visible in the footage.
- Anything published without the owner's approval.
- Publishing the same video twice.

## Constraints
- Quran text is used exactly as the API returns it, never edited or generated.
- Every verse must match the official King Fahd Complex text (kfgqpc_hafs_v30) mark by mark, or no video is made. Captions use the same verified text, never typed by hand.
- Text uses the QPC Hafs encoding (`text_qpc_hafs`) with the KFGQPC Hafs font, unmodified. Other fonts draw its tanween marks wrongly.
- Every caption credits Quran Foundation and the reciter.
- Downloaded recitation files are not kept longer than one week and are not rehosted.
- Footage audio is removed. No music.
- Keys live in GitHub Actions secrets, entered by the owner. Never in chat, code or logs.
- Only the owner's Telegram chat id can approve.

## Approaches
1. Telegram approval (picked): one tap from the phone, little to build.
2. Private web page: nicer to look at, more to build, and the owner must remember to open it.

## Builder's calls
- Python and ffmpeg, run by GitHub Actions on a schedule, so no computer has to stay on.
- Person filter: exclude by search terms, then run a person detector on sampled frames. The owner's review is the final check.
- If the owner has no Facebook Page, Instagram works alone and Facebook is added later.
- Order of work: trial video first, accounts connected after the look is accepted.
