"""수영 대회 Entry 데이터 모델."""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field


@dataclass
class Swimmer:
    """config/swimmers.yaml 에 등록된 아이 한 명."""

    id: str
    names: list[str]
    birth_year: int | None = None
    age: int | None = None
    team: str | None = None
    display_name: str | None = None  # 페이지에 표기할 이름(미지정 시 names[0])

    @property
    def shown_name(self) -> str:
        return self.display_name or self.names[0]

    def expected_ages(self, meet_year: int) -> set[int] | None:
        """대회 연도 기준으로 가능한 나이 집합(생일 전/후)."""
        if self.birth_year:
            base = meet_year - self.birth_year
            return {base - 1, base}
        if self.age is not None:
            return {self.age - 1, self.age, self.age + 1}
        return None


@dataclass
class Entry:
    """선수 1명의 출전 항목 1건."""

    swimmer_id: str
    swimmer_name: str          # PDF 에 표기된 이름
    age_or_group: str = ""
    team: str = ""
    event_no: int | None = None
    event_desc: str = ""
    distance_m: int | None = None
    stroke: str = ""
    heat: int | None = None
    lane: int | None = None
    entry_time: str = ""       # "38.21" / "1:32.10" / "NT"
    confidence: str = "high"   # high | low
    needs_review: bool = False
    notes: str = ""

    def sort_key(self) -> tuple:
        return (self.event_no if self.event_no is not None else 9999, self.heat or 0)

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Entry":
        known = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class MeetResult:
    """대회 1개에 대한 추출 결과(정규화 JSON 의 메모리 표현)."""

    meet_key: str              # 파일명/슬러그 (예: 2026-spring-open)
    name: str
    date: str = ""             # ISO (YYYY-MM-DD) 또는 빈 문자열
    venue: str = ""
    source_pdf: str = ""
    version_received: str = ""  # 원본 PDF mtime ISO
    generated_at: str = ""
    entries: list[Entry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "meet": {
                "key": self.meet_key,
                "name": self.name,
                "date": self.date,
                "venue": self.venue,
                "source_pdf": self.source_pdf,
                "version_received": self.version_received,
                "generated_at": self.generated_at,
            },
            "entries": [e.to_dict() for e in self.entries],
            "warnings": self.warnings,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "MeetResult":
        m = d.get("meet", {})
        return cls(
            meet_key=m.get("key", ""),
            name=m.get("name", ""),
            date=m.get("date", ""),
            venue=m.get("venue", ""),
            source_pdf=m.get("source_pdf", ""),
            version_received=m.get("version_received", ""),
            generated_at=m.get("generated_at", ""),
            entries=[Entry.from_dict(e) for e in d.get("entries", [])],
            warnings=list(d.get("warnings", [])),
        )
