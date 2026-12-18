"""Moodle scraper helpers (no browser, no network)."""
import pytest

from app.knowledge import moodle


def test_courses_from_ajax_unwraps_course_list():
    body = [{"error": False, "data": {"courses": [
        {"id": 42, "fullname": "Machine Learning: Supervised Techniques", "shortname": "ML1",
         "coursecategory": "AI", "viewurl": "https://moodle.jku.at/course/view.php?id=42",
         "summary": "<p>Regression and <b>classification</b></p>"},
    ]}}]
    [c] = moodle.courses_from_ajax(body)
    assert c["id"] == 42 and c["shortname"] == "ML1"
    assert "classification" in c["summary"] and "<" not in c["summary"]


def test_courses_from_ajax_raises_on_moodle_error():
    with pytest.raises(moodle.MoodleError, match="invalid sesskey"):
        moodle.courses_from_ajax([{"error": True, "exception": {"message": "invalid sesskey"}}])


def test_sesskey_found_or_error():
    assert moodle.sesskey('M.cfg = {"wwwroot":"x","sesskey":"Ab12Cd","userid":7}') == "Ab12Cd"
    with pytest.raises(moodle.MoodleError):
        moodle.sesskey("<html>guest</html>")


def test_load_env_fills_only_missing_moodle_vars(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('ANTHROPIC_API_KEY=x\nMOODLE_USERNAME=k123\nMOODLE_PASSWORD="p w"\n', encoding="utf-8")
    monkeypatch.delenv("MOODLE_USERNAME", raising=False)
    monkeypatch.setenv("MOODLE_PASSWORD", "already-set")
    moodle.load_env(env)
    assert moodle.credentials() == ("k123", "already-set")


def test_credentials_missing(monkeypatch):
    monkeypatch.delenv("MOODLE_USERNAME", raising=False)
    monkeypatch.delenv("MOODLE_PASSWORD", raising=False)
    with pytest.raises(moodle.MoodleError, match="MOODLE_USERNAME"):
        moodle.credentials()


@pytest.mark.parametrize("full,expected", [
    ("344.036, VL Probabilistic Models, Gerhard Widmer, 2026W", ("VL", "Probabilistic Models")),
    ("364.036/7/8, VL / UE AI and Visualization, Marc Streit et al., 2026W", ("VL/UE", "AI and Visualization")),
    ("365.107, VL LSTM & Transformers, Sepp Hochreiter, 2026W", ("VL", "LSTM & Transformers")),
    ("Some Course", ("", "Some Course")),
])
def test_split_fullname(full, expected):
    assert moodle.split_fullname(full) == expected
