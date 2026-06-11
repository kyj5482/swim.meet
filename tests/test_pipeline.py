"""PDF 생성 → 추출 → Markdown → HTML 전 구간 테스트 (reportlab 필요)."""
import textwrap

import pytest

reportlab = pytest.importorskip("reportlab")

from swimmeet.pipeline import Paths, build, extract_all  # noqa: E402

SAMPLE = """\
2026 Spring Open Swim Meet
Aquatic Center — March 14, 2026

Event 12 Girls 9-10 50 LC Meter Freestyle
Heat 3 of 5
1 Kim, Yuna 9 XYZ 41.05
4 Hong, Gildong 10 ABC Swim Club 38.21

Event 31 Girls 8 & Under 50 LC Meter Breaststroke
Heat 1 of 2
5 Hong, Gilsun 8 ABC Swim Club NT
"""


def make_pdf(path, text):
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    y = 750
    for line in text.splitlines():
        c.drawString(40, y, line)
        y -= 16
    c.save()


@pytest.fixture
def project(tmp_path):
    paths = Paths(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "input").mkdir()
    paths.config.write_text(textwrap.dedent("""\
        swimmers:
          - id: child1
            names: ["Hong Gildong", "홍길동"]
            birth_year: 2016
            display_name: "길동"
          - id: child2
            names: ["Hong Gilsun", "홍길순"]
            birth_year: 2018
    """), encoding="utf-8")
    make_pdf(paths.input / "spring_open_v1.pdf", SAMPLE)
    return paths


def test_end_to_end(project):
    results = extract_all(project, verbose=lambda *_: None)
    assert len(results) == 1
    r = results[0]
    assert r.date == "2026-03-14" and len(r.entries) == 2

    md = (project.meets / f"{r.meet_key}.md").read_text(encoding="utf-8")
    assert "## 길동" in md
    assert "| 12 | Girls 9-10 50 LC Meter Freestyle | 3 | 4 | 38.21 |" in md

    build(project, verbose=lambda *_: None)
    index = (project.site / "index.html").read_text(encoding="utf-8")
    assert "2026 Spring Open" in index
    meet_html = (project.site / f"{r.meet_key}.html").read_text(encoding="utf-8")
    assert "38.21" in meet_html and "table-wrap" in meet_html
    swimmer_html = (project.site / "swimmer-child1.html").read_text(encoding="utf-8")
    assert "길동" in swimmer_html


def test_rerun_updates_with_new_version(project, capsys):
    extract_all(project, verbose=lambda *_: None)
    # v2: Lane/기록 변경된 새 버전 PDF
    make_pdf(project.input / "spring_open_v2.pdf",
             SAMPLE.replace("4 Hong, Gildong 10 ABC Swim Club 38.21",
                            "6 Hong, Gildong 10 ABC Swim Club 37.80"))
    logs = []
    results = extract_all(project, verbose=logs.append)
    r = [x for x in results if x.entries][0]
    e = [e for e in r.entries if e.swimmer_id == "child1"][0]
    assert e.lane == 6 and e.entry_time == "37.80"
    assert any("Lane 4 → 6" in l for l in logs)
    assert any("구버전" in l for l in logs)
