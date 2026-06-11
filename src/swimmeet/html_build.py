"""meets/*.md + data/*.json → site/ 정적 HTML 빌드.

swimmers.yaml(실명 설정) 없이도 동작해야 한다 — GitHub Actions 에서는
커밋된 meets/, data/ 만으로 빌드한다.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import markdown

from .models import MeetResult

CSS = """
:root { --fg:#1a1a2e; --accent:#0b5ed7; --muted:#667; --warn:#b35900; }
* { box-sizing: border-box; }
body { font-family: -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
       margin: 0; padding: 16px; color: var(--fg); font-size: 18px; line-height: 1.55;
       max-width: 880px; margin-inline: auto; }
h1 { font-size: 1.5em; margin: .4em 0; }
h2 { font-size: 1.25em; margin-top: 1.4em; border-bottom: 2px solid #e3e6ee; padding-bottom: .2em; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
table { border-collapse: collapse; width: 100%; min-width: 480px; font-size: 1em; }
th, td { border: 1px solid #d8dce6; padding: 10px 12px; text-align: left; white-space: nowrap; }
th { background: #eef1f7; }
tr:nth-child(even) td { background: #f7f8fb; }
nav.jump { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 20px; }
nav.jump a { background: #eef1f7; padding: 8px 14px; border-radius: 999px; font-weight: 600; }
ul.meets { list-style: none; padding: 0; }
ul.meets li { padding: 14px 4px; border-bottom: 1px solid #e3e6ee; }
ul.meets .date { color: var(--muted); font-size: .9em; margin-right: .6em; }
.crumb { font-size: .9em; margin-bottom: 8px; }
footer { color: var(--muted); font-size: .85em; margin-top: 40px; }
"""

PAGE = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
{crumb}
{jump}
{body}
<footer>swim.meet — 자동 생성 페이지</footer>
</body>
</html>
"""


def _md_to_html(md_text: str) -> str:
    body = markdown.markdown(md_text, extensions=["tables"])
    return body.replace("<table>", '<div class="table-wrap"><table>') \
               .replace("</table>", "</table></div>")


def _slug(s: str) -> str:
    import re
    s = re.sub(r"[^\w가-힣-]+", "-", s.strip().lower()).strip("-")
    return s or "meet"


def _jump_nav(md_text: str) -> str:
    """## 제목들로 아이별 점프 링크 생성."""
    import re
    names = re.findall(r"^## (.+)$", md_text, re.MULTILINE)
    if len(names) < 2:
        return ""
    links = "".join(
        f'<a href="#{_anchor(n)}">{html.escape(n)}</a>' for n in names
    )
    return f'<nav class="jump">{links}</nav>'


def _anchor(heading: str) -> str:
    # python-markdown 기본 출력에는 id 가 없으므로 직접 부여한다
    return "s-" + _slug(heading)


def _add_heading_ids(body: str) -> str:
    import re

    def repl(m):
        text = re.sub(r"<[^>]+>", "", m.group(1))
        return f'<h2 id="{_anchor(text)}">{m.group(1)}</h2>'

    return re.sub(r"<h2>(.*?)</h2>", repl, body)


def load_results(data_dir: Path) -> list[tuple[MeetResult, dict]]:
    out = []
    for path in sorted(data_dir.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        out.append((MeetResult.from_dict(raw), raw))
    return out


def build_site(meets_dir: Path, data_dir: Path, site_dir: Path) -> list[Path]:
    site_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    results = load_results(data_dir)
    by_key = {r.meet_key: (r, raw) for r, raw in results}

    # 대회 페이지
    meet_pages: list[tuple[str, str, str]] = []  # (date, title, href)
    for md_path in sorted(meets_dir.glob("*.md")):
        md_text = md_path.read_text(encoding="utf-8")
        body = _add_heading_ids(_md_to_html(md_text))
        title = md_text.splitlines()[0].lstrip("# ").strip() if md_text else md_path.stem
        out = site_dir / f"{md_path.stem}.html"
        out.write_text(PAGE.format(
            title=html.escape(title), css=CSS,
            crumb='<div class="crumb"><a href="index.html">← 대회 목록</a></div>',
            jump=_jump_nav(md_text), body=body,
        ), encoding="utf-8")
        written.append(out)
        meet = by_key.get(md_path.stem)
        date = meet[0].date if meet else ""
        meet_pages.append((date, title, out.name))

    # 아이별 이력 페이지
    swimmer_names: dict[str, str] = {}
    swimmer_rows: dict[str, list[tuple]] = {}
    for r, raw in results:
        names = raw.get("swimmers", {})
        for e in r.entries:
            swimmer_names.setdefault(e.swimmer_id, names.get(e.swimmer_id, e.swimmer_name))
            swimmer_rows.setdefault(e.swimmer_id, []).append((r.date, r.name, r.meet_key, e))

    swimmer_links = []
    for sid, rows in sorted(swimmer_rows.items()):
        name = swimmer_names[sid]
        rows.sort(key=lambda t: (t[0] or "9999", t[3].sort_key()), reverse=False)
        body_rows = "".join(
            f"<tr><td>{html.escape(d or '-')}</td>"
            f"<td><a href='{html.escape(mk)}.html'>{html.escape(mn)}</a></td>"
            f"<td>{e.event_no or ''}</td><td>{html.escape(e.event_desc or '-')}</td>"
            f"<td>{e.heat or ''}</td><td>{e.lane or ''}</td>"
            f"<td>{html.escape(e.entry_time or 'NT')}</td>"
            f"<td>{'⚠️' if e.needs_review else ''}</td></tr>"
            for d, mn, mk, e in rows
        )
        page_body = (
            f"<h1>{html.escape(name)} — 출전 이력</h1>"
            '<div class="table-wrap"><table>'
            "<tr><th>일자</th><th>대회</th><th>Event</th><th>종목</th>"
            "<th>Heat</th><th>Lane</th><th>Entry Time</th><th></th></tr>"
            f"{body_rows}</table></div>"
        )
        out = site_dir / f"swimmer-{_slug(sid)}.html"
        out.write_text(PAGE.format(
            title=f"{name} 출전 이력", css=CSS,
            crumb='<div class="crumb"><a href="index.html">← 대회 목록</a></div>',
            jump="", body=page_body,
        ), encoding="utf-8")
        written.append(out)
        swimmer_links.append(f'<a href="{out.name}">{html.escape(name)}</a>')

    # 인덱스 (최신순)
    meet_pages.sort(key=lambda t: t[0] or "", reverse=True)
    items = "".join(
        f'<li><span class="date">{html.escape(d or "날짜 미상")}</span>'
        f'<a href="{href}">{html.escape(t)}</a></li>'
        for d, t, href in meet_pages
    ) or "<li>아직 등록된 대회가 없습니다.</li>"
    jump = f'<nav class="jump">{"".join(swimmer_links)}</nav>' if swimmer_links else ""
    index = site_dir / "index.html"
    index.write_text(PAGE.format(
        title="수영 대회 출전 정보", css=CSS, crumb="",
        jump="",
        body=f"<h1>수영 대회 출전 정보</h1>{jump}<ul class='meets'>{items}</ul>",
    ), encoding="utf-8")
    written.append(index)
    return written
