"""Offline tests for StudyMate (no API key needed).  Run: python -m pytest -q  or  python tests/test_core.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studymate.core import (  # noqa: E402
    DocumentError, StudyMateAI, chunk_text, load_document, validate_text, verify_quote,
)

SAMPLES = ROOT / "samples"
PHOTO = (SAMPLES / "photosynthesis.txt").read_text(encoding="utf-8")


def test_exact_quote_verified():
    ok, score = verify_quote("Photosynthesis takes place in the chloroplasts.", PHOTO)
    assert ok and score == 1.0


def test_quote_with_small_differences_verified():
    # curly quotes, case and punctuation differences should still match
    ok, _ = verify_quote("photosynthesis takes place in the CHLOROPLASTS", PHOTO)
    assert ok


def test_near_quote_with_one_word_changed_verified_fuzzy():
    ok, score = verify_quote("The Calvin cycle uses ATP and NADPH from the first step to fix carbon dioxide into sugar.", PHOTO)
    assert ok and 0.85 <= score < 1.0


def test_invented_quote_rejected():
    ok, score = verify_quote("Photosynthesis mainly happens in the mitochondria at night.", PHOTO)
    assert not ok and score < 0.85


def test_quote_from_other_document_rejected():
    ok, _ = verify_quote("Market equilibrium is the point where the supply curve and the demand curve intersect.", PHOTO)
    assert not ok


def test_too_short_quote_rejected():
    assert verify_quote("light", PHOTO)[0] is False


def test_chunking_keeps_all_text_and_respects_size():
    long = (SAMPLES / "networking_long.md").read_text(encoding="utf-8")
    chunks = chunk_text(long, max_chars=6000)
    assert len(chunks) >= 2
    assert all(len(c) <= 6000 for c in chunks)
    assert sum(len(c) for c in chunks) >= len(long.strip()) * 0.97


def test_text_pdf_loads():
    text = load_document("networking_long.pdf", (SAMPLES / "networking_long.pdf").read_bytes())
    assert "three-way handshake" in text


def test_scanned_pdf_gives_clear_error():
    try:
        load_document("scanned_no_text.pdf", (SAMPLES / "scanned_no_text.pdf").read_bytes())
    except DocumentError as e:
        assert "scanned" in str(e)
    else:
        raise AssertionError("expected DocumentError")


def test_corrupted_pdf_gives_clear_error():
    try:
        load_document("corrupted.pdf", (SAMPLES / "corrupted.pdf").read_bytes())
    except DocumentError as e:
        assert "damaged" in str(e) or "No readable text" in str(e)
    else:
        raise AssertionError("expected DocumentError")


def test_too_short_material_rejected():
    try:
        validate_text("Photosynthesis makes glucose.")
    except DocumentError as e:
        assert "too short" in str(e)
    else:
        raise AssertionError("expected DocumentError")


def test_item_validation_rejects_bad_mcq():
    good = {"kind": "mcq", "question": "Where?", "options": ["A", "B", "C", "D"], "answer": "b",
            "source_quote": "Photosynthesis takes place in the chloroplasts.", "explanation": ""}
    it = StudyMateAI._to_item(good, PHOTO, 0)
    assert it and it.answer == "B" and it.verified
    bad_answer = dict(good, answer="E")
    three_opts = dict(good, options=["A", "B", "C"])
    assert StudyMateAI._to_item(bad_answer, PHOTO, 0) is None
    assert StudyMateAI._to_item(three_opts, PHOTO, 0) is None


def test_parse_handles_code_fences():
    items = StudyMateAI._parse('```json\n{"items": [{"kind": "flashcard"}]}\n```')
    assert items == [{"kind": "flashcard"}]


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for f in fns:
        f()
        print("PASS", f.__name__)
    print(f"{len(fns)} tests passed")
