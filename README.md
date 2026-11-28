# 📘 StudyMate

**Turn your own study material into a practice quiz, with every answer linked to the sentence that proves it.**

StudyMate is a web app for students. You upload lecture notes, a textbook section or a PDF, and it
generates multiple-choice questions and flashcards **only from that material**. Each answer shows the
exact supporting sentence from your document, and StudyMate automatically checks that the sentence
really exists in what you uploaded. Items whose quote can't be found are flagged ⚠ so you know which
ones to double-check.

🌐 **Live app:** https://studymate-web.streamlit.app (public demo, 5 generations per visit) · ▶️ **Demo video:** https://youtu.be/DTKWk_H1j18

Built for the **Global AI Builder's Challenge** (Nov 21–28, 2026). New project, built entirely during the event.

---

## Why

Active recall (testing yourself) is one of the most effective study methods, but writing good practice
questions from your own notes takes a long time. General chatbots can write a quiz, but students can't
easily tell whether an answer came from *their* course material or from somewhere else, so a wrong or
off-syllabus answer looks just as confident as a right one.

StudyMate keeps the quiz tied to the student's own material and makes that link visible on every answer.

## Features

- 📄 **Upload PDF / TXT / Markdown, or paste text** (up to ~120k characters)
- 📝 **Interactive quiz**: pick an answer, check it, see the explanation and running score
- 🃏 **Flashcards** with show/hide and previous/next
- 🔎 **Source quote on every item**, marked ✔ *Found in your material* or ⚠ *Not found word-for-word*
- 🔁 **Auto-fix**: if a quote can't be found, StudyMate asks the AI once more to correct it
- 📚 **Long documents** are split into parts and questions are spread across all of them
- 🌐 **Questions in English, Vietnamese, Spanish or French** from material in another language
- ⬇️ **Export** to Anki / Quizlet (CSV) or JSON

## How it works

```
material ──► clean + validate ──► split into ~6k-char parts
                                        │
                     for each part:     ▼
         Muse Spark (grounded prompt: answer only from the text,
                     copy a supporting sentence exactly, strict JSON)
                                        │
                                        ▼
         structure check (4 distinct options, answer is one of them)
                                        │
                                        ▼
         verify_quote(): is the quote really in this part?  (exact or ≥85% fuzzy)
              │ yes ──► ✔ verified                │ no
              │                                   ▼
              │                     one repair request to the model
              │                                   │
              ▼                                   ▼
                   quiz + flashcards, ✔/⚠ shown on every item
```

Code: UI in [`app.py`](app.py), logic in [`studymate/core.py`](studymate/core.py).

---

## Setup

