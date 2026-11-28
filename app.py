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
:root { --accent:#818cf8; --cyan:#67e8f9; --ok:#4ade80; --warn:#fbbf24; --bad:#f87171;
        --glass:rgba(17,20,40,.62); --line:rgba(148,163,255,.16); --muted:#94a3b8; }
/* page background: deep night with soft aurora glows */
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(900px 420px at 15% -8%, rgba(79,70,229,.30), transparent 60%),
    radial-gradient(700px 380px at 95% 0%, rgba(14,165,233,.20), transparent 60%),
    radial-gradient(800px 500px at 50% 115%, rgba(168,85,247,.16), transparent 60%),
    #06070f; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { background: rgba(8,10,22,.85); border-right:1px solid var(--line); }
[data-testid="stSidebar"] h3 { font-size:.8rem; letter-spacing:.22em; text-transform:uppercase; color:var(--cyan); }
.block-container { padding-top: 2.2rem; max-width: 1100px; }

/* hero */
.sm-hero .eyebrow { font-size:.74rem; font-weight:700; letter-spacing:.36em; color:var(--cyan); text-transform:uppercase; }
.sm-hero h1 { font-size:3.6rem; font-weight:800; letter-spacing:-.04em; line-height:1.05; margin:.25rem 0 .35rem;
  background:linear-gradient(180deg,#fff 30%,#a5b4fc 100%); -webkit-background-clip:text; color:transparent;
  filter:drop-shadow(0 0 24px rgba(99,102,241,.35)); padding:0; }
.sm-hero p { color:#cbd5e1; margin:0 0 .6rem; font-size:1.12rem; }
.sm-hero p b { color:#fff; }
.sm-pills { display:flex; gap:8px; flex-wrap:wrap; margin:.4rem 0 1.4rem; }
.sm-pills span { font-size:.72rem; font-weight:700; letter-spacing:.08em; padding:5px 12px; border-radius:999px;
  border:1px solid rgba(103,232,249,.28); background:rgba(15,23,42,.6); color:#e2e8f0; }

/* step labels */
.sm-step { display:flex; align-items:center; gap:10px; font-size:.78rem; font-weight:800; letter-spacing:.16em;
  color:#c7d2fe; text-transform:uppercase; margin:1.4rem 0 .5rem; }
.sm-step::after { content:""; flex:1; height:1px; background:linear-gradient(90deg,var(--line),transparent); }

/* glass surfaces */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { }
div[data-testid="stVerticalBlockBorderWrapper"][style*="border"], .stContainer {
  background:var(--glass); border-color:var(--line)!important; border-radius:16px!important;
  box-shadow:0 10px 40px rgba(0,0,0,.35); backdrop-filter:blur(8px); }
[data-testid="stFileUploaderDropzone"] { background:rgba(15,18,38,.7); border:1.5px dashed rgba(129,140,248,.45);
  border-radius:16px; }
[data-testid="stTextArea"] textarea { background:rgba(15,18,38,.75); border-radius:12px; }
[data-testid="stMetric"] { background:var(--glass); border:1px solid var(--line); border-radius:16px;
  padding:14px 18px; box-shadow:0 8px 30px rgba(0,0,0,.3); }
[data-testid="stMetricLabel"] p { font-size:.72rem!important; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); }
[data-testid="stMetricValue"] { font-weight:800; background:linear-gradient(180deg,#fff,#c7d2fe);
  -webkit-background-clip:text; color:transparent; }

/* primary button: glowing gradient */
button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background:linear-gradient(90deg,#6366f1 0%,#8b5cf6 50%,#06b6d4 100%)!important; border:0!important;
  color:#fff!important; font-weight:700!important; letter-spacing:.02em; border-radius:12px!important;
  min-height:3rem; box-shadow:0 8px 28px rgba(99,102,241,.45), inset 0 1px 0 rgba(255,255,255,.25);
  transition:transform .15s, box-shadow .15s; }
button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover {
  transform:translateY(-1px); box-shadow:0 12px 36px rgba(99,102,241,.6); }
button[kind="secondary"], [data-testid="stBaseButton-secondary"] { border-radius:10px!important;
  border-color:var(--line)!important; background:rgba(30,35,70,.5)!important; }
[data-baseweb="tab-list"] { gap:6px; }
[data-baseweb="tab"] { font-weight:600; }

/* badges, quotes, results */
.badge { display:inline-block; padding:3px 11px; border-radius:999px; font-size:.74rem; font-weight:700;
  margin-right:6px; letter-spacing:.03em; }
.badge-ok   { background:rgba(74,222,128,.14); color:var(--ok); border:1px solid rgba(74,222,128,.3); }
.badge-warn { background:rgba(251,191,36,.14); color:var(--warn); border:1px solid rgba(251,191,36,.3); }
.badge-kind { background:rgba(129,140,248,.16); color:#c7d2fe; border:1px solid rgba(129,140,248,.3); }
.quote { border-left:3px solid var(--cyan); background:linear-gradient(90deg,rgba(34,211,238,.10),rgba(34,211,238,.02));
  padding:.7rem 1rem; border-radius:0 12px 12px 0; font-size:.95rem; color:#e2e8f0; }
.quote-warn { border-left-color:var(--warn); background:linear-gradient(90deg,rgba(251,191,36,.12),rgba(251,191,36,.02)); }
.quote small { color:var(--cyan); display:block; margin-bottom:.25rem; font-weight:700; letter-spacing:.04em; }
.quote-warn small { color:var(--warn); }
.result-ok  { color:var(--ok); font-weight:800; }
.result-bad { color:var(--bad); font-weight:800; }
.flash { position:relative; border-radius:18px; padding:2rem; min-height:170px; font-size:1.35rem; font-weight:600;
  display:flex; align-items:center; justify-content:center; text-align:center;
  background:linear-gradient(var(--glass),var(--glass)) padding-box,
             linear-gradient(135deg,#6366f1,#8b5cf6,#06b6d4) border-box;
  border:1.5px solid transparent; box-shadow:0 14px 50px rgba(99,102,241,.25); }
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
st.markdown('<div class="sm-hero"><div class="eyebrow">AI study companion</div><h1>StudyMate</h1>'
            '<p>Turn <b>your own notes</b> into a practice quiz — every answer is linked to the '
            'sentence in your material that proves it.</p>'
            '<div class="sm-pills"><span>CITATION-VERIFIED</span><span>PDF · TXT · MD</span>'
            '<span>EXPORT TO ANKI</span></div></div>', unsafe_allow_html=True)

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

import os as _os
LIMIT = int(_os.getenv("MAX_GENERATIONS_PER_SESSION", "0") or 0)   # 0 = unlimited (local use)
ss.setdefault("gen_count", 0)
if go and LIMIT and ss.gen_count >= LIMIT:
    st.warning(f"This public demo allows {LIMIT} generations per visit to keep API costs down. "
               "Run StudyMate locally with your own key for unlimited use (see the README).", icon="⏳")
    go = False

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
        ss.gen_count += 1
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
    c3.metric("Parts read", s.get("chunks", 1))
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
