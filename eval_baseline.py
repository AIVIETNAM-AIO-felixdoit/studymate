"""A2 evidence: StudyMate's grounded prompt vs a plain "make a quiz with sources" prompt.

Both outputs go through the same verify_quote() check against the material.
Run: python eval_baseline.py
"""
import json
import time
from pathlib import Path

from dotenv import load_dotenv

from studymate.core import StudyMateAI, get_settings, load_document, validate_text, verify_quote

load_dotenv()
ROOT = Path(__file__).parent

PLAIN = """Make a quiz from these notes: {n_mcq} multiple-choice questions (4 options) and {n_flash} flashcards.
For each item, include the source sentence from the notes. Answer in {language}.
Return JSON: {{"items":[{{"kind":"mcq|flashcard","question":"","options":[],"answer":"","explanation":"","source_quote":""}}]}}

NOTES:
{chunk}"""

FILES = [("photosynthesis.txt", "English"), ("supply_demand.txt", "English"),
         ("networking_long.pdf", "Vietnamese")]


def main():
    s = get_settings()
    ai = StudyMateAI(s["api_key"], s["base_url"], s["model"])
    rows = []
    for fname, lang in FILES:
        p = ROOT / "samples" / fname
        text = validate_text(load_document(p.name, p.read_bytes()))
        n_mcq, n_flash = (12, 6) if "long" in fname else (6, 4)
        t0 = time.time()
        content = ai._chat([{"role": "user", "content": PLAIN.format(
            n_mcq=n_mcq, n_flash=n_flash, language=lang, chunk=text)}])
        raw = ai._parse(content)
        n = len(raw)
        exact = fuzzy = missing = 0
        bad = []
        for r in raw:
            q = str(r.get("source_quote", "")).strip()
            ok, score = verify_quote(q, text)
            if not q:
                missing += 1
            elif score == 1.0:
                exact += 1
            elif ok:
                fuzzy += 1
            else:
                bad.append({"question": r.get("question"), "quote": q, "score": score})
        rows.append({"file": fname, "language": lang, "items": n, "exact": exact, "fuzzy": fuzzy,
                     "not_found": len(bad), "missing_quote": missing, "seconds": round(time.time() - t0, 1),
                     "not_found_examples": bad[:4]})
        print(rows[-1]["file"], {k: v for k, v in rows[-1].items() if k not in ("not_found_examples", "file")})
    (ROOT / "eval" / "baseline.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
