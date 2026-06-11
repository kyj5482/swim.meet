"""LLM(Anthropic API) 보강 추출 — 현재 비활성 훅.

규칙 기반 파싱이 불안정한 PDF 가 나타나면 이 모듈을 활성화한다.
활성화 방법: `pip install anthropic` 후 환경변수 ANTHROPIC_API_KEY 를 설정하고
pipeline.extract_one() 의 USE_LLM_FALLBACK 을 True 로 바꾼다.
"""
from __future__ import annotations

import json
import os

EXTRACTION_PROMPT = """\
다음은 수영 대회 Entry Sheet PDF 에서 추출한 텍스트입니다.
아래 선수들의 출전 항목을 모두 찾아 JSON 으로만 답하세요.

선수 목록: {swimmers}

JSON 스키마:
{{"meet": {{"name": str, "date": "YYYY-MM-DD", "venue": str}},
 "entries": [{{"swimmer_id": str, "swimmer_name": str, "age_or_group": str,
   "team": str, "event_no": int, "event_desc": str, "heat": int|null,
   "lane": int|null, "entry_time": str, "confidence": "high"|"low",
   "notes": str}}]}}

확신이 없는 값은 confidence 를 "low" 로 표시하고 notes 에 이유를 적으세요.
추측으로 값을 만들지 마세요.

--- PDF 텍스트 ---
{text}
"""


def llm_extract(text: str, swimmers_desc: str) -> dict:
    """Claude API 로 스키마 강제 JSON 추출. ANTHROPIC_API_KEY 필요."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY 환경변수가 설정되어 있지 않습니다.")
    import anthropic  # type: ignore

    client = anthropic.Anthropic()
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8000,
        messages=[{
            "role": "user",
            "content": EXTRACTION_PROMPT.format(swimmers=swimmers_desc, text=text[:150000]),
        }],
    )
    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    return json.loads(raw)
