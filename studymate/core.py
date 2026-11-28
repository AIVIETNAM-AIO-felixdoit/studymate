"""StudyMate core logic: document loading, chunking, AI generation, citation verification.

Kept separate from the Streamlit UI so it can be tested and evaluated (see eval.py).
"""
from __future__ import annotations

import io
import json
import os
import re
import time
from dataclasses import dataclass, field
from difflib import SequenceMatcher

# ---------------------------------------------------------------------------
# Errors with user-facing messages
# ---------------------------------------------------------------------------


class StudyMateError(Exception):
    """Base error whose message is safe to show to the user."""


class DocumentError(StudyMateError):
    """The input document is empty, unreadable or unsupported."""


class AIServiceError(StudyMateError):
    """The AI service failed (network, auth, quota, timeout)."""


class AIOutputError(StudyMateError):
    """The AI answered but the output could not be used."""


# ---------------------------------------------------------------------------
# Document loading
# ---------------------------------------------------------------------------

MIN_CHARS = 200          # below this there is not enough material for questions
MAX_CHARS = 120_000      # ~40 pages of dense text; keeps cost and time bounded


def load_document(name: str, data: bytes) -> str:
    """Return plain text from an uploaded .pdf / .txt / .md file."""
    lower = name.lower()
    if lower.endswith(".pdf"):
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise DocumentError(
                    "This PDF is password-protected. Remove the password and upload it again."
                )
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except DocumentError:
            raise
        except Exception as exc:  # corrupted / not really a PDF
            raise DocumentError(
                f"Could not read this PDF ({type(exc).__name__}). The file may be damaged."
            ) from exc
        if len(text.strip()) < MIN_CHARS:
            raise DocumentError(
                "No readable text found in this PDF. It is probably a scanned image. "
                "StudyMate needs a PDF with selectable text, or paste the text directly."
            )
        return text
    if lower.endswith((".txt", ".md")):
        for enc in ("utf-8", "utf-16", "cp1252"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        raise DocumentError("Could not decode this text file. Save it as UTF-8 and try again.")
    raise DocumentError("Unsupported file type. Upload a .pdf, .txt or .md file.")


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("­", "")
    text = re.sub(r"-\n(?=\w)", "", text)          # re-join hyphenated line breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def validate_text(text: str) -> str:
    text = clean_text(text)
    if len(text) < MIN_CHARS:
        raise DocumentError(
            f"The material is too short ({len(text)} characters). "
            f"Add at least {MIN_CHARS} characters of study material."
        )
    if len(text) > MAX_CHARS:
        raise DocumentError(
            f"The material is too long ({len(text):,} characters, limit {MAX_CHARS:,}). "
            "Split it into chapters and generate one chapter at a time."
        )
    return text


def chunk_text(text: str, max_chars: int = 6000) -> list[str]:
    """Split on paragraph boundaries into chunks of roughly max_chars."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks, current = [], ""
    for p in paragraphs:
        while len(p) > max_chars:  # a single huge paragraph
            if current:
                chunks.append(current)
                current = ""
            cut = p.rfind(". ", 0, max_chars)
            cut = cut + 1 if cut > max_chars // 2 else max_chars
            chunks.append(p[:cut].strip())
            p = p[cut:].strip()
        if len(current) + len(p) + 2 > max_chars and current:
            chunks.append(current)
            current = p
        else:
            current = f"{current}\n\n{p}" if current else p
    if current:
        chunks.append(current)
    return chunks


# ---------------------------------------------------------------------------
# Citation verification (the core design choice)
# ---------------------------------------------------------------------------


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[‘’“”\"'`]", "", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def verify_quote(quote: str, source: str, threshold: float = 0.85) -> tuple[bool, float]:
    """Check that `quote` actually appears in `source`.

    Returns (verified, score). Exact normalized substring -> 1.0. Otherwise the
    best fuzzy match over a sliding window of the same length.
    """
    q, s = _norm(quote), _norm(source)
    if len(q) < 15:
        return False, 0.0
    if q in s:
        return True, 1.0
    q_words, s_words = q.split(), s.split()
    n = len(q_words)
    if n == 0 or len(s_words) < n:
        return False, 0.0
    # anchor candidate windows on words from the quote to keep this fast
    anchors = set(q_words[:3]) | set(q_words[-3:])
    best = 0.0
    step = max(1, n // 4)
    for i in range(0, len(s_words) - n + 1):
        if s_words[i] not in anchors and i % step:
            continue
        window = " ".join(s_words[i : i + n])
        r = SequenceMatcher(None, q, window, autojunk=False).ratio()
        if r > best:
            best = r
            if best >= 0.99:
                break
    return best >= threshold, round(best, 3)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Item:
    kind: str                 # "mcq" or "flashcard"
    question: str
    answer: str
    explanation: str
    source_quote: str
    options: list[str] = field(default_factory=list)
    verified: bool = False
    match_score: float = 0.0
    chunk_index: int = 0

    def to_dict(self) -> dict:
        return self.__dict__.copy()


# ---------------------------------------------------------------------------
# AI client
# ---------------------------------------------------------------------------

DEFAULT_BASE_URL = "https://api.meta.ai/v1"
DEFAULT_MODEL = "muse-spark-1.3"

SYSTEM_PROMPT = """You are StudyMate, a careful study assistant for students.
You write practice questions ONLY from the study material the user provides.

Hard rules:
1. Every item must be answerable from the material alone. Do not use outside knowledge.
2. For every item, copy a supporting sentence from the material into "source_quote"
   EXACTLY, character for character (15-300 characters). Do not paraphrase the quote.
3. Multiple-choice items have exactly 4 options; "answer" must be identical to one option.
   Wrong options must be plausible but clearly wrong according to the material.
4. Flashcards: "question" is a term or prompt, "answer" is a short definition/fact.
5. Cover different parts of the material; do not ask the same thing twice.
6. Write questions, answers and explanations in {language}. Keep "source_quote" in the
   original language of the material.

Return ONLY a JSON object, no markdown fences:
{{"items": [{{"kind": "mcq" | "flashcard", "question": "...", "options": ["...","...","...","..."],
"answer": "...", "explanation": "...", "source_quote": "..."}}]}}
For flashcards use "options": []."""

USER_PROMPT = """Create {n_mcq} multiple-choice questions and {n_flash} flashcards.

STUDY MATERIAL (part {part} of {total}):
<<<
{chunk}
>>>"""

REPAIR_PROMPT = """These items had a source_quote that does NOT appear in the material:
{bad}
Rewrite ONLY these items. Copy source_quote exactly from the material, or replace the
item with a different one that you can support with an exact quote. Return the same JSON format."""


def get_settings() -> dict:
    return {
        "api_key": os.getenv("MODEL_API_KEY", "").strip(),
        "base_url": os.getenv("MODEL_BASE_URL", DEFAULT_BASE_URL).strip(),
        "model": os.getenv("MODEL_NAME", DEFAULT_MODEL).strip(),
    }


class StudyMateAI:
    def __init__(self, api_key: str, base_url: str = DEFAULT_BASE_URL,
                 model: str = DEFAULT_MODEL, timeout: float = 90.0, max_retries: int = 2):
        if not api_key:
            raise AIServiceError(
                "No API key configured. Copy .env.example to .env and set MODEL_API_KEY."
            )
        from openai import OpenAI

        # we do our own retry loop so we can report progress and classify errors
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=0)
        self.model = model
        self.max_retries = max_retries
        self.calls = 0

    # -- low level ---------------------------------------------------------
    def _chat(self, messages: list[dict]) -> str:
        import openai

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                self.calls += 1
                resp = self.client.chat.completions.create(
                    model=self.model, messages=messages, temperature=0.3,
                )
                content = resp.choices[0].message.content or ""
                if not content.strip():
                    raise AIOutputError("The AI returned an empty answer.")
                return content
            except openai.AuthenticationError as exc:
                raise AIServiceError("The API key was rejected. Check MODEL_API_KEY in .env.") from exc
            except openai.NotFoundError as exc:
                raise AIServiceError(
                    f"Model '{self.model}' was not found. Check MODEL_NAME in .env."
                ) from exc
            except (openai.RateLimitError, openai.APITimeoutError,
                    openai.APIConnectionError, openai.InternalServerError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(2 * (attempt + 1))
                    continue
            except openai.APIStatusError as exc:
                raise AIServiceError(f"The AI service returned an error ({exc.status_code}).") from exc
        kind = type(last_exc).__name__ if last_exc else "unknown"
        raise AIServiceError(
            f"The AI service is unavailable right now ({kind}) after "
            f"{self.max_retries + 1} attempts. Your material is kept, so try again in a minute."
        ) from last_exc

    @staticmethod
    def _parse(content: str) -> list[dict]:
        text = content.strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise AIOutputError("The AI answer was not in the expected format.")
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise AIOutputError("The AI answer was not valid JSON.") from exc
        items = data.get("items") if isinstance(data, dict) else None
        if not isinstance(items, list):
            raise AIOutputError("The AI answer did not contain a list of items.")
        return items

    @staticmethod
    def _to_item(raw: dict, chunk: str, idx: int) -> Item | None:
        """Validate structure; return None for unusable items."""
        if not isinstance(raw, dict):
            return None
        kind = str(raw.get("kind", "")).lower()
        q = str(raw.get("question", "")).strip()
        a = str(raw.get("answer", "")).strip()
        quote = str(raw.get("source_quote", "")).strip()
        if kind not in ("mcq", "flashcard") or not q or not a:
            return None
        options = [str(o).strip() for o in (raw.get("options") or []) if str(o).strip()]
        if kind == "mcq":
            if len(options) != 4 or len(set(options)) != 4:
                return None
            if a not in options:  # tolerate case / whitespace differences
                match = [o for o in options if o.lower() == a.lower()]
                if not match:
                    return None
                a = match[0]
        else:
            options = []
        ok, score = verify_quote(quote, chunk)
        return Item(kind=kind, question=q, answer=a, explanation=str(raw.get("explanation", "")).strip(),
                    source_quote=quote, options=options, verified=ok, match_score=score, chunk_index=idx)

    # -- one chunk ---------------------------------------------------------
    def generate_for_chunk(self, chunk: str, idx: int, total: int, n_mcq: int, n_flash: int,
                           language: str, repair: bool = True) -> tuple[list[Item], dict]:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(language=language)},
            {"role": "user", "content": USER_PROMPT.format(
                n_mcq=n_mcq, n_flash=n_flash, part=idx + 1, total=total, chunk=chunk)},
        ]
        stats = {"raw": 0, "malformed": 0, "repaired": 0, "format_retry": False}
        content = self._chat(messages)
        try:
            raw_items = self._parse(content)
        except AIOutputError:
            # one retry asking for strict JSON
            stats["format_retry"] = True
            messages += [{"role": "assistant", "content": content},
                         {"role": "user", "content": "Return ONLY the JSON object described, nothing else."}]
            content = self._chat(messages)
            raw_items = self._parse(content)
        stats["raw"] = len(raw_items)

        items = []
        for r in raw_items:
            it = self._to_item(r, chunk, idx)
            if it is None:
                stats["malformed"] += 1
            else:
                items.append(it)

        bad = [it for it in items if not it.verified]
        if repair and bad:
            bad_json = json.dumps({"items": [
                {k: v for k, v in it.to_dict().items()
                 if k in ("kind", "question", "options", "answer", "explanation", "source_quote")}
                for it in bad]}, ensure_ascii=False)
            messages += [{"role": "assistant", "content": content},
                         {"role": "user", "content": REPAIR_PROMPT.format(bad=bad_json)}]
            try:
                fixed_raw = self._parse(self._chat(messages))
                fixed = [x for x in (self._to_item(r, chunk, idx) for r in fixed_raw) if x]
                good = [it for it in items if it.verified]
                seen = {_norm(it.question) for it in good}
                fixed_ok = []
                for x in fixed:
                    # the model sometimes echoes items that were already fine: skip duplicates
                    if x.verified and _norm(x.question) not in seen and len(fixed_ok) < len(bad):
                        fixed_ok.append(x)
                        seen.add(_norm(x.question))
                stats["repaired"] = len(fixed_ok)
                # a repaired item replaces the bad item with the same question if there is one,
                # otherwise the first remaining bad one; unreplaced bad items stay, flagged
                remaining = list(bad)
                for x in fixed_ok:
                    same = [b for b in remaining if _norm(b.question) == _norm(x.question)]
                    remaining.remove(same[0] if same else remaining[0])
                items = good + fixed_ok + remaining
            except StudyMateError:
                pass  # keep what we have; unverified items stay flagged
        return items, stats

    # -- whole document ----------------------------------------------------
    def generate(self, text: str, n_mcq: int, n_flash: int, language: str = "English",
                 repair: bool = True, progress=None) -> tuple[list[Item], dict]:
        chunks = chunk_text(text)
        total = len(chunks)
        # spread the requested counts across chunks
        def spread(n):
            base, extra = divmod(n, total)
            return [base + (1 if i < extra else 0) for i in range(total)]
        mcq_split, flash_split = spread(n_mcq), spread(n_flash)

        all_items: list[Item] = []
        summary = {"chunks": total, "raw": 0, "malformed": 0, "repaired": 0,
                   "failed_chunks": [], "calls": 0}
        for i, chunk in enumerate(chunks):
            if mcq_split[i] + flash_split[i] == 0:
                continue
            if progress:
                progress(i, total)
            try:
                items, st = self.generate_for_chunk(chunk, i, total, mcq_split[i], flash_split[i],
                                                    language, repair)
            except AIOutputError:
                summary["failed_chunks"].append(i + 1)
                continue
            except AIServiceError:
                if not all_items:
                    raise
                # keep the work already done; report partial result
                summary["failed_chunks"].append(i + 1)
                summary["service_error"] = True
                break
            all_items.extend(items)
            for k in ("raw", "malformed", "repaired"):
                summary[k] += st[k]
        if progress:
            progress(total, total)
        summary["calls"] = self.calls
        if not all_items:
            raise AIOutputError("The AI did not produce any usable questions. Try again.")
        return all_items, summary


def to_anki_csv(items: list[Item]) -> str:
    """Front;Back CSV that Anki / Quizlet can import."""
    import csv

    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    for it in items:
        front = it.question
        if it.kind == "mcq":
            front += "\n" + "\n".join(f"{chr(65 + i)}. {o}" for i, o in enumerate(it.options))
        back = it.answer + (f"\n\n{it.explanation}" if it.explanation else "")
        back += f"\n\nSource: \"{it.source_quote}\""
        w.writerow([front, back])
    return buf.getvalue()
