"""No verse is drawn or captioned unless it matches the official King Fahd Complex text, mark by mark.

The reference holds one fingerprint per verse, made from kfgqpc_hafs_v30 (qurancomplex.gov.sa/techquran/dev,
zip sha256 6d4b6b2b6a290bda1d8e3179bc6aab7d49f6faedd3f2d31f7d589d5e6e99f8f4).
"""
import hashlib
import json
import unicodedata
from functools import lru_cache
from pathlib import Path

REFERENCE = Path(__file__).parent.parent / "assets" / "kfgqpc_hafs_v30.sha256.json"
REFERENCE_SHA = "7b02f57e67793be2a65116e8ae1850419f718758a1405031271fc6bb80a5abcb"
# Not part of the reading: line-stretching, direction mark, quarter sign.
DROP = {0x0640: None, 0x200F: None, 0x06DE: " "}
# The same three open-tanween signs, as encoded by the King Fahd file and by Quran.com.
SAME_SIGN = {0x08F0: 0x0657, 0x08F1: 0x065E, 0x08F2: 0x0656}


class TextNotVerified(RuntimeError):
    pass


def canonical(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text.translate(DROP).translate(SAME_SIGN)).split())


def fingerprint(text: str) -> str:
    return hashlib.sha256(canonical(text).encode()).hexdigest()


@lru_cache
def reference() -> dict[str, str]:
    raw = REFERENCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REFERENCE_SHA:
        raise TextNotVerified("The official reference file was changed or damaged")
    return json.loads(raw)


def check(verse_key: str, text: str) -> str:
    if reference().get(verse_key) != fingerprint(text):
        raise TextNotVerified(f"{verse_key}: text does not match the King Fahd Complex text; nothing was made")
    return text