**Requirements:** Python 3.10+, internet connection, a **Meta Model API** key (create one at
[dev.meta.ai](https://dev.meta.ai); the API is in public preview).

```bash
git clone <this repo>
cd <repo folder>
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
# open .env and paste your key after MODEL_API_KEY=
streamlit run app.py
```

Then open http://localhost:8501.

| Setting (`.env`) | Default | Meaning |
|---|---|---|
| `MODEL_API_KEY` | – | Your Meta Model API key (required, never commit it) |
| `MODEL_BASE_URL` | `https://api.meta.ai/v1` | OpenAI-compatible endpoint |
| `MODEL_NAME` | `muse-spark-1.3` | Model ID |

**Dependencies:** `streamlit` (UI), `openai` (client for the OpenAI-compatible Meta endpoint),
`pypdf` (PDF text), `python-dotenv` (settings). Dev only: `fpdf2` to rebuild sample PDFs.

**Tests (no API key needed):**
```bash
python tests/test_core.py      # 13 unit tests: citation checker, PDF loading, validation
python tests/test_ui_mock.py   # full UI flow with a mocked model + service-failure handling
```
**Evaluation with the real model:** `python eval.py`, `python eval_baseline.py`, `python eval_stress.py`
(results in [`eval/`](eval)).

---

## AI disclosure

### AI in the finished project
- **Model:** Meta **Muse Spark 1.3** through the Meta Model API (OpenAI-compatible Chat Completions).
- **Job:** read the student's material and write questions, answers, explanations and an exact supporting quote.
- **Project-specific design:** grounded system prompt (material only, exact quote, strict JSON) +
  deterministic citation verification in Python + one automatic repair request + chunking for long
  documents + structure validation. The verification step is plain code, not AI.

### AI during development
The code was drafted with an AI coding assistant (**Claude Code**). Every part was checked by running
tests against known results; the checks found two real bugs that were fixed. See [`DEVLOG.md`](DEVLOG.md).

---

## Evaluation

Reference for every check = the uploaded material itself. Full output in [`eval/`](eval).

### Results across cases (R2)

| Case | What should happen | What happened | Citations verified | Time |
|---|---|---|---|---|
| **Ordinary 1**: biology notes (TXT, 1.9k chars) | 6 MCQ + 4 cards, every answer backed by a real quote | 6 MCQ + 4 cards | **10/10** | 16 s |
| **Ordinary 2**: economics lecture (TXT, 2.5k chars) | same | 6 MCQ + 4 cards | **10/10** | 20 s |
| **Repeat**: Ordinary 1 again | same requirements met again (questions may differ) | 6 MCQ + 4 cards | **10/10** | 16 s |
| **Demanding**: 5-chapter PDF (~11k chars, split into 2 parts), English material → **Vietnamese** questions | 12 MCQ + 6 cards covering both parts, Vietnamese questions, quotes kept in English | 12 MCQ + 6 cards, from both parts | **18/18** | 81 s |

All MCQs passed the structure check (4 distinct options, answer is one of them); 0 items dropped.

### Grounded prompt vs plain prompt (A2)

Same model, same material. The plain prompt is *"Make a quiz from these notes… include the source sentence"*.
Both outputs are checked by the same code.

**Stress test:** 20 items requested from short material (more than it comfortably supports):

| | Plain prompt | StudyMate |
|---|---|---|
| Quote exists in material | 40/40 | 40/40 |
| **Quote actually supports the answer**¹ | **38/40** | **40/40** |

Example plain-prompt failure: *"Why do leaves look green?"* → cited *"This is why leaves look green to us."*,
a real sentence that does not contain the reason (the reason is in the sentence before it). StudyMate's prompt
requires a sentence that *supports* the answer, and all 40 of its items passed this check.

¹ Automatic check: at least half of the answer's content words appear in the quote (English answers only).

### What the evaluation shows, and its limits (A3)

- On clean, well-formed English material, Muse Spark 1.3 copied quotes exactly in **every** test
  (116 StudyMate items + 78 plain-prompt items), so the auto-repair step was **never triggered** with
  real output. Its behaviour is tested with a mocked model (`tests/test_ui_mock.py`), where it flags an
  invented quote and does not duplicate items.
- **Verified ≠ correct.** The checker proves the quote exists in your material. It does not prove the
  answer is the right reading of that quote. The keyword check covers this only for English answers.
- **Reliable for:** text-based notes, textbook sections and articles where the facts are stated in sentences.
- **Not reliable / not tested for:** scanned PDFs (rejected), tables, diagrams, formulas and maths
  derivations, very short material (< 200 chars, rejected), and material over ~120k characters (rejected; split it).

---

## Failure handling (R3)

| Failure | Cause type | How StudyMate detects and handles it | Evidence |
|---|---|---|---|
| Scanned PDF (no text layer) | unreadable data | Clear message: "probably a scanned image… paste the text directly"; nothing sent to the AI | `test_scanned_pdf_gives_clear_error` |
| Corrupted / password-protected PDF | unreadable data | Specific message; app keeps running | `test_corrupted_pdf_gives_clear_error` |
| AI service down / timeout / rate limit | service | 3 attempts with back-off, then a clear error; **pasted material and previous quiz kept** | `tests/test_ui_mock.py` |
| Wrong key / wrong model name | configuration | Specific message pointing to `.env` | `core.py` `_chat()` |
| AI returns invalid JSON | model output | One automatic retry asking for strict JSON | `core.py` `generate_for_chunk()` |
| Quote not found in material | model output | Auto-repair once; still not found → item kept but flagged ⚠ with match % | mocked test |
| One part of a long document fails | partial service failure | Items from finished parts are kept; warning names the failed part | `core.py` `generate()` |
| Too short / too long material | user input | Message with the limit and what to do | `test_too_short_material_rejected` |

## Limitations

- Needs internet and a Meta Model API key; the API is a public preview and may not be available in every country.
- Text only: no OCR for scanned pages, images or handwriting.
- The quiz is not saved between sessions (export CSV/JSON to keep it).
- Do not upload confidential documents: the material is sent to the Meta Model API.

## Third-party

Meta Muse Spark (Meta Model API), Streamlit, OpenAI Python SDK, pypdf, python-dotenv, fpdf2 (dev).
Sample study materials in [`samples/`](samples) were written for this project.
