import json
import unicodedata
from pathlib import Path
import pytest
from reels import verify
from reels.verify import TextNotVerified, check, reference

VERSES = json.loads((Path(__file__).parent / "verses.json").read_text(encoding="utf-8"))
V = "33:56"
HARAKAT = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u06e1\u0670\u0653\u06da"

def test_reference_is_complete():
    assert len(reference()) == 6236

def test_same_reading_is_accepted():
    t = VERSES[V]
    assert check(V, t) == t
    check(V, t.replace("\u0640", ""))
    check(V, unicodedata.normalize("NFC", t))

def test_every_single_character_removed_is_caught():
    t = VERSES[V]
    for i, c in enumerate(t):
        if c not in "\u0640 ":
            with pytest.raises(TextNotVerified): check(V, t[:i] + t[i + 1:])

def test_every_changed_mark_is_caught():
    t = VERSES[V]
    for i, c in enumerate(t):
        for h in HARAKAT:
            if c in HARAKAT and h != c:
                with pytest.raises(TextNotVerified): check(V, t[:i] + h + t[i + 1:])

def test_wrong_verse_or_swapped_words_are_caught():
    words = VERSES[V].split()
    words[0], words[1] = words[1], words[0]
    with pytest.raises(TextNotVerified): check(V, " ".join(words))
    with pytest.raises(TextNotVerified): check("33:55", VERSES[V])

def test_edited_reference_file_is_refused(tmp_path, monkeypatch):
    bad = tmp_path / "r.json"; bad.write_bytes(verify.REFERENCE.read_bytes() + b" ")
    monkeypatch.setattr(verify, "REFERENCE", bad); reference.cache_clear()
    try:
        with pytest.raises(TextNotVerified): reference()
    finally: reference.cache_clear()

def test_open_tanween_is_the_same_sign_in_both_encodings():
    t = VERSES["2:7"]
    assert "\u065e" in t
    check("2:7", t); check("2:7", t.replace("\u065e", "\u08f1"))
    with pytest.raises(TextNotVerified): check("2:7", t.replace("\u065e", "\u064c"))
