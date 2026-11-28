"""Per-session generation limit for the public demo. Run: python tests/test_limit.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["MODEL_API_KEY"] = "test-key"
os.environ["MAX_GENERATIONS_PER_SESSION"] = "1"

import studymate.core as core  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402
_src = (ROOT / "tests" / "test_ui_mock.py").read_text(encoding="utf-8")
FAKE = _src.split('FAKE = """')[1].split('"""')[0]   # reuse the mock answer without running that test

calls = {"n": 0}


def fake(self, messages):
    calls["n"] += 1
    return FAKE


core.StudyMateAI._chat = fake
at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
at.text_area[0].set_value((ROOT / "samples" / "photosynthesis.txt").read_text(encoding="utf-8")).run()
at.button[0].click().run()
n_after_first = calls["n"]
at.button[0].click().run()
assert calls["n"] == n_after_first, "second generation should be blocked"
assert any("generations per visit" in w.value for w in at.warning)
print("limit OK")
