# StudyMate development log (Nov 28, 2026)

StudyMate was built from scratch during the hackathon. Most code was drafted with an AI coding
assistant (Claude Code). Each AI contribution was checked by running tests against known results.

| # | AI-written part | How it was checked | What the check found | Decision |
|---|---|---|---|---|
| 1 | `verify_quote()` citation checker | 6 unit tests with known answers: exact quote, quote with case/punctuation changes, quote with one changed word, invented quote, quote from a *different* document, too-short quote (`tests/test_core.py`) | All 6 behaved as required | **Kept** |
| 2 | PDF loading and error messages | Tested with a real text PDF, a "scanned" PDF with no text layer and a corrupted file | Text PDF read correctly; both bad files gave clear, specific messages | **Kept** |
| 3 | Streamlit UI state | Headless run with `streamlit.testing.AppTest` | **Crash**: the session key `items` collided with the built-in `session_state.items()` method (`TypeError: 'method' object is not iterable`) | **Changed**: renamed the key to `pset` |
| 4 | Citation auto-repair (second AI call that fixes unverified quotes) | Mocked-AI UI test (`tests/test_ui_mock.py`): 3 items, 1 with an invented quote, repair call echoes all 3 items | **Bug**: expected 3 items / 2 verified, got **4 items / 4 verified**. Echoed good items were counted as "repairs", duplicating questions and silently dropping the flagged one | **Changed**: repairs are de-duplicated by question and only replace bad items; test now passes (3 items, 2/3 verified) |
| 5 | Service-failure handling | Mocked `APIConnectionError` after a successful run | Error shown; previous practice set and pasted material both preserved | **Kept** |
