from swimmeet.diff import summarize_changes
from swimmeet.models import Swimmer
from swimmeet.parser import parse_event_desc, parse_text

SW = [
    Swimmer(id="c1", names=["Hong Gildong", "홍길동"], birth_year=2016, team="ABC Swim Club"),
    Swimmer(id="c2", names=["Hong Gilsun", "홍길순"], birth_year=2018),
]

PROGRAM_TEXT = """\
2026 Spring Open Swim Meet
Aquatic Center — March 14, 2026
Meet Program

Event 12 Girls 9-10 50 LC Meter Freestyle
Heat 3 of 5
Lane Name Age Team Seed Time
1 Kim, Yuna 9 XYZ 41.05
4 Hong, Gildong 10 ABC Swim Club 38.21
6 Lee, Suji 10 DEF NT

Event 27 Girls 9-10 100 LC Meter Backstroke
Heat 5 of 6
2 Hong, Gildong 10 ABC Swim Club 1:32.10

Event 31 Girls 8 & Under 50 LC Meter Breaststroke
Heat 1 of 2
5 Hong, Gilsun 8 ABC Swim Club NT
""".splitlines()


def test_program_format():
    r = parse_text(PROGRAM_TEXT, SW, "spring_open_v1.pdf")
    assert r.date == "2026-03-14"
    assert "2026 Spring Open" in r.name
    assert len(r.entries) == 3

    e1 = [e for e in r.entries if e.swimmer_id == "c1" and e.event_no == 12][0]
    assert (e1.heat, e1.lane, e1.entry_time) == (3, 4, "38.21")
    assert e1.event_desc == "Girls 9-10 50 LC Meter Freestyle"
    assert e1.distance_m == 50 and e1.stroke == "Freestyle"
    assert not e1.needs_review

    e2 = [e for e in r.entries if e.event_no == 27][0]
    assert (e2.heat, e2.lane, e2.entry_time) == (5, 2, "1:32.10")

    e3 = [e for e in r.entries if e.swimmer_id == "c2"][0]
    assert e3.entry_time == "NT" and e3.lane == 5


PSYCH_TEXT = """\
2026 Summer Classic Psych Sheet
June 20, 2026

Event 5 Girls 10 & Under 100 Freestyle
12 Hong, Gildong 10 ABC Swim Club 1:25.40
13 Park, Jimin 9 QRS 1:26.00
""".splitlines()


def test_psych_format_no_heat_lane():
    r = parse_text(PSYCH_TEXT, SW, "summer.pdf")
    assert len(r.entries) == 1
    e = r.entries[0]
    assert e.event_no == 5 and e.heat is None and e.lane is None
    assert e.entry_time == "1:25.40"


INLINE_TEXT = """\
2026 Fall Invitational
2026-10-03 City Pool

Hong, Gildong (10) ABC Swim Club
#12 Girls 9-10 50m Free Heat 3 Lane 4 Seed: 38.21
""".splitlines()


def test_inline_heat_lane():
    r = parse_text(INLINE_TEXT, SW, "fall.pdf")
    entries = [e for e in r.entries if e.event_no == 12]
    assert entries, [e.to_dict() for e in r.entries]
    e = entries[0]
    assert e.heat == 3 and e.lane == 4 and e.entry_time == "38.21"


def test_age_mismatch_flagged():
    text = [
        "2026 Some Meet",
        "Event 3 Girls 13-14 50 Freestyle",
        "Heat 1 of 1",
        "4 Hong, Gildong 14 ABC 32.00",  # 등록 생년(2016)과 모순되는 나이
    ]
    r = parse_text(text, SW, "x.pdf", meet_year_hint=2026)
    assert len(r.entries) == 1
    assert r.entries[0].needs_review and "나이 불일치" in r.entries[0].notes
    assert r.warnings


def test_no_entries_for_unknown_meet():
    r = parse_text(["2026 Other Meet", "Event 1 Boys 50 Free", "1 Kim, A 10 X 30.00"],
                   SW, "other.pdf")
    assert r.entries == []


def test_parse_event_desc():
    assert parse_event_desc("Girls 9-10 50m Freestyle") == (50, "Freestyle")
    assert parse_event_desc("Boys 11-12 200 IM") == (200, "IM")
    assert parse_event_desc("여자 9-10세 50m 배영") == (50, "Backstroke")


def test_diff_summary():
    old = parse_text(PROGRAM_TEXT, SW, "v1.pdf")
    new_text = [l.replace("4 Hong, Gildong 10 ABC Swim Club 38.21",
                          "5 Hong, Gildong 10 ABC Swim Club 37.95") for l in PROGRAM_TEXT]
    new = parse_text(new_text, SW, "v2.pdf")
    changes = summarize_changes(old, new)
    assert any("Lane 4 → 5" in c for c in changes)
    assert any("38.21 → 37.95" in c for c in changes)
