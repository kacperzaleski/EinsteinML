from app.knowledge.moodle_details import (find_file_link, parse_assign, parse_dates, parse_page, parse_quiz,
                                          parse_url_target, sanitize, todo, truncated)

ASSIGN = """
<div data-region="activity-dates"><div><strong>Opened:</strong> Monday, 6 Oct 2026, 8:00 AM</div>
<div><strong>Due:</strong> Monday, 13 Oct 2026, 8:00 AM</div></div>
<div id="intro"><p>Solve   the sheet.</p><a href="https://m.example/pluginfile.php/1/mod_assign/intro/sheet.pdf">sheet.pdf</a></div>
<div class="submissionstatustable"><table>
<tr><th>Submission status</th><td>No submissions have been made yet</td></tr>
<tr><th>Grading status</th><td>Not graded</td></tr>
<tr><th>Time remaining</th><td>3 days</td></tr></table>
<a href="https://m.example/pluginfile.php/9/mod_assign/submission/mine.pdf">mine.pdf</a></div>
"""


def test_parse_assign():
    p = parse_assign(ASSIGN)
    assert p["intro"].startswith("Solve the sheet.")
    assert p["dates"] == {"Opened": "Monday, 6 Oct 2026, 8:00 AM", "Due": "Monday, 13 Oct 2026, 8:00 AM"}
    assert p["status"]["Submission status"].startswith("No submissions")
    assert p["status"]["Time remaining"] == "3 days"
    assert [l["name"] for l in p["file_links"]] == ["sheet.pdf"]


def test_parse_page_and_dates():
    html = '<div id="region-main"><div class="box generalbox"><h2>Title</h2><p>Body <b>text</b></p></div></div>'
    assert parse_page(html)["content"] == "Title\nBody\ntext"
    assert parse_dates(html) == {}


def test_parse_quiz_examples():
    html = '<div class="activity-description"><p>Intro</p></div><ul class="examples"><li>Ex 1</li><li>Ex 2</li></ul>'
    p = parse_quiz(html)
    assert p["intro"] == "Intro" and p["content"] == "Ex 1\nEx 2"


def test_find_file_link_and_url():
    html = '<div id="region-main"><div class="resourceworkaround"><a href="https://m.example/pluginfile.php/2/x/slides.pdf">slides.pdf</a></div></div>'
    assert find_file_link(html) == {"name": "slides.pdf", "url": "https://m.example/pluginfile.php/2/x/slides.pdf"}
    assert find_file_link("<p>nothing</p>") is None
    assert parse_url_target('<div class="urlworkaround">Open <a href="https://example.org/a">link</a></div>') == "https://example.org/a"


def test_sanitize_and_todo():
    assert sanitize("a/b:c?.pdf") == "a_b_c_.pdf"
    courses = {"courses": [{"id": 5, "sections": [{"activities": [
        {"name": "A", "type": "assign", "url": "u1"}, {"name": "V", "type": "opencast", "url": "u2"},
        {"name": "A", "type": "assign", "url": "u1"}, {"name": "P", "type": "page", "url": None}]}]}]}
    assert todo(courses) == [("u1", "assign", 5, "A")]


def test_truncated():
    out = truncated({"u": {"intro": "x" * 5000, "content": "", "files": [{"name": "f", "text_path": None}]}})
    assert len(out["u"]["intro"]) == 3000 and out["u"]["files"][0]["excerpt"] == ""
