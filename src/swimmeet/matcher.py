"""선수 이름 매칭: 표기 변형·대소문자·공백·한영 혼용에 관대한 비교."""
from __future__ import annotations

import difflib
import re

from .models import Swimmer

# "Hong, Gildong" / "Hong Gildong" / "홍길동" 형태의 이름 후보 토큰
_NAME_TOKEN_RE = re.compile(
    r"[A-Za-z가-힣][A-Za-z가-힣'.-]*(?:,?\s+[A-Za-z가-힣][A-Za-z가-힣'.-]*){0,3}"
)

FUZZY_THRESHOLD = 0.86


def normalize(s: str) -> str:
    """소문자화 + 한글/영문/숫자 외 문자 제거(공백·쉼표·점·하이픈 무시)."""
    return re.sub(r"[^a-z0-9가-힣]", "", s.lower())


def name_keys(name: str) -> set[str]:
    """등록 이름 1개에 대해 비교 가능한 정규화 키들(어순 뒤집기 포함)."""
    keys = {normalize(name)}
    parts = [p for p in re.split(r"[,\s]+", name.strip()) if p]
    if len(parts) >= 2:
        keys.add(normalize("".join(parts)))
        keys.add(normalize("".join(reversed(parts))))
        # "Last, First Middle" → First Middle Last
        if "," in name:
            last, rest = name.split(",", 1)
            keys.add(normalize(rest + last))
    return {k for k in keys if k}


class Match:
    def __init__(self, swimmer: Swimmer, matched_text: str, exact: bool, score: float):
        self.swimmer = swimmer
        self.matched_text = matched_text
        self.exact = exact
        self.score = score


def match_in_line(line: str, swimmers: list[Swimmer]) -> Match | None:
    """한 줄 안에서 등록 선수를 찾는다. 정확 일치 우선, 다음 유사도 매칭."""
    norm_line = normalize(line)
    if not norm_line:
        return None

    # 1) 정규화 부분문자열 일치 (어순 뒤집기 포함)
    for sw in swimmers:
        for nm in sw.names:
            for key in name_keys(nm):
                if key and key in norm_line:
                    return Match(sw, nm, exact=True, score=1.0)

    # 2) 줄에서 이름 후보 토큰을 뽑아 유사도 비교 (오타/철자 변형 대응)
    best: Match | None = None
    for token in _NAME_TOKEN_RE.findall(line):
        token_keys = name_keys(token)
        for sw in swimmers:
            for nm in sw.names:
                for nk in name_keys(nm):
                    for tk in token_keys:
                        if min(len(nk), len(tk)) < 4:
                            continue
                        ratio = difflib.SequenceMatcher(None, nk, tk).ratio()
                        if ratio >= FUZZY_THRESHOLD and (best is None or ratio > best.score):
                            best = Match(sw, token.strip(), exact=False, score=ratio)
    return best


def age_consistent(age_text: str, swimmer: Swimmer, meet_year: int) -> bool | None:
    """PDF 의 나이/연령그룹 표기가 등록 정보와 모순되지 않는지.

    반환: True(일치) / False(모순) / None(판단 불가).
    """
    expected = swimmer.expected_ages(meet_year)
    if not expected or not age_text:
        return None
    text = age_text.strip().lower()

    m = re.fullmatch(r"(\d{1,2})", text)
    if m:
        return int(m.group(1)) in expected

    m = re.fullmatch(r"(\d{1,2})\s*-\s*(\d{1,2})", text)  # "9-10"
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return any(lo <= a <= hi for a in expected)

    m = re.match(r"(\d{1,2})\s*&\s*(under|u)\b", text)  # "10 & Under"
    if m:
        return any(a <= int(m.group(1)) for a in expected)

    m = re.match(r"(\d{1,2})\s*&\s*(over|o)\b", text)  # "11 & Over"
    if m:
        return any(a >= int(m.group(1)) for a in expected)

    return None
