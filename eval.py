"""Evaluate StudyMate with the real model and write eval/RESULTS.md + eval/results.json.

Checks for every item (reference = the student's own material):
  * structure valid (4 distinct options, answer is one of them)      -> enforced by the app
  * source_quote found in the material (exact or >=85% fuzzy match)   -> citation verified
  * the answer is supported by the quoted sentence (key words of the answer appear in the quote,
    or the item is flagged for manual review)                          -> answer grounded
Run: python eval.py
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from dotenv import load_dotenv

from studymate.core import (StudyMateAI, _norm, get_settings, load_document, validate_text)

load_dotenv()
ROOT = Path(__file__).parent
OUT = ROOT / "eval"
OUT.mkdir(exist_ok=True)

STOP = set("the a an of and or to in on for is are was be by with as at from that this it its which "
           "their his her into than then they them these those not no".split())


def grounded(item) -> bool:
    """Most content words of the answer appear in the quote (language-independent only for EN answers)."""
    words = [w for w in _norm(item.answer).split() if w not in STOP and len(w) > 2]
    if not words:
        return True
    q = _norm(item.source_quote)
    hits = sum(1 for w in words if w in q or w.rstrip("s") in q)
    return hits / len(words) >= 0.5


def load(name):
    p = ROOT / "samples" / name
    return validate_text(load_document(p.name, p.read_bytes()))


CASES = [
    # id, title, file, n_mcq, n_flash, language, repair
    ("O1", "Ordinary 1 - Biology notes (TXT, 1.9k chars)", "photosynthesis.txt", 6, 4, "English", True),
    ("O2", "Ordinary 2 - Economics lecture (TXT, 2.5k chars)", "supply_demand.txt", 6, 4, "English", True),
    ("RP", "Repeat of O1 (same input, new run)", "photosynthesis.txt", 6, 4, "English", True),
    ("D1", "Demanding - 5-chapter PDF (~11k chars, 2 parts), questions in Vietnamese",
     "networking_long.pdf", 12, 6, "Vietnamese", True),
    # ablation for A2: same inputs without the auto-repair step
    ("A-O1", "Ablation: O1 without auto-repair", "photosynthesis.txt", 6, 4, "English", False),
    ("A-D1", "Ablation: D1 without auto-repair", "networking_long.pdf", 12, 6, "Vietnamese", False),
]


def main():
    s = get_settings()
    results = []
    for cid, title, fname, n_mcq, n_flash, lang, repair in CASES:
        text = load(fname)
        ai = StudyMateAI(s["api_key"], s["base_url"], s["model"])
        t0 = time.time()
        try:
            items, summary = ai.generate(text, n_mcq, n_flash, lang, repair)
            err = None
        except Exception as e:  # record, do not stop the evaluation
            items, summary, err = [], {}, f"{type(e).__name__}: {e}"
        secs = round(time.time() - t0, 1)
        mcq = [i for i in items if i.kind == "mcq"]
        fc = [i for i in items if i.kind == "flashcard"]
        ver = sum(i.verified for i in items)
        grd = sum(grounded(i) for i in items) if lang == "English" else None
        topics = len({i.source_quote[:40] for i in items})
        r = {
            "id": cid, "title": title, "file": fname, "requested": f"{n_mcq} MCQ + {n_flash} cards",
            "language": lang, "repair": repair, "seconds": secs, "error": err,
            "mcq": len(mcq), "flashcards": len(fc), "items": len(items), "verified": ver,
            "grounded": grd, "distinct_quotes": topics, "chunks": summary.get("chunks"),
            "malformed_dropped": summary.get("malformed"), "repaired": summary.get("repaired"),
            "api_calls": summary.get("calls"),
            "examples": [i.to_dict() for i in items[:3]],
            "unverified": [i.to_dict() for i in items if not i.verified],
        }
        results.append(r)
        print(f"{cid}: {len(items)} items ({len(mcq)} MCQ/{len(fc)} cards), verified {ver}/{len(items)}, "
              f"grounded {grd}, repaired {r['repaired']}, dropped {r['malformed_dropped']}, {secs}s"
              + (f"  ERROR {err}" if err else ""))
        (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    # markdown summary
    lines = [f"# StudyMate evaluation - model `{s['model']}`", "",
             f"Run: {time.strftime('%Y-%m-%d %H:%M')} · reference = the uploaded material itself", "",
             "| Case | Requested | Got | Citations verified | Answer supported by quote* | Repaired | Dropped (bad format) | Time |",
             "|---|---|---|---|---|---|---|---|"]
    for r in results:
        g = "n/a (VI)" if r["grounded"] is None else f"{r['grounded']}/{r['items']}"
        lines.append(f"| **{r['id']}** {r['title']} | {r['requested']} | {r['mcq']} MCQ + {r['flashcards']} cards "
                     f"| {r['verified']}/{r['items']} | {g} | {r['repaired']} | {r['malformed_dropped']} | {r['seconds']} s |")
    lines += ["", "*Automatic keyword check: at least half of the answer's content words appear in the cited sentence.",
              "", "## Unverified items", ""]
    for r in results:
        for u in r["unverified"]:
            lines.append(f"- **{r['id']}** Q: {u['question']} — quote: “{u['source_quote']}” (match {u['match_score']})")
    (OUT / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote eval/RESULTS.md")


if __name__ == "__main__":
    main()
