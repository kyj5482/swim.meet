"""PDF → 텍스트 줄 추출 (pdfplumber, OCR 폴백)."""
from __future__ import annotations

from pathlib import Path

MIN_TEXT_CHARS = 80  # 이보다 적으면 스캔(이미지) PDF 로 간주


class ExtractionError(Exception):
    pass


def extract_lines(pdf_path: Path) -> list[str]:
    """PDF 의 모든 페이지에서 텍스트 줄을 추출한다.

    텍스트 레이어가 없으면(스캔본) OCR 폴백을 시도하고,
    OCR 의존성이 없으면 설치 안내와 함께 실패한다.
    """
    import pdfplumber

    lines: list[str] = []
    total_chars = 0
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            total_chars += len(text)
            lines.extend(text.splitlines())

    if total_chars >= MIN_TEXT_CHARS:
        return lines
    return _ocr_fallback(pdf_path)


def _ocr_fallback(pdf_path: Path) -> list[str]:
    try:
        import pdf2image  # type: ignore
        import pytesseract  # type: ignore
    except ImportError as exc:
        raise ExtractionError(
            f"{pdf_path.name}: 텍스트 레이어가 거의 없습니다(스캔본으로 추정). "
            "OCR 폴백을 쓰려면 `pip install pytesseract pdf2image` 와 "
            "tesseract-ocr, poppler 시스템 패키지를 설치해 주세요."
        ) from exc

    lines: list[str] = []
    for image in pdf2image.convert_from_path(str(pdf_path), dpi=300):
        text = pytesseract.image_to_string(image, lang="eng+kor")
        lines.extend(text.splitlines())
    if not any(line.strip() for line in lines):
        raise ExtractionError(f"{pdf_path.name}: OCR 결과가 비어 있습니다.")
    return lines
