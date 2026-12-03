"""Подборки вакансий в Telegram-каналах: один пост → отдельные вакансии.

В подборке у каждой вакансии есть только название, компания и ссылка.
Описание бот читает по ссылке только с разрешённых сайтов (site_reader.py);
у остальных оценка и письмо строятся по названию.

id строится по адресу вакансии («tg:youngjunior.ru/project/jobs/1»), а не по
номеру поста: одну вакансию публикуют в нескольких каналах и несколько дней.
"""

from __future__ import annotations

import re
from typing import Any, Mapping
from urllib.parse import urlsplit

from .apply_link import choose, clean_url
from .channel_rules import TASHKENT
from .geekjob import _experience

PREFIX = "tg:"
NO_DESCRIPTION = "Вакансия из подборки: полного описания нет, известны только название и компания."
# «Project Manager в Ростелеком»: компания — после последнего « в »
_IN_COMPANY = re.compile(r"^(.+)\s+в\s+([«\"“A-ZА-ЯЁ0-9].*)$", re.S)
_AFTER_LINK = re.compile(r"^\s*(?:в|at|@|[-—–|/])\s+(.+)$")


def is_digest_id(vacancy_id: str) -> bool:
    """В id вакансии из подборки стоит адрес сайта; в имени канала точки не бывает."""
    return vacancy_id.startswith(PREFIX) and "." in vacancy_id[len(PREFIX):].split("/", 1)[0]


def digest_text(vacancy: Mapping[str, Any]) -> str:
    """«Описание» для оценки: всё, что известно из подборки."""
    company = str((vacancy.get("employer") or {}).get("name") or "")
    lines = [str(vacancy.get("name") or "")]
    if company and not company.startswith("@"):
        lines.append(f"Компания: {company}")
    if extra := str(vacancy.get("digest") or ""):
        lines.append(extra)
    if not vacancy.get("digest_full"):  # описание не прочитано с сайта
        lines.append(NO_DESCRIPTION)
    return "\n".join(lines)


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def split_digest(post: Mapping[str, Any], links: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """post — подборка, разобранная как обычный пост; links — (адрес, подпись)."""
    lines = [_squash(ln) for ln in str(post.get("description") or "").splitlines() if ln.strip()]
    labels = [(url.strip(), _squash(label)) for url, label in links]
    # строка каждой ссылки: подписи идут в посте по порядку
    placed: list[tuple[int, str, str]] = []
    at = 0
    for url, label in labels:
        row = next((i for i in range(at, len(lines)) if label and label in lines[i]), None)
        if row is not None:
            at = row
            placed.append((row, url, label))
    linked = {row for row, _, _ in placed}
    if lines and re.search(r"\bв офис", lines[0], re.I):
        return []  # «Подборка … в офис»: не удалёнка

    out: list[dict[str, Any]] = []
    for row, url, label in placed:
        # свои посты канала, приглашения и реклама в Telegram — не вакансии
        apply = choose([(url, "")], "")
        if apply is None:
            continue
        name, company = label, ""
        if m := _AFTER_LINK.match(lines[row].split(label, 1)[1]):
            company = m.group(1)
        elif m := _IN_COMPANY.match(label):
            name, company = m.group(1), m.group(2)
        section = next(
            (lines[i].rstrip(":") for i in range(row - 1, 0, -1) if i not in linked and lines[i].endswith(":")), ""
        )
        after = row + 1
        detail = lines[after] if after < len(lines) and after not in linked and not lines[after].endswith(":") else ""
        parts = urlsplit(clean_url(url))
        vid = f"{parts.netloc.lower().removeprefix('www.')}{parts.path.rstrip('/')}"
        vacancy: dict[str, Any] = {
            "id": PREFIX + vid + (f"?{parts.query}" if parts.query else ""),
            "name": name[:120],
            "employer": {"name": company[:80] or f"@{post.get('channel')}"},
            "area": (
                {"id": "2759", "name": "Ташкент"}
                if TASHKENT.search(f"{lines[row]} {detail}") else {"id": "", "name": ""}
            ),
            "salary": None,
            # «удалённо» в заголовке подборки относится ко всем её вакансиям
            "work_format": (
                [{"id": "REMOTE"}] if re.search(r"удал[её]н|remote", f"{lines[0]} {detail}", re.I) else []
            ),
            "published_at": post.get("published_at") or "",
            "alternate_url": post.get("alternate_url") or "",
            "source": post.get("source"),
            "channel": post.get("channel"),
            "internship": bool(re.search(r"стаж[её]р|стажировк|intern\b", f"{name} {section}", re.I)),
            "links": [url],
            "apply": apply if apply["kind"] == "hh" else {**apply, "label": parts.netloc.removeprefix("www.")},
            "digest": "\n".join(x for x in (lines[0], section, detail) if x),
        }
        if exp := _experience(name, f"{section} {detail}"):
            vacancy["experience"] = exp
        vacancy["description"] = digest_text(vacancy)
        out.append(vacancy)
    return out
