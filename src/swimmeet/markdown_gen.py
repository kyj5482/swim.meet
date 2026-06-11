"""MeetResult → 대회별 Markdown (REQUEST.md 6-1 템플릿)."""
from __future__ import annotations

from .models import MeetResult, Swimmer


def _fmt(v) -> str:
    return "" if v is None else str(v)


def render_meet_markdown(result: MeetResult, swimmers: list[Swimmer]) -> str:
    by_id = {s.id: s for s in swimmers}
    lines: list[str] = []
    title_date = f" ({result.date})" if result.date else ""
    lines.append(f"# {result.name}{title_date}")
    lines.append("")
    if result.venue:
        lines.append(f"- 장소: {result.venue}")
    lines.append(f"- 원본 PDF: {result.source_pdf} (버전/수신일: {result.version_received})")
    lines.append(f"- 생성/갱신 시각: {result.generated_at}")
    lines.append("")

    entries_by_swimmer: dict[str, list] = {}
    for e in result.entries:
        entries_by_swimmer.setdefault(e.swimmer_id, []).append(e)

    # 등록 순서대로 아이별 섹션 (출전 없는 아이도 명시)
    for sw in swimmers:
        entries = entries_by_swimmer.get(sw.id, [])
        age = ""
        if entries and entries[0].age_or_group:
            age = f" (만 {entries[0].age_or_group}세)" if entries[0].age_or_group.isdigit() \
                else f" ({entries[0].age_or_group})"
        lines.append(f"## {sw.shown_name}{age}")
        lines.append("")
        if not entries:
            lines.append("이 대회에 출전 항목이 없습니다.")
            lines.append("")
            continue
        lines.append("| Event | 종목 | Heat | Lane | Entry Time | 비고 |")
        lines.append("|------:|------|-----:|-----:|-----------:|------|")
        for e in sorted(entries, key=lambda x: x.sort_key()):
            note = "⚠️ 확인 필요" if e.needs_review else ""
            if e.notes and e.needs_review:
                note += f" ({e.notes})"
            lines.append(
                f"| {_fmt(e.event_no)} | {e.event_desc or '-'} | {_fmt(e.heat)} "
                f"| {_fmt(e.lane)} | {e.entry_time or 'NT'} | {note} |"
            )
        lines.append("")

    if result.warnings:
        lines.append("---")
        lines.append("")
        lines.append("**⚠️ 확인 필요 항목**")
        lines.append("")
        for w in result.warnings:
            lines.append(f"- {w}")
        lines.append("")
    return "\n".join(lines)
