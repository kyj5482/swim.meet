# swim.meet — 에이전트 동작 규칙 / 컨벤션

수영 대회 Entry Sheet PDF → 아이별 출전 정보 Markdown/HTML → GitHub Pages 파이프라인.
원 요구사항은 `REQUEST.md` 참고.

## 명령

```bash
python scripts/run.py            # extract + build 전체 실행
python scripts/run.py extract    # input/*.pdf → data/*.json + meets/*.md
python scripts/run.py build      # meets/ + data/ → site/ (로컬 미리보기)
python scripts/run.py publish    # data/, meets/ 커밋·푸시 → Actions 가 Pages 배포
python -m pytest tests/ -q       # 테스트
```

## 아키텍처

- `src/swimmeet/pdf_extract.py` — pdfplumber 텍스트 추출, 스캔본이면 OCR 폴백(선택 의존성).
- `src/swimmeet/parser.py` — 규칙 기반 파싱. Event/Heat 헤더 컨텍스트를 추적하며
  등록 선수가 등장하는 줄을 해석한다. 지원 레이아웃: Hy-Tek Meet Program(Heat/Lane),
  Psych Sheet(미배정), 선수 섹션형(이름 줄 + `#12 ...` 이벤트 줄).
- `src/swimmeet/matcher.py` — 이름 정규화(공백·쉼표·대소문자·한영 무시) + 어순 뒤집기 +
  유사도 매칭. 생년 기준 나이 검증(`age_consistent`).
- `src/swimmeet/pipeline.py` — 대회 단위 멱등 갱신. 같은 meet_key 의 PDF 가 여럿이면
  mtime 최신본 채택, 기존 JSON 과 diff 요약 출력.
- `src/swimmeet/llm_extract.py` — LLM 보강 추출 훅. **현재 비활성**
  (`pipeline.USE_LLM_FALLBACK = False`). 활성화 시 `anthropic` 설치 + `ANTHROPIC_API_KEY` 필요.
- `.github/workflows/pages.yml` — main 푸시 시 `run.py build` → Pages 배포.
  Actions 빌드는 `config/swimmers.yaml` 없이 커밋된 `meets/`, `data/` 만으로 동작해야 한다.

## 불변 규칙

1. **개인정보**: `input/`(원본 PDF)과 `config/swimmers.yaml`(실명·생년)은 절대 커밋하지
   않는다(.gitignore). 단, 합의에 따라 생성물(meets/, data/)의 표기 이름은 실명을 쓴다.
2. **조용한 누락 금지**: 파싱이 불확실한 항목은 빼지 말고 `needs_review=True` 로 두어
   Markdown 에 `⚠️ 확인 필요` 로 표시한다. 출전 항목이 없으면 "출전 항목이 없습니다"를 명시한다.
3. **멱등성**: 같은 PDF 로 재실행하면 동일 결과(타임스탬프 제외). 신버전 PDF 는 같은
   대회 파일을 덮어쓴다.
4. **정렬**: 아이별 섹션 안에서는 Event 번호 순.
5. **커밋 메시지**: 대회 데이터 갱신은 `meet: {대회명} {일자} 업데이트` 형식
   (`run.py publish` 가 자동 생성).
6. 파서를 고치면 반드시 `tests/` 에 해당 레이아웃의 회귀 테스트를 추가한다.
