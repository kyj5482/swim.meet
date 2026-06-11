"""swimmers.yaml 로더."""
from __future__ import annotations

from pathlib import Path

import yaml

from .models import Swimmer


class ConfigError(Exception):
    pass


def load_swimmers(path: Path) -> list[Swimmer]:
    if not path.exists():
        example = path.with_name("swimmers.example.yaml")
        raise ConfigError(
            f"설정 파일이 없습니다: {path}\n"
            f"{example.name} 을 복사해 {path.name} 으로 만들고 아이 정보를 채워 주세요."
        )
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    swimmers = []
    for item in raw.get("swimmers", []):
        if not item.get("id") or not item.get("names"):
            raise ConfigError(f"swimmers 항목에 id/names 가 필요합니다: {item}")
        if not item.get("birth_year") and item.get("age") is None:
            raise ConfigError(
                f"'{item['id']}' 에 birth_year(권장) 또는 age 중 하나가 필요합니다."
            )
        swimmers.append(
            Swimmer(
                id=str(item["id"]),
                names=[str(n) for n in item["names"]],
                birth_year=item.get("birth_year"),
                age=item.get("age"),
                team=item.get("team"),
                display_name=item.get("display_name"),
            )
        )
    if not swimmers:
        raise ConfigError(f"{path} 에 등록된 swimmers 가 없습니다.")
    return swimmers
