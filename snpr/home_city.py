"""Ваши города на внешних сайтах и в Telegram: [geo.city_names] в конфиге.

У вакансий hh есть ID города, у остальных источников — только название или
текст. Здесь название превращается в ID, чтобы офис в вашем городе прошёл
фильтр [geo].areas. Ташкент источники узнают сами.
"""

from __future__ import annotations

import re
from typing import Any, Mapping


class HomeCities:
    def __init__(self, city_names: Mapping[str, Any] | None = None):
        self._cities: list[tuple[str, str, re.Pattern[str]]] = []
        for area_id, names in (city_names or {}).items():
            words = [str(n).strip() for n in ([names] if isinstance(names, str) else names) if str(n).strip()]
            if words:
                pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + ")", re.I)
                self._cities.append((str(area_id), words[0], pattern))

    @property
    def names(self) -> list[str]:
        """Полные названия — для поиска по городу (SuperJob)."""
        return [name for _, name, _ in self._cities]

    def find(self, text: str) -> dict[str, str] | None:
        for area_id, name, pattern in self._cities:
            if pattern.search(text):
                return {"id": area_id, "name": name}
        return None

    def mark(self, vacancy: dict[str, Any]) -> None:
        """Проставить ID города, если источник его не знает."""
        area = vacancy.get("area") or {}
        if area.get("id"):
            return
        text = str(area.get("name") or "")
        if not text and str(vacancy.get("id") or "").startswith("tg:"):
            text = f"{vacancy.get('name') or ''}\n{vacancy.get('description') or ''}"
        if city := self.find(text):
            vacancy["area"] = city
