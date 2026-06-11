from swimmeet.matcher import age_consistent, match_in_line, normalize
from swimmeet.models import Swimmer

SW = [
    Swimmer(id="c1", names=["Hong Gildong", "홍길동"], birth_year=2016),
    Swimmer(id="c2", names=["Hong Gilsun", "홍길순"], birth_year=2018),
]


def test_normalize():
    assert normalize("Hong, Gil-Dong ") == "honggildong"
    assert normalize("홍 길동") == "홍길동"


def test_exact_match_last_first():
    m = match_in_line("4 Hong, Gildong 10 ABC Swim Club 38.21", SW)
    assert m and m.swimmer.id == "c1" and m.exact


def test_reversed_order_match():
    m = match_in_line("Gildong Hong 10 ABC 38.21", SW)
    assert m and m.swimmer.id == "c1" and m.exact


def test_korean_match():
    m = match_in_line("3번 레인 홍길순 8세 ABC 수영클럽", SW)
    assert m and m.swimmer.id == "c2"


def test_fuzzy_match_flags_low_confidence():
    m = match_in_line("4 Hong, Gildon 10 ABC 38.21", SW)  # 오타
    assert m and m.swimmer.id == "c1" and not m.exact


def test_no_match():
    assert match_in_line("4 Kim, Cheolsu 10 XYZ 40.00", SW) is None


def test_age_consistent():
    sw = SW[0]  # birth_year 2016 → 2026년 대회면 9~10세
    assert age_consistent("10", sw, 2026) is True
    assert age_consistent("9-10", sw, 2026) is True
    assert age_consistent("10 & Under", sw, 2026) is True
    assert age_consistent("13", sw, 2026) is False
    assert age_consistent("11 & Over", sw, 2026) is False
    assert age_consistent("", sw, 2026) is None
