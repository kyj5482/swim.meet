# swim.meet

수영 대회 Entry Sheet PDF에서 우리 아이들의 출전 정보(Event / Heat / Lane / Entry Time)를
추출해 대회별 페이지로 정리하고 GitHub Pages 로 공개하는 파이프라인.

## 처음 한 번 설정

```bash
pip install -r requirements.txt
cp config/swimmers.example.yaml config/swimmers.yaml
# swimmers.yaml 에 아이 이름(표기 변형 포함)·생년·팀을 채운다 (커밋되지 않음)
```

GitHub Pages: 저장소 **Settings → Pages → Source 를 "GitHub Actions"** 로 설정한다.
이후 `meets/`·`data/` 가 main 에 푸시될 때마다 자동으로 빌드/배포된다.

## 평소 사용 흐름

1. 코치가 보낸 PDF 를 `input/` 에 저장한다.
2. 실행:
   ```bash
   python scripts/run.py          # 추출 + 로컬 HTML 빌드
   open site/index.html           # 결과 미리보기
   ```
3. 이상 없으면 퍼블리시:
   ```bash
   python scripts/run.py publish  # data/, meets/ 커밋·푸시 → Actions 가 배포
   ```
4. 갱신된 PDF 가 오면 다시 `input/` 에 넣고 재실행 — 같은 대회는 최신본(파일 수정시각
   기준)으로 안전하게 덮어쓰이고, 바뀐 Heat/Lane/기록이 콘솔에 diff 로 요약된다.

### 단계별 실행

```bash
python scripts/run.py extract   # PDF → data/*.json + meets/*.md 만
python scripts/run.py build     # site/ HTML 만
python scripts/run.py publish   # 커밋/푸시만
```

## 동작 방식

- `pdfplumber` 로 텍스트 추출 (스캔본은 `pytesseract`+`pdf2image` 설치 시 OCR 폴백).
- 등록된 이름의 표기 변형(한/영, 어순, 쉼표)을 정규화해 매칭하고, 생년으로 나이를 검증해
  동명이인을 거른다. 애매한 매칭·나이 불일치는 자동 채택하지 않고 `⚠️ 확인 필요` 로 표시된다.
- 중간 산출물 `data/<대회>.json` 으로 추출 결과를 검증할 수 있다.
- 규칙 파싱이 어려운 포맷을 만나면 LLM 보강 경로(`src/swimmeet/llm_extract.py`)를
  활성화할 수 있다 (Anthropic API, 현재 비활성).

## 디렉토리

```
config/swimmers.yaml   아이 등록 정보 (gitignore — 실명·생년 보호)
input/                 원본 PDF (gitignore)
data/                  정규화 JSON (커밋됨 — 검증/이력용)
meets/                 대회별 Markdown (커밋됨)
site/                  로컬 빌드 HTML (gitignore — 배포는 Actions 가 수행)
src/swimmeet/          파싱·매칭·렌더 코드
scripts/run.py         실행 진입점
```
