"""Свой город ([geo.city_names]) узнаётся на сайтах и в постах Telegram."""

from __future__ import annotations

from typing import Any

from snpr.home_city import HomeCities
from snpr.sources import ExternalSources

MOSCOW = {"1": ["Москва", "Москв", "Moscow"]}


def test_marks_site_city_and_telegram_text() -> None:
    cities = HomeCities(MOSCOW)
    site: dict[str, Any] = {"id": "hc:1", "area": {"id": "", "name": "Москва"}}
    post: dict[str, Any] = {"id": "tg:c/1", "name": "Дизайнер", "description": "Офис в Москве", "area": {"id": "", "name": ""}}
    cities.mark(site)
    cities.mark(post)
    assert site["area"] == post["area"] == {"id": "1", "name": "Москва"}
    assert cities.names == ["Москва"]


def test_other_city_and_known_id_stay() -> None:
    cities = HomeCities(MOSCOW)
    kazan: dict[str, Any] = {"id": "hc:1", "area": {"id": "", "name": "Казань"}, "description": "клиенты в Москве"}
    known: dict[str, Any] = {"id": "tg:c/1", "area": {"id": "2759", "name": "Ташкент"}, "description": "Москва"}
    cities.mark(kazan)
    cities.mark(known)
    assert kazan["area"]["id"] == "" and known["area"]["id"] == "2759"
    assert HomeCities(None).find("Москва") is None


def test_superjob_searches_configured_towns(monkeypatch) -> None:
    monkeypatch.setenv("SJ_KEY", "k")
    source = ExternalSources({"superjob": True}, city_names=MOSCOW).active["superjob"]
    assert source.scopes == [{"place_of_work": 2}, {"town": "Москва"}]
