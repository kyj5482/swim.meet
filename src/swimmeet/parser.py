"""규칙 기반 Entry Sheet 파서.

Hy-Tek Meet Program / Psych Sheet 계열의 흔한 레이아웃을 가정한 1차 파서.
형식이 달라 파싱이 불안정한 항목은 confidence="low" / needs_review 로 남긴다.
(LLM 보강 추출 경로는 llm_extract.py 훅으로 분리 — 현재 비활성.)
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import re
from pathlib import Path

from .matcher import age_consistent, match_in_line
from .models import Entry, MeetResult, Swimmer

# ---------- 공통 패턴 ----------

EVENT_HEADER_RE = re.compile(
    r"^\s*(?:#\s*)?Event\s+#?(\d{1,3})\s+(.+?)\s*$", re.IGNORECASE
)
# 선수 섹션형 레이아웃에서 이름 줄 뒤에 오는 "#12 Girls 9-10 50m Free ..." 류
SECTION_EVENT_LINE_RE = re.compile(r"^\s*#(\d{1,3})\s+(.+?)\s*$")
HEAT_HEADER_RE = re.compile(r"^\s*Heat\s+#?(\d{1,3})(?:\s+of\s+\d+)?", re.IGNORECASE)
SESSION_RE = re.compile(r"^\s*(?:Session|Day)\s+\d+", re.IGNORECASE)

TIME_RE = r"(?:\d{1,2}:)?\d{1,2}\.\d{2}[LSY]?"
NOTIME_RE = r"(?:NT|N/T|--+|XT)"
TIME_OR_NT_RE = re.compile(rf"({TIME_RE}|{NOTIME_RE})", re.IGNORECASE)

AGE_GROUP_RE = r"(?:\d{1,2}\s*-\s*\d{1,2}|\d{1,2}\s*&\s*(?:Under|Over|U|O)|Open|\d{1,2})"

# 줄 안에 직접 박혀 있는 Heat/Lane 표기: "Heat 3 Lane 4" / "Ht 3 Ln 4" / "H3 L4"
INLINE_HEAT_RE = re.compile(r"\b(?:Heat|Ht|H)\s*[#:]?\s*(\d{1,3})\b", re.IGNORECASE)
INLINE_LANE_RE = re.compile(r"\b(?:Lane|Ln|L)\s*[#:]?\s*(\d{1,2})\b", re.IGNORECASE)
INLINE_EVENT_RE = re.compile(r"(?:^|\s)#(\d{1,3})\b|\b(?:Event|Ev|Evt)\s*[#:]?\s*(\d{1,3})\b", re.IGNORECASE)

STROKES = {
    "freestyle": "Freestyle", "free": "Freestyle",
    "backstroke": "Backstroke", "back": "Backstroke",
    "breaststroke": "Breaststroke", "breast": "Breaststroke",
    "butterfly": "Butterfly", "fly": "Butterfly",
    "im": "IM", "individual medley": "IM", "medley": "Medley",
    "자유형": "Freestyle", "배영": "Backstroke", "평영": "Breaststroke",
    "접영": "Butterfly", "개인혼영": "IM", "혼계영": "Medley Relay", "계영": "Relay",
}

DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})[-./년]\s*(\d{1,2})[-./월]\s*(\d{1,2})\b"), "ymd"),
    (re.compile(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
        r"\s+(\d{1,2})(?:\s*[-–]\s*\d{1,2})?,?\s+(\d{4})", re.IGNORECASE), "mdy_name"),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), "mdy"),
]
MONTHS = {m.lower(): i + 1 for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"])}


STANDARD_DISTANCES = {25, 50, 100, 200, 400, 500, 800, 1000, 1500, 1650}


def parse_event_desc(desc: str) -> tuple[int | None, str]:
    """이벤트 설명에서 (거리 m, 영법) 추출.

    연령그룹 표기(9-10, 10 & Under)의 숫자를 거리로 오인하지 않도록
    단위가 붙은 숫자를 우선하고, 없으면 표준 거리 숫자만 인정한다.
    """
    distance = None
    m = re.search(
        r"\b(\d{2,4})\s*(?:LC|SC)?\s*(?:m\b|meters?|metres?|y\b|yds?|yards?)",
        desc, re.IGNORECASE)
    if m:
        distance = int(m.group(1))
    else:
        for m2 in re.finditer(r"(?<![\d&.-])(\d{2,4})\b(?!\s*[-&.])", desc):
            if int(m2.group(1)) in STANDARD_DISTANCES:
                distance = int(m2.group(1))
                break
    stroke = ""
    low = desc.lower()
    for key in sorted(STROKES, key=len, reverse=True):
        if re.search(rf"(?<![a-z가-힣]){re.escape(key)}(?![a-z가-힣])", low):
            stroke = STROKES[key]
            break
    return distance, stroke


def find_date(text: str) -> str:
    for pat, kind in DATE_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        try:
            if kind == "ymd":
                d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            elif kind == "mdy_name":
                d = dt.date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
            else:
                d = dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
            return d.isoformat()
        except ValueError:
            continue
    return ""


def guess_meet_name(lines: list[str], fallback: str) -> str:
    """첫 페이지 상단에서 대회명으로 보이는 줄을 고른다."""
    skip = re.compile(
        r"^(licensed to|hy-?tek|page \d|psych sheet|meet program|session report|"
        r"entry list|heat sheet|results)", re.IGNORECASE)
    for line in lines[:15]:
        s = line.strip()
        if len(s) < 6 or skip.match(s):
            continue
        if re.search(r"[A-Za-z가-힣]{3}", s) and not EVENT_HEADER_RE.match(s):
            return re.sub(r"\s{2,}", " ", s)
    return fallback


def _clean_team(text: str) -> str:
    return re.sub(r"\s{2,}", " ", text).strip(" -|")


def _strip_entry_suffix(desc: str) -> str:
    """이벤트 설명 꼬리에 붙은 Heat/Lane/Seed/기록 표기를 잘라낸다."""
    cut = len(desc)
    for pat in (INLINE_HEAT_RE, INLINE_LANE_RE,
                re.compile(r"\bSeed\b", re.IGNORECASE), TIME_OR_NT_RE):
        m = pat.search(desc)
        if m:
            cut = min(cut, m.start())
    return re.sub(r"\s{2,}", " ", desc[:cut]).strip(" -:|")


def _parse_program_line(line: str) -> dict | None:
    """Heat 컨텍스트 안의 줄: 'Lane Name Age Team SeedTime' 류.

    예) '4 Hong, Gildong 10 ABC Swim Club 38.21'
        '4 홍길동 10 ABC 38.21'
    """
    m = re.match(
        rf"^\s*(\d{{1,2}})\s+(.+?)\s+({AGE_GROUP_RE})\s+(.*?)\s*({TIME_RE}|{NOTIME_RE})?\s*$",
        line, re.IGNORECASE)
    if not m:
        return None
    return {
        "lane": int(m.group(1)),
        "name": m.group(2).strip(),
        "age": m.group(3).strip(),
        "team": _clean_team(m.group(4)),
        "time": (m.group(5) or "").upper().replace("N/T", "NT") or "",
    }


def _parse_psych_line(line: str) -> dict | None:
    """Psych sheet 류의 줄: 'Rank Name Age Team SeedTime' (Heat/Lane 미배정).

    예) '12 Hong, Gildong 10 ABC Swim Club 38.21'
    """
    d = _parse_program_line(line)
    if d:
        d["rank"] = d.pop("lane")
        d["lane"] = None
    return d


def _parse_name_first_line(line: str) -> dict | None:
    """이름이 맨 앞에 오는 줄: 'Hong, Gildong 10 ABC 38.21' 또는 인라인 Heat/Lane 포함."""
    m = re.match(
        rf"^\s*([A-Za-z가-힣][A-Za-z가-힣'., -]+?)\s+\(?({AGE_GROUP_RE})\)?\s+(.*)$",
        line)
    if not m:
        return None
    rest = m.group(3)
    tm = TIME_OR_NT_RE.search(rest)
    return {
        "lane": None,
        "name": m.group(1).strip(" ,"),
        "age": m.group(2).strip(),
        "team": _clean_team(TIME_OR_NT_RE.sub("", INLINE_HEAT_RE.sub(
            "", INLINE_LANE_RE.sub("", INLINE_EVENT_RE.sub("", rest))))),
        "time": tm.group(1).upper().replace("N/T", "NT") if tm else "",
    }


def normalize_time(t: str) -> str:
    t = (t or "").strip().upper()
    if not t or re.fullmatch(NOTIME_RE, t, re.IGNORECASE):
        return "NT"
    return t


def parse_text(
    lines: list[str],
    swimmers: list[Swimmer],
    source_name: str,
    meet_year_hint: int | None = None,
) -> MeetResult:
    """추출된 텍스트 줄들에서 등록 선수의 출전 항목을 찾는다."""
    full_text = "\n".join(lines[:60])
    date = find_date(full_text)
    name = guess_meet_name(lines, fallback=Path(source_name).stem)
    meet_year = (
        int(date[:4]) if date else (meet_year_hint or dt.date.today().year)
    )

    result = MeetResult(meet_key="", name=name, date=date, source_pdf=source_name)

    cur_event_no: int | None = None
    cur_event_desc: str = ""
    cur_heat: int | None = None
    pending: Entry | None = None  # 이름줄 다음 줄에 종목이 오는 레이아웃 대비

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            continue

        ev = EVENT_HEADER_RE.match(line)
        sec = SECTION_EVENT_LINE_RE.match(line) if not ev else None
        if ev or (sec and pending is not None):
            no = int((ev or sec).group(1))
            tail = (ev or sec).group(2)
            if ev:
                cur_event_no = no
                cur_event_desc = _strip_entry_suffix(tail)
                cur_heat = None
            # 선수 섹션형 레이아웃: 직전에 이름만 나온 선수에게 이 이벤트를 붙인다
            if pending is not None:
                e = dataclasses.replace(pending)
                e.event_no = no
                e.event_desc = _strip_entry_suffix(tail)
                e.distance_m, e.stroke = parse_event_desc(e.event_desc)
                h = INLINE_HEAT_RE.search(tail)
                ln = INLINE_LANE_RE.search(tail)
                tm = TIME_OR_NT_RE.search(tail)
                if h:
                    e.heat = int(h.group(1))
                if ln:
                    e.lane = int(ln.group(1))
                if tm:
                    e.entry_time = normalize_time(tm.group(1))
                result.entries.append(e)
                if ev:  # 일반 Event 헤더는 선수 섹션의 끝으로 본다
                    pending = None
            continue

        ht = HEAT_HEADER_RE.match(line)
        if ht:
            cur_heat = int(ht.group(1))
            continue

        match = match_in_line(line, swimmers)
        if not match:
            continue

        sw = match.swimmer
        parsed = (
            (_parse_program_line(line) if cur_heat is not None else None)
            or _parse_psych_line(line)
            or _parse_name_first_line(line)
        )

        entry = Entry(
            swimmer_id=sw.id,
            swimmer_name=parsed["name"] if parsed else match.matched_text,
            event_no=cur_event_no,
            event_desc=cur_event_desc,
            heat=cur_heat,
        )
        if cur_event_desc:
            entry.distance_m, entry.stroke = parse_event_desc(cur_event_desc)

        if parsed:
            entry.age_or_group = parsed["age"]
            entry.team = parsed["team"] or (sw.team or "")
            entry.lane = parsed["lane"] if parsed.get("lane") is not None else entry.lane
            entry.entry_time = normalize_time(parsed["time"])
        else:
            entry.confidence = "low"
            entry.needs_review = True
            entry.notes = "줄 형식을 해석하지 못함"
            entry.team = sw.team or ""

        # 줄 안에 직접 적힌 Event/Heat/Lane 이 있으면 우선
        iev = INLINE_EVENT_RE.search(line)
        if iev and entry.event_no is None:
            entry.event_no = int(iev.group(1) or iev.group(2))
        ih = INLINE_HEAT_RE.search(line)
        if ih and not HEAT_HEADER_RE.match(line):
            entry.heat = int(ih.group(1))
        il = INLINE_LANE_RE.search(line)
        if il:
            entry.lane = int(il.group(1))

        # 매칭 신뢰도/나이 검증
        if not match.exact:
            entry.confidence = "low"
            entry.needs_review = True
            entry.notes = (entry.notes + "; " if entry.notes else "") + \
                f"이름 유사 매칭({match.matched_text}, {match.score:.2f})"
        consistent = age_consistent(entry.age_or_group, sw, meet_year)
        if consistent is False:
            entry.confidence = "low"
            entry.needs_review = True
            entry.notes = (entry.notes + "; " if entry.notes else "") + \
                f"나이 불일치(표기 {entry.age_or_group})"

        if entry.event_no is None and not entry.event_desc:
            # 이름만 나온 헤더 줄(선수 섹션형) → 다음 Event 줄에 붙인다
            pending = entry
            continue

        pending = None
        result.entries.append(entry)

    # 중복 제거: 같은 (선수, 이벤트, heat, lane) 는 한 번만
    seen: set[tuple] = set()
    unique: list[Entry] = []
    for e in result.entries:
        key = (e.swimmer_id, e.event_no, e.event_desc, e.heat, e.lane)
        if key in seen:
            continue
        seen.add(key)
        unique.append(e)
    result.entries = sorted(unique, key=Entry.sort_key)

    for e in result.entries:
        if e.needs_review:
            result.warnings.append(
                f"{e.swimmer_name} / Event {e.event_no or '?'}: {e.notes}"
            )
    return result
