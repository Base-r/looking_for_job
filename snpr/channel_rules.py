"""Особенности отдельных Telegram-каналов: служебный хвост поста и шапка.

Хвост (реклама, ссылки на соседние каналы) сбивает разбор: ссылка
«Удалёнка» на другой канал выглядит как удалённая работа.
"""

from __future__ import annotations

import re

# Ташкент по-русски, по-английски и по-узбекски (Toshkent, Toşkent, Тошкент)
TASHKENT = re.compile(r"ташкент|тошкент|ta(?:sh|s)kent|to(?:sh|\u015f|s\u0327)kent", re.I)

# каналы vseti.app: «Понравилась вакансия?» и меню соседних каналов
_VSETI_TAIL = re.compile(
    r"\n(?:Понравилась вакансия\?|[—–-]{3,}\n(?=.*(?:Разместить вакансию|Создать резюме))).*\Z", re.S
)
# @itjobsu дописывает ко всем постам памятку о мошенниках. Только для этого
# канала: в чужом посте такая строка может скрывать настоящую просьбу
_ITJOBSU_TAIL = re.compile(r"\n\u26a0[^\n]*(?:мошенник|scam|firibgar)[^\n]*(?:\n.*)?\Z", re.S)

_REMOTE = re.compile(r"удал[её]н|remote|masofaviy", re.I)
_FORMAT = re.compile(r"офис|ofis|on-?site|гибрид|gibrid|hybrid|удал[её]н|remote|masofaviy", re.I)


def strip_tail(channel: str, text: str) -> str:
    text = _VSETI_TAIL.sub("", text)
    if channel.lower() == "itjobsu":
        text = _ITJOBSU_TAIL.sub("", text)
    return text.strip()


def header(channel: str, text: str) -> tuple[str, bool] | None:
    """@itjobsu: вторая строка «Компания · Город · Формат» → (компания, удалёнка)."""
    lines = text.splitlines()
    if channel.lower() != "itjobsu" or len(lines) < 2:
        return None
    parts = [p.strip() for p in lines[1].split(" · ")]
    if not _FORMAT.search(parts[-1]):
        return None
    company = parts[0] if len(parts) > 1 and not TASHKENT.fullmatch(parts[0]) else ""
    return company, bool(_REMOTE.search(parts[-1]))
