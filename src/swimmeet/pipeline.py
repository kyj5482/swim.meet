"""전체 파이프라인: input/*.pdf → data/*.json → meets/*.md → site/."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from .config import load_swimmers
from .diff import summarize_changes
from .html_build import build_site
from .markdown_gen import render_meet_markdown
from .models import MeetResult
from .parser import parse_text
from .pdf_extract import ExtractionError, extract_lines

USE_LLM_FALLBACK = False  # llm_extract.py 참고. 활성화 전까지 규칙 기반만 사용.


class Paths:
    def __init__(self, root: Path):
        self.root = root
        self.config = root / "config" / "swimmers.yaml"
        self.input = root / "input"
        self.data = root / "data"
        self.meets = root / "meets"
        self.site = root / "site"


def _slug(s: str) -> str:
    s = re.sub(r"[^\w가-힣-]+", "-", s.strip().lower()).strip("-")
    return s or "meet"


def meet_key_for(result: MeetResult) -> str:
    base = _slug(result.name)[:60]
    return f"{result.date}-{base}" if result.date else base


def _received_iso(pdf: Path) -> str:
    return dt.datetime.fromtimestamp(pdf.stat().st_mtime).isoformat(timespec="seconds")


def extract_all(paths: Paths, verbose=print) -> list[MeetResult]:
    """input/ 의 모든 PDF 를 추출해 대회별 JSON/MD 를 갱신한다.

    같은 대회의 PDF 가 여럿이면 수정시각(mtime)이 가장 최신인 파일을 채택한다.
    """
    swimmers = load_swimmers(paths.config)
    pdfs = sorted(paths.input.glob("*.pdf")) + sorted(paths.input.glob("*.PDF"))
    if not pdfs:
        verbose(f"input/ 에 PDF 가 없습니다: {paths.input}")
        return []

    # 1) 각 PDF 파싱
    parsed: list[tuple[Path, MeetResult]] = []
    for pdf in pdfs:
        try:
            lines = extract_lines(pdf)
        except ExtractionError as exc:
            verbose(f"⚠️ {exc}")
            continue
        result = parse_text(lines, swimmers, source_name=pdf.name)
        result.meet_key = meet_key_for(result)
        result.version_received = _received_iso(pdf)
        parsed.append((pdf, result))
        verbose(f"· {pdf.name}: '{result.name}' — 매칭 {len(result.entries)}건")

    # 2) 같은 대회(meet_key)별로 최신 버전만 채택
    latest: dict[str, tuple[Path, MeetResult]] = {}
    for pdf, result in parsed:
        cur = latest.get(result.meet_key)
        if cur is None or pdf.stat().st_mtime > cur[0].stat().st_mtime:
            latest[result.meet_key] = (pdf, result)
    for pdf, result in parsed:
        chosen = latest[result.meet_key][0]
        if chosen != pdf:
            verbose(f"· {pdf.name} 은(는) 구버전으로 판단되어 건너뜀 (최신: {chosen.name})")

    # 3) JSON / Markdown 갱신 (+ 이전 결과와 diff)
    paths.data.mkdir(exist_ok=True)
    paths.meets.mkdir(exist_ok=True)
    results = []
    for key, (pdf, result) in sorted(latest.items()):
        result.generated_at = dt.datetime.now().isoformat(timespec="seconds")
        json_path = paths.data / f"{key}.json"
        if json_path.exists():
            old = MeetResult.from_dict(json.loads(json_path.read_text(encoding="utf-8")))
            changes = summarize_changes(old, result)
            if changes:
                verbose(f"\n[{result.name}] 변경분:")
                for line in changes:
                    verbose(f"  {line}")
            else:
                verbose(f"[{result.name}] 변경 없음")

        payload = result.to_dict()
        payload["swimmers"] = {s.id: s.shown_name for s in swimmers}
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        md_path = paths.meets / f"{key}.md"
        md_path.write_text(render_meet_markdown(result, swimmers), encoding="utf-8")
        verbose(f"✓ {md_path.relative_to(paths.root)} / {json_path.relative_to(paths.root)} 갱신")
        results.append(result)

        if not result.entries:
            verbose(f"  (참고) '{result.name}' 에서 등록 선수의 출전 항목을 찾지 못했습니다.")
    return results


def build(paths: Paths, verbose=print) -> None:
    written = build_site(paths.meets, paths.data, paths.site)
    verbose(f"✓ site/ 에 {len(written)}개 파일 생성 (index: {paths.site / 'index.html'})")
