"""Проверка настроек: `python -m snpr check`. Обязательное проверяется и перед
поиском, иначе бот искал бы и оценивал по чужому примеру профиля."""

from __future__ import annotations

import os
from typing import Any, Mapping

from .personal import letter_style_path, load_letter_style, load_profile, profile_path

TEMPLATE_MARK = "ЗАПОЛНИТЕ"


def problems(config: Mapping[str, Any]) -> list[str]:
    """Без чего искать нельзя."""
    out = []
    search = config.get("search") or {}
    sources = search.get("sources") or {}
    if not (search.get("queries") or sources.get("professional_roles")):
        out.append("нет поисковых запросов: [search] queries в snpr/config.local.toml")
    for path, text in (
        (profile_path(config), load_profile(config)),
        (letter_style_path(config), load_letter_style(config)),
    ):
        if not text:
            out.append(f"нет файла {path.name}: скопируйте его из папки examples")
        elif TEMPLATE_MARK in text:
            out.append(f"{path.name}: заполните места со словом «{TEMPLATE_MARK}»")
    key = os.environ.get("SNE_AI_API_KEY", "").strip()
    if not key or key == "sk-your-key":
        out.append("нет ключа ИИ: SNE_AI_API_KEY в .env")
    return out


def sources_state(config: Mapping[str, Any]) -> list[tuple[str, bool, str]]:
    """(источник, работает ли, что сделать)."""
    cfg = (config.get("search") or {}).get("sources") or {}

    def state(name: str, flag: str, needs: list[tuple[bool, str]]) -> tuple[str, bool, str]:
        if not cfg.get(flag):
            return name, False, "выключен"
        missing = [text for ok, text in needs if not ok]
        return name, not missing, "; ".join(missing)

    env = os.environ.get
    telethon = str(cfg.get("telegram_backend") or "web") == "telethon"
    return [
        state("Telegram", "telegram", [
            (bool(cfg.get("telegram_channels")), "добавьте telegram_channels"),
            (not telethon or bool(env("TG_API_ID") and env("TG_API_HASH")), "нет TG_API_ID и TG_API_HASH в .env"),
        ]),
        state("GeekJob", "geekjob", []),
        state("Habr Career", "habr", [(bool(cfg.get("habr_queries")), "добавьте habr_queries")]),
        state("SuperJob", "superjob", [
            (bool(env("SJ_KEY")), "нет SJ_KEY в .env"),
            (bool(cfg.get("superjob_queries")), "добавьте superjob_queries"),
        ]),
        state("Talent Move", "talent_move", [
            (bool(cfg.get("talent_move_categories")), "добавьте talent_move_categories"),
        ]),
    ]


def run_check(config: Mapping[str, Any]) -> int:
    found = problems(config)
    for text in found:
        print(f"[!] {text}")
    if not found:
        print("[ok] Обязательные настройки заполнены.")
    print("\nДополнительные источники (без них поиск идёт по hh):")
    for name, ok, note in sources_state(config):
        print(f"  {'[ok]' if ok else '[--]'} {name}{': ' + note if note else ''}")
    print("\nВход в hh проверяется так: python -m snpr resumes")
    return 1 if found else 0
