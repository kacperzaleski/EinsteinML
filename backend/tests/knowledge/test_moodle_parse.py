"""Tests for Moodle 4.x course page HTML parser."""

from app.knowledge.moodle_parse import parse_course_page

MOODLE_COURSE_HTML = """
<!DOCTYPE html>
<html>
<head>
  <title>Course: Ignored Title | Moodle</title>
</head>
<body>
  <div id="page-header">
    <div class="page-header-headings">
      <h1 class="h2">Machine Learning</h1>
    </div>
  </div>
  <ul class="course-content">
    <li class="section course-section main clearfix" id="section-0" data-sectionid="0"
        data-sectionname="General">
      <h3 class="sectionname"><a href="#">General</a></h3>
      <div class="summarytext">Welcome to the course.</div>
      <ul class="section m-0 p-0 img-text">
        <li class="activity activity-wrapper modtype_forum modtype_1" id="module-10">
          <div class="activity-item">
            <a class="aalink" href="https://moodle.example/mod/forum/view.php?id=10">
              <span class="instancename">Announcements</span>
            </a>
          </div>
        </li>
        <li class="activity activity-wrapper modtype_label modtype_2" id="module-11">
          <div class="activity-item contentwithoutlink">
            <span class="accesshide">Label</span>
            This is a short label line for the general section.
          </div>
        </li>
      </ul>
    </li>
    <li class="section course-section main clearfix" id="section-1" data-sectionid="1">
      <h3 class="sectionname"><a href="#">Week 1</a></h3>
      <ul>
        <li class="activity activity-wrapper modtype_resource modtype_3" id="module-20">
          <div class="activity-item">
            <a class="aalink" href="https://moodle.example/mod/resource/view.php?id=20">
              <span class="instancename">Lecture slides<span class="accesshide "> File</span></span>
            </a>
          </div>
        </li>
        <li class="activity activity-wrapper modtype_assign modtype_4" id="module-21"
            data-activityname="Homework 1">
          <div class="activity-item">
            <a class="aalink" href="https://moodle.example/mod/assign/view.php?id=21">
              <span class="activityname"><span class="instancename">Homework 1</span></span>
            </a>
            <div class="contentafterlink">Submit   your work by Friday.</div>
          </div>
        </li>
      </ul>
    </li>
    <li class="section course-section main clearfix" id="section-2" data-sectionid="2">
      <div class="summary"></div>
    </li>
  </ul>
</body>
</html>
"""


def test_parse_realistic_course_fixture():
    out = parse_course_page(MOODLE_COURSE_HTML)
    assert out["title"] == "Machine Learning"
    assert len(out["sections"]) == 2

    general = out["sections"][0]
    assert general["name"] == "General"
    assert general["summary"] == "Welcome to the course."
    assert len(general["activities"]) == 2
    assert general["activities"][0] == {
        "name": "Announcements",
        "type": "forum",
        "url": "https://moodle.example/mod/forum/view.php?id=10",
        "description": "",
    }
    label = general["activities"][1]
    assert label["type"] == "label"
    assert label["url"] is None
    assert label["name"] == "This is a short label line for the general section."
    assert "general section" in label["description"]

    week1 = out["sections"][1]
    assert week1["name"] == "Week 1"
    assert week1["activities"][0]["name"] == "Lecture slides"
    assert week1["activities"][0]["type"] == "resource"
    assert week1["activities"][1]["name"] == "Homework 1"
    assert week1["activities"][1]["description"] == "Submit your work by Friday."


def test_title_fallback_from_document_title():
    html = "<html><head><title>Course: Deep Learning | JKU Moodle</title></head><body></body></html>"
    out = parse_course_page(html)
    assert out["title"] == "Deep Learning"
    assert out["sections"] == []


def test_garbage_html_returns_empty_structure():
    assert parse_course_page("<html></html>") == {"title": "", "sections": []}