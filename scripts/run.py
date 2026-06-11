#!/usr/bin/env python3
"""수영 대회 Entry Sheet 파이프라인 실행 진입점.

사용법:
  python scripts/run.py            # extract + build (전체)
  python scripts/run.py extract    # PDF → JSON/Markdown 만
  python scripts/run.py build      # Markdown/JSON → site/ HTML 만
  python scripts/run.py publish    # data/meets 커밋 + 푸시 (Actions 가 배포)
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from swimmeet.config import ConfigError  # noqa: E402
from swimmeet.pipeline import Paths, build, extract_all  # noqa: E402


def cmd_publish(paths: Paths) -> int:
    changed = subprocess.run(
        ["git", "status", "--porcelain", "data", "meets"],
        cwd=paths.root, capture_output=True, text=True, check=True,
    ).stdout.strip()
    if not changed:
        print("커밋할 변경이 없습니다 (data/, meets/).")
        return 0

    # 커밋 메시지: meet: {대회명} {일자} 업데이트
    import json
    names = []
    for line in changed.splitlines():
        p = paths.root / line[3:].strip().strip('"')
        if p.suffix == ".json" and p.exists():
            meta = json.loads(p.read_text(encoding="utf-8")).get("meet", {})
            names.append(f"{meta.get('name', p.stem)} {meta.get('date', '')}".strip())
    summary = ", ".join(dict.fromkeys(names)) or "대회 데이터"
    message = f"meet: {summary} 업데이트"

    subprocess.run(["git", "add", "data", "meets"], cwd=paths.root, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=paths.root, check=True)
    subprocess.run(["git", "push"], cwd=paths.root, check=True)
    print(f"✓ 푸시 완료: {message}")
    print("  GitHub Actions 가 빌드/배포를 진행합니다 (Actions 탭에서 확인).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", default="all",
                        choices=["all", "extract", "build", "publish"])
    args = parser.parse_args()
    paths = Paths(ROOT)

    try:
        if args.command in ("all", "extract"):
            extract_all(paths)
        if args.command in ("all", "build"):
            build(paths)
        if args.command == "publish":
            return cmd_publish(paths)
    except ConfigError as exc:
        print(f"설정 오류: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
