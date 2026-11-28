"""StudyMate - turn your own study material into a verified practice quiz.

Run:  streamlit run app.py
"""
from __future__ import annotations

import html
import json
import time

import streamlit as st
from dotenv import load_dotenv

from studymate.core import (
    AIOutputError, AIServiceError, DocumentError, StudyMateAI, get_settings,
    load_document, to_anki_csv, validate_text,
)

load_dotenv()
st.set_page_config(page_title="StudyMate", page_icon="📘", layout="wide")

# ---------------------------------------------------------------------------
# Styles: one accent colour, consistent cards and badges
# ---------------------------------------------------------------------------
st.markdown("""
<style>
:root { --accent:#2563eb; --ok:#15803d; --warn:#b45309; --bad:#b91c1c; }
.block-container { padding-top: 2rem; max-width: 1100px; }
.sm-hero h1 { margin-bottom: .2rem; }
.sm-hero p { color:#64748b; margin-top:0; font-size:1.05rem; }
.sm-step { font-size:.8rem; font-weight:700; letter-spacing:.06em; color:var(--accent);
           text-transform:uppercase; margin-bottom:.2rem; }
.badge { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.78rem;
         font-weight:600; margin-right:6px; }
.badge-ok   { background:#dcfce7; color:var(--ok); }
.badge-warn { background:#fef3c7; color:var(--warn); }
.badge-kind { background:#e0e7ff; color:#3730a3; }
.quote { border-left:4px solid var(--accent); background:rgba(37,99,235,.06);
         padding:.6rem .9rem; border-radius:0 8px 8px 0; font-size:.93rem; }
.quote-warn { border-left-color:var(--warn); background:rgba(180,83,9,.07); }
.quote small { color:#64748b; display:block; margin-bottom:.2rem; font-weight:600; }
.result-ok  { color:var(--ok); font-weight:700; }
.result-bad { color:var(--bad); font-weight:700; }
.flash { border:1px solid rgba(100,116,139,.35); border-radius:12px; padding:1.4rem;
         min-height:140px; font-size:1.15rem; }
</style>
""", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("text", "")
ss.setdefault("pset", [])
ss.setdefault("summary", None)
ss.setdefault("answers", {})
ss.setdefault("submitted", set())
ss.setdefault("flash_i", 0)
ss.setdefault("flash_show", False)


def badge(text: str, kind: str) -> str:
    return f'<span class="badge badge-{kind}">{html.escape(text)}</span>'


def quote_box(item) -> str:
    cls = "quote" if item.verified else "quote quote-warn"
    label = ("✔ Found in your material" if item.verified
             else f"⚠ Not found word-for-word in your material (match {item.match_score:.0%}) — double-check")
    return (f'<div class="{cls}"><small>{label}</small>'
            f'“{html.escape(item.source_quote)}”</div>')


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown('<div class="sm-hero"><h1>📘 StudyMate</h1>'
            '<p>Turn your own notes into a practice quiz — every answer is linked to the '
            'sentence in your material that proves it.</p></div>', unsafe_allow_html=True)

settings = get_settings()

with st.sidebar:
    st.subheader("Settings")
    n_mcq = st.slider("Multiple-choice questions", 0, 20, 6)
    n_flash = st.slider("Flashcards", 0, 20, 4)
    language = st.selectbox("Question language", ["English", "Vietnamese", "Spanish", "French"])
    repair = st.toggle("Auto-fix unverified citations", value=True,
                       help="If a cited quote is not found in your material, StudyMate asks the AI "
                            "once more to correct it before showing it to you.")
    st.divider()
    st.caption(f"Model: `{settings['model']}`")
    if not settings["api_key"]:
        st.error("No API key. Copy `.env.example` to `.env` and set `MODEL_API_KEY`.")

# ---------------------------------------------------------------------------
# Step 1 - material
# ---------------------------------------------------------------------------
st.markdown('<div class="sm-step">Step 1 · Add your material</div>', unsafe_allow_html=True)
tab_up, tab_paste = st.tabs(["📄 Upload file", "✍️ Paste text"])
with tab_up:
    up = st.file_uploader("PDF, TXT or Markdown", type=["pdf", "txt", "md"],
                          label_visibility="collapsed")
    if up is not None and ss.get("uploaded_name") != up.name + str(up.size):
        try:
            ss.text = load_document(up.name, up.getvalue())
            ss.uploaded_name = up.name + str(up.size)
            ss.pop("upload_error", None)
        except DocumentError as e:
            ss.upload_error = str(e)
            ss.uploaded_name = up.name + str(up.size)
    if ss.get("upload_error"):
        st.error(ss.upload_error, icon="📄")
with tab_paste:
    ss.text = st.text_area("Study material", value=ss.text, height=220,
                           placeholder="Paste lecture notes, a textbook section or an article…",
                           label_visibility="collapsed")

st.caption(f"{len(ss.text):,} characters · ~{max(1, len(ss.text.split()) // 200)} min read")

# ---------------------------------------------------------------------------
# Step 2 - generate
# ---------------------------------------------------------------------------
st.markdown('<div class="sm-step">Step 2 · Generate</div>', unsafe_allow_html=True)
go = st.button("✨ Generate practice set", type="primary", use_container_width=True,
               disabled=(n_mcq + n_flash == 0))

if go:
    try:
        text = validate_text(ss.text)
        ai = StudyMateAI(settings["api_key"], settings["base_url"], settings["model"])
        bar = st.progress(0.0, text="Reading your material…")
        t0 = time.time()

        def progress(i, total):
            bar.progress(min(i / total, 1.0),
                         text=f"Writing questions for part {min(i + 1, total)} of {total}…")

        items, summary = ai.generate(text, n_mcq, n_flash, language, repair, progress)
        summary["seconds"] = round(time.time() - t0, 1)
        bar.empty()
        ss.pset, ss.summary = items, summary
        ss.answers, ss.submitted, ss.flash_i, ss.flash_show = {}, set(), 0, False
    except DocumentError as e:
        st.warning(str(e), icon="📄")
    except AIServiceError as e:
        st.error(str(e), icon="🔌")
        if ss.pset:
            st.info("Your previous practice set is still below.")
    except AIOutputError as e:
        st.error(str(e), icon="🤖")

# ---------------------------------------------------------------------------
# Step 3 - practice
# ---------------------------------------------------------------------------
items = ss.pset
if items:
    s = ss.summary or {}
    n_ok = sum(it.verified for it in items)
    st.markdown('<div class="sm-step">Step 3 · Practice</div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Items", len(items))
    c2.metric("Citations verified", f"{n_ok}/{len(items)}")
    c3.metric("Parts of material used", s.get("chunks", 1))
    c4.metric("Time", f"{s.get('seconds', 0)} s")
    if s.get("failed_chunks"):
        st.warning(f"Part(s) {s['failed_chunks']} could not be processed"
                   + (" because the AI service stopped responding." if s.get("service_error") else ".")
                   + " The items below come from the other parts.", icon="⚠️")
    if n_ok < len(items):
        st.info(f"{len(items) - n_ok} item(s) are marked ⚠ because their quote could not be found in "
                "your material. Check them against your notes before trusting them.")

    mcqs = [it for it in items if it.kind == "mcq"]
    flashes = [it for it in items if it.kind == "flashcard"]
    t_quiz, t_flash, t_export = st.tabs([f"📝 Quiz ({len(mcqs)})",
                                         f"🃏 Flashcards ({len(flashes)})", "⬇️ Export"])

    with t_quiz:
        if not mcqs:
            st.caption("No multiple-choice questions in this set.")
        answered = [i for i in range(len(mcqs)) if i in ss.submitted]
        if answered:
            score = sum(ss.answers.get(i) == mcqs[i].answer for i in answered)
            st.progress(len(answered) / len(mcqs),
                        text=f"Score {score}/{len(answered)} · {len(answered)} of {len(mcqs)} answered")
        for i, it in enumerate(mcqs):
            with st.container(border=True):
                st.markdown(badge(f"Q{i + 1}", "kind")
                            + (badge("✔ verified", "ok") if it.verified else badge("⚠ check source", "warn")),
                            unsafe_allow_html=True)
                st.markdown(f"**{it.question}**")
                choice = st.radio("Choose", it.options, index=None, key=f"q{i}",
                                  label_visibility="collapsed", disabled=i in ss.submitted)
                if i not in ss.submitted:
                    if st.button("Check answer", key=f"c{i}", disabled=choice is None):
                        ss.answers[i] = choice
                        ss.submitted.add(i)
                        st.rerun()
                else:
                    correct = ss.answers[i] == it.answer
                    st.markdown(f'<span class="result-{"ok" if correct else "bad"}">'
                                f'{"✓ Correct" if correct else "✗ Not quite"}</span> — '
                                f'answer: **{html.escape(it.answer)}**', unsafe_allow_html=True)
                    if it.explanation:
                        st.write(it.explanation)
                    st.markdown(quote_box(it), unsafe_allow_html=True)

    with t_flash:
        if not flashes:
            st.caption("No flashcards in this set.")
        else:
            ss.flash_i %= len(flashes)
            it = flashes[ss.flash_i]
            st.caption(f"Card {ss.flash_i + 1} of {len(flashes)}")
            side = it.answer if ss.flash_show else it.question
            st.markdown(f'<div class="flash">{html.escape(side)}</div>', unsafe_allow_html=True)
            if ss.flash_show:
                st.markdown(quote_box(it), unsafe_allow_html=True)
            b1, b2, b3 = st.columns(3)
            if b1.button("← Previous", use_container_width=True):
                ss.flash_i -= 1; ss.flash_show = False; st.rerun()
            if b2.button("Hide answer" if ss.flash_show else "Show answer", type="primary",
                         use_container_width=True):
                ss.flash_show = not ss.flash_show; st.rerun()
            if b3.button("Next →", use_container_width=True):
                ss.flash_i += 1; ss.flash_show = False; st.rerun()

    with t_export:
        st.write("Import into Anki or Quizlet (semicolon-separated, front;back), "
                 "or keep the JSON to reopen later.")
        e1, e2 = st.columns(2)
        e1.download_button("Download for Anki / Quizlet (.csv)", to_anki_csv(items),
                           "studymate_cards.csv", "text/csv", use_container_width=True)
        e2.download_button("Download JSON", json.dumps([it.to_dict() for it in items],
                           ensure_ascii=False, indent=2), "studymate_set.json",
                           "application/json", use_container_width=True)
else:
    st.caption("Your quiz will appear here.")

st.divider()
st.caption("StudyMate generates questions with AI (Meta Muse Spark). Questions marked ⚠ could not be "
           "matched to your material — always check them. Do not upload private or confidential documents.")
