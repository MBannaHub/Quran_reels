"""No verse is drawn or captioned unless two separately obtained texts agree on every letter and mark."""
import hashlib
import json
import unicodedata
from functools import lru_cache
from pathlib import Path

REFERENCE = Path(__file__).parent.parent / "assets" / "quran_reference.json"  # The Noble Qur'an Encyclopedia, via quran-json 3.1.2
REFERENCE_SHA = "7240f5d2bf06610e0d766b9553bdcbb3548df8b69737d3c474047eb29b6cc34c"
TATWEEL = "\u0640"


class TextNotVerified(RuntimeError):
    pass


def canonical(text: str) -> str:
    """Ignore only what is not part of the reading: line-stretching, mark order, spacing and the quarter sign."""
    return " ".join(unicodedata.normalize("NFC", text.replace(TATWEEL, "").replace("\u06de", " ")).split())


@lru_cache
def reference() -> dict[str, str]:
    raw = REFERENCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REFERENCE_SHA:
        raise TextNotVerified("The reference Quran file was changed or damaged")
    return json.loads(raw)


def check(verse_key: str, text: str) -> str:
    expected = reference().get(verse_key)
    if expected is None or canonical(expected) != canonical(text):
        raise TextNotVerified(f"{verse_key}: the source text does not match the reference; nothing was made")
    return text
