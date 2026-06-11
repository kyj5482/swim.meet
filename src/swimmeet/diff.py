"""대회 재추출 시 이전 결과(JSON)와의 변경분 요약."""
from __future__ import annotations

from .models import Entry, MeetResult

_FIELDS = [("heat", "Heat"), ("lane", "Lane"), ("entry_time", "Entry Time"),
           ("event_desc", "종목")]


def _key(e: Entry) -> tuple:
    return (e.swimmer_id, e.event_no, e.event_desc if e.event_no is None else "")


def summarize_changes(old: MeetResult, new: MeetResult) -> list[str]:
    """사람이 읽을 변경 요약 줄 목록. 변경 없으면 빈 리스트."""
    old_map = {_key(e): e for e in old.entries}
    new_map = {_key(e): e for e in new.entries}
    lines: list[str] = []

    for key, ne in new_map.items():
        oe = old_map.get(key)
        label = f"{ne.swimmer_name} Event {ne.event_no or '?'} ({ne.event_desc or '-'})"
        if oe is None:
            lines.append(f"+ 추가: {label} — Heat {ne.heat} Lane {ne.lane} {ne.entry_time}")
            continue
        changes = []
        for attr, name in _FIELDS:
            ov, nv = getattr(oe, attr), getattr(ne, attr)
            if ov != nv:
                changes.append(f"{name} {ov} → {nv}")
        if changes:
            lines.append(f"~ 변경: {label} — " + ", ".join(changes))

    for key, oe in old_map.items():
        if key not in new_map:
            lines.append(
                f"- 삭제: {oe.swimmer_name} Event {oe.event_no or '?'} ({oe.event_desc or '-'})"
            )
    return lines
