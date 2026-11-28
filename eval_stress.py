"""A2/A3 stress test: ask for more items than short material can support.

Compares StudyMate's pipeline (grounded prompt + verify + repair) with the plain prompt
from eval_baseline.py, both checked with verify_quote() and the keyword grounding check.
Run: python eval_stress.py
"""
import json
from pathlib import Path

from dotenv import load_dotenv

from eval import grounded
from eval_baseline import PLAIN
from studymate.core import Item, StudyMateAI, get_settings, load_document, validate_text, verify_quote

load_dotenv()
ROOT = Path(__file__).parent
N_MCQ, N_FLASH = 15, 5


def main():
    s = get_settings()
    out = {}
    for fname in ("photosynthesis.txt", "supply_demand.txt"):
        p = ROOT / "samples" / fname
        text = validate_text(load_document(p.name, p.read_bytes()))

        ai = StudyMateAI(s["api_key"], s["base_url"], s["model"])
        raw = ai._parse(ai._chat([{"role": "user", "content": PLAIN.format(
            n_mcq=N_MCQ, n_flash=N_FLASH, language="English", chunk=text)}]))
        plain = []
        for r in raw:
            ok, sc = verify_quote(str(r.get("source_quote", "")), text)
            it = Item(kind=str(r.get("kind")), question=str(r.get("question")), answer=str(r.get("answer")),
                      explanation="", source_quote=str(r.get("source_quote", "")), verified=ok, match_score=sc)
            plain.append(it)

        ai2 = StudyMateAI(s["api_key"], s["base_url"], s["model"])
        sm, summary = ai2.generate(text, N_MCQ, N_FLASH, "English", repair=True)

        def stats(items):
            return {"items": len(items), "verified": sum(i.verified for i in items),
                    "answer_supported": sum(grounded(i) for i in items),
                    "unsupported_examples": [{"q": i.question, "a": i.answer, "quote": i.source_quote,
                                              "verified": i.verified} for i in items
                                             if not (i.verified and grounded(i))][:5]}
        out[fname] = {"plain_prompt": stats(plain), "studymate": stats(sm),
                      "studymate_repaired": summary.get("repaired"),
                      "studymate_dropped": summary.get("malformed")}
        print(fname, "plain:", {k: v for k, v in out[fname]["plain_prompt"].items() if k != "unsupported_examples"},
              "| studymate:", {k: v for k, v in out[fname]["studymate"].items() if k != "unsupported_examples"},
              "repaired", summary.get("repaired"), "dropped", summary.get("malformed"))
    (ROOT / "eval" / "stress.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
