"""UI flow test with a mocked AI (no API key needed). Run: python tests/test_ui_mock.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ["MODEL_API_KEY"] = "test-key"

import studymate.core as core  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

PHOTO = (ROOT / "samples" / "photosynthesis.txt").read_text(encoding="utf-8")
FAKE = """{"items": [
 {"kind":"mcq","question":"Where does photosynthesis take place?","options":["Mitochondria","Chloroplasts","Nucleus","Ribosomes"],
  "answer":"Chloroplasts","explanation":"The notes say so.","source_quote":"Photosynthesis takes place in the chloroplasts."},
 {"kind":"mcq","question":"Which enzyme captures CO2?","options":["Amylase","RuBisCO","Lipase","ATP synthase"],
  "answer":"RuBisCO","explanation":"","source_quote":"RuBisCO is found in every animal cell."},
 {"kind":"flashcard","question":"Stomata","options":[],"answer":"Small pores on the underside of leaves",
  "explanation":"","source_quote":"Stomata are small pores on the underside of leaves."}
]}"""

calls = {"n": 0}


def fake_chat(self, messages):
    calls["n"] += 1
    return FAKE  # repair call returns same output -> unverified item stays flagged


core.StudyMateAI._chat = fake_chat

at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
at.text_area[0].set_value(PHOTO).run()
at.button[0].click().run()
assert not at.exception, at.exception
metrics = {m.label: m.value for m in at.metric}
print("metrics:", metrics)
assert metrics["Items"] == "3"
assert metrics["Citations verified"] == "2/3"
assert calls["n"] == 2, calls  # 1 generate + 1 repair attempt
# answer Q1 correctly
at.radio[0].set_value("Chloroplasts").run()
check = [b for b in at.button if b.label == "Check answer"][0]
check.click().run()
assert not at.exception, at.exception
md = " ".join(m.value for m in at.markdown)
assert "Correct" in md and "Found in your material" in md
print("UI mock flow OK")

# service failure keeps the previous set
import openai  # noqa: E402


def failing_chat(self, messages):
    raise core.AIServiceError("The AI service is unavailable right now (APIConnectionError) after 3 attempts. "
                              "Your material is kept, so try again in a minute.")


core.StudyMateAI._chat = failing_chat
at.button[0].click().run()
errs = [e.value for e in at.error]
print("errors:", errs)
assert any("unavailable" in e for e in errs)
assert {m.label: m.value for m in at.metric}["Items"] == "3"   # old set preserved
assert at.text_area[0].value.startswith("Biology 10")           # material preserved
print("service-failure handling OK")
